"""
RugCheck API Adapter

Provides LP lock verification and token security analysis using the free RugCheck API.
This replaces the need to penalize tokens for missing LP data - we now get definitive status.

API Endpoint: https://api.rugcheck.xyz/v1/tokens/{token_address}/report
Documentation: https://api.rugcheck.xyz/swagger/index.html

Created: Dec 8, 2025
"""

import requests
import logging
import time
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
from functools import lru_cache
import threading

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LPLockStatus(Enum):
    """Definitive LP lock status from RugCheck"""
    LOCKED = "locked"       # LP is locked or burned - SAFE
    UNLOCKED = "unlocked"   # LP is NOT locked - HIGH RUG RISK
    UNKNOWN = "unknown"     # Could not determine (API error)


@dataclass
class RugCheckResult:
    """Result from RugCheck API analysis"""
    token_address: str
    lp_status: LPLockStatus
    lp_burned_pct: float          # 0-100 percentage of LP burned
    lp_locked_pct: float          # 0-100 percentage of LP locked
    mint_authority_disabled: bool  # True = can't mint more tokens
    freeze_authority_disabled: bool  # True = can't freeze wallets
    top_holder_pct: float         # Percentage held by top holder
    risk_score: int               # 0-100 risk score (lower = safer)
    risk_level: str               # "Good", "Warn", "Danger"
    is_safe: bool                 # Overall safety assessment
    raw_data: Dict[str, Any]      # Full API response for debugging
    error: Optional[str] = None   # Error message if failed
    
    def is_lp_safe(self) -> bool:
        """Returns True if LP is locked/burned (safe from rug)"""
        return self.lp_status == LPLockStatus.LOCKED
    
    def get_lp_lock_source(self) -> str:
        """Returns human-readable LP lock source"""
        if self.lp_burned_pct >= 95:
            return f"LP burned {self.lp_burned_pct:.1f}%"
        elif self.lp_locked_pct >= 95:
            return f"LP locked {self.lp_locked_pct:.1f}%"
        elif self.lp_burned_pct + self.lp_locked_pct >= 95:
            return f"LP {self.lp_burned_pct:.1f}% burned + {self.lp_locked_pct:.1f}% locked"
        elif self.lp_status == LPLockStatus.UNLOCKED:
            return "LP NOT locked (rug risk)"
        else:
            return "LP status unknown"


class RugCheckAdapter:
    """
    Adapter for RugCheck API - provides LP lock verification for Solana tokens.
    
    Features:
    - Free API (no key required)
    - Caching to reduce API calls
    - Rate limiting to avoid blocks
    - Comprehensive security analysis
    """
    
    BASE_URL = "https://api.rugcheck.xyz/v1"
    
    # Rate limiting: max 10 requests per second
    _rate_limit_lock = threading.Lock()
    _last_request_time = 0
    _min_request_interval = 0.1  # 100ms between requests
    
    # Cache for results (token_address -> (result, timestamp))
    _cache: Dict[str, Tuple[RugCheckResult, float]] = {}
    _cache_ttl = 300  # 5 minutes cache
    _cache_lock = threading.Lock()
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'PumpFunBot/1.0',
            'Accept': 'application/json'
        })
        # Configure connection pool for faster failover
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry
        retry_strategy = Retry(
            total=2,
            backoff_factor=0.5,
            status_forcelist=[500, 502, 503, 504]
        )
        adapter = HTTPAdapter(max_retries=retry_strategy, pool_connections=5, pool_maxsize=5)
        self.session.mount("https://", adapter)
    
    def _rate_limit(self):
        """Enforce rate limiting"""
        with self._rate_limit_lock:
            now = time.time()
            elapsed = now - self._last_request_time
            if elapsed < self._min_request_interval:
                time.sleep(self._min_request_interval - elapsed)
            self._last_request_time = time.time()
    
    def _get_cached(self, token_address: str) -> Optional[RugCheckResult]:
        """Get cached result if still valid"""
        with self._cache_lock:
            if token_address in self._cache:
                result, timestamp = self._cache[token_address]
                if time.time() - timestamp < self._cache_ttl:
                    logger.debug(f"RugCheck cache hit for {token_address[:8]}")
                    return result
                else:
                    del self._cache[token_address]
        return None
    
    def _set_cache(self, token_address: str, result: RugCheckResult):
        """Cache a result"""
        with self._cache_lock:
            self._cache[token_address] = (result, time.time())
    
    def get_token_report(self, token_address: str, use_cache: bool = True) -> RugCheckResult:
        """
        Get comprehensive security report for a token from RugCheck API.
        
        Args:
            token_address: Solana token mint address
            use_cache: Whether to use cached results (default True)
            
        Returns:
            RugCheckResult with LP lock status and security info
        """
        # Check cache first
        if use_cache:
            cached = self._get_cached(token_address)
            if cached:
                return cached
        
        # Rate limit
        self._rate_limit()
        
        # Use a thread-based watchdog timeout as extra safety
        # This ensures even if requests library hangs, we don't block forever
        result_container = [None]
        error_container = [None]
        
        def do_request():
            try:
                url = f"{self.BASE_URL}/tokens/{token_address}/report"
                logger.info(f"🔍 RugCheck API: Checking {token_address[:8]}...")
                
                # Tuple timeout: (connect_timeout, read_timeout)
                # This ensures both DNS/SSL handshake AND response reading are bounded
                response = self.session.get(url, timeout=(5, 10))
                
                if response.status_code == 404:
                    logger.warning(f"RugCheck: Token {token_address[:8]} not found (404)")
                    result_container[0] = self._create_unknown_result(token_address, "Token not found in RugCheck database")
                    return
                
                if response.status_code == 429:
                    logger.warning(f"RugCheck: Rate limited, waiting...")
                    result_container[0] = self._create_unknown_result(token_address, "Rate limited by RugCheck API")
                    return
                
                if response.status_code != 200:
                    logger.error(f"RugCheck API error: {response.status_code}")
                    result_container[0] = self._create_unknown_result(token_address, f"API error: {response.status_code}")
                    return
                
                data = response.json()
                result = self._parse_report(token_address, data)
                
                # Cache successful result
                self._set_cache(token_address, result)
                result_container[0] = result
                
            except requests.exceptions.Timeout:
                logger.warning(f"RugCheck API timeout for {token_address[:8]}")
                result_container[0] = self._create_unknown_result(token_address, "API timeout")
            except requests.exceptions.RequestException as e:
                logger.error(f"RugCheck API request error: {e}")
                result_container[0] = self._create_unknown_result(token_address, f"Request error: {str(e)}")
            except Exception as e:
                logger.error(f"RugCheck unexpected error: {e}")
                error_container[0] = str(e)
        
        # Run in thread with 20-second hard timeout (extra safety beyond requests timeout)
        request_thread = threading.Thread(target=do_request, daemon=True)
        request_thread.start()
        request_thread.join(timeout=20)  # Hard watchdog timeout
        
        if request_thread.is_alive():
            logger.error(f"🚨 RugCheck WATCHDOG TIMEOUT for {token_address[:8]} - request thread stuck!")
            return self._create_unknown_result(token_address, "Watchdog timeout - request hung")
        
        if error_container[0]:
            return self._create_unknown_result(token_address, f"Unexpected error: {error_container[0]}")
        
        if result_container[0]:
            return result_container[0]
        
        return self._create_unknown_result(token_address, "No result from request")
    
    def _parse_report(self, token_address: str, data: Dict[str, Any]) -> RugCheckResult:
        """Parse RugCheck API response into structured result"""
        try:
            # Extract LP information from markets
            markets = data.get('markets', [])
            risks = data.get('risks', [])
            
            lp_burned_pct = 0.0
            lp_locked_pct = 0.0
            has_market_data = False
            lp_unlocked_risk = False  # Flag if risks array warns about unlocked LP
            max_lp_unlocked = 0  # Track max unlocked LP across all markets for deterministic check
            
            # FIRST: Check risks array for explicit "LP Unlocked" warnings
            # This is the most reliable indicator from RugCheck
            for risk in risks:
                risk_name = risk.get('name', '').lower()
                risk_level = risk.get('level', '')
                if 'lp unlocked' in risk_name or 'liquidity unlocked' in risk_name:
                    if risk_level == 'danger':
                        lp_unlocked_risk = True
                        logger.warning(f"⚠️ RugCheck RISK: {risk.get('name')} = {risk.get('value')}")
            
            # Check markets for LP info - use lpLockedPct directly from RugCheck
            for market in markets:
                lp = market.get('lp', {})
                
                # Check if market has meaningful data
                lp_total_supply = lp.get('lpTotalSupply', 0) or 0
                reserve_supply = lp.get('reserveSupply', 0) or 0
                
                if lp_total_supply > 0 or reserve_supply > 0:
                    has_market_data = True
                
                # PRIMARY METHOD: Read lpLockedPct directly from RugCheck (already calculated correctly)
                # This is the percentage of LP tokens that are LOCKED (burned or in locker)
                market_lp_locked_pct = lp.get('lpLockedPct', 0) or 0
                lp_locked_pct = max(lp_locked_pct, market_lp_locked_pct)
                
                # Also check lpUnlocked vs lpLocked ratio
                lp_locked = lp.get('lpLocked', 0) or 0
                lp_unlocked = lp.get('lpUnlocked', 0) or 0
                total_lp = lp_locked + lp_unlocked
                
                # Track max unlocked LP for deterministic threshold check
                max_lp_unlocked = max(max_lp_unlocked, lp_unlocked)
                
                if total_lp > 0:
                    has_market_data = True
                    # Calculate what percentage is actually locked
                    calc_locked_pct = (lp_locked / total_lp) * 100
                    lp_locked_pct = max(lp_locked_pct, calc_locked_pct)
                    
                    # If almost all LP is unlocked, flag it
                    if lp_unlocked > 0 and lp_locked < lp_unlocked * 0.05:  # Less than 5% locked
                        lp_unlocked_risk = True
                
                # 🔥 Jan 3, 2026 FIX: REMOVED incorrect "burned" detection
                # The old logic wrongly assumed lpCurrentSupply=0 && lpMaxSupply=0 means LP is burned
                # But this is FALSE for PumpSwap tokens - they show 0 supply but have actual lpUnlocked values
                # Example: KALshi had lpCurrentSupply=0 but lpUnlocked=2.3 TRILLION = NOT BURNED
                # The lpBurnedPct field from RugCheck API is the ONLY reliable burned indicator
                market_lp_burned_pct = lp.get('lpBurnedPct', 0) or 0
                lp_burned_pct = max(lp_burned_pct, market_lp_burned_pct)
            
            # Determine LP lock status
            # 🔥 Jan 3, 2026 FIX v2: PRIORITIZE risks array "LP Unlocked" danger warning
            # This is RugCheck's most authoritative indicator - if they say LP is unlocked, BLOCK IT
            # The lpLockedPct/lpBurnedPct can be misleading for newer AMM types
            total_secured = lp_burned_pct + lp_locked_pct
            
            logger.info(f"📊 RugCheck LP Analysis for {token_address[:8]}:")
            logger.info(f"   lp_burned_pct: {lp_burned_pct:.4f}%, lp_locked_pct: {lp_locked_pct:.6f}%")
            logger.info(f"   total_secured: {total_secured:.4f}%, lp_unlocked_risk: {lp_unlocked_risk}")
            
            if not has_market_data:
                logger.warning(f"⚠️ RugCheck: No market data for {token_address[:8]} - returning UNKNOWN")
                lp_status = LPLockStatus.UNKNOWN
            elif lp_unlocked_risk:
                # 🚨 CRITICAL: "Large Amount of LP Unlocked: danger" from risks array = ALWAYS BLOCK
                # This is RugCheck's authoritative analysis - trust it over calculated percentages
                # The risks array explicitly warns about rug pull risk
                logger.error(f"🚫 RugCheck: LP UNLOCKED DANGER for {token_address[:8]} - BLOCKING")
                logger.error(f"   ⚠️ Risks array contains 'LP Unlocked: danger' - authoritative rug risk indicator")
                lp_status = LPLockStatus.UNLOCKED
            elif total_secured < 5 and max_lp_unlocked > 0:
                # 🚨 DETERMINISTIC THRESHOLD: If <5% secured AND unlocked LP exists, BLOCK IT
                # This catches tokens where RugCheck risks array is missing but data clearly shows unlocked LP
                # Example: lp_locked=101 vs lp_unlocked=2,358,879,152,210 = BLOCK regardless of risk array
                logger.error(f"🚫 RugCheck: MINIMAL LP SECURED for {token_address[:8]} - BLOCKING")
                logger.error(f"   ⚠️ Only {total_secured:.4f}% secured with active unlocked LP = HIGH RUG RISK")
                lp_status = LPLockStatus.UNLOCKED
            elif total_secured >= 95:
                # High secured percentage AND no unlocked risk = SAFE
                lp_status = LPLockStatus.LOCKED
                logger.info(f"✅ RugCheck LP SECURED: {token_address[:8]} - {lp_burned_pct:.1f}% burned, {lp_locked_pct:.1f}% locked")
            elif total_secured <= 20:
                lp_status = LPLockStatus.UNLOCKED
                logger.warning(f"🚫 RugCheck: Low LP secured ({total_secured:.1f}%) for {token_address[:8]}")
            else:
                lp_status = LPLockStatus.UNKNOWN
                logger.warning(f"⚠️ RugCheck: Uncertain LP status ({total_secured:.1f}% secured) for {token_address[:8]}")
            
            # Extract authority info
            token_meta = data.get('tokenMeta', {}) or data.get('token', {}) or {}
            
            # Check for mint/freeze authority in various locations
            mint_authority = data.get('mintAuthority')
            freeze_authority = data.get('freezeAuthority')
            
            # Also check risks array for authority issues
            risks = data.get('risks', [])
            mint_authority_disabled = mint_authority is None or mint_authority == ""
            freeze_authority_disabled = freeze_authority is None or freeze_authority == ""
            
            # Check risks for authority warnings
            for risk in risks:
                risk_name = risk.get('name', '').lower()
                if 'mint' in risk_name and 'authority' in risk_name:
                    mint_authority_disabled = False
                if 'freeze' in risk_name and 'authority' in risk_name:
                    freeze_authority_disabled = False
            
            # Get top holders info (pct is already in percentage format, not decimal)
            top_holders = data.get('topHolders', [])
            top_holder_pct = 0.0
            if top_holders:
                # RugCheck returns pct as percentage (e.g., 16.11 = 16.11%)
                top_holder_pct = top_holders[0].get('pct', 0) or 0.0
            
            # Get overall risk assessment
            risk_score = data.get('score', 50)  # Default to medium risk
            risk_level = data.get('riskLevel', 'unknown')
            
            # Normalize risk level
            if isinstance(risk_level, str):
                risk_level = risk_level.capitalize()
            
            # Determine overall safety
            is_safe = (
                lp_status == LPLockStatus.LOCKED and
                freeze_authority_disabled and
                risk_score <= 50
            )
            
            result = RugCheckResult(
                token_address=token_address,
                lp_status=lp_status,
                lp_burned_pct=lp_burned_pct,
                lp_locked_pct=lp_locked_pct,
                mint_authority_disabled=mint_authority_disabled,
                freeze_authority_disabled=freeze_authority_disabled,
                top_holder_pct=top_holder_pct,
                risk_score=risk_score,
                risk_level=risk_level,
                is_safe=is_safe,
                raw_data=data
            )
            
            # 🔥 UNIFIED LOGGING
            token_symbol = token_data.get('symbol', 'UNK') if isinstance(token_data, dict) else 'UNK'
            if not token_symbol or token_symbol == 'UNK':
                # Try to get from data if available
                token_symbol = data.get('tokenMeta', {}).get('symbol', 'UNK')

            from logging_utils import CheckResult, PipelineStage, DecisionResult
            status_emoji = DecisionResult.PASS if lp_status == LPLockStatus.LOCKED else (DecisionResult.BLOCK if lp_status == LPLockStatus.UNLOCKED else DecisionResult.WARNING)
            
            header = f"[{token_symbol} | SECURITY | RUGCHECK | {status_emoji.value}]"
            logger.info(header)
            logger.info(f"   LP: {result.get_lp_lock_source()}")
            logger.info(f"   Risk Level: {risk_level}")
            logger.info(f"   Secured: {total_secured:.2f}%")
            
            return result
            
        except Exception as e:
            logger.error(f"Error parsing RugCheck response: {e}")
            return self._create_unknown_result(token_address, f"Parse error: {str(e)}")
    
    def _create_unknown_result(self, token_address: str, error: str) -> RugCheckResult:
        """Create a result for when we can't determine status"""
        return RugCheckResult(
            token_address=token_address,
            lp_status=LPLockStatus.UNKNOWN,
            lp_burned_pct=0.0,
            lp_locked_pct=0.0,
            mint_authority_disabled=True,  # Assume safe to avoid false blocks
            freeze_authority_disabled=True,
            top_holder_pct=0.0,
            risk_score=50,
            risk_level="Unknown",
            is_safe=False,
            raw_data={},
            error=error
        )
    
    def check_lp_lock(self, token_address: str) -> Tuple[LPLockStatus, str, float]:
        """
        Quick LP lock check - returns status, source description, and confidence penalty.
        
        Returns:
            Tuple of (LPLockStatus, source_description, confidence_penalty)
            - LOCKED: (LOCKED, "LP burned 99%", 0.0)
            - UNLOCKED: (UNLOCKED, "LP NOT locked", 0.0)  
            - UNKNOWN: (UNKNOWN, "API error", 0.15)
        """
        result = self.get_token_report(token_address)
        
        penalty = 0.0
        if result.lp_status == LPLockStatus.UNKNOWN:
            penalty = 0.15  # 15% confidence penalty for unknown
        
        return (result.lp_status, result.get_lp_lock_source(), penalty)
    
    def clear_cache(self):
        """Clear all cached results"""
        with self._cache_lock:
            self._cache.clear()
        logger.info("RugCheck cache cleared")


# Global instance for reuse
_rugcheck_adapter: Optional[RugCheckAdapter] = None


def get_rugcheck_adapter() -> RugCheckAdapter:
    """Get or create the global RugCheck adapter instance"""
    global _rugcheck_adapter
    if _rugcheck_adapter is None:
        _rugcheck_adapter = RugCheckAdapter()
    return _rugcheck_adapter


def check_lp_lock_status(token_address: str) -> Tuple[LPLockStatus, str, float]:
    """
    Convenience function to check LP lock status for a token.
    
    Returns:
        Tuple of (LPLockStatus, source_description, confidence_penalty)
    """
    adapter = get_rugcheck_adapter()
    return adapter.check_lp_lock(token_address)


# For testing
if __name__ == "__main__":
    # Test with a known token
    test_address = "DvD2LH2Z5JYRuPuTp83HMRcsB1n5vXeCMUakW69Kpump"  # floor796
    
    adapter = RugCheckAdapter()
    result = adapter.get_token_report(test_address)
    
    print(f"\n=== RugCheck Result for {test_address[:8]} ===")
    print(f"LP Status: {result.lp_status.value}")
    print(f"LP Burned: {result.lp_burned_pct:.1f}%")
    print(f"LP Locked: {result.lp_locked_pct:.1f}%")
    print(f"LP Source: {result.get_lp_lock_source()}")
    print(f"Mint Auth Disabled: {result.mint_authority_disabled}")
    print(f"Freeze Auth Disabled: {result.freeze_authority_disabled}")
    print(f"Risk Score: {result.risk_score}")
    print(f"Risk Level: {result.risk_level}")
    print(f"Is Safe: {result.is_safe}")
    if result.error:
        print(f"Error: {result.error}")

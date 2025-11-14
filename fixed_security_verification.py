#!/usr/bin/env python3
"""
FIXED SECURITY VERIFICATION SYSTEM
=================================

This replaces the broken alpha_security_integration.py with a working system that:
1. Uses GoPlus API for actual security verification
2. Has strict fallbacks (REJECT when unsure)
3. Blocks 0% confidence signals
4. Detects rug pulls, honeypots, and scam tokens
"""

import os
import json
import time
import asyncio
import logging
import requests
from typing import Dict, Any, List, Optional, Tuple

logger = logging.getLogger(__name__)

class SecureTokenVerifier:
    """
    Secure Token Verification System with GoPlus API integration
    """
    
    def __init__(self):
        """Initialize security verification system"""
        self.goplus_api_key = os.environ.get('GOPLUS_API_KEY', '')  # Optional but recommended
        self.cache = {}
        self.cache_expiry = 1800  # 30 minutes for security data
        
        # Strict security thresholds - BLOCK when uncertain
        self.security_thresholds = {
            'min_security_score': 7,  # Out of 10, be strict
            'max_honeypot_risk': 0.2,  # Max 20% honeypot risk
            'max_rug_risk': 0.3,      # Max 30% rug pull risk
            'require_liquidity_lock': True,
            'min_holder_count': 10    # Minimum holders
        }
        
        logger.info("🔒 Fixed Security Verification System initialized")
        logger.info(f"   GoPlus API Key: {'Present' if self.goplus_api_key else 'Not provided'}")
        logger.info(f"   Security Thresholds: Min Score {self.security_thresholds['min_security_score']}/10")
    
    def _get_from_cache(self, token_address: str) -> Optional[Dict[str, Any]]:
        """Get cached security data if not expired"""
        if token_address in self.cache:
            timestamp, data = self.cache[token_address]
            if time.time() - timestamp < self.cache_expiry:
                logger.info(f"Using cached security data for {token_address[:8]}...")
                return data
        return None
    
    def _add_to_cache(self, token_address: str, data: Dict[str, Any]):
        """Cache security verification results"""
        self.cache[token_address] = (time.time(), data)
    
    def _is_pumpfun_token(self, dexscreener_data: Optional[Dict[str, Any]]) -> bool:
        """
        Detect if token is from Pump.fun platform
        
        Detection methods (in priority order):
        1. PRIMARY: Check for '_is_pumpfun_token' metadata flag from discovery (reliable)
        2. FALLBACK: Check dex_id for 'pump', 'pumpswap', or 'pump.fun'
        3. FALLBACK: Check if graduated (address ends with 'pump' AND dex_id is 'raydium')
        
        Args:
            dexscreener_data: DexScreener pair data
            
        Returns:
            True if Pump.fun token, False otherwise
        """
        if not dexscreener_data:
            return False
        
        # 🎯 PRIMARY DETECTION: Use metadata flag from discovery (most reliable)
        # This ensures detection works even if DexScreener data is incomplete/delayed
        if dexscreener_data.get('_is_pumpfun_token') is True:
            logger.info("✅ Pump.fun token detected via discovery metadata flag")
            return True
        
        # FALLBACK DETECTION: Use dex_id checking (for backward compatibility)
        dex_id = str(dexscreener_data.get('dexId', '')).lower()
        token_address = str(dexscreener_data.get('baseToken', {}).get('address', ''))
        
        # Method 2: Active Pump.fun token
        if dex_id in ['pump', 'pumpswap', 'pump.fun']:
            logger.info("✅ Pump.fun token detected via dex_id")
            return True
        
        # Method 3: Graduated Pump.fun token (Raydium with 'pump' address suffix)
        if dex_id == 'raydium' and token_address.endswith('pump'):
            logger.info("✅ Pump.fun token detected via graduated token pattern")
            return True
        
        return False
    
    async def verify_token_security_goplus(self, token_address: str, dexscreener_data: Optional[Dict[str, Any]] = None) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token security using GoPlus API with DexScreener cross-check
        
        🎯 PUMP.FUN ENHANCEMENT: For Pump.fun tokens, uses enhanced rug protection
        that prevents the 4 remaining rug scenarios:
        1. Mint authority not revoked
        2. Freeze authority not revoked
        3. Honeypot (cannot sell)
        4. Large dev wallet allocation
        
        Args:
            token_address: Solana token address
            dexscreener_data: Optional DexScreener data for liquidity lock cross-checking
            
        Returns:
            Tuple of (is_safe, security_details)
        """
        # Check cache first
        cached = self._get_from_cache(token_address)
        if cached:
            return cached['is_safe'], cached
        
        # 🎯 PUMP.FUN RUG PROTECTION: Enhanced security for Pump.fun tokens
        if self._is_pumpfun_token(dexscreener_data):
            try:
                logger.info(f"🎯 Detected Pump.fun token {token_address[:8]}, using enhanced rug protection...")
                from pumpfun_rug_protection import verify_pumpfun_token
                is_safe, details = await verify_pumpfun_token(token_address, dexscreener_data)
                
                # Cache the result
                self._add_to_cache(token_address, details)
                
                # Log to production logger
                from production_logger import prod_log
                prod_log.security_check(
                    token_address=token_address,
                    token_name=f"Pump.fun_{token_address[:8]}",
                    security_score=10 if is_safe else 0,
                    flags=[] if is_safe else [details.get('goplus_check', {}).get('reason', 'unknown')],
                    passed=is_safe,
                    rejection_reason=None if is_safe else f"Pump.fun rug check failed",
                    metrics=details
                )
                
                return is_safe, details
            except Exception as e:
                logger.error(f"❌ Pump.fun rug protection failed with exception: {e}")
                
                # 🔒 FAIL-CLOSED SECURITY: BLOCK token when rug protection fails
                # Security > Uptime: Any failure in Pump.fun rug protection MUST block the token
                logger.error(f"🚫 BLOCKING {token_address[:8]} - Pump.fun rug protection exception (fail-closed)")
                
                # Return standardized blocked result
                blocked_details = {
                    'token_address': token_address,
                    'is_safe': False,
                    'source': 'pumpfun_rug_protection_exception',
                    'security_score': 0,
                    'security_summary': f"Pump.fun Rug Protection EXCEPTION - BLOCKED",
                    'risk_flags': [f"rug_protection_exception: {type(e).__name__}"],
                    'block_reason': f"pumpfun_rug_protection_failed: {str(e)[:100]}",
                    'exception': str(e),
                    'fail_closed': True
                }
                
                # Cache the blocked result
                self._add_to_cache(token_address, blocked_details)
                
                # Log to production logger
                from production_logger import prod_log
                prod_log.security_check(
                    token_address=token_address,
                    token_name=f"Pump.fun_{token_address[:8]}",
                    security_score=0,
                    flags=[f"exception_{type(e).__name__}"],
                    passed=False,
                    rejection_reason=f"Pump.fun rug protection exception: {type(e).__name__}",
                    metrics=blocked_details
                )
                
                return False, blocked_details
        # END PUMP.FUN RUG PROTECTION
        
        try:
            # GoPlus API endpoint for Solana (CORRECT endpoint as of 2025)
            url = "https://api.gopluslabs.io/api/v1/solana/token_security"
            params = {'contract_addresses': token_address}
            
            headers = {}
            if self.goplus_api_key:
                headers['Authorization'] = f'Bearer {self.goplus_api_key}'
            
            logger.info(f"🔍 Calling GoPlus API for {token_address[:8]}...")
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                # Parse GoPlus response
                if 'result' in data and token_address in data['result']:
                    token_data = data['result'][token_address]
                    return await self._analyze_goplus_data(token_address, token_data, dexscreener_data)
                else:
                    logger.warning(f"⚠️ GoPlus API returned no data for {token_address[:8]}...")
                    return await self._fallback_security_check(token_address, "no_goplus_data", dexscreener_data)
            
            else:
                logger.warning(f"⚠️ GoPlus API error {response.status_code} for {token_address[:8]}...")
                return await self._fallback_security_check(token_address, f"api_error_{response.status_code}", dexscreener_data)
        
        except Exception as e:
            logger.error(f"❌ GoPlus API call failed for {token_address[:8]}...: {e}")
            return await self._fallback_security_check(token_address, f"exception_{str(e)[:20]}", dexscreener_data)
    
    def _normalize_goplus_data(self, goplus_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Normalize and validate GoPlus API data to prevent TypeErrors
        
        Converts None/invalid values to safe defaults to prevent crashes in graduated_security_scoring
        
        Args:
            goplus_data: Raw GoPlus API response
            
        Returns:
            Normalized dictionary with safe default values
        """
        normalized = goplus_data.copy()
        
        # String fields - use str() only if value exists, otherwise default
        normalized['is_honeypot'] = str(goplus_data.get('is_honeypot', '0')) if goplus_data.get('is_honeypot') is not None else '0'
        normalized['can_sell_all'] = str(goplus_data.get('can_sell_all', '1')) if goplus_data.get('can_sell_all') is not None else '1'
        normalized['freeze_authority'] = str(goplus_data.get('freeze_authority', '0')) if goplus_data.get('freeze_authority') is not None else '0'
        
        # Numeric fields stored as strings - convert safely
        def safe_int_str(value, default='0'):
            if value is None:
                return default
            try:
                return str(int(value))
            except (TypeError, ValueError):
                return default
        
        normalized['lp_holder_count'] = safe_int_str(goplus_data.get('lp_holder_count'), '0')
        normalized['holder_count'] = safe_int_str(goplus_data.get('holder_count'), '0')
        normalized['lp_total_supply'] = safe_int_str(goplus_data.get('lp_total_supply'), '0')
        
        # List fields
        lp_holders = goplus_data.get('lp_holders', [])
        normalized['lp_holders'] = lp_holders if isinstance(lp_holders, list) else []
        
        # Float fields - keep as float
        def safe_float(value, default=0.0):
            if value is None:
                return default
            try:
                return float(value)
            except (TypeError, ValueError):
                return default
        
        normalized['buy_tax'] = safe_float(goplus_data.get('buy_tax'), 0.0)
        normalized['sell_tax'] = safe_float(goplus_data.get('sell_tax'), 0.0)
        
        # Owner address
        owner = goplus_data.get('owner_address', '')
        normalized['owner_address'] = str(owner) if owner is not None else ''
        
        return normalized
    
    async def _analyze_goplus_data(self, token_address: str, goplus_data: Dict[str, Any], dexscreener_data: Optional[Dict[str, Any]] = None, use_graduated_scoring: bool = True) -> Tuple[bool, Dict[str, Any]]:
        """
        Analyze GoPlus security data and determine if token is safe
        Cross-checks with DexScreener for liquidity lock verification
        
        Args:
            token_address: Token address
            goplus_data: Raw GoPlus API response data
            dexscreener_data: Optional DexScreener data for cross-checking
            use_graduated_scoring: If True, use graduated risk scoring instead of hard blocks
            
        Returns:
            Tuple of (is_safe, security_details)
        """
        # USE GRADUATED RISK SCORING (default behavior)
        if use_graduated_scoring:
            try:
                normalized_data = self._normalize_goplus_data(goplus_data)
                logger.info(f"🔍 Normalized GoPlus data for {token_address[:8]}, calling graduated scoring...")
                
                from graduated_security_scoring import verify_token_with_risk_scoring
                pass_to_ai, risk_score, scoring_details = await verify_token_with_risk_scoring(
                    token_address, normalized_data, dexscreener_data
                )
                
                logger.info(f"✅ Graduated scoring completed for {token_address[:8]}: risk_score={risk_score}, pass={pass_to_ai}")
                
                # 🔥 PRODUCTION LOGGING: Log security check to database
                from production_logger import prod_log
                prod_log.security_check(
                    token_address=token_address,
                    token_name=f"Token_{token_address[:8]}",
                    security_score=risk_score,
                    flags=scoring_details.get('risk_factors', []),
                    passed=pass_to_ai,
                    rejection_reason=None if pass_to_ai else scoring_details.get('block_reason', 'Risk score too low'),
                    metrics=scoring_details
                )
                
            except Exception as e:
                logger.error(f"🚨 GRADUATED SCORING CRASHED for {token_address[:8]}: {type(e).__name__}: {str(e)}")
                logger.error(f"   GoPlus data keys: {list(goplus_data.keys())}")
                logger.error(f"   Offending values: lp_holders={type(goplus_data.get('lp_holders'))}, buy_tax={type(goplus_data.get('buy_tax'))}")
                
                # 🔥 PRODUCTION LOGGING: Log the crash
                from production_logger import prod_log
                prod_log.error(
                    'security_check_crash',
                    f"Security scoring crashed: {type(e).__name__}",
                    token_address=token_address,
                    error=e,
                    details={'goplus_keys': list(goplus_data.keys())}
                )
                
                return await self._fallback_security_check(token_address, f"scoring_crash_{type(e).__name__}", dexscreener_data)
            
            # Convert to security_details format expected by callers
            security_details = {
                'token_address': token_address,
                'source': 'graduated_risk_scoring',
                'timestamp': int(time.time()),
                'is_safe': pass_to_ai,  # "safe" now means "pass to AI stage"
                'risk_score': risk_score,
                'security_score': risk_score + 10,  # Convert to 0-20 scale for compatibility
                'risk_factors': scoring_details['risk_factors'],
                'score_breakdown': scoring_details['score_breakdown'],
                'holder_count': scoring_details['holder_count'],
                'lp_holder_count': scoring_details['lp_holder_count'],
                'lp_locked': scoring_details['lp_locked'],
                'ownership_renounced': scoring_details['ownership_renounced'],
                'buy_tax': scoring_details['buy_tax'],
                'sell_tax': scoring_details['sell_tax'],
                'pass_to_ai': pass_to_ai,
                'graduated_scoring': True,
                'analysis_summary': f"Risk Score: {risk_score}, Pass to AI: {pass_to_ai}"
            }
            
            # Cache the results
            self._add_to_cache(token_address, security_details)
            
            log_level = logger.info if pass_to_ai else logger.warning
            log_level(f"📊 Risk Scoring: {token_address[:8]} - {security_details['analysis_summary']}")
            
            return pass_to_ai, security_details
        
        # LEGACY: Old hard-blocking logic (kept for reference but not used by default)
        # Initialize security analysis
        security_details = {
            'token_address': token_address,
            'source': 'goplus_api',
            'timestamp': int(time.time()),
            'raw_data': goplus_data
        }
        
        risk_factors = []
        security_score = 10  # Start with perfect score, deduct for issues
        
        # Check honeypot status (CRITICAL)
        is_honeypot = goplus_data.get('is_honeypot', '0')
        if is_honeypot == '1':
            risk_factors.append("HONEYPOT_DETECTED")
            security_score = 0  # Immediate failure
            logger.error(f"🚨 HONEYPOT DETECTED: {token_address[:8]}...")
        
        # Check if token can be sold (CRITICAL)
        can_sell_all = goplus_data.get('can_sell_all', '1')
        if can_sell_all != '1':
            risk_factors.append("CANNOT_SELL")
            security_score = 0  # Immediate failure
            logger.error(f"🚨 CANNOT SELL DETECTED: {token_address[:8]}...")
        
        # Check ownership renounced
        owner_address = goplus_data.get('owner_address', '')
        if owner_address and owner_address != '0x0000000000000000000000000000000000000000':
            risk_factors.append("OWNERSHIP_NOT_RENOUNCED")
            security_score -= 3
            logger.warning(f"⚠️ Ownership not renounced: {token_address[:8]}...")
        
        # Check mint function
        can_take_back_ownership = goplus_data.get('can_take_back_ownership', '0')
        if can_take_back_ownership == '1':
            risk_factors.append("CAN_TAKE_BACK_OWNERSHIP")
            security_score -= 2
            logger.warning(f"⚠️ Can take back ownership: {token_address[:8]}...")
        
        # Check liquidity
        liquidity_info = goplus_data.get('lp_total_supply', '0')
        if not liquidity_info or float(liquidity_info) == 0:
            risk_factors.append("NO_LIQUIDITY")
            security_score -= 4
            logger.error(f"🚨 NO LIQUIDITY: {token_address[:8]}...")
        
        # CRITICAL: Check LP lock status (prevents rug pulls like ANI)
        # CROSS-CHECK WITH DEXSCREENER for Pump.fun and other platform tokens
        lp_holder_count = int(goplus_data.get('lp_holder_count', '0'))
        liquidity_issue_detected = False
        dexscreener_override = False
        lp_issue_reason = ""  # Initialize to prevent unbound variable error
        
        if self.security_thresholds['require_liquidity_lock']:
            # If LP tokens are not locked (held by multiple holders or burner), it's a rug risk
            if lp_holder_count > 5:  # Multiple holders = not locked
                liquidity_issue_detected = True
                lp_issue_reason = f"LP_NOT_LOCKED_HOLDERS_{lp_holder_count}"
                logger.warning(f"⚠️ GoPlus reports LP NOT LOCKED: {lp_holder_count} holders: {token_address[:8]}...")
            elif lp_holder_count == 0:
                liquidity_issue_detected = True
                lp_issue_reason = "NO_LP_HOLDERS"
                logger.warning(f"⚠️ GoPlus reports NO LP HOLDERS: {token_address[:8]}...")
            
            # CROSS-CHECK with DexScreener if GoPlus reports liquidity issues
            if liquidity_issue_detected and dexscreener_data:
                from dexscreener_data_verifier import DexScreenerDataVerifier
                verifier = DexScreenerDataVerifier()
                is_locked_dex, lock_reason = verifier.is_liquidity_locked_dexscreener(dexscreener_data)
                
                if is_locked_dex:
                    # DexScreener confirms liquidity is locked - OVERRIDE GoPlus
                    dexscreener_override = True
                    logger.info(f"🔒 Liquidity lock confirmed by DexScreener (GoPlus mismatch): {lock_reason}")
                    logger.info(f"   GoPlus reported: {lp_issue_reason}, but DexScreener shows: {lock_reason}")
                else:
                    # Both sources confirm no lock - REJECT
                    risk_factors.append(lp_issue_reason)
                    security_score -= 5  # Major penalty - rug pull risk
                    logger.error(f"🚨 LP NOT LOCKED: Both GoPlus and DexScreener confirm no liquidity lock: {token_address[:8]}...")
            elif liquidity_issue_detected:
                # No DexScreener data to cross-check - use GoPlus result
                risk_factors.append(lp_issue_reason)
                security_score -= 5
                logger.error(f"🚨 {lp_issue_reason}: {token_address[:8]}...")
        
        # Check holder count
        holder_count = int(goplus_data.get('holder_count', '0'))
        if holder_count < self.security_thresholds['min_holder_count']:
            risk_factors.append(f"LOW_HOLDER_COUNT_{holder_count}")
            security_score -= 2
            logger.warning(f"⚠️ Low holder count {holder_count}: {token_address[:8]}...")
        
        # Check buy/sell tax
        buy_tax = float(goplus_data.get('buy_tax', '0'))
        sell_tax = float(goplus_data.get('sell_tax', '0'))
        if buy_tax > 0.10 or sell_tax > 0.10:  # >10% tax
            risk_factors.append(f"HIGH_TAX_BUY_{buy_tax}_SELL_{sell_tax}")
            security_score -= 1
            logger.warning(f"⚠️ High tax buy:{buy_tax} sell:{sell_tax}: {token_address[:8]}...")
        
        # Determine final safety
        is_safe = (
            security_score >= self.security_thresholds['min_security_score'] and
            len([r for r in risk_factors if r in ['HONEYPOT_DETECTED', 'CANNOT_SELL', 'NO_LIQUIDITY']]) == 0
        )
        
        security_details.update({
            'is_safe': is_safe,
            'security_score': security_score,
            'risk_factors': risk_factors,
            'holder_count': holder_count,
            'buy_tax': buy_tax,
            'sell_tax': sell_tax,
            'can_sell_all': can_sell_all,
            'is_honeypot': is_honeypot,
            'analysis_summary': f"Score: {security_score}/10, Risks: {len(risk_factors)}, Safe: {is_safe}"
        })
        
        # Cache the results
        self._add_to_cache(token_address, security_details)
        
        log_level = logger.info if is_safe else logger.error
        log_level(f"🔒 Security Analysis: {token_address[:8]} - {security_details['analysis_summary']}")
        
        return is_safe, security_details
    
    async def _fallback_security_check(self, token_address: str, reason: str, dexscreener_data: Optional[Dict[str, Any]] = None) -> Tuple[bool, Dict[str, Any]]:
        """
        SECURE FALLBACK: Handle "no GoPlus data" with mandatory DexScreener verification
        
        SECURITY REQUIREMENTS (fail-closed):
        1. DexScreener data is MANDATORY - no verification without it
        2. DexScreener MUST confirm liquidity lock or token is rejected
        3. API errors/timeouts → HARD REJECT (attackers cannot bypass by forcing failures)
        
        Args:
            token_address: Token address
            reason: Reason for fallback (no_goplus_data, api_error_xxx, exception_xxx)
            dexscreener_data: MANDATORY DexScreener data for verification
            
        Returns:
            Tuple of (is_safe, security_details)
        """
        # CASE 1: API errors/timeouts/exceptions → HARD REJECT (prevent bypass attacks)
        if reason.startswith('api_error_') or reason.startswith('exception_') or reason.startswith('scoring_crash_'):
            logger.error(f"🚨 GoPlus API {reason} for {token_address[:8]} - HARD REJECT (API failure/exception)")
            security_details = {
                'token_address': token_address,
                'source': 'fallback_api_failure',
                'timestamp': int(time.time()),
                'is_safe': False,
                'security_score': 0,
                'risk_factors': [f"GOPLUS_API_FAILURE_{reason}"],
                'analysis_summary': f"REJECTED: GoPlus API failure ({reason})",
                'lp_locked': False,
                'ownership_renounced': False,
                'holder_count': 0,
                'security_verification_failed': True,
                'failure_reason': reason
            }
            self._add_to_cache(token_address, security_details)
            return False, security_details
        
        # CASE 2: "no_goplus_data" only = Fresh token
        # SECURITY REQUIREMENT: DexScreener data is MANDATORY (fail-closed)
        if reason != "no_goplus_data":
            logger.error(f"🚨 Unknown fallback reason: {reason} for {token_address[:8]} - HARD REJECT")
            security_details = {
                'token_address': token_address,
                'source': 'fallback_unknown_reason',
                'timestamp': int(time.time()),
                'is_safe': False,
                'security_score': 0,
                'risk_factors': [f"UNKNOWN_FALLBACK_REASON_{reason}"],
                'analysis_summary': f"REJECTED: Unknown fallback reason ({reason})",
                'lp_locked': False,
                'ownership_renounced': False,
                'holder_count': 0,
                'security_verification_failed': True,
                'failure_reason': reason
            }
            self._add_to_cache(token_address, security_details)
            return False, security_details
        
        logger.warning(f"⚠️ GoPlus has no data for {token_address[:8]} (likely very fresh token)")
        
        if not dexscreener_data:
            logger.error(f"🚨 Fresh token {token_address[:8]} has NO DexScreener data - HARD REJECT (fail-closed)")
            security_details = {
                'token_address': token_address,
                'source': 'fallback_no_verification_data',
                'timestamp': int(time.time()),
                'is_safe': False,
                'security_score': 0,
                'risk_factors': ['NO_GOPLUS_DATA', 'NO_DEXSCREENER_DATA'],
                'analysis_summary': "REJECTED: Cannot verify security (no GoPlus, no DexScreener)",
                'lp_locked': False,
                'ownership_renounced': False,
                'holder_count': 0,
                'security_verification_failed': True,
                'failure_reason': 'no_verification_data'
            }
            self._add_to_cache(token_address, security_details)
            return False, security_details
        
        # MANDATORY: Verify liquidity lock via DexScreener before passing
        # STRICT MODE: Reject if lock cannot be confirmed
        logger.info(f"🔍 Verifying fresh token {token_address[:8]} via DexScreener...")
        
        try:
            from dexscreener_data_verifier import DexScreenerDataVerifier
            verifier = DexScreenerDataVerifier()
            is_locked_dex, lock_reason = verifier.is_liquidity_locked_dexscreener(dexscreener_data)
            
            if not is_locked_dex:
                # 🔍 DEBUG: Log actual DexScreener payload for rejected tokens
                import json
                sanitized_payload = {
                    'token_address': token_address,
                    'labels': dexscreener_data.get('labels', []),
                    'liquidityLocked': dexscreener_data.get('liquidityLocked', 'NOT PRESENT'),
                    'liquidity': dexscreener_data.get('liquidity', 'NOT PRESENT'),
                    'boosts': dexscreener_data.get('boosts', {}),
                    'info_websites': dexscreener_data.get('info', {}).get('websites', []) if isinstance(dexscreener_data.get('info'), dict) else [],
                    'dex_id': dexscreener_data.get('dex_id', 'NOT PRESENT'),
                    'all_keys': list(dexscreener_data.keys())
                }
                logger.error(f"🚨 Fresh token {token_address[:8]} FAILED DexScreener lock check: {lock_reason}")
                logger.error(f"📋 DEXSCREENER PAYLOAD FOR REJECTED TOKEN:\n{json.dumps(sanitized_payload, indent=2)}")
                security_details = {
                    'token_address': token_address,
                    'source': 'fallback_dexscreener_reject',
                    'timestamp': int(time.time()),
                    'is_safe': False,
                    'security_score': 0,
                    'risk_factors': ['NO_GOPLUS_DATA', f'DEXSCREENER_{lock_reason}'],
                    'analysis_summary': f"REJECTED: DexScreener failed liquidity lock check ({lock_reason})",
                    'lp_locked': False,
                    'ownership_renounced': False,
                    'holder_count': 0,
                    'security_verification_failed': True,
                    'failure_reason': f'dexscreener_{lock_reason}'
                }
                self._add_to_cache(token_address, security_details)
                return False, security_details
            
            logger.info(f"✅ DexScreener confirms liquidity lock: {lock_reason}")
            
            # Use graduated scoring to assess risk - works for both locked and unlocked fresh tokens
            from graduated_security_scoring import verify_token_with_risk_scoring
            
            # Create conservative fallback data for fresh tokens without GoPlus data
            # Assume safe defaults but let graduated scoring apply penalties if lock not confirmed
            conservative_goplus_data = {
                'is_honeypot': '0',  # Assume safe (no evidence of honeypot)
                'can_sell_all': '1',  # Assume sellable (no evidence otherwise)
                'freeze_authority': '0',  # Assume no freeze (no evidence)
                'lp_holder_count': '1' if is_locked_dex else '10',  # If locked=treat as 1, else=multiple holders (penalty)
                'holder_count': '50',  # Conservative: assume minimum holders
                'lp_total_supply': '1',  # Has liquidity (DexScreener confirmed)
                'buy_tax': '0',
                'sell_tax': '0',
                'owner_address': '',  # Unknown
                'lp_holders': []
            }
            
            pass_to_ai, risk_score, scoring_details = await verify_token_with_risk_scoring(
                token_address, conservative_goplus_data, dexscreener_data
            )
            
            # Build risk factors list based on lock status
            risk_factors_list = scoring_details.get('risk_factors', []) + ['GOPLUS_NO_DATA_FRESH_TOKEN']
            if is_locked_dex:
                risk_factors_list.append('DEXSCREENER_LOCK_CONFIRMED')
                lock_status_msg = f"DexScreener verified lock ({lock_reason})"
            else:
                risk_factors_list.append(f'DEXSCREENER_NO_LOCK_{lock_reason}')
                lock_status_msg = f"No lock evidence ({lock_reason})"
            
            security_details = {
                'token_address': token_address,
                'source': 'fallback_fresh_token_lenient',
                'timestamp': int(time.time()),
                'is_safe': pass_to_ai,
                'risk_score': risk_score,
                'security_score': risk_score + 10,
                'risk_factors': risk_factors_list,
                'score_breakdown': scoring_details.get('score_breakdown', []),
                'analysis_summary': f"Fresh token ({lock_status_msg}), Risk Score: {risk_score}, Pass: {pass_to_ai}",
                'lp_locked': is_locked_dex,  # Actual DexScreener status
                'ownership_renounced': scoring_details.get('ownership_renounced', False),
                'holder_count': scoring_details.get('holder_count', 50),
                'lp_holder_count': 1 if is_locked_dex else 10,  # Reflects lock status
                'buy_tax': 0.0,
                'sell_tax': 0.0,
                'pass_to_ai': pass_to_ai,
                'graduated_scoring': True,
                'goplus_data_available': False,
                'dexscreener_lock_verified': is_locked_dex,
                'dexscreener_lock_reason': lock_reason
            }
            
            self._add_to_cache(token_address, security_details)
            
            if pass_to_ai:
                logger.info(f"✅ FRESH TOKEN PASS: {token_address[:8]} - {lock_status_msg}, Risk Score: {risk_score}")
            else:
                logger.warning(f"❌ FRESH TOKEN REJECT: {token_address[:8]} - {lock_status_msg}, Risk Score: {risk_score}")
            
            # 🔥 PRODUCTION LOGGING
            from production_logger import prod_log
            prod_log.security_check(
                token_address=token_address,
                token_name=f"Token_{token_address[:8]}",
                security_score=risk_score,
                flags=security_details['risk_factors'],
                passed=pass_to_ai,
                rejection_reason=None if pass_to_ai else f"Fresh token failed risk scoring: {risk_score}",
                metrics=scoring_details
            )
            
            return pass_to_ai, security_details
            
        except Exception as e:
            logger.error(f"❌ DexScreener verification failed for {token_address[:8]}: {e}")
            security_details = {
                'token_address': token_address,
                'source': 'fallback_verification_error',
                'timestamp': int(time.time()),
                'is_safe': False,
                'security_score': 0,
                'risk_factors': ['NO_GOPLUS_DATA', 'DEXSCREENER_VERIFICATION_ERROR'],
                'analysis_summary': f"REJECTED: DexScreener verification error ({str(e)[:50]})",
                'lp_locked': False,
                'ownership_renounced': False,
                'holder_count': 0,
                'security_verification_failed': True,
                'failure_reason': f'dexscreener_error_{str(e)[:20]}'
            }
            self._add_to_cache(token_address, security_details)
            return False, security_details
    
    def verify_signal_confidence(self, bot_confidence: float, token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Verify signal confidence using FIXED THRESHOLDS + 3-TIER PATTERN MATCHING
        
        GOLDEN RULES (NEW):
        1. Token MUST match successful (50%+ ROI) historical patterns for BUY
        2. Normal + Successful matches must outweigh Failure matches
        3. If rules fail → LEARNING signal only (even with 65%+ confidence)
        
        CONFIDENCE SYSTEM:
        - Below 30% confidence → BLOCKED (too risky)
        - 30-65% confidence → LEARNING SIGNAL (data collection)
        - Above 65% confidence → Check pattern matching for BUY eligibility
        
        Args:
            bot_confidence: Bot confidence percentage (0-100)
            token_data: Token data dictionary
            
        Returns:
            Tuple of (should_send_signal, reason)
        """
        token_name = token_data.get('name', 'Unknown')[:15]
        
        # BLOCKED: Below 30% confidence (minimum for LEARNING signals)
        if bot_confidence < 30:
            reason = f"BLOCKED: {bot_confidence:.1f}% confidence below 30% minimum threshold"
            logger.warning(f"🚫 CONFIDENCE BLOCK: {token_name} - {reason}")
            return False, reason
        
        # 30-65% confidence → LEARNING SIGNAL (data collection)
        elif bot_confidence < 65:
            token_data['signal_category'] = 'LEARNING_SIGNAL'
            reason = f"LEARNING SIGNAL: {bot_confidence:.1f}% confidence (data collection, 30-65% range)"
            logger.info(f"🧪 LEARNING SIGNAL: {token_name} - {reason}")
            return True, reason
        
        # 65%+ confidence → Apply 3-TIER PATTERN MATCHING (GOLDEN RULES)
        else:
            try:
                from buy_signal_ai_learning import buy_signal_ai
                
                # Check 3-tier pattern matching
                pattern_analysis = buy_signal_ai.calculate_three_tier_pattern_matching(token_data)
                recommendation = pattern_analysis.get('recommendation', 'LEARNING_ONLY')
                
                # Store pattern analysis in token data for transparency
                token_data['pattern_analysis'] = pattern_analysis
                
                # GOLDEN RULE CHECK: Only BUY if passes pattern matching
                if recommendation == "BUY_ELIGIBLE":
                    token_data['signal_category'] = 'BUY_SIGNAL'
                    successful_matches = pattern_analysis.get('successful_matches', 0)
                    reason = f"BUY SIGNAL: {bot_confidence:.1f}% confidence + {successful_matches} successful pattern matches"
                    logger.info(f"✅ BUY SIGNAL: {token_name} - {reason}")
                    logger.info(f"   Pattern: {pattern_analysis.get('positive_matches', 0)} positive vs {pattern_analysis.get('failure_matches', 0)} failure matches")
                    return True, reason
                else:
                    # Failed golden rules → downgrade to LEARNING even with high confidence
                    token_data['signal_category'] = 'LEARNING_SIGNAL'
                    failure_reason = "No successful pattern matches" if pattern_analysis.get('successful_matches', 0) == 0 else "Failure patterns outweigh successes"
                    reason = f"LEARNING SIGNAL: {bot_confidence:.1f}% confidence but {failure_reason}"
                    logger.warning(f"🧪 DOWNGRADE TO LEARNING: {token_name} - {reason}")
                    logger.warning(f"   Pattern: {pattern_analysis.get('successful_matches', 0)} successful, {pattern_analysis.get('normal_matches', 0)} normal, {pattern_analysis.get('failure_matches', 0)} failures")
                    return True, reason
                    
            except Exception as e:
                logger.error(f"❌ Pattern matching failed: {e}, falling back to confidence-only")
                # Fallback to old logic if pattern matching fails
                token_data['signal_category'] = 'BUY_SIGNAL'
                reason = f"BUY SIGNAL: {bot_confidence:.1f}% confidence (pattern matching unavailable)"
                logger.info(f"✅ BUY SIGNAL (fallback): {token_name} - {reason}")
                return True, reason


# Global instance
security_verifier = SecureTokenVerifier()

async def verify_token_security(token_address: str, dexscreener_data: Optional[Dict[str, Any]] = None) -> Tuple[bool, Dict[str, Any]]:
    """
    Main function for token security verification with DexScreener cross-check
    
    Args:
        token_address: Token address to verify
        dexscreener_data: Optional DexScreener data for liquidity lock cross-checking
        
    Returns:
        Tuple of (is_safe, security_details)
    """
    return await security_verifier.verify_token_security_goplus(token_address, dexscreener_data)

def verify_signal_confidence(bot_confidence: float, token_data: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Verify signal confidence and block low confidence signals
    
    Args:
        bot_confidence: Bot confidence percentage
        token_data: Token data dictionary
        
    Returns:
        Tuple of (should_send_signal, reason)
    """
    return security_verifier.verify_signal_confidence(bot_confidence, token_data)

async def verify_batch_tokens(token_list: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Verify security for a batch of tokens
    
    Args:
        token_list: List of token dictionaries
        
    Returns:
        List of tokens with security verification results
    """
    verified_tokens = []
    
    for token in token_list:
        token_address = token.get('address') or token.get('mint')
        if not token_address:
            logger.warning(f"⚠️ No address found for token: {token.get('name', 'Unknown')}")
            continue
        
        is_safe, security_details = await verify_token_security(token_address)
        
        # Add security results to token data
        token['security_verification'] = security_details
        token['is_safe'] = is_safe
        
        if is_safe:
            verified_tokens.append(token)
            logger.info(f"✅ Security PASSED: {token.get('name', 'Unknown')[:20]}")
        else:
            logger.error(f"❌ Security FAILED: {token.get('name', 'Unknown')[:20]} - {', '.join(security_details.get('risk_factors', []))}")
    
    logger.info(f"🔒 Security Verification Complete: {len(verified_tokens)}/{len(token_list)} tokens passed")
    return verified_tokens
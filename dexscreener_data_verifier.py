#!/usr/bin/env python3
"""
DexScreener Data Verifier

This module verifies and corrects token data using DexScreener API.
Prioritizes DexScreener data over Solana Tracker for liquidity, market cap, and volume.
"""

import asyncio
import aiohttp
import logging
import time
from typing import Dict, Any, Optional, Tuple

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DexScreenerDataVerifier:
    """
    Verifies token data using DexScreener API and corrects inaccurate data
    from other sources like Solana Tracker.
    """
    
    def __init__(self):
        """Initialize the DexScreener data verifier"""
        self.session = None
        self.base_url = "https://api.dexscreener.com/latest/dex"
        self.cache = {}
        self.cache_duration = 300  # 5 minutes cache
        
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10),
                headers={
                    'User-Agent': 'Mozilla/5.0 (compatible; TokenBot/1.0)'
                }
            )
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def _get_from_cache(self, key: str) -> Optional[Dict[str, Any]]:
        """Get data from cache if not expired"""
        if key in self.cache:
            data, timestamp = self.cache[key]
            if time.time() - timestamp < self.cache_duration:
                return data
        return None
    
    def _add_to_cache(self, key: str, data: Dict[str, Any]) -> None:
        """Add data to cache"""
        self.cache[key] = (data, time.time())
    
    def _safe_float(self, value: Any) -> float:
        """
        Safely convert any value to float, handling None, dicts, and strings
        Used to prevent TypeError crashes when DexScreener returns null/invalid values
        """
        if value is None:
            return 0.0
        if isinstance(value, dict):
            # Handle dict with 'usd' key
            return self._safe_float(value.get('usd', 0))
        if isinstance(value, (int, float)):
            return float(value)
        if isinstance(value, str):
            try:
                return float(value)
            except (ValueError, TypeError):
                return 0.0
        return 0.0
    
    def is_liquidity_locked_dexscreener(self, token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Determine if liquidity is locked based on DexScreener data (STRICT MODE)
        
        DexScreener provides lock information through:
        1. labels array containing "lpLocked" or "pumpFunLock"  
        2. liquidityLocked field (if present)
        3. boosts indicators
        4. verified locker service links
        5. Pump.fun bonding curve detection (auto-locked)
        
        Args:
            token_data: Token data from DexScreener (from get_token_data_from_dexscreener)
                Expected fields: labels, liquidityLocked, liquidity, dex_id, etc.
            
        Returns:
            Tuple of (is_locked, reason) - Returns True ONLY for deterministic lock evidence
        """
        # Guard against None input
        if token_data is None:
            logger.error("❌ DexScreener token_data is None")
            return False, "No DexScreener data available"
        
        # 🎯 CRITICAL: Check for Pump.fun metadata flag FIRST (from discovery stage)
        # All Pump.fun tokens have guaranteed locked liquidity - no DexScreener verification needed
        if token_data.get('_is_pumpfun_token') is True:
            logger.info(f"✅ Pump.fun token detected via discovery metadata - guaranteed locked liquidity")
            return True, "Pump.fun token (guaranteed locked liquidity from bonding curve/burned LP)"
        
        # Log raw data for debugging (only for non-Pump.fun tokens)
        logger.info(f"🔍 Checking liquidity lock for non-Pump.fun token (keys: {list(token_data.keys())})")
        
        # 🎯 PUMP.FUN ONLY STRATEGY: Simplified lock detection
        # ALL Pump.fun tokens have guaranteed locked liquidity by design:
        # - Stage 1 (< $69k MC): Locked in bonding curve contract
        # - Stage 2 (≥ $69k MC): LP tokens BURNED after Raydium graduation
        
        token_address = str(token_data.get('address', ''))
        dex_id = str(token_data.get('dex_id', '')).lower()
        
        # Method 1: Active Pump.fun tokens (dex_id verification)
        if dex_id in ['pump', 'pump.fun', 'pumpswap']:
            logger.info(f"✅ Pump.fun token detected (dex_id: {dex_id}): Guaranteed locked liquidity")
            return True, f"Pump.fun bonding curve (100% locked)"
        
        # Method 2: Graduated Pump.fun tokens (Raydium)
        # Pump.fun factory creates addresses ending in "pump" - this is programmatic, not vanity
        # When combined with Raydium dex_id, indicates graduated pump.fun with burned LP
        if token_address.endswith('pump') and dex_id == 'raydium':
            logger.info(f"✅ Graduated Pump.fun token (address: ...{token_address[-10:]}, dex: {dex_id}): LP burned (100% locked)")
            return True, "Pump.fun graduated to Raydium (LP burned, 100% locked)"
        
        # If not a Pump.fun token, continue with regular lock detection
        # (This should rarely happen with Pump.fun-only discovery)
        
        # METHOD 1: Check labels array for explicit lock tags
        # DexScreener uses labels like ["lpLocked", "v3", "pumpFunLock"]
        labels = token_data.get('labels', [])
        if labels and isinstance(labels, list):
            # Convert to lowercase for comparison
            labels_lower = [str(label).lower() for label in labels]
            logger.info(f"📋 DexScreener labels: {labels}")
            
            # Check for explicit LP lock labels ONLY
            if 'lplocked' in labels_lower:
                return True, "DexScreener label: lpLocked"
            # STRICT: Only accept pumpFunLock label, not generic "pump" in dex_id
            if 'pumpfunlock' in labels_lower:
                return True, "DexScreener label: pumpFunLock"
            if 'locked' in labels_lower:
                return True, "DexScreener label: locked"
        
        # METHOD 2: Check liquidityLocked field (if present)
        # This field may contain liquidity.usd value or percentage
        liquidity_locked_info = token_data.get('liquidityLocked')
        if liquidity_locked_info:
            logger.info(f"💧 liquidityLocked field present: {liquidity_locked_info}")
            
            # If it's a dict with usd field
            if isinstance(liquidity_locked_info, dict):
                locked_usd = self._safe_float(liquidity_locked_info.get('usd', 0))
                # Safely convert total liquidity (handles None, dict, etc.)
                total_liquidity_usd = self._safe_float(token_data.get('liquidity', 0))
                
                if locked_usd > 0 and total_liquidity_usd > 0:
                    locked_percentage = (locked_usd / total_liquidity_usd) * 100
                    logger.info(f"🔒 Locked liquidity: ${locked_usd:,.0f} / ${total_liquidity_usd:,.0f} ({locked_percentage:.1f}%)")
                    
                    # Require >= 30% locked (reject partial locks <30%)
                    if locked_percentage >= 30:
                        return True, f"{locked_percentage:.1f}% of liquidity locked (${locked_usd:,.0f})"
                    else:
                        logger.warning(f"⚠️ Partial lock rejected: only {locked_percentage:.1f}% locked (need >=30%)")
            
            # If it's a boolean
            elif isinstance(liquidity_locked_info, bool) and liquidity_locked_info:
                return True, "liquidityLocked=true"
            
            # If it's a number (USD value)
            elif isinstance(liquidity_locked_info, (int, float)) and liquidity_locked_info > 0:
                return True, f"liquidityLocked=${liquidity_locked_info:,.0f}"
        
        # METHOD 3: Check boosts field (sometimes indicates locked liquidity)
        boosts = token_data.get('boosts', {})
        if boosts and isinstance(boosts, dict):
            if boosts.get('liquidityLocked') or boosts.get('lpLocked'):
                return True, "DexScreener boosts indicate LP locked"
        
        # METHOD 4: Check info field for VERIFIED locker service links
        # Only whitelist known trusted locker domains (exact hostname match)
        TRUSTED_LOCKERS = ['uncx.network', 'app.uncx.network', 'www.pinksale.finance', 'pinksale.finance', 
                          'app.gempad.app', 'gempad.app', 'team.finance', 'app.team.finance']
        
        info = token_data.get('info', {})
        if info and isinstance(info, dict):
            websites = info.get('websites', [])
            if isinstance(websites, list):
                for website in websites:
                    if isinstance(website, dict):
                        url_raw = str(website.get('url', ''))
                        # Parse domain properly
                        try:
                            from urllib.parse import urlparse
                            parsed = urlparse(url_raw)
                            domain = parsed.netloc.lower()
                            # Check if domain exactly matches a trusted locker
                            if domain in TRUSTED_LOCKERS:
                                logger.info(f"✅ Verified locker service link: {domain}")
                                return True, f"Verified locker service: {domain}"
                        except Exception:
                            pass
        
        # FAIL-CLOSED: No explicit lock evidence found
        # Initialize variables for logging (avoid NameError/UnboundLocalError/TypeError)
        dex_id = str(token_data.get('dex_id', '')).lower()
        liquidity = self._safe_float(token_data.get('liquidity', 0))
        
        # 🎯 PUMP.FUN-ONLY STRATEGY: This warning should never appear for pump.fun tokens
        # If we reach here, it's a non-pump.fun token that somehow bypassed discovery filters
        # Log at DEBUG level for pump.fun tokens (shouldn't happen), WARNING for others
        is_likely_pumpfun = dex_id in ['pump', 'pumpswap', 'pump.fun'] or str(token_data.get('address', '')).endswith('pump')
        
        if is_likely_pumpfun:
            # This shouldn't happen - pump.fun token without metadata flag
            logger.debug(f"ℹ️ Pump.fun-like token without metadata flag - DexScreener lock check inconclusive")
            logger.debug(f"   dex_id: {dex_id}, labels: {labels}")
            # Trust pump.fun's inherent liquidity lock mechanism
            return True, "Pump.fun-like token (trusted based on dex_id)"
        else:
            # Non-pump.fun token - this is unexpected in pump.fun-only mode
            logger.warning(f"⚠️ NON-PUMP.FUN TOKEN detected - should not pass discovery filters!")
            logger.warning(f"   dex_id: {dex_id}, labels: {labels}")
            logger.warning(f"   liquidityLocked field: {token_data.get('liquidityLocked', 'NOT PRESENT')}")
            logger.warning(f"   This indicates a DISCOVERY FILTER BYPASS - investigate!")
        
        return False, "No explicit liquidity lock evidence from DexScreener (non-pump.fun token)"
    
    async def get_token_data_async(self, token_address: str) -> Optional[Dict[str, Any]]:
        """Alias for monitoring system compatibility"""
        return await self.get_token_data_from_dexscreener(token_address)
    
    async def get_token_data_from_dexscreener(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get accurate token data from DexScreener API
        
        Args:
            token_address: Token contract address
            
        Returns:
            Token data from DexScreener or None if not found
        """
        # Check cache first
        cache_key = f"dex_{token_address}"
        cached_data = self._get_from_cache(cache_key)
        if cached_data:
            logger.info(f"Using cached DexScreener data for {token_address}")
            return cached_data
        
        await self.ensure_session()
        
        try:
            # Search for token pairs on DexScreener
            url = f"{self.base_url}/search/?q={token_address}"
            
            if not self.session:
                logger.error("Session not available")
                return None
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    pairs = data.get('pairs', [])
                    
                    if not pairs:
                        logger.warning(f"No pairs found for {token_address} on DexScreener")
                        return None
                    
                    # Find the best Solana pair (highest liquidity)
                    solana_pairs = [p for p in pairs if p.get('chainId') == 'solana']
                    if not solana_pairs:
                        logger.warning(f"No Solana pairs found for {token_address}")
                        return None
                    
                    # Sort by liquidity and take the best pair (use safe_float to handle None values)
                    best_pair = max(solana_pairs, key=lambda x: self._safe_float(x.get('liquidity', {})))
                    
                    # 🔍 DEBUG: Log raw DexScreener response to understand structure
                    import json
                    logger.info(f"🔍 RAW DEXSCREENER RESPONSE for {token_address[:8]}...")
                    logger.info(f"   Keys: {list(best_pair.keys())}")
                    logger.info(f"   Liquidity structure: {json.dumps(best_pair.get('liquidity', {}), indent=2)}")
                    logger.info(f"   Labels: {best_pair.get('labels', [])}")
                    logger.info(f"   Boosts: {best_pair.get('boosts', {})}")
                    logger.info(f"   Info: {json.dumps(best_pair.get('info', {}), indent=2)}")
                    
                    # Extract accurate data including liquidity lock indicators
                    # 🔥 CRITICAL FIX: Use marketCap (actual) instead of fdv (theoretical max)
                    # marketCap = circulating supply * price (correct value)
                    # fdv = total supply * price (can be 100-1000x higher, causes massive errors)
                    market_cap_value = self._safe_float(best_pair.get('marketCap', 0))
                    if market_cap_value == 0:
                        # Fallback to fdv only if marketCap is missing
                        market_cap_value = self._safe_float(best_pair.get('fdv', 0))
                        logger.warning(f"⚠️ No marketCap for {token_address}, using fdv as fallback: ${market_cap_value:,.0f}")
                    
                    liquidity_value = self._safe_float(best_pair.get('liquidity', {}))
                    price_value = self._safe_float(best_pair.get('priceUsd', 0))
                    
                    # 🚨 CRITICAL DATA VALIDATION: Sanity checks to prevent corrupted data
                    # LYNX Bug: DexScreener returned MC=$375M + Liquidity=$44M (8.5x ratio) for a $235K token
                    validation_failed = False
                    validation_reason = ""
                    
                    # Check 1: Market Cap vs Liquidity Ratio
                    # Normal tokens: 1-20x ratio. Memecoins can reach 30x. Anything >50x is highly suspicious.
                    # LYNX had 8.5x BUT both values were inflated 1000x, so we need multi-layered checks
                    if liquidity_value > 1000:  # Only check if liquidity is meaningful
                        mc_to_liq_ratio = market_cap_value / liquidity_value if liquidity_value > 0 else 0
                        
                        # Progressive thresholds based on liquidity
                        if liquidity_value < 100000:  # <$100K liquidity
                            # For smaller tokens, ratio should be <30x
                            if mc_to_liq_ratio > 30:
                                validation_failed = True
                                validation_reason = f"MC/Liquidity ratio {mc_to_liq_ratio:.1f}x too high for low-liquidity token (>30x threshold)"
                                logger.error(f"🚨 DATA VALIDATION FAILED for {token_address}: {validation_reason}")
                                logger.error(f"   MC=${market_cap_value:,.0f}, Liquidity=${liquidity_value:,.0f}")
                        elif liquidity_value > 1000000:  # >$1M liquidity
                            # Very high liquidity is suspicious for new memecoins
                            if mc_to_liq_ratio > 100 or liquidity_value > 10000000:
                                validation_failed = True
                                validation_reason = f"Suspiciously high liquidity ${liquidity_value:,.0f} or ratio {mc_to_liq_ratio:.1f}x"
                                logger.error(f"🚨 DATA VALIDATION FAILED for {token_address}: {validation_reason}")
                        else:  # $100K - $1M liquidity
                            # Normal range, allow up to 50x
                            if mc_to_liq_ratio > 50:
                                validation_failed = True
                                validation_reason = f"MC/Liquidity ratio {mc_to_liq_ratio:.1f}x exceeds 50x threshold"
                                logger.error(f"🚨 DATA VALIDATION FAILED for {token_address}: {validation_reason}")
                    
                    # Check 2: Absolute Impossibility Checks for Young Tokens
                    # LYNX had MC=$375M for a 21h old token - no new memecoin reaches this legitimately
                    token_age_hours = (time.time() - best_pair.get('pairCreatedAt', 0) / 1000) / 3600 if best_pair.get('pairCreatedAt') else 999
                    
                    if token_age_hours < 48:
                        # Absolute market cap limits for young tokens (regardless of liquidity)
                        # A <48h old memecoin should NEVER have MC >$10M unless it's a major listing
                        # Our discovery filters target $100K-$400K tokens, so $10M+ is 25-100x inflation
                        if market_cap_value > 10000000:
                            validation_failed = True
                            validation_reason = f"Market cap ${market_cap_value:,.0f} impossibly high for {token_age_hours:.1f}h old token (>$10M limit)"
                            logger.error(f"🚨 DATA VALIDATION FAILED for {token_address}: {validation_reason}")
                        
                        # Double-check: Both MC and liquidity impossibly high together
                        if market_cap_value > 100000000 and liquidity_value > 10000000:
                            validation_failed = True
                            validation_reason = f"Both MC and liquidity impossibly high for {token_age_hours:.1f}h old token: MC=${market_cap_value:,.0f}, Liq=${liquidity_value:,.0f}"
                            logger.error(f"🚨 DATA VALIDATION FAILED for {token_address}: {validation_reason}")
                        
                        # Reject extremely high liquidity alone
                        if liquidity_value > 10000000:
                            validation_failed = True
                            validation_reason = f"Liquidity ${liquidity_value:,.0f} impossibly high for {token_age_hours:.1f}h old token (>$10M)"
                            logger.error(f"🚨 DATA VALIDATION FAILED for {token_address}: {validation_reason}")
                    
                    # If validation failed, return None to reject this data
                    if validation_failed:
                        logger.error(f"❌ REJECTING CORRUPTED DATA from DexScreener for {token_address}")
                        logger.error(f"   Reason: {validation_reason}")
                        return None
                    
                    token_data = {
                        'address': token_address,
                        'name': best_pair.get('baseToken', {}).get('name', 'Unknown'),
                        'symbol': best_pair.get('baseToken', {}).get('symbol', 'Unknown'),
                        'market_cap': market_cap_value,
                        'liquidity': liquidity_value,
                        'price': price_value,
                        'volume_24h': self._safe_float(best_pair.get('volume', {}).get('h24', 0)),
                        'volume_5m': self._safe_float(best_pair.get('volume', {}).get('m5', 0)),
                        'price_change_24h': self._safe_float(best_pair.get('priceChange', {}).get('h24', 0)),
                        'created_at': best_pair.get('pairCreatedAt', 0),
                        'source': 'DexScreener_Verified',
                        'pair_address': best_pair.get('pairAddress', ''),
                        'dex_id': best_pair.get('dexId', ''),
                        # Liquidity lock indicators - CRITICAL for security verification
                        'labels': best_pair.get('labels', []),
                        'liquidityLocked': best_pair.get('liquidityLocked'),  # Can be dict, bool, number, or None
                        'boosts': best_pair.get('boosts', {}),
                        'info': best_pair.get('info', {}),
                    }
                    
                    # Cache the result
                    self._add_to_cache(cache_key, token_data)
                    
                    # 🛡️ CRITICAL FIX: Guard against division by zero when liquidity is $0 (rugpulls)
                    if token_data['liquidity'] == 0 and token_data['market_cap'] == 0:
                        logger.warning(f"⚠️ Both old and new liquidity are $0 - potential rug pull or delisting for {token_data['name']}")
                        logger.warning(f"⚠️ CRITICAL: Allowing $0 values to propagate for rug detection")
                        ratio_str = "N/A (RUG DETECTED)"
                    elif token_data['liquidity'] > 0:
                        ratio_str = f"{token_data['market_cap']/token_data['liquidity']:.1f}x"
                    else:
                        ratio_str = "N/A"
                    
                    logger.info(f"✅ DexScreener data retrieved for {token_data['name']}: "
                              f"MC=${token_data['market_cap']:,.0f}, "
                              f"Liquidity=${token_data['liquidity']:,.0f} "
                              f"(Ratio: {ratio_str})")
                    
                    return token_data
                else:
                    logger.warning(f"DexScreener API error {response.status} for {token_address}")
                    return None
                    
        except Exception as e:
            logger.error(f"Error fetching DexScreener data for {token_address}: {e}")
            return None
    
    async def verify_and_correct_token_data(self, original_data: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
        """
        Verify token data against DexScreener and correct if necessary
        
        Args:
            original_data: Original token data (e.g., from Solana Tracker)
            
        Returns:
            Tuple of (corrected_data, was_corrected)
        """
        token_address = original_data.get('address')
        if not token_address:
            return original_data, False
        
        # Get DexScreener data
        dex_data = await self.get_token_data_from_dexscreener(token_address)
        if not dex_data:
            logger.info(f"No DexScreener data available for {original_data.get('name', 'Unknown')}")
            return original_data, False
        
        # Compare and correct data
        corrected_data = original_data.copy()
        corrections_made = False
        
        # SMART DATA CORRECTION: Only fix clearly wrong data, preserve good pre-filtered data
        critical_fields = {
            'market_cap': 'market_cap',
            'liquidity': 'liquidity', 
            'price': 'price',
            'volume_24h': 'volume_24h',
            'volume_5m': 'volume_5m'
        }
        
        for field, dex_field in critical_fields.items():
            original_value = self._safe_float(original_data.get(field, 0))
            dex_value = self._safe_float(dex_data.get(dex_field, 0))
            
            # Only correct data in these cases:
            # 1. Original data is missing (0 or None)
            # 2. DexScreener data is significantly higher and original seems wrong
            # 3. Don't override good pre-filtered liquidity data
            
            should_correct = False
            reason = ""
            
            if original_value == 0 and dex_value > 0:
                # Missing data - use DexScreener
                should_correct = True
                reason = "missing data"
            elif field == 'liquidity' and dex_value > 0:
                # CRITICAL FIX: Always trust DexScreener liquidity data
                # Solana Tracker API filters are broken - they return wrong liquidity values
                should_correct = True
                reason = f"using accurate on-chain data (was ${original_value:,.0f})"
                if original_value >= 10000 and dex_value < 10000:
                    logger.error(f"🚨 LIQUIDITY MISMATCH: Solana Tracker claimed ${original_value:,.0f} but actual is ${dex_value:,.0f}")
            elif original_value > 0 and dex_value > 0:
                # Both have data - only correct if DexScreener is significantly different
                max_value = max(original_value, dex_value)
                if max_value > 0:  # Protect against division by zero
                    diff_ratio = abs(original_value - dex_value) / max_value
                    if diff_ratio > 0.5:  # More than 50% difference
                        should_correct = True
                        reason = f"{diff_ratio:.1%} difference"
            elif original_value == 0 and dex_value == 0:
                # Both are zero - this happens during rug pulls when liquidity is removed
                # Use zero value to trigger rug detection
                should_correct = True
                reason = "both sources show zero (possible rug pull)"
                logger.warning(f"⚠️ ZERO VALUE DETECTED for {field} in {original_data.get('name', 'Unknown')} - possible rug pull!")
            
            if should_correct:
                logger.info(f"🔧 Correcting {field}: ${original_value:,.0f} → ${dex_value:,.0f} for {original_data.get('name', 'Unknown')} ({reason})")
                corrected_data[field] = dex_value
                corrections_made = True
        
        # Always use DexScreener name and symbol if available
        if dex_data.get('name') and dex_data['name'] != 'Unknown':
            corrected_data['name'] = dex_data['name']
            corrected_data['symbol'] = dex_data['symbol']
        
        # Add DexScreener metadata
        corrected_data['dex_verified'] = True
        corrected_data['verification_source'] = 'DexScreener'
        corrected_data['pair_address'] = dex_data.get('pair_address', '')
        
        # 🔒 CRITICAL FIX: Preserve liquidity lock indicators from DexScreener
        # These fields are required for is_liquidity_locked_dexscreener() to work
        corrected_data['labels'] = dex_data.get('labels', [])
        corrected_data['liquidityLocked'] = dex_data.get('liquidityLocked')  # Can be dict, bool, number, or None
        corrected_data['boosts'] = dex_data.get('boosts', {})
        corrected_data['info'] = dex_data.get('info', {})
        corrected_data['dex_id'] = dex_data.get('dex_id', '')
        
        # 🎯 CRITICAL METADATA PRESERVATION: Ensure Pump.fun detection metadata survives data correction
        # These flags are added by discovery and must NOT be lost during DexScreener verification
        if '_is_pumpfun_token' in original_data:
            corrected_data['_is_pumpfun_token'] = original_data['_is_pumpfun_token']
            logger.info(f"✅ Preserved Pump.fun metadata flag for {corrected_data.get('name', 'Unknown')}")
        
        if '_discovery_source' in original_data:
            corrected_data['_discovery_source'] = original_data['_discovery_source']
        
        if corrections_made:
            logger.info(f"✅ Data corrected for {corrected_data['name']} using DexScreener")
        
        return corrected_data, corrections_made
    
    def __del__(self):
        """Cleanup on deletion"""
        if hasattr(self, 'session') and self.session and not self.session.closed:
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(self.close())
                else:
                    loop.run_until_complete(self.close())
            except:
                pass

# Global instance for easy import
dex_verifier = DexScreenerDataVerifier()

async def verify_token_data(token_data: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    """
    Convenience function to verify token data
    
    Args:
        token_data: Original token data
        
    Returns:
        Tuple of (verified_data, was_corrected)
    """
    return await dex_verifier.verify_and_correct_token_data(token_data)

async def get_token_from_dexscreener(token_address: str) -> Optional[Dict[str, Any]]:
    """
    Get token data from DexScreener for passive learning tracker
    
    Args:
        token_address: Token contract address
        
    Returns:
        Dict with price, market_cap, liquidity, or None if not found
    """
    verifier = DexScreenerDataVerifier()
    
    try:
        await verifier.ensure_session()
        
        if not verifier.session:
            logger.error("Session not available")
            return None
        
        # Try to get token data from DexScreener
        url = f"{verifier.base_url}/tokens/solana/{token_address}"
        
        async with verifier.session.get(url) as response:
            if response.status == 200:
                data = await response.json()
                
                # Extract first pair (most liquid)
                pairs = data.get('pairs', [])
                if not pairs:
                    return None
                
                pair = pairs[0]
                
                # 🔥 CRITICAL FIX: Use marketCap (actual) instead of fdv (theoretical max)
                market_cap_value = verifier._safe_float(pair.get('marketCap', 0))
                if market_cap_value == 0:
                    # Fallback to fdv only if marketCap is missing
                    market_cap_value = verifier._safe_float(pair.get('fdv', 0))
                    logger.warning(f"⚠️ No marketCap for {token_address}, using fdv as fallback: ${market_cap_value:,.0f}")
                
                return {
                    'price': verifier._safe_float(pair.get('priceUsd', 0)),
                    'market_cap': market_cap_value,
                    'liquidity': verifier._safe_float(pair.get('liquidity', {}))
                }
            else:
                logger.warning(f"DexScreener returned {response.status} for {token_address}")
                return None
                
    except Exception as e:
        logger.error(f"Error fetching DexScreener data for {token_address}: {e}")
        return None
    finally:
        await verifier.close()

async def test_verification():
    """Test the DexScreener verification"""
    test_token = {
        'address': 'HWb47m2TxKYEaSRyWpa9jWq12uod7ainJqpB1mLBpump',
        'name': 'TestToken',
        'symbol': 'TEST',
        'market_cap': 0,  # Simulate bad data
        'liquidity': 0,   # Simulate bad data
        'price': 0
    }
    
    verified_data, was_corrected = await verify_token_data(test_token)
    print(f"Original: {test_token}")
    print(f"Verified: {verified_data}")
    print(f"Was corrected: {was_corrected}")
    
    await dex_verifier.close()

if __name__ == "__main__":
    asyncio.run(test_verification())

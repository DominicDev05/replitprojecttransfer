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
    
    def is_liquidity_locked_dexscreener(self, token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Determine if liquidity is locked based on DexScreener data
        
        Args:
            token_data: Token data from DexScreener with labels, boosts, info fields
            
        Returns:
            Tuple of (is_locked, reason)
        """
        # Check labels for liquidity lock indicators
        labels = token_data.get('labels', [])
        if labels:
            # Common liquidity lock labels on DexScreener
            lock_indicators = ['v2', 'v3']  # Raydium v2/v3 typically have locked liquidity
            for label in labels:
                if label.lower() in lock_indicators:
                    return True, f"DexScreener label: {label}"
        
        # Check dex_id for known locked liquidity platforms
        dex_id = token_data.get('dex_id', '').lower()
        locked_dex_platforms = ['raydium', 'pumpswap', 'pump']  # Pump.fun locks liquidity by default
        for platform in locked_dex_platforms:
            if platform in dex_id:
                return True, f"Platform {dex_id} has locked liquidity"
        
        # Check boosts - tokens with active boosts often have locked liquidity
        boosts = token_data.get('boosts', {})
        if isinstance(boosts, dict) and boosts.get('active', 0) > 0:
            return True, f"DexScreener boosts active: {boosts.get('active')}"
        
        # If we have liquidity data and it's not zero, assume locked for Pump.fun tokens
        liquidity = token_data.get('liquidity', 0)
        if liquidity > 0 and 'pump' in dex_id:
            return True, "Pump.fun token with liquidity (locked by default)"
        
        return False, "No liquidity lock indicators found"
    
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
                    
                    # Sort by liquidity and take the best pair
                    best_pair = max(solana_pairs, key=lambda x: float((x.get('liquidity') or {}).get('usd', 0)))
                    
                    # Extract accurate data including liquidity lock indicators
                    token_data = {
                        'address': token_address,
                        'name': best_pair.get('baseToken', {}).get('name', 'Unknown'),
                        'symbol': best_pair.get('baseToken', {}).get('symbol', 'Unknown'),
                        'market_cap': float(best_pair.get('fdv', 0)),
                        'liquidity': float(best_pair.get('liquidity', {}).get('usd', 0)),
                        'price': float(best_pair.get('priceUsd', 0)),
                        'volume_24h': float(best_pair.get('volume', {}).get('h24', 0)),
                        'volume_5m': float(best_pair.get('volume', {}).get('m5', 0)),
                        'price_change_24h': float(best_pair.get('priceChange', {}).get('h24', 0)),
                        'created_at': best_pair.get('pairCreatedAt', 0),
                        'source': 'DexScreener_Verified',
                        'pair_address': best_pair.get('pairAddress', ''),
                        'dex_id': best_pair.get('dexId', ''),
                        # Liquidity lock indicators
                        'labels': best_pair.get('labels', []),
                        'boosts': best_pair.get('boosts', {}),
                        'info': best_pair.get('info', {}),
                    }
                    
                    # Cache the result
                    self._add_to_cache(cache_key, token_data)
                    
                    logger.info(f"✅ DexScreener data retrieved for {token_data['name']}: "
                              f"MC=${token_data['market_cap']:,.0f}, "
                              f"Liquidity=${token_data['liquidity']:,.0f}")
                    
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
            original_value = float(original_data.get(field, 0))
            dex_value = float(dex_data.get(dex_field, 0))
            
            # Only correct data in these cases:
            # 1. Original data is missing (0 or None)
            # 2. DexScreener data is significantly higher and original seems wrong
            # 3. Don't override good pre-filtered liquidity data
            
            should_correct = False
            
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
                diff_ratio = abs(original_value - dex_value) / max(original_value, dex_value)
                if diff_ratio > 0.5:  # More than 50% difference
                    should_correct = True
                    reason = f"{diff_ratio:.1%} difference"
            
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
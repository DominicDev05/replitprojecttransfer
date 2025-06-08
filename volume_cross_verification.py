"""
Volume Cross-Verification Module

This module provides real-time volume verification by cross-referencing
Solana Tracker data with DexScreener to catch volume discrepancies.
"""

import requests
import logging
import time
from typing import Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)

class VolumeCrossVerifier:
    """Cross-verify volume data between Solana Tracker and DexScreener"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        
    def get_dexscreener_volume(self, token_address: str) -> Optional[float]:
        """
        Get real-time 5-minute volume from DexScreener
        
        Args:
            token_address: Token mint address
            
        Returns:
            5-minute volume in USD or None if not found
        """
        try:
            url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            response = self.session.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                pairs = data.get('pairs', [])
                
                if pairs:
                    # Use the first Solana pair with highest volume
                    solana_pairs = [p for p in pairs if p.get('chainId') == 'solana']
                    if solana_pairs:
                        pair = max(solana_pairs, key=lambda x: float(x.get('volume', {}).get('h24', 0)))
                        volume_5m = pair.get('volume', {}).get('m5', 0)
                        return float(volume_5m) if volume_5m else 0.0
                        
        except Exception as e:
            logger.warning(f"DexScreener volume check failed for {token_address}: {e}")
            
        return None
    
    def verify_volume_consistency(self, token_address: str, solana_tracker_volume: float, 
                                tolerance_pct: float = 50.0) -> Tuple[bool, Dict[str, Any]]:
        """
        Cross-verify volume data between sources
        
        Args:
            token_address: Token mint address
            solana_tracker_volume: Volume reported by Solana Tracker
            tolerance_pct: Acceptable percentage difference
            
        Returns:
            Tuple of (is_consistent, verification_details)
        """
        dex_volume = self.get_dexscreener_volume(token_address)
        
        verification = {
            'solana_tracker_volume': solana_tracker_volume,
            'dexscreener_volume': dex_volume,
            'verified': False,
            'discrepancy_pct': 0.0,
            'warning': None
        }
        
        if dex_volume is None:
            verification['warning'] = "DexScreener data unavailable"
            # If we can't verify, trust Solana Tracker but flag it
            verification['verified'] = solana_tracker_volume >= 1000
        else:
            # Calculate percentage difference
            if solana_tracker_volume > 0:
                discrepancy = abs(solana_tracker_volume - dex_volume) / solana_tracker_volume * 100
                verification['discrepancy_pct'] = discrepancy
                
                # Check if both sources show sufficient volume
                both_above_threshold = solana_tracker_volume >= 1000 and dex_volume >= 1000
                within_tolerance = discrepancy <= tolerance_pct
                
                verification['verified'] = both_above_threshold and within_tolerance
                
                if not both_above_threshold:
                    verification['warning'] = f"Volume below 1K threshold (ST: ${solana_tracker_volume:,.0f}, DX: ${dex_volume:,.0f})"
                elif not within_tolerance:
                    verification['warning'] = f"Volume discrepancy {discrepancy:.1f}% exceeds {tolerance_pct}% tolerance"
            else:
                verification['verified'] = False
                verification['warning'] = "Solana Tracker reports zero volume"
        
        return verification['verified'], verification
    
    def batch_verify_tokens(self, tokens: list) -> list:
        """
        Verify volume data for a batch of tokens
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            List of verified tokens that pass volume consistency checks
        """
        verified_tokens = []
        rejected_count = 0
        
        for token in tokens:
            token_address = token.get('mint') or token.get('address')
            volume_5m = token.get('volume_5m', 0)
            token_name = token.get('name', 'Unknown')
            
            if not token_address:
                logger.warning(f"No token address found for {token_name}")
                rejected_count += 1
                continue
            
            is_verified, details = self.verify_volume_consistency(token_address, volume_5m)
            
            if is_verified:
                logger.info(f"✅ Volume verified: {token_name} - ST: ${details['solana_tracker_volume']:,.0f}, DX: ${details['dexscreener_volume'] or 0:,.0f}")
                verified_tokens.append(token)
            else:
                logger.warning(f"🚫 Volume rejected: {token_name} - {details['warning']}")
                rejected_count += 1
            
            # Rate limiting
            time.sleep(0.2)
        
        if rejected_count > 0:
            logger.warning(f"Volume cross-verification: {rejected_count} tokens rejected, {len(verified_tokens)} verified")
            
        return verified_tokens

async def test_volume_verification():
    """Test the volume cross-verification system"""
    verifier = VolumeCrossVerifier()
    
    # Test with a known token
    test_address = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"  # USDC
    is_verified, details = verifier.verify_volume_consistency(test_address, 50000)
    
    print(f"Test verification result: {is_verified}")
    print(f"Details: {details}")

if __name__ == "__main__":
    import asyncio
    asyncio.run(test_volume_verification())
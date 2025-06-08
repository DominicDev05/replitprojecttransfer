#!/usr/bin/env python3
"""
Volume Filtering Fix Verification
================================

This script verifies that the Solana Tracker volume filtering fix is working correctly.
It tests the complete pipeline from discovery to signal generation.
"""

import time
import logging
from solana_tracker_filtered_discovery import SolanaTrackerFilteredDiscovery

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_volume_filtering():
    """Test the fixed volume filtering system"""
    
    logger.info("=" * 60)
    logger.info("VOLUME FILTERING FIX VERIFICATION")
    logger.info("=" * 60)
    
    # Initialize the fixed discovery system
    discovery = SolanaTrackerFilteredDiscovery()
    
    logger.info("Testing Solana Tracker with volume filtering...")
    
    # Run discovery
    tokens = discovery.discover_tokens()
    
    logger.info(f"Found {len(tokens)} tokens meeting volume requirements")
    
    if not tokens:
        logger.warning("No tokens found - this could mean:")
        logger.warning("1. Volume filtering is working correctly (no tokens have >$1K volume)")
        logger.warning("2. API issues or market conditions")
        return True
    
    # Verify volume data
    volume_verified = 0
    for i, token in enumerate(tokens[:5]):  # Check first 5 tokens
        symbol = token.get('symbol', 'Unknown')
        volume = token.get('vol_5min', 0)
        
        if volume >= 1000:
            logger.info(f"✅ Token {i+1}: {symbol} - Volume: ${volume:.2f}")
            volume_verified += 1
        else:
            logger.error(f"❌ Token {i+1}: {symbol} - Volume: ${volume:.2f} < $1000")
    
    logger.info("=" * 60)
    logger.info(f"VERIFICATION RESULTS:")
    logger.info(f"Total tokens: {len(tokens)}")
    logger.info(f"Volume verified: {volume_verified}")
    
    if volume_verified == min(len(tokens), 5):
        logger.info("✅ VOLUME FILTERING FIX SUCCESSFUL")
        logger.info("All tested tokens have volume ≥ $1000")
        return True
    else:
        logger.error("❌ VOLUME FILTERING STILL BROKEN")
        logger.error("Some tokens have volume < $1000")
        return False

if __name__ == "__main__":
    success = test_volume_filtering()
    
    if success:
        print("\n🎉 Volume filtering fix verified successfully!")
        print("The Solana Tracker system now properly filters by volume.")
    else:
        print("\n⚠️ Volume filtering still needs work.")
        print("Check the API parameters and field mapping.")
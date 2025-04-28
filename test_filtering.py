#!/usr/bin/env python3
"""
Test Token Filtering

This script tests the token filtering logic to ensure tokens with zero market cap are rejected.
"""

import sys
import json
import logging
from run_discovery_pipeline import DiscoveryPipeline

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

def test_market_cap_filtering():
    """Test that tokens with zero market cap are properly filtered out"""
    pipeline = DiscoveryPipeline()
    
    # Create test tokens
    test_tokens = [
        {
            "name": "Valid Token",
            "symbol": "VLD",
            "address": "ValidTokenAddress123456789",
            "market_cap": 250000,
            "volume_24h": 100000,
            "liquidity": 50000,
            "has_price_data": True,
            "data_source": "birdeye"
        },
        {
            "name": "Zero Market Cap Token",
            "symbol": "ZMC",
            "address": "ZeroMarketCapAddress123456789",
            "market_cap": 0,
            "volume_24h": 100000,
            "liquidity": 50000,
            "has_price_data": True,
            "data_source": "birdeye"
        },
        {
            "name": "New Token No Price",
            "symbol": "NEW",
            "address": "NewTokenAddress123456789pump",
            "market_cap": 100000,  # Should pass because > MIN_MARKET_CAP
            "volume_24h": 0,
            "liquidity": 0,
            "has_price_data": False,
            "data_source": "jupiter"
        },
        {
            "name": "New Token Zero Market Cap",
            "symbol": "NZM",
            "address": "NewTokenZeroMcapAddress123456789",
            "market_cap": 0,  # Should fail
            "volume_24h": 0,
            "liquidity": 0,
            "has_price_data": False,
            "data_source": "jupiter"
        }
    ]
    
    # Run filtering
    filtered_tokens = pipeline.filter_tokens(test_tokens)
    
    # Check results
    passed_tokens = [t["symbol"] for t in filtered_tokens]
    logger.info(f"Tokens that passed filtering: {passed_tokens}")
    
    # Validate zero market cap was filtered out
    zero_mc_tokens = [t for t in filtered_tokens if t.get("market_cap", 0) == 0]
    if zero_mc_tokens:
        logger.error(f"TEST FAILED: {len(zero_mc_tokens)} tokens with zero market cap passed filtering")
        for t in zero_mc_tokens:
            logger.error(f"  - {t['symbol']} ({t['filter_status']})")
        return False
    else:
        logger.info("TEST PASSED: All tokens with zero market cap were filtered out")
        return True

def main():
    """Main function"""
    logger.info("Testing token filtering logic...")
    success = test_market_cap_filtering()
    
    if success:
        logger.info("All tests passed!")
        return 0
    else:
        logger.error("Tests failed!")
        return 1

if __name__ == "__main__":
    sys.exit(main())
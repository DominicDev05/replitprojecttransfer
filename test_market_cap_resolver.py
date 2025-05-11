#!/usr/bin/env python3
"""
Test Market Cap Resolution 

This script tests the improved market cap resolver implementation
with mocked API responses to ensure fallback behavior works correctly.
"""

import asyncio
import logging
from typing import Dict, Any, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_resolver")

# Simulate successful response
MOCK_SUCCESS = {
    "SOL": {
        "market_cap": 20000000000,
        "price": 100.0,
        "supply": 200000000
    },
    "USDT": {
        "market_cap": 80000000000,
        "price": 1.0,
        "supply": 80000000000
    }
}

async def test_resolver_with_mocked_success():
    """Test market cap resolver with mocked success responses"""
    from market_cap_resolver import MarketCapResolver
    
    # Create a custom resolver with overridden methods for testing
    class TestResolver(MarketCapResolver):
        async def _get_birdeye_market_cap(self, token_address: str) -> Optional[float]:
            """Mocked BirdEye market cap response"""
            # Simulate BirdEye success for SOL only
            if token_address == "So11111111111111111111111111111111111111112":
                return MOCK_SUCCESS["SOL"]["market_cap"]
            return None
        
        async def _get_jupiter_price(self, token_address: str) -> Optional[float]:
            """Mocked Jupiter price response"""
            # Simulate success for USDT only
            if token_address == "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v":
                return MOCK_SUCCESS["USDT"]["price"]
            return None
        
        async def _get_solscan_supply(self, token_address: str) -> Optional[float]:
            """Mocked Solscan supply response"""
            # Simulate success for all tokens
            if token_address == "So11111111111111111111111111111111111111112":
                return MOCK_SUCCESS["SOL"]["supply"]
            elif token_address == "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v":
                return MOCK_SUCCESS["USDT"]["supply"]
            return None
    
    # Create the test resolver
    resolver = TestResolver()
    
    try:
        # Test SOL - should get market cap directly from BirdEye
        sol_token_address = "So11111111111111111111111111111111111111112"
        sol_market_cap = await resolver.get_token_market_cap(sol_token_address)
        logger.info(f"SOL market cap from BirdEye: ${sol_market_cap}")
        assert sol_market_cap == MOCK_SUCCESS["SOL"]["market_cap"]
        
        # Test USDT - should get market cap from Jupiter price + Solscan supply
        usdt_token_address = "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        usdt_market_cap = await resolver.get_token_market_cap(usdt_token_address)
        logger.info(f"USDT market cap from Jupiter+Solscan: ${usdt_market_cap}")
        expected_market_cap = MOCK_SUCCESS["USDT"]["price"] * MOCK_SUCCESS["USDT"]["supply"]
        assert usdt_market_cap == expected_market_cap
        
        # Test token enrichment
        sample_token = {
            "address": sol_token_address,
            "symbol": "SOL",
            "name": "Wrapped SOL",
            "price": 0,
            "market_cap": 0
        }
        
        enriched = await resolver.enrich_token_data(sample_token)
        logger.info(f"Enriched token: {enriched}")
        assert enriched["market_cap"] == MOCK_SUCCESS["SOL"]["market_cap"]
        assert enriched["market_cap_source"] == "alternative"
        
        logger.info("All tests passed!")
        return True
    except AssertionError as e:
        logger.error(f"Test failed: {e}")
        return False
    finally:
        await resolver.close()

async def test_resolver_with_mocked_failures():
    """Test market cap resolver with mocked failure responses"""
    from market_cap_resolver import MarketCapResolver
    
    # Create a custom resolver with overridden methods for testing
    class TestFailingResolver(MarketCapResolver):
        async def _get_birdeye_market_cap(self, token_address: str) -> Optional[float]:
            """Mocked BirdEye market cap response - always fail"""
            return None
        
        async def _get_jupiter_price(self, token_address: str) -> Optional[float]:
            """Mocked Jupiter price response - always fail"""
            return None
        
        async def _get_solscan_price(self, token_address: str) -> Optional[float]:
            """Mocked Solscan price response - succeed for third fallback"""
            if token_address == "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263":  # BONK
                return 0.00002
            return None
        
        async def _get_solscan_supply(self, token_address: str) -> Optional[float]:
            """Mocked Solscan supply response"""
            if token_address == "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263":  # BONK
                return 500000000000
            return None
        
        async def _get_jupiter_v6_price(self, token_address: str) -> Optional[float]:
            """Mocked Jupiter V6 price response"""
            if token_address == "So11111111111111111111111111111111111111112":  # SOL
                return 100.0
            return None
    
    # Create the test resolver
    resolver = TestFailingResolver()
    
    try:
        # Test BONK - should get market cap from Solscan price + supply
        bonk_token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        bonk_market_cap = await resolver.get_token_market_cap(bonk_token_address)
        logger.info(f"BONK market cap from Solscan price+supply: ${bonk_market_cap}")
        expected_market_cap = 0.00002 * 500000000000
        assert bonk_market_cap == expected_market_cap
        
        # Test SOL - should get market cap from Jupiter V6 + Solscan supply (but will fail because we mocked supply to fail)
        sol_token_address = "So11111111111111111111111111111111111111112"
        sol_market_cap = await resolver.get_token_market_cap(sol_token_address)
        logger.info(f"SOL market cap after all fallbacks: ${sol_market_cap}")
        # This should be None since all methods fail
        assert sol_market_cap is None
        
        # Test token enrichment with a failing token
        sample_token = {
            "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDT
            "symbol": "USDT", 
            "name": "USDT",
            "price": 0,
            "market_cap": 0
        }
        
        enriched = await resolver.enrich_token_data(sample_token)
        logger.info(f"Enriched token (should fail): {enriched}")
        assert enriched["market_cap_resolution_attempted"] is True
        assert enriched["market_cap_resolution_success"] is False
        
        logger.info("All failure tests passed!")
        return True
    except AssertionError as e:
        logger.error(f"Test failed: {e}")
        return False
    finally:
        await resolver.close()

async def main():
    """Run all tests"""
    logger.info("Testing market cap resolver with mocked responses")
    
    # Run success tests
    logger.info("\n--- Testing success scenarios ---")
    success_result = await test_resolver_with_mocked_success()
    
    # Run failure tests
    logger.info("\n--- Testing failure scenarios ---")
    failure_result = await test_resolver_with_mocked_failures()
    
    # Print results
    logger.info("\n--- Test Results ---")
    logger.info(f"Success tests: {'PASSED' if success_result else 'FAILED'}")
    logger.info(f"Failure tests: {'PASSED' if failure_result else 'FAILED'}")
    
    # Overall result
    if success_result and failure_result:
        logger.info("✅ All tests passed!")
        return 0
    else:
        logger.error("❌ Some tests failed!")
        return 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
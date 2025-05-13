#!/usr/bin/env python3
"""
Test the SolScan fallback mechanisms

This script tests the fallback capabilities of the SolScan client
to ensure it can automatically switch to alternative data sources
when the primary SolScan API fails.
"""

import os
import json
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

from adaptive_solscan_client import AdaptiveSolScanClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("solscan_fallback_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("solscan_fallback_test")

# Test tokens (real Solana tokens to test with)
TEST_TOKENS = [
    # BONK - a popular Solana memecoin
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    # WIF - a newer Solana memecoin
    "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
    # DUST - Dust Protocol token
    "DUSTawucrTsGU8hcqRdHDCbuYhCPADMLM2VcCb8VnFnQ"
]

class SolScanFallbackTester:
    """
    Tests the fallback mechanisms of the SolScan client
    """
    def __init__(self):
        """Initialize the SolScan fallback tester"""
        self.client = AdaptiveSolScanClient()
        self.results = {
            "token_info": {"success": 0, "failure": 0, "fallback_used": 0},
            "token_holders": {"success": 0, "failure": 0, "fallback_used": 0},
            "token_price": {"success": 0, "failure": 0, "fallback_used": 0}
        }
        self.test_start_time = datetime.now()
        
    async def _test_endpoint_with_fallback(self, endpoint_type: str, token_address: str) -> bool:
        """
        Test an endpoint with fallback capabilities
        
        Args:
            endpoint_type: Type of endpoint to test
            token_address: Token address to use for test
            
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Testing {endpoint_type} for token {token_address}")
            
            # Force SolScan API to fail to test the fallback
            # We'll do this by temporarily breaking the client's API URL
            original_url = self.client.current_api_url
            
            # Break the URL to force fallback
            self.client.current_api_url = "https://nonexistent-api.solscan.notreal"
            
            # Make the request which should fail and trigger fallback
            if endpoint_type == "token_info":
                result = await self.client.get_token_info(token_address)
            elif endpoint_type == "token_holders":
                result = await self.client.get_token_holders(token_address)
            elif endpoint_type == "token_price":
                # SolScan doesn't have a direct token price endpoint
                # but we can check if the fallback mechanism provides price info
                endpoint = self.client.endpoints.get("token_info", "/token/meta")
                url = f"{self.client.current_api_url}{endpoint}"
                params = {"token": token_address}
                result = await self.client._make_request("token_price", url, params)
            else:
                result = None
                
            # Restore the original URL for further tests
            self.client.current_api_url = original_url
            
            if result:
                logger.info(f"✅ Successfully retrieved {endpoint_type} with fallback: {json.dumps(result)[:200]}...")
                self.results[endpoint_type]["success"] += 1
                self.results[endpoint_type]["fallback_used"] += 1
                return True
            else:
                logger.error(f"❌ Failed to retrieve {endpoint_type} even with fallback")
                self.results[endpoint_type]["failure"] += 1
                return False
                
        except Exception as e:
            logger.error(f"Error testing {endpoint_type} fallback: {e}")
            self.results[endpoint_type]["failure"] += 1
            return False
            
    async def run_fallback_tests(self):
        """Run all fallback tests"""
        for token_address in TEST_TOKENS:
            # Test token info fallback
            await self._test_endpoint_with_fallback("token_info", token_address)
            
            # Test token holders fallback
            await self._test_endpoint_with_fallback("token_holders", token_address)
            
            # Test token price fallback
            await self._test_endpoint_with_fallback("token_price", token_address)
            
    def report_results(self):
        """Report test results"""
        total_time = (datetime.now() - self.test_start_time).total_seconds()
        
        logger.info("=" * 50)
        logger.info("SolScan Fallback Test Results")
        logger.info("=" * 50)
        
        for endpoint_type, results in self.results.items():
            success_rate = 0
            if (results["success"] + results["failure"]) > 0:
                success_rate = (results["success"] / (results["success"] + results["failure"])) * 100
                
            logger.info(f"{endpoint_type}:")
            logger.info(f"  Success: {results['success']}")
            logger.info(f"  Failure: {results['failure']}")
            logger.info(f"  Fallback Used: {results['fallback_used']}")
            logger.info(f"  Success Rate: {success_rate:.2f}%")
            
        logger.info(f"Total test time: {total_time:.2f} seconds")
        
        # Overall assessment
        total_success = sum(r["success"] for r in self.results.values())
        total_tests = sum(r["success"] + r["failure"] for r in self.results.values())
        total_fallbacks = sum(r["fallback_used"] for r in self.results.values())
        
        if total_tests > 0:
            overall_success_rate = (total_success / total_tests) * 100
            fallback_effectiveness = (total_fallbacks / total_tests) * 100
            
            logger.info(f"Overall Success Rate: {overall_success_rate:.2f}%")
            logger.info(f"Fallback Effectiveness: {fallback_effectiveness:.2f}%")
            
            if overall_success_rate >= 80:
                logger.info("✅ Fallback mechanism is working effectively!")
            elif overall_success_rate >= 50:
                logger.info("⚠️ Fallback mechanism is partially working")
            else:
                logger.info("❌ Fallback mechanism needs improvement")

async def main():
    """Main entry point"""
    logger.info("Starting SolScan fallback tests")
    
    tester = SolScanFallbackTester()
    
    # Initialize the client
    await tester.client.ensure_session()
    
    try:
        # Run fallback tests
        await tester.run_fallback_tests()
        
        # Report results
        tester.report_results()
        
    finally:
        # Close the client session
        await tester.client.close()
        
    logger.info("SolScan fallback tests completed")

if __name__ == "__main__":
    asyncio.run(main())
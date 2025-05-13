#!/usr/bin/env python3
"""
Test the self-healing capabilities of the API integration system

This script simulates API failures and verifies that the system
can automatically recover by trying alternative endpoints or
using fallback mechanisms.
"""

import os
import json
import asyncio
import logging
import time
import random
from typing import Dict, Any, List, Optional, Tuple

from adaptive_birdeye_client import birdeye_client
from adaptive_jupiter_client import jupiter_client
from adaptive_dexscreener_client import dexscreener_client
from adaptive_solscan_client import solscan_client
from self_healing_api_integration import SelfHealingApiIntegration
from api_endpoint_discovery import api_discovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("healing_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("self_healing_test")

# Test parameters
TEST_TOKEN = "So11111111111111111111111111111111111111112"  # SOL (wrapped)
TEST_ITERATIONS = 5
FAILURE_CHANCE = 0.5  # 50% chance of simulated failure

class APIHealingTester:
    """
    Tester for API healing capabilities
    """
    
    def __init__(self):
        """Initialize the API healing tester"""
        self.api_integration = SelfHealingApiIntegration()
        self.test_results = {
            "birdeye": {"success": 0, "failure": 0, "recovery": 0},
            "jupiter": {"success": 0, "failure": 0, "recovery": 0},
            "dexscreener": {"success": 0, "failure": 0, "recovery": 0},
            "solscan": {"success": 0, "failure": 0, "recovery": 0}
        }
        self.original_functions = {}
        
    async def initialize(self):
        """Initialize the API integration"""
        await self.api_integration.ensure_initialization()
    
    def _patch_client_function(self, client, function_name: str, fail_chance: float = FAILURE_CHANCE):
        """
        Patch a client function to introduce random failures
        
        Args:
            client: Client to patch
            function_name: Function name to patch
            fail_chance: Chance of failure (0.0 to 1.0)
        """
        original_function = getattr(client, function_name)
        self.original_functions[f"{client.__class__.__name__}.{function_name}"] = original_function
        
        async def patched_function(*args, **kwargs):
            # Simulate random failure
            if random.random() < fail_chance:
                logger.info(f"Simulating failure for {client.__class__.__name__}.{function_name}")
                return None
            
            # Call original function
            return await original_function(*args, **kwargs)
        
        setattr(client, function_name, patched_function)
        logger.info(f"Patched {client.__class__.__name__}.{function_name} with {fail_chance*100}% failure rate")
    
    def _restore_client_functions(self):
        """Restore all patched client functions"""
        for func_name, original_function in self.original_functions.items():
            client_name, function_name = func_name.split(".")
            
            if client_name == "AdaptiveBirdEyeClient":
                setattr(birdeye_client, function_name, original_function)
            elif client_name == "AdaptiveJupiterClient":
                setattr(jupiter_client, function_name, original_function)
            elif client_name == "AdaptiveDexScreenerClient":
                setattr(dexscreener_client, function_name, original_function)
            elif client_name == "AdaptiveSolScanClient":
                setattr(solscan_client, function_name, original_function)
        
        logger.info(f"Restored {len(self.original_functions)} original client functions")
    
    async def test_birdeye_healing(self):
        """Test BirdEye API healing"""
        logger.info("=== Testing BirdEye API Healing ===")
        
        # Patch the get_token_price function
        self._patch_client_function(birdeye_client, "get_token_price")
        
        # Test multiple iterations
        for i in range(TEST_ITERATIONS):
            logger.info(f"BirdEye Test Iteration {i+1}/{TEST_ITERATIONS}")
            
            # First attempt
            price = await birdeye_client.get_token_price(TEST_TOKEN)
            
            if price is not None:
                logger.info(f"✅ BirdEye token price: {price}")
                self.test_results["birdeye"]["success"] += 1
            else:
                logger.warning("❌ BirdEye token price failed, checking for recovery...")
                self.test_results["birdeye"]["failure"] += 1
                
                # Wait for potential recovery
                await asyncio.sleep(2)
                
                # Second attempt after recovery
                price = await birdeye_client.get_token_price(TEST_TOKEN)
                
                if price is not None:
                    logger.info(f"✅ BirdEye recovered and returned token price: {price}")
                    self.test_results["birdeye"]["recovery"] += 1
                else:
                    logger.error("❌ BirdEye failed to recover")
        
        # Restore original function
        self._restore_client_functions()
    
    async def test_jupiter_healing(self):
        """Test Jupiter API healing"""
        logger.info("=== Testing Jupiter API Healing ===")
        
        # Patch the get_token_list function
        self._patch_client_function(jupiter_client, "get_token_list")
        
        # Test multiple iterations
        for i in range(TEST_ITERATIONS):
            logger.info(f"Jupiter Test Iteration {i+1}/{TEST_ITERATIONS}")
            
            # First attempt
            tokens = await jupiter_client.get_token_list()
            
            if tokens is not None and len(tokens) > 0:
                logger.info(f"✅ Jupiter token list returned {len(tokens)} tokens")
                self.test_results["jupiter"]["success"] += 1
            else:
                logger.warning("❌ Jupiter token list failed, checking for recovery...")
                self.test_results["jupiter"]["failure"] += 1
                
                # Wait for potential recovery
                await asyncio.sleep(2)
                
                # Second attempt after recovery
                tokens = await jupiter_client.get_token_list()
                
                if tokens is not None and len(tokens) > 0:
                    logger.info(f"✅ Jupiter recovered and returned {len(tokens)} tokens")
                    self.test_results["jupiter"]["recovery"] += 1
                else:
                    logger.error("❌ Jupiter failed to recover")
        
        # Restore original function
        self._restore_client_functions()
    
    async def test_dexscreener_healing(self):
        """Test DexScreener API healing"""
        logger.info("=== Testing DexScreener API Healing ===")
        
        # Patch the search_tokens function
        self._patch_client_function(dexscreener_client, "search_tokens")
        
        # Test multiple iterations
        for i in range(TEST_ITERATIONS):
            logger.info(f"DexScreener Test Iteration {i+1}/{TEST_ITERATIONS}")
            
            # First attempt
            tokens = await dexscreener_client.search_tokens("solana")
            
            if tokens is not None and len(tokens) > 0:
                logger.info(f"✅ DexScreener search returned {len(tokens)} tokens")
                self.test_results["dexscreener"]["success"] += 1
            else:
                logger.warning("❌ DexScreener search failed, checking for recovery...")
                self.test_results["dexscreener"]["failure"] += 1
                
                # Wait for potential recovery
                await asyncio.sleep(2)
                
                # Second attempt after recovery
                tokens = await dexscreener_client.search_tokens("solana")
                
                if tokens is not None and len(tokens) > 0:
                    logger.info(f"✅ DexScreener recovered and returned {len(tokens)} tokens")
                    self.test_results["dexscreener"]["recovery"] += 1
                else:
                    logger.error("❌ DexScreener failed to recover")
        
        # Restore original function
        self._restore_client_functions()
    
    async def test_solscan_healing(self):
        """Test SolScan API healing"""
        logger.info("=== Testing SolScan API Healing ===")
        
        # Patch the get_token_info function
        self._patch_client_function(solscan_client, "get_token_info")
        
        # Test multiple iterations
        for i in range(TEST_ITERATIONS):
            logger.info(f"SolScan Test Iteration {i+1}/{TEST_ITERATIONS}")
            
            # First attempt
            token_info = await solscan_client.get_token_info(TEST_TOKEN)
            
            if token_info is not None:
                logger.info(f"✅ SolScan token info retrieved successfully")
                self.test_results["solscan"]["success"] += 1
            else:
                logger.warning("❌ SolScan token info failed, checking for recovery...")
                self.test_results["solscan"]["failure"] += 1
                
                # Wait for potential recovery
                await asyncio.sleep(2)
                
                # Second attempt after recovery
                token_info = await solscan_client.get_token_info(TEST_TOKEN)
                
                if token_info is not None:
                    logger.info(f"✅ SolScan recovered and returned token info")
                    self.test_results["solscan"]["recovery"] += 1
                else:
                    logger.error("❌ SolScan failed to recover")
        
        # Restore original function
        self._restore_client_functions()
    
    async def run_all_tests(self):
        """Run all healing tests"""
        logger.info("=== Starting Self-Healing API Tests ===")
        
        # Initialize API integration
        await self.initialize()
        
        # Run individual tests
        await self.test_birdeye_healing()
        await self.test_jupiter_healing()
        await self.test_dexscreener_healing()
        await self.test_solscan_healing()
        
        # Calculate and report results
        await self.report_results()
    
    async def report_results(self):
        """Report test results"""
        logger.info("=== Self-Healing API Test Results ===")
        
        overall_success = 0
        overall_failure = 0
        overall_recovery = 0
        overall_recovery_rate = 0.0
        
        for api, results in self.test_results.items():
            success = results["success"]
            failure = results["failure"]
            recovery = results["recovery"]
            
            total = success + failure
            success_rate = (success / total) * 100 if total > 0 else 0
            recovery_rate = (recovery / failure) * 100 if failure > 0 else 0
            
            logger.info(f"{api.capitalize()} API:")
            logger.info(f"  Success Rate: {success_rate:.2f}% ({success}/{total})")
            logger.info(f"  Recovery Rate: {recovery_rate:.2f}% ({recovery}/{failure})")
            
            overall_success += success
            overall_failure += failure
            overall_recovery += recovery
        
        overall_total = overall_success + overall_failure
        overall_success_rate = (overall_success / overall_total) * 100 if overall_total > 0 else 0
        overall_recovery_rate = (overall_recovery / overall_failure) * 100 if overall_failure > 0 else 0
        
        logger.info("Overall Results:")
        logger.info(f"  Success Rate: {overall_success_rate:.2f}% ({overall_success}/{overall_total})")
        logger.info(f"  Recovery Rate: {overall_recovery_rate:.2f}% ({overall_recovery}/{overall_failure})")
        logger.info(f"  Combined Effectiveness: {(overall_success + overall_recovery) / overall_total * 100:.2f}%")
        
        if overall_recovery_rate >= 80:
            logger.info("✅ Self-healing system is working effectively!")
        elif overall_recovery_rate >= 50:
            logger.info("⚠️ Self-healing system is partially effective")
        else:
            logger.info("❌ Self-healing system needs improvement")

async def main():
    """Main entry point"""
    tester = APIHealingTester()
    await tester.run_all_tests()

if __name__ == "__main__":
    asyncio.run(main())
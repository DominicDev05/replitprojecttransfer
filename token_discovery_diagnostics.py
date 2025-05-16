#!/usr/bin/env python3
"""
Token Discovery Diagnostics and Auto-Correction

This module provides automatic diagnostics and self-healing specifically
for the token discovery pipeline. It extends the general API diagnostics
with token-specific tests and recovery actions.
"""

import os
import json
import time
import logging
import asyncio
import traceback
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Set

# Import API diagnostics
from api_self_diagnostics import api_diagnostics

# Import token discovery components
from adaptive_dexscreener_client import AdaptiveDexScreenerClient
from adaptive_jupiter_client import AdaptiveJupiterClient
from adaptive_birdeye_client import AdaptiveBirdEyeClient
from token_registry import TokenRegistry

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("token_discovery_diagnostics")

# Test token addresses for validation
TEST_TOKENS = {
    "USDC": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    "SOL": "So11111111111111111111111111111111111111112",
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "UBER": "8V6pDEmXV3iKC3nVjDUeDqMPBrTq8y69EovCxTokyyFd",
    "MANIFEST": "8HCnEAGKTtY28Qi94t18bKUyqGNW7eM6bxfBPAiLkJh5",
    "CREAMPIE": "6FQ8TZuwB3PTJjmoJ2huUue17xAW71NsSx4szGSKEwEz",
    "VADERAI": "FjzAjRJMxKwXAHf4AwMouMxyGrNT1v9omiiPqzLrAj8F",
    "INTERNET": "4xzTbEb23PafrWisnS6QQBWJvdj4cwRcLsm1ktYrzBAd",
    "YAPPER": "ARwzSvwhpns5S2vAzTV41kra4qvRizbH3aS6ZWBf5usA"
}

# Test keyword mapping for validation
TEST_KEYWORDS = {
    "MANIFEST": "Manifest",
    "CREAMPIE": "Creampie",
    "VADERAI": "Vaderai",
    "INTERNET": "Internet",
    "YAPPER": "Yapper",
    "UBER": "uber"
}

class TokenDiscoveryDiagnostics:
    """
    Diagnostics and auto-correction for token discovery pipeline.
    """
    
    def __init__(self):
        """Initialize the token discovery diagnostics."""
        self.dexscreener = AdaptiveDexScreenerClient()
        self.jupiter = AdaptiveJupiterClient()
        self.birdeye = AdaptiveBirdEyeClient()
        self.token_registry = TokenRegistry()
        self.diagnostics_results = {}
        self.last_run = 0
        self.auto_correction_applied = False
        self.diagnostics_file = "data/token_discovery_diagnostics.json"
    
    async def _test_token_search(self, service: str, token_symbol: str, token_address: str, keyword: str) -> Dict[str, Any]:
        """
        Test token search using a specific service.
        
        Args:
            service: Service name (dexscreener, jupiter, birdeye)
            token_symbol: Token symbol to search for
            token_address: Expected token address
            keyword: Keyword to search for
            
        Returns:
            Test results
        """
        results = {
            "success": False,
            "token_found": False,
            "error": None,
            "details": {},
            "logs": []
        }
        
        try:
            # Log start
            log_message = f"Testing {service} token search for {token_symbol} using keyword '{keyword}'"
            logger.info(log_message)
            results["logs"].append(log_message)
            
            # Perform search based on service
            if service == "dexscreener":
                # Search by keyword
                search_results = await self.dexscreener.search_tokens(keyword)
                
                if search_results:
                    results["success"] = True
                    results["details"]["total_results"] = len(search_results)
                    
                    # Check if the specific token was found
                    for token in search_results:
                        if token.get("address", "").lower() == token_address.lower():
                            results["token_found"] = True
                            results["details"]["found_token"] = token
                            log_message = f"✅ Found {token_symbol} ({token_address}) in DexScreener search results"
                            logger.info(log_message)
                            results["logs"].append(log_message)
                            break
                    
                    if not results["token_found"]:
                        log_message = f"❌ {token_symbol} ({token_address}) not found in DexScreener search results"
                        logger.warning(log_message)
                        results["logs"].append(log_message)
                else:
                    log_message = f"⚠️ DexScreener search returned no results for '{keyword}'"
                    logger.warning(log_message)
                    results["logs"].append(log_message)
                
                # Direct search by address (as fallback)
                if not results["token_found"]:
                    log_message = f"Trying direct address search for {token_symbol} ({token_address})"
                    logger.info(log_message)
                    results["logs"].append(log_message)
                    
                    # Use internal _make_request to bypass error handling
                    direct_results = await self.dexscreener._make_request(
                        "token_details", 
                        f"https://api.dexscreener.com/latest/dex/tokens/solana/{token_address}"
                    )
                    
                    if direct_results and direct_results.get("pairs"):
                        results["success"] = True
                        results["details"]["direct_search_results"] = direct_results
                        
                        # Check if any pair has the matching address
                        for pair in direct_results.get("pairs", []):
                            base_token = pair.get("baseToken", {})
                            if base_token.get("address", "").lower() == token_address.lower():
                                results["token_found"] = True
                                results["details"]["found_token"] = {
                                    "address": base_token.get("address"),
                                    "symbol": base_token.get("symbol"),
                                    "name": base_token.get("name"),
                                    "price": pair.get("priceUsd"),
                                    "source": "dexscreener_direct"
                                }
                                log_message = f"✅ Found {token_symbol} ({token_address}) in DexScreener direct search"
                                logger.info(log_message)
                                results["logs"].append(log_message)
                                break
                        
                        if not results["token_found"]:
                            log_message = f"❌ {token_symbol} ({token_address}) not found in DexScreener direct search results"
                            logger.warning(log_message)
                            results["logs"].append(log_message)
                    else:
                        log_message = f"⚠️ DexScreener direct search returned no results for {token_address}"
                        logger.warning(log_message)
                        results["logs"].append(log_message)
            
            elif service == "jupiter":
                # Search by keyword
                search_results = await self.jupiter.search_tokens(keyword)
                
                if search_results:
                    results["success"] = True
                    results["details"]["total_results"] = len(search_results)
                    
                    # Check if the specific token was found
                    for token in search_results:
                        if token.get("address", "").lower() == token_address.lower():
                            results["token_found"] = True
                            results["details"]["found_token"] = token
                            log_message = f"✅ Found {token_symbol} ({token_address}) in Jupiter search results"
                            logger.info(log_message)
                            results["logs"].append(log_message)
                            break
                    
                    if not results["token_found"]:
                        log_message = f"❌ {token_symbol} ({token_address}) not found in Jupiter search results"
                        logger.warning(log_message)
                        results["logs"].append(log_message)
                else:
                    log_message = f"⚠️ Jupiter search returned no results for '{keyword}'"
                    logger.warning(log_message)
                    results["logs"].append(log_message)
                
                # Get token list and check if the token is present
                if not results["token_found"]:
                    token_list = await self.jupiter.get_token_list()
                    
                    if token_list:
                        results["success"] = True
                        
                        # Check if the specific token is in the list
                        for token in token_list:
                            if token.get("address", "").lower() == token_address.lower():
                                results["token_found"] = True
                                results["details"]["found_token"] = token
                                log_message = f"✅ Found {token_symbol} ({token_address}) in Jupiter token list"
                                logger.info(log_message)
                                results["logs"].append(log_message)
                                break
                        
                        if not results["token_found"]:
                            log_message = f"❌ {token_symbol} ({token_address}) not found in Jupiter token list"
                            logger.warning(log_message)
                            results["logs"].append(log_message)
                    else:
                        log_message = f"⚠️ Jupiter token list returned no results"
                        logger.warning(log_message)
                        results["logs"].append(log_message)
            
            elif service == "birdeye":
                # BirdEye doesn't have a direct search function, so we'll check by address
                price = await self.birdeye.get_token_price(token_address)
                
                if price is not None:
                    results["success"] = True
                    results["token_found"] = True
                    results["details"]["price"] = price
                    log_message = f"✅ Found {token_symbol} ({token_address}) in BirdEye price check: ${price}"
                    logger.info(log_message)
                    results["logs"].append(log_message)
                else:
                    log_message = f"❌ {token_symbol} ({token_address}) not found in BirdEye price check"
                    logger.warning(log_message)
                    results["logs"].append(log_message)
        
        except Exception as e:
            error_message = f"Error testing {service} token search for {token_symbol}: {str(e)}"
            logger.error(error_message)
            logger.error(traceback.format_exc())
            results["error"] = error_message
            results["logs"].append(error_message)
        
        return results
    
    async def run_diagnostics(self, force: bool = False) -> Dict[str, Any]:
        """
        Run comprehensive token discovery diagnostics.
        
        Args:
            force: Force running diagnostics even if recently run
            
        Returns:
            Diagnostics results
        """
        # Check if diagnostics were run recently (within the last hour)
        current_time = time.time()
        if not force and (current_time - self.last_run) < 3600:
            logger.info("Skipping token discovery diagnostics: last run was less than an hour ago")
            return self.diagnostics_results
        
        logger.info("Running token discovery diagnostics...")
        self.last_run = current_time
        self.diagnostics_results = {
            "timestamp": datetime.now().isoformat(),
            "services": {},
            "auto_correction": {
                "required": False,
                "applied": False,
                "actions": []
            }
        }
        
        # First, run API diagnostics
        api_results = await api_diagnostics.run_diagnostics(force=force)
        self.diagnostics_results["api_diagnostics"] = {
            "summary": api_diagnostics.get_overall_health(),
            "timestamp": api_results.get("timestamp")
        }
        
        # Test token discovery for each service
        for service in ["dexscreener", "jupiter", "birdeye"]:
            self.diagnostics_results["services"][service] = {
                "test_tokens": {}
            }
            
            # Test well-known tokens first
            for symbol in ["USDC", "SOL", "BONK"]:
                token_address = TEST_TOKENS[symbol]
                test_results = await self._test_token_search(service, symbol, token_address, symbol.lower())
                self.diagnostics_results["services"][service]["test_tokens"][symbol] = test_results
            
            # Test specific tokens with keywords
            for symbol, keyword in TEST_KEYWORDS.items():
                if symbol in TEST_TOKENS:
                    token_address = TEST_TOKENS[symbol]
                    test_results = await self._test_token_search(service, symbol, token_address, keyword)
                    self.diagnostics_results["services"][service]["test_tokens"][symbol] = test_results
        
        # Analyze results and determine if auto-correction is needed
        self._analyze_results()
        
        # Save results
        self._save_diagnostics_results()
        
        logger.info("Token discovery diagnostics completed")
        return self.diagnostics_results
    
    def _analyze_results(self) -> None:
        """Analyze diagnostics results and determine if auto-correction is needed."""
        auto_correction_required = False
        auto_correction_actions = []
        
        # Check if any service is not operational
        api_health = self.diagnostics_results["api_diagnostics"]["summary"]
        if api_health["status"] != "healthy":
            auto_correction_required = True
            auto_correction_actions.append({
                "type": "api_health",
                "description": f"API health is {api_health['status']}: {api_health['message']}",
                "action": "diagnose_api_issues"
            })
        
        # Check token discovery success rates for each service
        for service, service_data in self.diagnostics_results["services"].items():
            total_tests = len(service_data["test_tokens"])
            successful_tests = sum(1 for token_data in service_data["test_tokens"].values() if token_data["token_found"])
            success_rate = successful_tests / total_tests if total_tests > 0 else 0
            
            service_data["success_rate"] = success_rate
            
            if success_rate < 0.5:  # Less than 50% success rate
                auto_correction_required = True
                auto_correction_actions.append({
                    "type": "token_discovery",
                    "service": service,
                    "description": f"{service} token discovery success rate is {success_rate:.0%} ({successful_tests}/{total_tests})",
                    "action": f"fix_{service}_token_discovery"
                })
        
        # Update diagnostics results
        self.diagnostics_results["auto_correction"]["required"] = auto_correction_required
        self.diagnostics_results["auto_correction"]["actions"] = auto_correction_actions
    
    async def apply_auto_correction(self) -> Dict[str, Any]:
        """
        Apply automatic corrections based on diagnostics results.
        
        Returns:
            Auto-correction results
        """
        if not self.diagnostics_results:
            logger.warning("No diagnostics results available. Run diagnostics first.")
            return {
                "success": False,
                "message": "No diagnostics results available",
                "actions_taken": []
            }
        
        if not self.diagnostics_results["auto_correction"]["required"]:
            logger.info("No auto-correction required")
            return {
                "success": True,
                "message": "No auto-correction required",
                "actions_taken": []
            }
        
        logger.info("Applying auto-correction...")
        actions_taken = []
        
        # Apply corrections for each action
        for action in self.diagnostics_results["auto_correction"]["actions"]:
            action_type = action["type"]
            action_name = action["action"]
            
            if action_type == "api_health":
                # Run API diagnostics with force to refresh endpoints
                logger.info("Running API diagnostics with force to refresh endpoints")
                await api_diagnostics.run_diagnostics(force=True)
                actions_taken.append({
                    "action": action_name,
                    "result": "refresh_api_endpoints",
                    "success": True
                })
            
            elif action_type == "token_discovery":
                service = action["service"]
                
                if service == "dexscreener":
                    # Fix DexScreener token discovery
                    logger.info("Fixing DexScreener token discovery")
                    
                    # Reset DexScreener client
                    await self.dexscreener.close()
                    self.dexscreener = AdaptiveDexScreenerClient()
                    
                    # Force endpoint discovery for token search
                    from api_endpoint_discovery import api_discovery
                    await api_discovery.discover_endpoints(service="dexscreener", endpoint_type="token_search", force=True)
                    
                    actions_taken.append({
                        "action": action_name,
                        "result": "reset_dexscreener_client",
                        "success": True
                    })
                
                elif service == "jupiter":
                    # Fix Jupiter token discovery
                    logger.info("Fixing Jupiter token discovery")
                    
                    # Reset Jupiter client
                    await self.jupiter.close()
                    self.jupiter = AdaptiveJupiterClient()
                    
                    # Force endpoint discovery for token list
                    from api_endpoint_discovery import api_discovery
                    await api_discovery.discover_endpoints(service="jupiter", endpoint_type="token_list", force=True)
                    
                    actions_taken.append({
                        "action": action_name,
                        "result": "reset_jupiter_client",
                        "success": True
                    })
                
                elif service == "birdeye":
                    # Fix BirdEye token discovery
                    logger.info("Fixing BirdEye token discovery")
                    
                    # Reset BirdEye client
                    await self.birdeye.close()
                    self.birdeye = AdaptiveBirdEyeClient()
                    
                    # Force endpoint discovery for token price
                    from api_endpoint_discovery import api_discovery
                    await api_discovery.discover_endpoints(service="birdeye", endpoint_type="token_price", force=True)
                    
                    actions_taken.append({
                        "action": action_name,
                        "result": "reset_birdeye_client",
                        "success": True
                    })
        
        # Update diagnostics results
        self.diagnostics_results["auto_correction"]["applied"] = True
        self.diagnostics_results["auto_correction"]["actions_taken"] = actions_taken
        self._save_diagnostics_results()
        
        logger.info(f"Auto-correction applied with {len(actions_taken)} actions")
        
        # Run diagnostics again to verify fixes
        await self.run_diagnostics(force=True)
        
        return {
            "success": True,
            "message": f"Auto-correction applied with {len(actions_taken)} actions",
            "actions_taken": actions_taken
        }
    
    def _save_diagnostics_results(self) -> None:
        """Save diagnostics results to file."""
        try:
            with open(self.diagnostics_file, 'w') as f:
                json.dump(self.diagnostics_results, f, indent=2)
                logger.info(f"Saved token discovery diagnostics to {self.diagnostics_file}")
        except Exception as e:
            logger.error(f"Error saving diagnostics results: {e}")
    
    async def close(self) -> None:
        """Close all clients."""
        await self.dexscreener.close()
        await self.jupiter.close()
        await self.birdeye.close()

# Initialize global instance
token_discovery_diagnostics = TokenDiscoveryDiagnostics()

async def test_token_discovery_diagnostics():
    """Test the token discovery diagnostics."""
    try:
        # Run diagnostics
        results = await token_discovery_diagnostics.run_diagnostics(force=True)
        
        # Print results
        print(f"\nToken Discovery Diagnostics Results:")
        print(f"API Health: {results['api_diagnostics']['summary']['status']} - {results['api_diagnostics']['summary']['message']}")
        
        for service, service_data in results["services"].items():
            success_rate = service_data.get("success_rate", 0)
            print(f"\nService: {service} - Success Rate: {success_rate:.0%}")
            
            for token, token_data in service_data["test_tokens"].items():
                token_found = "✅" if token_data["token_found"] else "❌"
                print(f"  {token_found} {token}: {token_data['logs'][-1] if token_data['logs'] else 'No logs'}")
        
        # Check if auto-correction is required
        if results["auto_correction"]["required"]:
            print(f"\nAuto-correction required!")
            for action in results["auto_correction"]["actions"]:
                print(f"  - {action['description']}")
            
            # Apply auto-correction
            correction_results = await token_discovery_diagnostics.apply_auto_correction()
            print(f"\nAuto-correction results: {correction_results['message']}")
            for action in correction_results.get("actions_taken", []):
                print(f"  - {action['action']}: {action['result']} ({'Success' if action['success'] else 'Failed'})")
            
            # Check new diagnostics
            new_results = await token_discovery_diagnostics.run_diagnostics(force=True)
            for service, service_data in new_results["services"].items():
                old_rate = results["services"][service].get("success_rate", 0)
                new_rate = service_data.get("success_rate", 0)
                change = new_rate - old_rate
                print(f"\nService: {service} - Success Rate: {new_rate:.0%} ({'+' if change >= 0 else ''}{change:.0%} change)")
        else:
            print(f"\nNo auto-correction required!")
    
    finally:
        await token_discovery_diagnostics.close()

if __name__ == "__main__":
    asyncio.run(test_token_discovery_diagnostics())
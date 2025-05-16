"""
Token Discovery Diagnostics Module

This module provides diagnostics for token discovery, analyzing the various
components of the token discovery pipeline to identify issues and suggest fixes.
"""

import asyncio
import json
import logging
import os
import time
import traceback
from typing import Any, Dict, List, Optional, Tuple

import aiohttp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("token_discovery_diagnostics.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("token_discovery_diagnostics")

# Constants
DATA_DIR = "data"
DIAGNOSTICS_DIR = os.path.join(DATA_DIR, "diagnostics")
DISCOVERY_STATS_FILE = os.path.join(DIAGNOSTICS_DIR, "discovery_stats.json")
TEST_TOKENS_FILE = os.path.join(DIAGNOSTICS_DIR, "test_tokens.json")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(DIAGNOSTICS_DIR, exist_ok=True)

# Test tokens for discovery verification
DEFAULT_TEST_TOKENS = [
    {
        "address": "8V6pDEmXV3iKC3nVjDUeDqMPBrTq8y69EovCxTokyyFd",  # Uberdotfun (UBER)
        "name": "Uberdotfun",
        "symbol": "UBER",
        "dex": "meteora"
    },
    {
        "address": "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",  # Bonk
        "name": "Bonk",
        "symbol": "BONK",
        "dex": "raydium"
    }
]

class TokenDiscoveryDiagnostics:
    """
    Diagnoses token discovery issues by testing various components
    of the discovery pipeline.
    """
    
    def __init__(self):
        """Initialize the token discovery diagnostics"""
        self.session = None
        self.stats = self._load_stats()
        self.test_tokens = self._load_test_tokens()
        
    def _load_stats(self) -> Dict[str, Any]:
        """Load discovery statistics from file"""
        try:
            if os.path.exists(DISCOVERY_STATS_FILE):
                with open(DISCOVERY_STATS_FILE, "r") as f:
                    return json.load(f)
            return {
                "runs": 0,
                "last_run": 0,
                "discovery_rates": {},
                "issues": []
            }
        except Exception as e:
            logger.error(f"Error loading discovery stats: {e}")
            return {
                "runs": 0,
                "last_run": 0,
                "discovery_rates": {},
                "issues": []
            }
            
    def _save_stats(self) -> None:
        """Save discovery statistics to file"""
        try:
            with open(DISCOVERY_STATS_FILE, "w") as f:
                json.dump(self.stats, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving discovery stats: {e}")
            
    def _load_test_tokens(self) -> List[Dict[str, Any]]:
        """Load test tokens from file"""
        try:
            if os.path.exists(TEST_TOKENS_FILE):
                with open(TEST_TOKENS_FILE, "r") as f:
                    return json.load(f)
            
            # Create default test tokens file
            with open(TEST_TOKENS_FILE, "w") as f:
                json.dump(DEFAULT_TEST_TOKENS, f, indent=2)
                
            return DEFAULT_TEST_TOKENS
        except Exception as e:
            logger.error(f"Error loading test tokens: {e}")
            return DEFAULT_TEST_TOKENS
            
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            
    async def test_dexscreener_discovery(self) -> Dict[str, Any]:
        """
        Test token discovery via DexScreener.
        
        Returns:
            Diagnostic results
        """
        await self.ensure_session()
        
        results = {
            "status": "unknown",
            "issues": []
        }
        
        # Test discovery by address
        try:
            address_success = 0
            address_total = len(self.test_tokens)
            
            for token in self.test_tokens:
                address = token.get("address")
                if not address:
                    continue
                    
                url = f"https://api.dexscreener.com/latest/dex/tokens/solana/{address}"
                try:
                    async with self.session.get(url, timeout=10) as response:
                        if response.status == 200:
                            data = await response.json()
                            if data.get("pairs") and len(data["pairs"]) > 0:
                                address_success += 1
                            else:
                                results["issues"].append({
                                    "type": "dexscreener_no_pairs",
                                    "address": address,
                                    "description": f"DexScreener returned no pairs for address {address}"
                                })
                        else:
                            results["issues"].append({
                                "type": "dexscreener_address_error",
                                "address": address,
                                "status": response.status,
                                "description": f"DexScreener address lookup failed with status {response.status}"
                            })
                except Exception as e:
                    results["issues"].append({
                        "type": "dexscreener_address_exception",
                        "address": address,
                        "error": str(e),
                        "description": f"DexScreener address lookup threw exception: {str(e)}"
                    })
            
            # Test search by term
            term_success = 0
            term_total = len(self.test_tokens)
            
            for token in self.test_tokens:
                symbol = token.get("symbol")
                if not symbol:
                    continue
                    
                url = f"https://api.dexscreener.com/latest/dex/search?q={symbol.lower()}%20solana"
                try:
                    async with self.session.get(url, timeout=10) as response:
                        if response.status == 200:
                            data = await response.json()
                            if data.get("pairs") and len(data["pairs"]) > 0:
                                term_success += 1
                            else:
                                results["issues"].append({
                                    "type": "dexscreener_no_search_results",
                                    "symbol": symbol,
                                    "description": f"DexScreener returned no search results for term '{symbol} solana'"
                                })
                        else:
                            results["issues"].append({
                                "type": "dexscreener_search_error",
                                "symbol": symbol,
                                "status": response.status,
                                "description": f"DexScreener search failed with status {response.status}"
                            })
                except Exception as e:
                    results["issues"].append({
                        "type": "dexscreener_search_exception",
                        "symbol": symbol,
                        "error": str(e),
                        "description": f"DexScreener search threw exception: {str(e)}"
                    })
            
            # Calculate success rates
            address_rate = address_success / address_total if address_total > 0 else 0
            term_rate = term_success / term_total if term_total > 0 else 0
            overall_rate = (address_success + term_success) / (address_total + term_total) if (address_total + term_total) > 0 else 0
            
            # Determine status
            if overall_rate >= 0.8:
                results["status"] = "healthy"
            elif overall_rate >= 0.5:
                results["status"] = "degraded"
            else:
                results["status"] = "critical"
                
            # Add metrics
            results["metrics"] = {
                "address_success_rate": address_rate,
                "term_success_rate": term_rate,
                "overall_success_rate": overall_rate
            }
            
            # Track in stats
            self.stats["discovery_rates"]["dexscreener"] = overall_rate
            
            return results
            
        except Exception as e:
            logger.error(f"Error testing DexScreener discovery: {e}")
            logger.error(traceback.format_exc())
            results["status"] = "error"
            results["error"] = str(e)
            results["issues"].append({
                "type": "dexscreener_test_exception",
                "error": str(e),
                "description": f"Error testing DexScreener discovery: {str(e)}"
            })
            return results
            
    async def test_birdeye_discovery(self) -> Dict[str, Any]:
        """
        Test token discovery via BirdEye.
        
        Returns:
            Diagnostic results
        """
        await self.ensure_session()
        
        results = {
            "status": "unknown",
            "issues": []
        }
        
        # Check if BirdEye API key is available
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
        if not birdeye_api_key:
            results["status"] = "degraded"
            results["issues"].append({
                "type": "birdeye_no_api_key",
                "description": "BirdEye API key not found in environment"
            })
            return results
            
        # Test token price lookup
        try:
            address_success = 0
            address_total = len(self.test_tokens)
            
            for token in self.test_tokens:
                address = token.get("address")
                if not address:
                    continue
                    
                url = "https://public-api.birdeye.so/public/price"
                params = {
                    "address": address
                }
                headers = {
                    "X-API-KEY": birdeye_api_key
                }
                
                try:
                    async with self.session.get(url, params=params, headers=headers, timeout=10) as response:
                        if response.status == 200:
                            data = await response.json()
                            if data.get("data") and data["data"].get("value") is not None:
                                address_success += 1
                            else:
                                results["issues"].append({
                                    "type": "birdeye_no_price",
                                    "address": address,
                                    "description": f"BirdEye returned no price for address {address}"
                                })
                        else:
                            results["issues"].append({
                                "type": "birdeye_price_error",
                                "address": address,
                                "status": response.status,
                                "description": f"BirdEye price lookup failed with status {response.status}"
                            })
                except Exception as e:
                    results["issues"].append({
                        "type": "birdeye_price_exception",
                        "address": address,
                        "error": str(e),
                        "description": f"BirdEye price lookup threw exception: {str(e)}"
                    })
            
            # Calculate success rate
            address_rate = address_success / address_total if address_total > 0 else 0
            
            # Determine status
            if address_rate >= 0.8:
                results["status"] = "healthy"
            elif address_rate >= 0.5:
                results["status"] = "degraded"
            else:
                results["status"] = "critical"
                
            # Add metrics
            results["metrics"] = {
                "price_success_rate": address_rate
            }
            
            # Track in stats
            self.stats["discovery_rates"]["birdeye"] = address_rate
            
            return results
            
        except Exception as e:
            logger.error(f"Error testing BirdEye discovery: {e}")
            logger.error(traceback.format_exc())
            results["status"] = "error"
            results["error"] = str(e)
            results["issues"].append({
                "type": "birdeye_test_exception",
                "error": str(e),
                "description": f"Error testing BirdEye discovery: {str(e)}"
            })
            return results
            
    async def test_jupiter_discovery(self) -> Dict[str, Any]:
        """
        Test token discovery via Jupiter.
        
        Returns:
            Diagnostic results
        """
        await self.ensure_session()
        
        results = {
            "status": "unknown",
            "issues": []
        }
        
        # Test token metadata lookup
        try:
            address_success = 0
            address_total = len(self.test_tokens)
            
            for token in self.test_tokens:
                address = token.get("address")
                if not address:
                    continue
                    
                url = f"https://quote-api.jup.ag/v6/tokens"
                
                try:
                    async with self.session.get(url, timeout=10) as response:
                        if response.status == 200:
                            data = await response.json()
                            found = False
                            for token_data in data:
                                if token_data.get("address") == address:
                                    address_success += 1
                                    found = True
                                    break
                                    
                            if not found:
                                results["issues"].append({
                                    "type": "jupiter_token_not_found",
                                    "address": address,
                                    "description": f"Jupiter token not found in tokens list: {address}"
                                })
                        else:
                            results["issues"].append({
                                "type": "jupiter_tokens_error",
                                "status": response.status,
                                "description": f"Jupiter tokens API failed with status {response.status}"
                            })
                except Exception as e:
                    results["issues"].append({
                        "type": "jupiter_tokens_exception",
                        "error": str(e),
                        "description": f"Jupiter tokens API threw exception: {str(e)}"
                    })
                    
                    # Skip remaining tokens on API failure
                    break
            
            # Calculate success rate
            address_rate = address_success / address_total if address_total > 0 else 0
            
            # Determine status
            if address_rate >= 0.8:
                results["status"] = "healthy"
            elif address_rate >= 0.5:
                results["status"] = "degraded"
            else:
                results["status"] = "critical"
                
            # Add metrics
            results["metrics"] = {
                "metadata_success_rate": address_rate
            }
            
            # Track in stats
            self.stats["discovery_rates"]["jupiter"] = address_rate
            
            return results
            
        except Exception as e:
            logger.error(f"Error testing Jupiter discovery: {e}")
            logger.error(traceback.format_exc())
            results["status"] = "error"
            results["error"] = str(e)
            results["issues"].append({
                "type": "jupiter_test_exception",
                "error": str(e),
                "description": f"Error testing Jupiter discovery: {str(e)}"
            })
            return results
            
    async def run_diagnostics(self, force: bool = False) -> Dict[str, Any]:
        """
        Run discovery diagnostics.
        
        Args:
            force: If True, run diagnostics even if run recently
            
        Returns:
            Diagnostic results
        """
        current_time = time.time()
        last_run = self.stats.get("last_run", 0)
        
        # Check if we should run diagnostics (not more than once an hour unless forced)
        if not force and (current_time - last_run) < 3600:
            logger.info(f"Skipping diagnostics, last run {int(current_time - last_run)}s ago")
            return {
                "status": "skipped",
                "message": f"Diagnostics ran recently ({int(current_time - last_run)}s ago)"
            }
            
        logger.info("Running token discovery diagnostics")
        
        try:
            await self.ensure_session()
            
            # Run tests for each discovery service
            dexscreener_results = await self.test_dexscreener_discovery()
            birdeye_results = await self.test_birdeye_discovery()
            jupiter_results = await self.test_jupiter_discovery()
            
            # Collect all issues
            all_issues = []
            all_issues.extend(dexscreener_results.get("issues", []))
            all_issues.extend(birdeye_results.get("issues", []))
            all_issues.extend(jupiter_results.get("issues", []))
            
            # Determine overall status
            statuses = [
                dexscreener_results.get("status", "unknown"),
                birdeye_results.get("status", "unknown"),
                jupiter_results.get("status", "unknown")
            ]
            
            if "critical" in statuses:
                overall_status = "critical"
            elif "degraded" in statuses:
                overall_status = "degraded"
            elif all(s == "healthy" for s in statuses):
                overall_status = "healthy"
            else:
                overall_status = "degraded"
                
            # Prepare results
            results = {
                "status": overall_status,
                "timestamp": current_time,
                "services": {
                    "dexscreener": dexscreener_results,
                    "birdeye": birdeye_results,
                    "jupiter": jupiter_results
                },
                "issues": all_issues,
                "issues_found": len(all_issues)
            }
            
            # Update stats
            self.stats["runs"] += 1
            self.stats["last_run"] = current_time
            self.stats["last_status"] = overall_status
            self.stats["discovery_rates"] = {
                "dexscreener": dexscreener_results.get("metrics", {}).get("overall_success_rate", 0),
                "birdeye": birdeye_results.get("metrics", {}).get("price_success_rate", 0),
                "jupiter": jupiter_results.get("metrics", {}).get("metadata_success_rate", 0)
            }
            
            # Save stats
            self._save_stats()
            
            logger.info(f"Discovery diagnostics complete: status={overall_status}, issues={len(all_issues)}")
            
            return results
            
        except Exception as e:
            logger.error(f"Error running discovery diagnostics: {e}")
            logger.error(traceback.format_exc())
            
            return {
                "status": "error",
                "timestamp": current_time,
                "error": str(e),
                "issues": [{
                    "type": "diagnostics_exception",
                    "error": str(e),
                    "description": f"Error running discovery diagnostics: {str(e)}"
                }],
                "issues_found": 1
            }
        finally:
            await self.close()

async def main():
    """Run token discovery diagnostics"""
    diagnostics = TokenDiscoveryDiagnostics()
    
    try:
        results = await diagnostics.run_diagnostics(force=True)
        
        print(f"Discovery diagnostics complete: status={results.get('status')}")
        print(f"Issues found: {results.get('issues_found', 0)}")
        
        if results.get("issues_found", 0) > 0:
            print("\nIssues:")
            for i, issue in enumerate(results.get("issues", [])):
                print(f"{i+1}. {issue.get('description')}")
                
        print("\nService Status:")
        for service, service_results in results.get("services", {}).items():
            print(f"  {service}: {service_results.get('status')}")
            
    except Exception as e:
        print(f"Error running diagnostics: {e}")
        traceback.print_exc()
        
if __name__ == "__main__":
    asyncio.run(main())
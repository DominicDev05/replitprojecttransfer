"""
Token Discovery Diagnostics Module

This module provides diagnostics for the token discovery process,
identifying issues with token discovery and suggesting potential fixes.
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

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(DIAGNOSTICS_DIR, exist_ok=True)

class TokenDiscoveryDiagnostics:
    """
    Diagnoses issues with token discovery.
    """
    
    def __init__(self):
        """Initialize the token discovery diagnostics"""
        self.session = None
        self.stats = self._load_stats()
        
        # Test tokens for diagnostics
        self.test_tokens = {
            "uber": {
                "name": "UBER",
                "address": "8V6pDEmXV3iKC3nVjDUeDqMPBrTq8y69EovCxTokyyFd",
                "symbol": "UBER"
            },
            "bonk": {
                "name": "BONK",
                "address": "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",
                "symbol": "BONK"
            },
            "pyth": {
                "name": "PYTH",
                "address": "HZ1JovNiVvGrGNiiYvEozEVgZ58xaU3RKwX8eACQBCt3",
                "symbol": "PYTH"
            }
        }
        
    def _load_stats(self) -> Dict[str, Any]:
        """Load discovery statistics from file"""
        try:
            if os.path.exists(DISCOVERY_STATS_FILE):
                with open(DISCOVERY_STATS_FILE, "r") as f:
                    return json.load(f)
            return {
                "last_run": 0,
                "last_status": "unknown",
                "discovery_rates": {},
                "affected_services": []
            }
        except Exception as e:
            logger.error(f"Error loading discovery stats: {e}")
            return {
                "last_run": 0,
                "last_status": "unknown",
                "discovery_rates": {},
                "affected_services": []
            }
            
    def _save_stats(self) -> None:
        """Save discovery statistics to file"""
        try:
            with open(DISCOVERY_STATS_FILE, "w") as f:
                json.dump(self.stats, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving discovery stats: {e}")
            
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=10)
            self.session = aiohttp.ClientSession(timeout=timeout)
            
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            
    async def test_dexscreener_token_lookup(self, token_address: str) -> Dict[str, Any]:
        """
        Test DexScreener token lookup.
        
        Args:
            token_address: Token address to look up
            
        Returns:
            Test results
        """
        await self.ensure_session()
        
        results = {
            "service": "dexscreener",
            "endpoint": "tokens",
            "token_address": token_address,
            "status": "unknown",
            "error": None,
            "response_data": None
        }
        
        try:
            # First try address-based lookup
            url = f"https://api.dexscreener.com/latest/dex/tokens/solana/{token_address}"
            
            async with self.session.get(url) as response:
                results["status_code"] = response.status
                
                if response.status == 200:
                    data = await response.json()
                    results["response_data"] = data
                    
                    if "pairs" in data and len(data["pairs"]) > 0:
                        results["status"] = "healthy"
                        results["found_pairs"] = len(data["pairs"])
                    else:
                        results["status"] = "degraded"
                        results["error"] = "No pairs found for token"
                elif response.status == 404:
                    results["status"] = "degraded"
                    results["error"] = "Token not found with address lookup"
                    
                    # Try term-based search as fallback
                    logger.info(f"Trying term-based search for {token_address}")
                    term_results = await self.test_dexscreener_term_search(token_address)
                    
                    if term_results["status"] == "healthy":
                        results["status"] = "healthy"
                        results["error"] = "Address lookup failed but term search works"
                        results["alternative_method"] = "term_search"
                        results["alternative_results"] = term_results
                    else:
                        results["status"] = "critical"
                        results["error"] = "Both address and term search failed"
                elif response.status == 429:
                    results["status"] = "degraded"
                    results["error"] = "Rate limited (429)"
                    
                    # Check for retry headers
                    if "retry-after" in response.headers:
                        results["retry_after"] = response.headers["retry-after"]
                elif 500 <= response.status < 600:
                    results["status"] = "critical" 
                    results["error"] = f"Server error: {response.status}"
                else:
                    results["status"] = "critical"
                    results["error"] = f"Unexpected status code: {response.status}"
        except asyncio.TimeoutError:
            results["status"] = "critical"
            results["error"] = "Request timed out"
        except aiohttp.ClientConnectorError as conn_err:
            results["status"] = "critical"
            results["error"] = f"Connection error: {str(conn_err)}"
        except Exception as e:
            results["status"] = "critical"
            results["error"] = f"Request failed: {str(e)}"
            
        return results
        
    async def test_dexscreener_term_search(self, token_symbol: str) -> Dict[str, Any]:
        """
        Test DexScreener term search.
        
        Args:
            token_symbol: Token symbol for the search
            
        Returns:
            Test results
        """
        await self.ensure_session()
        
        results = {
            "service": "dexscreener",
            "endpoint": "search",
            "query": f"{token_symbol} solana",
            "status": "unknown",
            "error": None,
            "response_data": None
        }
        
        try:
            url = f"https://api.dexscreener.com/latest/dex/search?q={token_symbol}%20solana"
            
            async with self.session.get(url, timeout=10) as response:
                results["status_code"] = response.status
                
                if response.status == 200:
                    data = await response.json()
                    results["response_data"] = data
                    
                    if "pairs" in data and len(data["pairs"]) > 0:
                        # Look for matching pairs
                        matching_pairs = [
                            pair for pair in data["pairs"] 
                            if pair.get("chainId") == "solana" and 
                            (pair.get("baseToken", {}).get("symbol", "").lower() == token_symbol.lower() or
                             pair.get("quoteToken", {}).get("symbol", "").lower() == token_symbol.lower())
                        ]
                        
                        if matching_pairs:
                            results["status"] = "healthy"
                            results["matching_pairs"] = len(matching_pairs)
                        else:
                            results["status"] = "degraded"
                            results["error"] = "No matching pairs found"
                    else:
                        results["status"] = "degraded"
                        results["error"] = "No pairs found"
                else:
                    results["status"] = "critical"
                    results["error"] = f"Unexpected status code: {response.status}"
        except asyncio.TimeoutError:
            results["status"] = "critical"
            results["error"] = "Request timed out"
        except Exception as e:
            results["status"] = "critical"
            results["error"] = f"Request failed: {str(e)}"
            
        return results
        
    async def test_jupiter_token_lookup(self, token_address: str) -> Dict[str, Any]:
        """
        Test Jupiter token lookup.
        
        Args:
            token_address: Token address to look up
            
        Returns:
            Test results
        """
        await self.ensure_session()
        
        results = {
            "service": "jupiter",
            "endpoint": "price",
            "token_address": token_address,
            "status": "unknown",
            "error": None,
            "response_data": None
        }
        
        try:
            # Try price endpoint
            url = f"https://price.jup.ag/v4/price?ids={token_address}"
            
            async with self.session.get(url, timeout=10) as response:
                results["status_code"] = response.status
                
                if response.status == 200:
                    data = await response.json()
                    results["response_data"] = data
                    
                    if "data" in data and token_address in data["data"]:
                        results["status"] = "healthy"
                    else:
                        results["status"] = "degraded"
                        results["error"] = "Token not found in price data"
                else:
                    results["status"] = "critical"
                    results["error"] = f"Unexpected status code: {response.status}"
        except asyncio.TimeoutError:
            results["status"] = "critical"
            results["error"] = "Request timed out"
        except Exception as e:
            results["status"] = "critical"
            results["error"] = f"Request failed: {str(e)}"
            
        return results
        
    async def test_birdeye_token_lookup(self, token_address: str) -> Dict[str, Any]:
        """
        Test BirdEye token lookup.
        
        Args:
            token_address: Token address to look up
            
        Returns:
            Test results
        """
        await self.ensure_session()
        
        results = {
            "service": "birdeye",
            "endpoint": "price",
            "token_address": token_address,
            "status": "unknown",
            "error": None,
            "response_data": None
        }
        
        # Check if API key is available
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
        if not birdeye_api_key:
            results["status"] = "degraded"
            results["error"] = "BirdEye API key is missing"
            return results
            
        try:
            # Try price endpoint
            url = f"https://public-api.birdeye.so/v1/public/price?address={token_address}"
            headers = {
                "X-API-KEY": birdeye_api_key
            }
            
            async with self.session.get(url, headers=headers, timeout=10) as response:
                results["status_code"] = response.status
                
                if response.status == 200:
                    data = await response.json()
                    results["response_data"] = data
                    
                    if "data" in data and "value" in data["data"]:
                        results["status"] = "healthy"
                    else:
                        results["status"] = "degraded"
                        results["error"] = "Token price data not found"
                elif response.status == 429:
                    results["status"] = "degraded"
                    results["error"] = "Rate limited"
                else:
                    results["status"] = "critical"
                    results["error"] = f"Unexpected status code: {response.status}"
        except asyncio.TimeoutError:
            results["status"] = "critical"
            results["error"] = "Request timed out"
        except Exception as e:
            results["status"] = "critical"
            results["error"] = f"Request failed: {str(e)}"
            
        return results
        
    async def test_solscan_token_lookup(self, token_address: str) -> Dict[str, Any]:
        """
        Test SolScan token lookup.
        
        Args:
            token_address: Token address to look up
            
        Returns:
            Test results
        """
        await self.ensure_session()
        
        results = {
            "service": "solscan",
            "endpoint": "token",
            "token_address": token_address,
            "status": "unknown",
            "error": None,
            "response_data": None
        }
        
        # Check if API key is available
        solscan_api_key = os.environ.get("SOLSCAN_API_KEY")
        headers = {}
        
        if solscan_api_key:
            headers["Accept"] = "application/json"
            headers["API-KEY"] = solscan_api_key
            
        try:
            # Try token endpoint
            url = f"https://public-api.solscan.io/token/{token_address}"
            
            async with self.session.get(url, headers=headers, timeout=10) as response:
                results["status_code"] = response.status
                
                if response.status == 200:
                    data = await response.json()
                    results["response_data"] = data
                    
                    if "address" in data and data["address"] == token_address:
                        results["status"] = "healthy"
                    else:
                        results["status"] = "degraded"
                        results["error"] = "Token data incomplete"
                elif response.status == 429:
                    results["status"] = "degraded"
                    results["error"] = "Rate limited"
                else:
                    results["status"] = "critical"
                    results["error"] = f"Unexpected status code: {response.status}"
        except asyncio.TimeoutError:
            results["status"] = "critical"
            results["error"] = "Request timed out"
        except Exception as e:
            results["status"] = "critical"
            results["error"] = f"Request failed: {str(e)}"
            
        return results
        
    async def diagnose_discovery_process(self) -> Dict[str, Any]:
        """
        Diagnose the token discovery process by testing each component.
        
        Returns:
            Diagnostic results
        """
        logger.info("Starting token discovery diagnostics")
        
        results = {
            "timestamp": time.time(),
            "status": "unknown",
            "service_results": {},
            "affected_services": [],
            "recommendations": []
        }
        
        try:
            await self.ensure_session()
            
            # Test each API service with a known token
            test_token = self.test_tokens["uber"]
            
            # DexScreener tests
            dexscreener_address_results = await self.test_dexscreener_token_lookup(test_token["address"])
            dexscreener_term_results = await self.test_dexscreener_term_search(test_token["symbol"])
            
            # Jupiter tests
            jupiter_results = await self.test_jupiter_token_lookup(test_token["address"])
            
            # BirdEye tests
            birdeye_results = await self.test_birdeye_token_lookup(test_token["address"])
            
            # SolScan tests
            solscan_results = await self.test_solscan_token_lookup(test_token["address"])
            
            # Compile the results
            results["service_results"]["dexscreener"] = {
                "address_lookup": dexscreener_address_results,
                "term_search": dexscreener_term_results
            }
            results["service_results"]["jupiter"] = jupiter_results
            results["service_results"]["birdeye"] = birdeye_results
            results["service_results"]["solscan"] = solscan_results
            
            # Analyze the results
            critical_services = []
            degraded_services = []
            
            # DexScreener analysis
            if dexscreener_address_results["status"] == "critical" and dexscreener_term_results["status"] == "critical":
                critical_services.append("dexscreener")
            elif dexscreener_address_results["status"] != "healthy" or dexscreener_term_results["status"] != "healthy":
                degraded_services.append("dexscreener")
                
                # Add recommendation for DexScreener
                if dexscreener_address_results["status"] != "healthy" and dexscreener_term_results["status"] == "healthy":
                    results["recommendations"].append({
                        "service": "dexscreener",
                        "message": "Use term-based search instead of address-based lookup",
                        "priority": "high"
                    })
                    
            # Jupiter analysis
            if jupiter_results["status"] == "critical":
                critical_services.append("jupiter")
            elif jupiter_results["status"] != "healthy":
                degraded_services.append("jupiter")
                
            # BirdEye analysis
            if birdeye_results["status"] == "critical":
                critical_services.append("birdeye")
            elif birdeye_results["status"] != "healthy":
                degraded_services.append("birdeye")
                
                # Add recommendation for BirdEye
                if "error" in birdeye_results and "API key" in birdeye_results["error"]:
                    results["recommendations"].append({
                        "service": "birdeye",
                        "message": "Add BIRDEYE_API_KEY to environment variables",
                        "priority": "high"
                    })
                    
            # SolScan analysis
            if solscan_results["status"] == "critical":
                critical_services.append("solscan")
            elif solscan_results["status"] != "healthy":
                degraded_services.append("solscan")
                
                # Add recommendation for SolScan
                if solscan_results.get("error") == "Rate limited":
                    results["recommendations"].append({
                        "service": "solscan",
                        "message": "Add SOLSCAN_API_KEY to environment variables to avoid rate limits",
                        "priority": "medium"
                    })
                    
            # Determine overall discovery status
            if critical_services:
                results["status"] = "critical"
                results["affected_services"] = critical_services
                
                # Add general recommendation for critical services
                results["recommendations"].append({
                    "service": "general",
                    "message": f"Fix critical issues with: {', '.join(critical_services)}",
                    "priority": "critical"
                })
            elif degraded_services:
                results["status"] = "degraded"
                results["affected_services"] = degraded_services
                
                # Add general recommendation for degraded services
                results["recommendations"].append({
                    "service": "general",
                    "message": f"Address performance issues with: {', '.join(degraded_services)}",
                    "priority": "high"
                })
            else:
                results["status"] = "healthy"
                
            # Check for fallback capabilities
            if dexscreener_address_results["status"] != "healthy" and dexscreener_term_results["status"] == "healthy":
                results["recommendations"].append({
                    "service": "dexscreener",
                    "message": "Setup automatic fallback from address lookup to term search",
                    "priority": "high"
                })
                
            # Update stats
            discovery_rates = {}
            service_tests = {
                "dexscreener_address": dexscreener_address_results["status"] == "healthy",
                "dexscreener_term": dexscreener_term_results["status"] == "healthy",
                "jupiter": jupiter_results["status"] == "healthy",
                "birdeye": birdeye_results["status"] == "healthy",
                "solscan": solscan_results["status"] == "healthy"
            }
            
            for service, success in service_tests.items():
                rate = 1.0 if success else 0.0
                discovery_rates[service] = rate
                
            self.stats["discovery_rates"] = discovery_rates
            self.stats["last_run"] = results["timestamp"]
            self.stats["last_status"] = results["status"]
            self.stats["affected_services"] = results["affected_services"]
            self._save_stats()
            
            logger.info(f"Token discovery diagnostics complete: {results['status']}")
            
            return results
        except Exception as e:
            logger.error(f"Error diagnosing discovery process: {e}")
            logger.error(traceback.format_exc())
            
            results["status"] = "error"
            results["error"] = str(e)
            return results
        finally:
            await self.close()

async def main():
    """Run token discovery diagnostics"""
    diagnostics = TokenDiscoveryDiagnostics()
    
    try:
        results = await diagnostics.diagnose_discovery_process()
        
        print(f"Token discovery diagnostics complete at {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Overall status: {results['status']}")
        
        if "affected_services" in results and results["affected_services"]:
            print(f"\nAffected services: {', '.join(results['affected_services'])}")
            
        if "recommendations" in results and results["recommendations"]:
            print("\nRecommendations:")
            for rec in results["recommendations"]:
                print(f"  [{rec['priority']}] {rec['service']}: {rec['message']}")
                
        # Show detailed results for each service
        print("\nDetailed results:")
        
        # DexScreener
        dex_results = results.get("service_results", {}).get("dexscreener", {})
        address_status = dex_results.get("address_lookup", {}).get("status", "unknown")
        term_status = dex_results.get("term_search", {}).get("status", "unknown")
        print(f"  DexScreener: Address lookup - {address_status}, Term search - {term_status}")
        
        # Jupiter
        jupiter_status = results.get("service_results", {}).get("jupiter", {}).get("status", "unknown")
        print(f"  Jupiter: {jupiter_status}")
        
        # BirdEye
        birdeye_status = results.get("service_results", {}).get("birdeye", {}).get("status", "unknown")
        print(f"  BirdEye: {birdeye_status}")
        
        # SolScan
        solscan_status = results.get("service_results", {}).get("solscan", {}).get("status", "unknown")
        print(f"  SolScan: {solscan_status}")
        
    except Exception as e:
        print(f"Error running diagnostics: {e}")
        traceback.print_exc()
        
if __name__ == "__main__":
    asyncio.run(main())
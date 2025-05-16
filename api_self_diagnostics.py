"""
API Self-Diagnostics Module

This module provides diagnostics for API services used in the token discovery pipeline,
identifying issues with API endpoints and suggesting potential fixes.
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
        logging.FileHandler("api_diagnostics.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_diagnostics")

# Constants
DATA_DIR = "data"
DIAGNOSTICS_DIR = os.path.join(DATA_DIR, "diagnostics")
API_ENDPOINTS_FILE = os.path.join(DATA_DIR, "api_endpoints.json")
API_STATS_FILE = os.path.join(DIAGNOSTICS_DIR, "api_stats.json")

# Default API endpoints
DEFAULT_API_ENDPOINTS = {
    "birdeye": {
        "base_urls": [
            "https://public-api.birdeye.so/v1",
            "https://public-api.birdeye.so",
            "https://api.birdeye.so/v1",
            "https://api.birdeye.so"
        ],
        "endpoints": {
            "price": "/public/price?address={address}",
            "token_list": "/public/tokenlist",
            "search": "/public/search_token?subset=SPL&query={query}"
        }
    },
    "dexscreener": {
        "base_urls": [
            "https://api.dexscreener.com/latest/dex",
            "https://api-staging.dexscreener.com/latest/dex"
        ],
        "endpoints": {
            "pairs": "/pairs/solana/{address}",
            "tokens": "/tokens/solana/{address}",
            "search": "/search?q={query}"
        }
    },
    "jupiter": {
        "base_urls": [
            "https://quote-api.jup.ag/v6",
            "https://price.jup.ag/v4"
        ],
        "endpoints": {
            "tokens": "/tokens",
            "price": "/price?ids={address}"
        }
    },
    "solscan": {
        "base_urls": [
            "https://public-api.solscan.io",
            "https://api.solscan.io"
        ],
        "endpoints": {
            "token": "/token/{address}",
            "account": "/account/{address}",
            "token_holders": "/token/holders/{address}",
            "token_meta": "/token/meta/{address}"
        }
    },
    "helius": {
        "base_urls": [
            "https://api.helius.xyz/v0",
            "https://mainnet.helius-rpc.com"
        ],
        "endpoints": {
            "token_metadata": "/tokens/metadata?api-key={api_key}",
            "token_balances": "/addresses/{address}/balances?api-key={api_key}"
        }
    },
    "goplus": {
        "base_urls": [
            "https://api.gopluslabs.io/api/v1",
            "https://api.gopluslabs.io"
        ],
        "endpoints": {
            "token_security": "/token_security/{chain_id}?contract_addresses={address}",
            "address_security": "/address_security/{chain_id}?addresses={address}",
            "approval_security": "/approval_security/{chain_id}?contract_addresses={address}"
        }
    }
}

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(DIAGNOSTICS_DIR, exist_ok=True)

# Create default API endpoints file if it doesn't exist
if not os.path.exists(API_ENDPOINTS_FILE):
    with open(API_ENDPOINTS_FILE, "w") as f:
        json.dump(DEFAULT_API_ENDPOINTS, f, indent=2)

class ApiDiagnostics:
    """
    Diagnoses API issues by testing endpoints and checking response quality.
    """
    
    def __init__(self):
        """Initialize the API diagnostics"""
        self.session = None
        self.endpoints = self._load_endpoints()
        self.stats = self._load_stats()
        
    def _load_endpoints(self) -> Dict[str, Any]:
        """Load API endpoints from file"""
        try:
            if os.path.exists(API_ENDPOINTS_FILE):
                with open(API_ENDPOINTS_FILE, "r") as f:
                    # Try to load existing endpoints file
                    stored_endpoints = json.load(f)
                    
                    # Check if file has the expected format
                    if all(k in stored_endpoints for k in ["birdeye", "dexscreener", "jupiter", "solscan", "helius"]):
                        # Check if each service has the expected 'base_urls' and 'endpoints' fields
                        valid_format = True
                        for service in ["birdeye", "dexscreener", "jupiter", "solscan", "helius"]:
                            if not all(k in stored_endpoints.get(service, {}) for k in ["base_urls", "endpoints"]):
                                valid_format = False
                                break
                                
                        if valid_format:
                            return stored_endpoints
                            
                    # If format doesn't match, use default with enhanced data
                    logger.warning("API endpoints file has unexpected format, using defaults with enhanced data")
                    # Keep track of working endpoint URLs from old format
                    enhanced_endpoints = DEFAULT_API_ENDPOINTS.copy()
                    
                    # Process Jupiter endpoints
                    if "jupiter" in stored_endpoints and "token_list" in stored_endpoints["jupiter"]:
                        jupiter_urls = list(stored_endpoints["jupiter"]["token_list"].keys())
                        if jupiter_urls:
                            # Add any additional URLs that were successful
                            enhanced_endpoints["jupiter"]["base_urls"] = list(set(
                                enhanced_endpoints["jupiter"]["base_urls"] + 
                                [url.split("/")[0] + "//" + url.split("/")[2] for url in jupiter_urls]
                            ))
                    
                    # Process DexScreener endpoints        
                    if "dexscreener" in stored_endpoints and "token_search" in stored_endpoints["dexscreener"]:
                        dexscreener_urls = list(stored_endpoints["dexscreener"]["token_search"].keys())
                        if dexscreener_urls:
                            # Add any additional URLs that were successful
                            enhanced_endpoints["dexscreener"]["base_urls"] = list(set(
                                enhanced_endpoints["dexscreener"]["base_urls"] + 
                                [url.split("/")[0] + "//" + url.split("/")[2] for url in dexscreener_urls]
                            ))
                    
                    # Process BirdEye endpoints
                    if "birdeye" in stored_endpoints and "token_price" in stored_endpoints["birdeye"]:
                        birdeye_urls = list(stored_endpoints["birdeye"]["token_price"].keys())
                        if birdeye_urls:
                            # Add any additional URLs that were successful
                            enhanced_endpoints["birdeye"]["base_urls"] = list(set(
                                enhanced_endpoints["birdeye"]["base_urls"] + 
                                [url.split("/")[0] + "//" + url.split("/")[2] for url in birdeye_urls]
                            ))
                    
                    return enhanced_endpoints
            
            return DEFAULT_API_ENDPOINTS
        except Exception as e:
            logger.error(f"Error loading API endpoints: {e}")
            logger.error(traceback.format_exc())
            return DEFAULT_API_ENDPOINTS
            
    def _load_stats(self) -> Dict[str, Any]:
        """Load API statistics from file"""
        try:
            if os.path.exists(API_STATS_FILE):
                with open(API_STATS_FILE, "r") as f:
                    return json.load(f)
            return {
                "runs": 0,
                "last_run": 0,
                "service_status": {},
                "endpoint_status": {}
            }
        except Exception as e:
            logger.error(f"Error loading API stats: {e}")
            return {
                "runs": 0,
                "last_run": 0,
                "service_status": {},
                "endpoint_status": {}
            }
            
    def _save_stats(self) -> None:
        """Save API statistics to file"""
        try:
            with open(API_STATS_FILE, "w") as f:
                json.dump(self.stats, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving API stats: {e}")
            
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            timeout = aiohttp.ClientTimeout(total=10)
            self.session = aiohttp.ClientSession(timeout=timeout)
            
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            
    async def test_endpoint(self, url: str, headers: Optional[Dict[str, str]] = None, 
                            params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Test an API endpoint.
        
        Args:
            url: Full API URL to test
            headers: Optional headers to include
            params: Optional query parameters
            
        Returns:
            Diagnostic results
        """
        await self.ensure_session()
        
        start_time = time.time()
        results = {
            "url": url,
            "status": "unknown",
            "response_time": 0,
            "status_code": None,
            "error": None
        }
        
        if self.session is None or self.session.closed:
            results["status"] = "critical"
            results["error"] = "Session unavailable"
            results["response_time"] = time.time() - start_time
            return results
            
        try:
            async with self.session.get(url, headers=headers, params=params, 
                            timeout=aiohttp.ClientTimeout(total=10)) as response:
                response_time = time.time() - start_time
                results["response_time"] = response_time
                results["status_code"] = response.status
                
                if response.status == 200:
                    try:
                        # Try to parse JSON to ensure it's valid
                        data = await response.json()
                        results["status"] = "healthy"
                        results["data_sample"] = str(data)[:200] + "..." if len(str(data)) > 200 else str(data)
                    except Exception as e:
                        results["status"] = "degraded"
                        results["error"] = f"Invalid JSON response: {str(e)}"
                elif response.status >= 500:
                    results["status"] = "critical"
                    results["error"] = f"Server error: {response.status}"
                elif response.status == 429:
                    results["status"] = "degraded"
                    results["error"] = "Rate limited"
                elif response.status >= 400:
                    results["status"] = "degraded"
                    results["error"] = f"Client error: {response.status}"
                else:
                    results["status"] = "degraded"
                    results["error"] = f"Unexpected status: {response.status}"
                    
                return results
        except asyncio.TimeoutError:
            results["status"] = "critical"
            results["error"] = "Request timed out"
            results["response_time"] = time.time() - start_time
            return results
        except Exception as e:
            results["status"] = "critical"
            results["error"] = f"Request failed: {str(e)}"
            results["response_time"] = time.time() - start_time
            return results
            
    async def diagnose_birdeye(self) -> Dict[str, Any]:
        """
        Diagnose BirdEye API.
        
        Returns:
            Diagnostic results
        """
        logger.info("Diagnosing BirdEye API...")
        
        results = {
            "service": "birdeye",
            "status": "unknown",
            "timestamp": time.time(),
            "api_key_status": "unknown",
            "endpoints": []
        }
        
        # Check if API key is available
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
        if not birdeye_api_key:
            results["api_key_status"] = "missing"
            results["status"] = "degraded"
            return results
        else:
            results["api_key_status"] = "available"
            
        # Test each base URL
        birdeye_config = self.endpoints.get("birdeye", {})
        base_urls = birdeye_config.get("base_urls", [])
        
        healthy_endpoints = 0
        total_endpoints = 0
        
        for base_url in base_urls:
            # Test token price endpoint
            test_address = "8V6pDEmXV3iKC3nVjDUeDqMPBrTq8y69EovCxTokyyFd"  # UBER
            price_endpoint = birdeye_config.get("endpoints", {}).get("price", "")
            
            if not price_endpoint:
                continue
                
            url = f"{base_url}{price_endpoint.replace('{address}', test_address)}"
            headers = {
                "X-API-KEY": birdeye_api_key
            }
            
            endpoint_result = await self.test_endpoint(url, headers=headers)
            endpoint_result["endpoint_type"] = "price"
            endpoint_result["base_url"] = base_url
            
            results["endpoints"].append(endpoint_result)
            total_endpoints += 1
            
            if endpoint_result["status"] == "healthy":
                healthy_endpoints += 1
                
        # Determine overall status
        if total_endpoints == 0:
            results["status"] = "unknown"
        elif healthy_endpoints == 0:
            results["status"] = "critical"
        elif healthy_endpoints / total_endpoints < 0.5:
            results["status"] = "degraded"
        else:
            results["status"] = "healthy"
            
        # Update stats
        self.stats["service_status"]["birdeye"] = results["status"]
        self._save_stats()
        
        logger.info(f"BirdEye API diagnosis complete: {results['status']}")
        return results
        
    async def diagnose_dexscreener(self) -> Dict[str, Any]:
        """
        Diagnose DexScreener API.
        
        Returns:
            Diagnostic results
        """
        logger.info("Diagnosing DexScreener API...")
        
        results = {
            "service": "dexscreener",
            "status": "unknown",
            "timestamp": time.time(),
            "endpoints": []
        }
        
        # Test each base URL
        dexscreener_config = self.endpoints.get("dexscreener", {})
        base_urls = dexscreener_config.get("base_urls", [])
        
        healthy_endpoints = 0
        total_endpoints = 0
        
        for base_url in base_urls:
            # Test token lookup endpoint
            test_address = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"  # BONK
            tokens_endpoint = dexscreener_config.get("endpoints", {}).get("tokens", "")
            
            if not tokens_endpoint:
                continue
                
            url = f"{base_url}{tokens_endpoint.replace('{address}', test_address)}"
            
            endpoint_result = await self.test_endpoint(url)
            endpoint_result["endpoint_type"] = "tokens"
            endpoint_result["base_url"] = base_url
            
            results["endpoints"].append(endpoint_result)
            total_endpoints += 1
            
            if endpoint_result["status"] == "healthy":
                healthy_endpoints += 1
                
            # Test search endpoint
            search_endpoint = dexscreener_config.get("endpoints", {}).get("search", "")
            
            if not search_endpoint:
                continue
                
            url = f"{base_url}{search_endpoint.replace('{query}', 'bonk%20solana')}"
            
            endpoint_result = await self.test_endpoint(url)
            endpoint_result["endpoint_type"] = "search"
            endpoint_result["base_url"] = base_url
            
            results["endpoints"].append(endpoint_result)
            total_endpoints += 1
            
            if endpoint_result["status"] == "healthy":
                healthy_endpoints += 1
                
        # Determine overall status
        if total_endpoints == 0:
            results["status"] = "unknown"
        elif healthy_endpoints == 0:
            results["status"] = "critical"
        elif healthy_endpoints / total_endpoints < 0.5:
            results["status"] = "degraded"
        else:
            results["status"] = "healthy"
            
        # Update stats
        self.stats["service_status"]["dexscreener"] = results["status"]
        self._save_stats()
        
        logger.info(f"DexScreener API diagnosis complete: {results['status']}")
        return results
        
    async def diagnose_jupiter(self) -> Dict[str, Any]:
        """
        Diagnose Jupiter API.
        
        Returns:
            Diagnostic results
        """
        logger.info("Diagnosing Jupiter API...")
        
        results = {
            "service": "jupiter",
            "status": "unknown",
            "timestamp": time.time(),
            "fixed_processor_available": False,
            "endpoints": []
        }
        
        # Check if fixed Jupiter processor is available
        try:
            from fixed_jupiter_processor import jupiter_processor
            results["fixed_processor_available"] = True
        except ImportError:
            results["fixed_processor_available"] = False
            
        # Test each base URL
        jupiter_config = self.endpoints.get("jupiter", {})
        base_urls = jupiter_config.get("base_urls", [])
        
        healthy_endpoints = 0
        total_endpoints = 0
        
        for base_url in base_urls:
            # Test tokens endpoint
            tokens_endpoint = jupiter_config.get("endpoints", {}).get("tokens", "")
            
            if not tokens_endpoint:
                continue
                
            url = f"{base_url}{tokens_endpoint}"
            
            endpoint_result = await self.test_endpoint(url)
            endpoint_result["endpoint_type"] = "tokens"
            endpoint_result["base_url"] = base_url
            
            results["endpoints"].append(endpoint_result)
            total_endpoints += 1
            
            if endpoint_result["status"] == "healthy":
                healthy_endpoints += 1
                
            # Test price endpoint
            test_address = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"  # BONK
            price_endpoint = jupiter_config.get("endpoints", {}).get("price", "")
            
            if not price_endpoint:
                continue
                
            url = f"{base_url}{price_endpoint.replace('{address}', test_address)}"
            
            endpoint_result = await self.test_endpoint(url)
            endpoint_result["endpoint_type"] = "price"
            endpoint_result["base_url"] = base_url
            
            results["endpoints"].append(endpoint_result)
            total_endpoints += 1
            
            if endpoint_result["status"] == "healthy":
                healthy_endpoints += 1
                
        # Determine overall status
        if total_endpoints == 0:
            results["status"] = "unknown"
        elif healthy_endpoints == 0:
            results["status"] = "critical"
        elif healthy_endpoints / total_endpoints < 0.5:
            results["status"] = "degraded"
        else:
            results["status"] = "healthy"
            
        # Update stats
        self.stats["service_status"]["jupiter"] = results["status"]
        self._save_stats()
        
        logger.info(f"Jupiter API diagnosis complete: {results['status']}")
        return results
        
    async def diagnose_solscan(self) -> Dict[str, Any]:
        """
        Diagnose SolScan API.
        
        Returns:
            Diagnostic results
        """
        logger.info("Diagnosing SolScan API...")
        
        results = {
            "service": "solscan",
            "status": "unknown",
            "timestamp": time.time(),
            "api_key_status": "unknown",
            "endpoints": []
        }
        
        # Check if API key is available
        solscan_api_key = os.environ.get("SOLSCAN_API_KEY")
        if not solscan_api_key:
            results["api_key_status"] = "missing"
        else:
            results["api_key_status"] = "available"
            
        # Test each base URL
        solscan_config = self.endpoints.get("solscan", {})
        base_urls = solscan_config.get("base_urls", [])
        
        healthy_endpoints = 0
        total_endpoints = 0
        
        for base_url in base_urls:
            # Test token endpoint
            test_address = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"  # BONK
            token_endpoint = solscan_config.get("endpoints", {}).get("token", "")
            
            if not token_endpoint:
                continue
                
            url = f"{base_url}{token_endpoint.replace('{address}', test_address)}"
            headers = {}
            
            if solscan_api_key:
                headers["Accept"] = "application/json"
                headers["API-KEY"] = solscan_api_key
                
            endpoint_result = await self.test_endpoint(url, headers=headers)
            endpoint_result["endpoint_type"] = "token"
            endpoint_result["base_url"] = base_url
            
            results["endpoints"].append(endpoint_result)
            total_endpoints += 1
            
            if endpoint_result["status"] == "healthy":
                healthy_endpoints += 1
                
            # Test token metadata endpoint
            token_meta_endpoint = solscan_config.get("endpoints", {}).get("token_meta", "")
            
            if not token_meta_endpoint:
                continue
                
            url = f"{base_url}{token_meta_endpoint.replace('{address}', test_address)}"
            
            endpoint_result = await self.test_endpoint(url, headers=headers)
            endpoint_result["endpoint_type"] = "token_meta"
            endpoint_result["base_url"] = base_url
            
            results["endpoints"].append(endpoint_result)
            total_endpoints += 1
            
            if endpoint_result["status"] == "healthy":
                healthy_endpoints += 1
                
        # Determine overall status
        if total_endpoints == 0:
            results["status"] = "unknown"
        elif healthy_endpoints == 0:
            results["status"] = "critical"
        elif healthy_endpoints / total_endpoints < 0.5:
            results["status"] = "degraded"
        else:
            results["status"] = "healthy"
            
        # Update stats
        self.stats["service_status"]["solscan"] = results["status"]
        self._save_stats()
        
        logger.info(f"SolScan API diagnosis complete: {results['status']}")
        return results
        
    async def diagnose_helius(self) -> Dict[str, Any]:
        """
        Diagnose Helius API.
        
        Returns:
            Diagnostic results
        """
        logger.info("Diagnosing Helius API...")
        
        results = {
            "service": "helius",
            "status": "unknown",
            "timestamp": time.time(),
            "api_key_status": "unknown",
            "endpoints": []
        }
        
        # Check if API key is available
        helius_api_key = os.environ.get("HELIUS_API_KEY")
        if not helius_api_key:
            results["api_key_status"] = "missing"
            results["status"] = "degraded"
            return results
        else:
            results["api_key_status"] = "available"
            
        # Test each base URL
        helius_config = self.endpoints.get("helius", {})
        base_urls = helius_config.get("base_urls", [])
        
        healthy_endpoints = 0
        total_endpoints = 0
        
        for base_url in base_urls:
            # Test token metadata endpoint
            token_metadata_endpoint = helius_config.get("endpoints", {}).get("token_metadata", "")
            
            if not token_metadata_endpoint:
                continue
                
            # Create payload for token metadata
            payload = {
                "mintAccounts": ["7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"]  # BONK
            }
            
            url = f"{base_url}{token_metadata_endpoint.replace('{api_key}', helius_api_key)}"
            
            # Special handling for Helius API
            try:
                await self.ensure_session()
                
                if self.session is None or self.session.closed:
                    endpoint_result = {
                        "url": url,
                        "endpoint_type": "token_metadata",
                        "base_url": base_url,
                        "status": "critical",
                        "error": "Session unavailable",
                        "response_time": 0,
                        "status_code": None
                    }
                    results["endpoints"].append(endpoint_result)
                    total_endpoints += 1
                    continue
                
                async with self.session.post(url, json=payload, 
                                    timeout=aiohttp.ClientTimeout(total=10)) as response:
                    endpoint_result = {
                        "url": url,
                        "endpoint_type": "token_metadata",
                        "base_url": base_url,
                        "status": "unknown",
                        "response_time": 0,
                        "status_code": response.status
                    }
                    
                    if response.status == 200:
                        endpoint_result["status"] = "healthy"
                    elif response.status >= 500:
                        endpoint_result["status"] = "critical"
                        endpoint_result["error"] = f"Server error: {response.status}"
                    else:
                        endpoint_result["status"] = "degraded"
                        endpoint_result["error"] = f"Status code: {response.status}"
                        
                    results["endpoints"].append(endpoint_result)
                    total_endpoints += 1
                    
                    if endpoint_result["status"] == "healthy":
                        healthy_endpoints += 1
            except Exception as e:
                endpoint_result = {
                    "url": url,
                    "endpoint_type": "token_metadata",
                    "base_url": base_url,
                    "status": "critical",
                    "error": str(e)
                }
                
                results["endpoints"].append(endpoint_result)
                total_endpoints += 1
                
        # Determine overall status
        if total_endpoints == 0:
            results["status"] = "unknown"
        elif healthy_endpoints == 0:
            results["status"] = "critical"
        elif healthy_endpoints / total_endpoints < 0.5:
            results["status"] = "degraded"
        else:
            results["status"] = "healthy"
            
        # Update stats
        self.stats["service_status"]["helius"] = results["status"]
        self._save_stats()
        
        logger.info(f"Helius API diagnosis complete: {results['status']}")
        return results
        
    async def diagnose_goplus(self) -> Dict[str, Any]:
        """
        Diagnose GoPlus API.
        
        Returns:
            Diagnostic results
        """
        logger.info("Diagnosing GoPlus API...")
        
        results = {
            "service": "goplus",
            "status": "unknown",
            "timestamp": time.time(),
            "api_key_status": "not_required",  # GoPlus doesn't require an API key
            "endpoints": []
        }
            
        # Test each base URL
        goplus_config = self.endpoints.get("goplus", {})
        base_urls = goplus_config.get("base_urls", [])
        
        healthy_endpoints = 0
        total_endpoints = 0
        
        for base_url in base_urls:
            # Test token security endpoint
            token_security_endpoint = goplus_config.get("endpoints", {}).get("token_security", "")
            
            if not token_security_endpoint:
                continue
                
            # Test with a known Solana token
            test_address = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU"  # BONK
            chain_id = "solana"
            
            url = f"{base_url}{token_security_endpoint.replace('{chain_id}', chain_id).replace('{address}', test_address)}"
            
            endpoint_result = await self.test_endpoint(url)
            endpoint_result["endpoint_type"] = "token_security"
            endpoint_result["base_url"] = base_url
            
            results["endpoints"].append(endpoint_result)
            total_endpoints += 1
            
            if endpoint_result["status"] == "healthy":
                healthy_endpoints += 1
                
        # Determine overall status
        if total_endpoints == 0:
            results["status"] = "unknown"
        elif healthy_endpoints == 0:
            results["status"] = "critical"
        elif healthy_endpoints / total_endpoints < 0.5:
            results["status"] = "degraded"
        else:
            results["status"] = "healthy"
            
        # Update stats
        self.stats["service_status"]["goplus"] = results["status"]
        self._save_stats()
        
        logger.info(f"GoPlus API diagnosis complete: {results['status']}")
        return results
    
    async def diagnose_all_services(self) -> Dict[str, Any]:
        """
        Diagnose all API services.
        
        Returns:
            Diagnostic results for all services
        """
        logger.info("Running diagnostics on all API services...")
        
        try:
            await self.ensure_session()
            
            # Run diagnostics for each service
            birdeye_results = await self.diagnose_birdeye()
            dexscreener_results = await self.diagnose_dexscreener()
            jupiter_results = await self.diagnose_jupiter()
            solscan_results = await self.diagnose_solscan()
            helius_results = await self.diagnose_helius()
            goplus_results = await self.diagnose_goplus()
            
            # Compile results
            results = {
                "timestamp": time.time(),
                "services": {
                    "birdeye": birdeye_results,
                    "dexscreener": dexscreener_results,
                    "jupiter": jupiter_results,
                    "solscan": solscan_results,
                    "helius": helius_results,
                    "goplus": goplus_results
                }
            }
            
            # Update stats
            self.stats["runs"] += 1
            self.stats["last_run"] = results["timestamp"]
            self._save_stats()
            
            # Count service status
            healthy_count = sum(1 for svc, res in results["services"].items() if res.get("status") == "healthy")
            degraded_count = sum(1 for svc, res in results["services"].items() if res.get("status") == "degraded")
            critical_count = sum(1 for svc, res in results["services"].items() if res.get("status") == "critical")
            
            logger.info(f"API diagnostics complete: {healthy_count} healthy, {degraded_count} degraded, {critical_count} critical")
            
            return results
        except Exception as e:
            logger.error(f"Error running API diagnostics: {e}")
            logger.error(traceback.format_exc())
            
            return {
                "status": "error",
                "timestamp": time.time(),
                "error": str(e)
            }
        finally:
            await self.close()

async def main():
    """Run API diagnostics"""
    diagnostics = ApiDiagnostics()
    
    try:
        results = await diagnostics.diagnose_all_services()
        
        print(f"API diagnostics complete at {time.strftime('%Y-%m-%d %H:%M:%S')}")
        
        for service, service_results in results.get("services", {}).items():
            print(f"\n{service.upper()} API: {service_results.get('status')}")
            
            if service_results.get("api_key_status") == "missing":
                print(f"  Warning: {service} API key is missing")
                
            for endpoint in service_results.get("endpoints", []):
                status = endpoint.get("status")
                url = endpoint.get("url", "")
                endpoint_type = endpoint.get("endpoint_type", "unknown")
                
                if status == "healthy":
                    print(f"  ✓ {endpoint_type}: {url}")
                else:
                    error = endpoint.get("error", "Unknown error")
                    print(f"  ✗ {endpoint_type}: {url} - {error}")
                    
    except Exception as e:
        print(f"Error running diagnostics: {e}")
        traceback.print_exc()
        
if __name__ == "__main__":
    asyncio.run(main())
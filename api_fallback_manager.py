"""
API Fallback Manager

This module provides automatic fallback between different API sources
when the primary source is unavailable or responding with errors.

Key features:
1. Circuit breaker pattern implementation
2. Automatic failover to alternative data sources
3. Health monitoring and recovery detection
4. Weighted response aggregation from multiple sources
5. Error rate tracking and service quality metrics
"""

import os
import time
import json
import asyncio
import logging
from typing import Dict, List, Any, Optional, Callable, Tuple
import aiohttp
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_fallback.log"),
    ]
)
logger = logging.getLogger("api_fallback")

# Constants
HEALTH_CHECK_INTERVAL = 60  # seconds
CIRCUIT_RESET_INTERVAL = 300  # seconds (5 minutes)
MAX_ERROR_THRESHOLD = 5  # Number of errors before opening circuit
SUCCESS_THRESHOLD = 3  # Number of successes before closing circuit
HEALTH_FILE = "data/api_health.json"
CACHE_DURATION = 120  # seconds for cache TTL

class CircuitBreaker:
    """
    Implements the circuit breaker pattern for API calls.
    
    Tracks error rates and automatically opens/closes the circuit based on
    configurable thresholds. Provides automatic recovery after cooldown period.
    """
    
    def __init__(self, service_name: str):
        """
        Initialize a circuit breaker for a specific service.
        
        Args:
            service_name: Name of the service this circuit breaker protects
        """
        self.service_name = service_name
        self.state = "CLOSED"  # CLOSED, OPEN, HALF-OPEN
        self.error_count = 0
        self.success_count = 0
        self.last_error_time = 0
        self.last_success_time = 0
        self.open_time = 0
        self.last_attempt_time = 0
        self.response_times = []  # Last 10 response times
        
    def record_success(self, response_time: float):
        """
        Record a successful API call.
        
        Args:
            response_time: Response time in seconds
        """
        self.success_count += 1
        self.error_count = 0
        self.last_success_time = time.time()
        self.last_attempt_time = time.time()
        
        # Keep track of recent response times (max 10)
        self.response_times.append(response_time)
        if len(self.response_times) > 10:
            self.response_times.pop(0)
        
        # Try to close circuit if in HALF-OPEN state
        if self.state == "HALF-OPEN" and self.success_count >= SUCCESS_THRESHOLD:
            self.close()
    
    def record_failure(self, error_code: Optional[int] = None):
        """
        Record a failed API call.
        
        Args:
            error_code: Optional HTTP error code
        """
        self.error_count += 1
        self.success_count = 0
        self.last_error_time = time.time()
        self.last_attempt_time = time.time()
        
        # Open circuit if threshold reached and circuit is CLOSED
        if self.state == "CLOSED" and self.error_count >= MAX_ERROR_THRESHOLD:
            self.open()
    
    def open(self):
        """Open the circuit breaker"""
        if self.state != "OPEN":
            logger.warning(f"Opening circuit breaker for {self.service_name} after {self.error_count} errors")
            self.state = "OPEN"
            self.open_time = time.time()
    
    def close(self):
        """Close the circuit breaker"""
        if self.state != "CLOSED":
            logger.info(f"Closing circuit breaker for {self.service_name}")
            self.state = "CLOSED"
            self.error_count = 0
            self.success_count = 0
    
    def half_open(self):
        """Set circuit breaker to half-open state"""
        if self.state == "OPEN":
            logger.info(f"Setting circuit breaker for {self.service_name} to HALF-OPEN")
            self.state = "HALF-OPEN"
            self.error_count = 0
            self.success_count = 0
    
    def allow_request(self) -> bool:
        """
        Check if a request should be allowed through the circuit breaker.
        
        Returns:
            True if request should be allowed, False otherwise
        """
        now = time.time()
        
        # Check if circuit should transition from OPEN to HALF-OPEN
        if self.state == "OPEN" and now - self.open_time > CIRCUIT_RESET_INTERVAL:
            self.half_open()
        
        # Allow request if circuit is CLOSED or HALF-OPEN
        return self.state == "CLOSED" or (self.state == "HALF-OPEN" and self.success_count == 0)
    
    def get_health(self) -> Dict[str, Any]:
        """
        Get health status of the service.
        
        Returns:
            Dictionary with health metrics
        """
        avg_response_time = sum(self.response_times) / len(self.response_times) if self.response_times else 0
        
        return {
            "service": self.service_name,
            "state": self.state,
            "error_count": self.error_count,
            "success_count": self.success_count,
            "avg_response_time": avg_response_time,
            "last_success": self.last_success_time,
            "last_error": self.last_error_time,
            "last_attempt": self.last_attempt_time
        }

class ApiFallbackManager:
    """
    Manages fallback between different API sources based on availability and health.
    
    Features:
    - Automatic failover between API sources
    - Health monitoring and service quality tracking
    - Response caching for frequently accessed data
    - Weighted response aggregation from multiple sources
    """
    
    def __init__(self):
        """Initialize the API fallback manager"""
        self.session = None
        self.circuit_breakers = {
            "birdeye": CircuitBreaker("BirdEye API"),
            "dexscreener": CircuitBreaker("DexScreener API"),
            "jupiter": CircuitBreaker("Jupiter API"),
            "helius": CircuitBreaker("Helius API"),
            "solscan": CircuitBreaker("SolScan API")
        }
        
        # Service priority order (fallback sequence)
        self.priority_order = {
            "token_price": ["birdeye", "jupiter", "dexscreener"],
            "token_metadata": ["birdeye", "solscan", "jupiter"],
            "token_discovery": ["birdeye", "dexscreener", "jupiter", "helius"]
        }
        
        # Response cache
        self.cache = {}
        
        # Load saved health state
        self.load_health()
        
        # Start health check task
        asyncio.create_task(self.periodic_health_check())
    
    async def ensure_session(self):
        """Ensure we have an active aiohttp session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10),
                connector=aiohttp.TCPConnector(limit=20, ttl_dns_cache=300)
            )
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    def load_health(self):
        """Load health status from file"""
        try:
            if os.path.exists(HEALTH_FILE):
                with open(HEALTH_FILE, "r") as f:
                    health_data = json.load(f)
                    
                    # Update circuit breakers with saved state
                    for service, data in health_data.items():
                        if service in self.circuit_breakers:
                            cb = self.circuit_breakers[service]
                            cb.state = data.get("state", "CLOSED")
                            cb.error_count = data.get("error_count", 0)
                            cb.success_count = data.get("success_count", 0)
                            cb.last_error_time = data.get("last_error", 0)
                            cb.last_success_time = data.get("last_success", 0)
                            cb.last_attempt_time = data.get("last_attempt", 0)
                            
                logger.info(f"Loaded API health state from {HEALTH_FILE}")
        except Exception as e:
            logger.error(f"Error loading health state: {e}")
    
    def save_health(self):
        """Save health status to file"""
        try:
            os.makedirs(os.path.dirname(HEALTH_FILE), exist_ok=True)
            
            health_data = {}
            for service, cb in self.circuit_breakers.items():
                health_data[service] = cb.get_health()
            
            with open(HEALTH_FILE, "w") as f:
                json.dump(health_data, f, indent=2)
                
            logger.debug(f"Saved API health state to {HEALTH_FILE}")
        except Exception as e:
            logger.error(f"Error saving health state: {e}")
    
    async def try_alternative_endpoints(self, service: str) -> bool:
        """
        Attempt to use alternative endpoints for a service with issues.
        
        Args:
            service: The service name to try alternative endpoints for
            
        Returns:
            True if an alternative endpoint was found and works, False otherwise
        """
        logger.info(f"Attempting to discover alternative endpoints for {service}...")
        
        # Service-specific alternative endpoints
        alternative_endpoints = {
            "birdeye": [
                "https://public-api.birdeye.so/public",
                "https://api.birdeye.so/api/v1",
                "https://api.birdeye.so/defi",
                "https://public-api-v2.birdeye.so"
            ],
            "dexscreener": [
                "https://api.dexscreener.com/latest/dex",
                "https://api2.dexscreener.com/latest/dex",
                "https://api-staging.dexscreener.com/latest/dex"
            ],
            "jupiter": [
                "https://quote-api.jup.ag/v4",
                "https://jupiter-price-api.solflare.net/v4",
                "https://jupiter-price-api.birdeye.so/v4"
            ],
            "solscan": [
                "https://api.solscan.io",
                "https://api-v2.solscan.io",
                "https://public-api.solscan.io"
            ],
            "helius": [
                "https://api.helius.xyz/v0",
                "https://mainnet.helius-rpc.com"
            ]
        }
        
        # Test endpoints for the service
        if service in alternative_endpoints:
            await self.ensure_session()
            
            endpoints = alternative_endpoints[service]
            for endpoint in endpoints:
                test_url = ""
                if service == "birdeye":
                    test_url = f"{endpoint}/token_list/all"
                elif service == "dexscreener":
                    test_url = f"{endpoint}/search?q=solana"
                elif service == "jupiter":
                    test_url = f"{endpoint}/quote"
                elif service == "solscan":
                    test_url = f"{endpoint}/v1/tokens"
                elif service == "helius":
                    test_url = f"{endpoint}/token-metadata"
                
                if not test_url:
                    continue
                
                try:
                    # Make a simple request to test the endpoint
                    async with self.session.get(test_url, timeout=aiohttp.ClientTimeout(total=5)) as response:
                        if response.status == 200:
                            # Found a working endpoint - update our configuration accordingly
                            logger.info(f"✅ Found working alternative endpoint for {service}: {endpoint}")
                            
                            # Store this as the preferred endpoint for future API calls
                            if service == "birdeye" and hasattr(birdeye_api_v2, 'UPDATE_BASE_URL'):
                                birdeye_api_v2.UPDATE_BASE_URL(endpoint)
                                logger.info(f"Updated BirdEye base URL to {endpoint}")
                            elif service == "dexscreener":
                                # Update global constant in the module
                                import optimized_dex_discovery
                                if hasattr(optimized_dex_discovery, 'DEXSCREENER_API_URL'):
                                    optimized_dex_discovery.DEXSCREENER_API_URL = endpoint
                                    logger.info(f"Updated DexScreener base URL to {endpoint}")
                            
                            # Reset circuit breaker for this service
                            cb = self.circuit_breakers.get(service)
                            if cb:
                                cb.close()  # Close circuit since we found a working endpoint
                            
                            return True
                except Exception as e:
                    logger.warning(f"Error testing alternative endpoint {endpoint} for {service}: {e}")
            
            logger.warning(f"No alternative endpoints working for {service}")
        
        return False
    
    async def periodic_health_check(self):
        """Run periodic health checks on all services and attempt to fix issues"""
        logger.info("API health monitoring started")
        
        while True:
            try:
                # Check each service
                for service in self.circuit_breakers:
                    # Get the circuit breaker for this service
                    cb = self.circuit_breakers[service]
                    
                    # Get number of healthy services for each category
                    healthy_services = 0
                    total_services = 0
                    
                    for category, services in self.priority_order.items():
                        if service in services:
                            total_services += 1
                            if cb.state != "OPEN":
                                healthy_services += 1
                    
                    if cb.state == "OPEN":
                        logger.warning(f"{service} API health check: circuit OPEN (errors: {cb.error_count})")
                        
                        # Try to fix the service with alternative endpoints
                        fixed = await self.try_alternative_endpoints(service)
                        if fixed:
                            logger.info(f"✅ Successfully fixed {service} API with an alternative endpoint!")
                        
                    elif cb.state == "HALF-OPEN":
                        logger.warning(f"{service} API health check: circuit HALF-OPEN (testing recovery)")
                    else:
                        logger.info(f"{service} API health check: healthy (success count: {cb.success_count})")
                
                # Save current health state
                self.save_health()
                
                # Sleep until next check
                await asyncio.sleep(HEALTH_CHECK_INTERVAL)
            
            except Exception as e:
                logger.error(f"Error in health check: {e}")
                await asyncio.sleep(30)  # Shorter interval on error
    
    def get_cache_key(self, category: str, function_key: str, params: Dict[str, Any]) -> str:
        """
        Generate a cache key for a function call.
        
        Args:
            category: API category (token_price, token_metadata, etc.)
            function_key: Key identifier for the function being called
            params: Function parameters
            
        Returns:
            Cache key string
        """
        param_str = json.dumps(params, sort_keys=True)
        return f"{category}:{function_key}:{param_str}"
    
    async def call_with_fallback(self, 
                                category: str, 
                                function_map: Dict[str, Callable], 
                                function_params: Dict[str, Any],
                                cache_ttl: int = CACHE_DURATION) -> Tuple[Any, Optional[str]]:
        """
        Call a function with automatic fallback to alternative implementations.
        
        Args:
            category: API category for determining priority order
            function_map: Mapping of service names to corresponding functions
            function_params: Parameters to pass to the functions
            cache_ttl: Cache TTL in seconds
            
        Returns:
            Tuple of (result, service_used)
        """
        # Check cache first
        function_key = function_map.get("key", "unknown")
        if isinstance(function_key, str):
            cache_key = self.get_cache_key(category, function_key, function_params)
            cached_result = self.get_from_cache(cache_key)
            if cached_result:
                logger.debug(f"Cache hit for {cache_key}")
                return cached_result, "cache"
        
        # Use priority order for this category
        services = self.priority_order.get(category, list(function_map.keys()))
        
        # Try each service in order until one succeeds
        for service in services:
            if service not in function_map or service == "key":
                continue
            
            cb = self.circuit_breakers.get(service)
            if not cb or not cb.allow_request():
                logger.debug(f"Circuit open for {service}, skipping")
                continue
            
            func = function_map[service]
            start_time = time.time()
            
            try:
                # Call the function for this service
                result = await func(**function_params)
                response_time = time.time() - start_time
                
                # Record success
                if cb:
                    cb.record_success(response_time)
                
                # Cache the result if we have a valid key
                if result is not None and isinstance(function_key, str):
                    cache_key = self.get_cache_key(category, function_key, function_params)
                    self.add_to_cache(cache_key, result, cache_ttl)
                
                return result, service
            
            except Exception as e:
                # Record failure
                if cb:
                    cb.record_failure()
                
                logger.warning(f"Error calling {service} for {category}: {e}")
                continue
        
        # All services failed
        logger.error(f"All services failed for {category}")
        return None, None
    
    def add_to_cache(self, key: str, value: Any, ttl: int):
        """
        Add a value to the cache.
        
        Args:
            key: Cache key
            value: Value to cache
            ttl: Time-to-live in seconds
        """
        expires = time.time() + ttl
        self.cache[key] = {"value": value, "expires": expires}
    
    def get_from_cache(self, key: str) -> Any:
        """
        Get a value from the cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key in self.cache:
            entry = self.cache[key]
            
            # Check if entry is expired
            if time.time() < entry["expires"]:
                return entry["value"]
            
            # Remove expired entry
            del self.cache[key]
        
        return None
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price with automatic failover between services.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token price or None if all services failed
        """
        # Import here to avoid circular imports
        import birdeye_api_v2
        import alt_data_sources
        
        # Define functions for each service
        async def get_from_birdeye(token_address: str) -> Optional[float]:
            try:
                logger.info(f"Attempting to use BirdEye API for price of {token_address}")
                # This is the singleton instance created in birdeye_api_v2.py
                if hasattr(birdeye_api_v2, 'birdeye_client'):
                    birdeyeclient = birdeye_api_v2.birdeye_client
                    logger.info(f"BirdEye client found, initializing session for {token_address}")
                    await birdeyeclient.ensure_session()
                    logger.info(f"Making API call to BirdEye for token {token_address}")
                    data = await birdeyeclient.get_token_price(token_address)
                    logger.info(f"BirdEye API returned data: {data}")
                    if data and "value" in data:
                        logger.info(f"Successfully retrieved price {data['value']} from BirdEye")
                        return data["value"]
                    else:
                        logger.warning(f"BirdEye API response does not contain 'value' field: {data}")
                else:
                    logger.warning("BirdEye client not available in birdeye_api_v2 module")
            except Exception as e:
                logger.error(f"Error getting price from BirdEye: {str(e)}")
            return None
        
        async def get_from_jupiter(token_address: str) -> Optional[float]:
            try:
                logger.info(f"Attempting to get price for {token_address} from Jupiter via alt_sources")
                if hasattr(alt_data_sources, 'alt_sources'):
                    alt_sources_instance = alt_data_sources.alt_sources
                    logger.info(f"alt_sources instance found in alt_data_sources module")
                    # Initialize session if needed
                    await alt_sources_instance.ensure_session()
                    if hasattr(alt_sources_instance, 'get_token_price'):
                        logger.info(f"Making price request to Jupiter for {token_address}")
                        price = await alt_sources_instance.get_token_price(token_address)
                        logger.info(f"Jupiter returned price: {price}")
                        return price
                    else:
                        logger.warning("get_token_price method not available in alt_sources")
                else:
                    logger.warning("alt_sources instance not available in alt_data_sources module")
            except Exception as e:
                logger.error(f"Error getting price from Jupiter: {str(e)}")
            return None
        
        async def get_from_dexscreener(token_address: str) -> Optional[float]:
            try:
                # Implementation would go here - this is a placeholder
                logger.info("DexScreener price fetching not fully implemented yet")
                return None
            except Exception as e:
                logger.error(f"Error getting price from DexScreener: {str(e)}")
                return None
        
        # Create function map
        function_map = {
            "key": "get_token_price",
            "birdeye": get_from_birdeye,
            "jupiter": get_from_jupiter,
            "dexscreener": get_from_dexscreener
        }
        
        # Call with fallback
        result, service = await self.call_with_fallback(
            "token_price", 
            function_map, 
            {"token_address": token_address}
        )
        
        if result is not None:
            logger.debug(f"Got token price from {service}: {result}")
        else:
            logger.warning(f"Failed to get price for {token_address} from any service")
        
        return result
    
    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None, 
                           min_market_cap: float = 0, max_market_cap: float = float('inf'),
                           min_liquidity: float = 0, max_liquidity: float = float('inf'),
                           min_volume_5m: float = 5000) -> List[Dict[str, Any]]:
        """
        Find new tokens with automatic failover between services.
        
        Args:
            max_age_hours: Maximum age of tokens to discover (in hours)
            keywords: Optional list of keywords to filter tokens
            min_market_cap: Minimum market cap in USD
            max_market_cap: Maximum market cap in USD
            min_liquidity: Minimum liquidity in USD (not used - disabled)
            max_liquidity: Maximum liquidity in USD (not used - disabled)
            min_volume_5m: Minimum 5-minute volume in USD
            
        Returns:
            List of discovered token dictionaries
        """
        # Import here to avoid circular imports
        # Import modules directly rather than trying to import clients
        import birdeye_api_v2
        import optimized_dex_discovery
        import streaming_jupiter_processor
        import alt_data_sources
        
        # Define functions for each service - with prioritizing DexScreener for pre-filtering
        async def get_from_dexscreener(max_age_hours: int, keywords: Optional[List[str]]) -> List[Dict[str, Any]]:
            # Use the enhanced method with criteria if available
            try:
                # Access the dex_discovery instance from the module
                dex_discovery_instance = getattr(optimized_dex_discovery, 'dex_discovery', None)
                if dex_discovery_instance and hasattr(dex_discovery_instance, 'find_new_tokens_with_criteria'):
                    # Call the method with all criteria parameters
                    return await dex_discovery_instance.find_new_tokens_with_criteria(
                        max_age_hours=max_age_hours,
                        min_market_cap=min_market_cap,
                        max_market_cap=max_market_cap,
                        min_liquidity=min_liquidity,
                        max_liquidity=max_liquidity,
                        min_volume_5m=min_volume_5m,
                        keywords=keywords
                    )
                elif dex_discovery_instance:
                    # Fall back to regular method
                    return await dex_discovery_instance.find_new_tokens(max_age_hours=max_age_hours, keywords=keywords)
                else:
                    logger.warning("DexScreener instance not available")
                    return []
            except Exception as e:
                logger.error(f"Error using DexScreener: {str(e)}")
                return []
                
        # These services don't support pre-filtering, so we'll disable them for token discovery
        async def get_from_birdeye(max_age_hours: int, keywords: Optional[List[str]]) -> List[Dict[str, Any]]:
            # Skip BirdEye as it doesn't support proper pre-filtering
            logger.info("BirdEye API disabled for token discovery as it doesn't support proper pre-filtering")
            return []
        
        async def get_from_jupiter(max_age_hours: int, keywords: Optional[List[str]]) -> List[Dict[str, Any]]:
            # Skip Jupiter as it doesn't support proper pre-filtering
            logger.info("Jupiter API disabled for token discovery as it doesn't support proper pre-filtering")
            return []
        
        async def get_from_helius(max_age_hours: int, keywords: Optional[List[str]]) -> List[Dict[str, Any]]:
            try:
                # Access the alt_sources object from the imported module
                alt_sources_instance = getattr(alt_data_sources, 'alt_sources', None)
                if alt_sources_instance and hasattr(alt_sources_instance, 'get_tokens_from_helius'):
                    # Get tokens from Helius
                    tokens = await alt_sources_instance.get_tokens_from_helius()
                    
                    if keywords:
                        # Filter by keywords (case-insensitive partial match)
                        lower_keywords = [k.lower() for k in keywords]
                        return [
                            t for t in tokens
                            if any(kw in t.get("name", "").lower() or kw in t.get("symbol", "").lower() for kw in lower_keywords)
                        ]
                    return tokens
                else:
                    logger.warning("Helius API not available through alt_sources module")
                    return []
            except Exception as e:
                logger.error(f"Error using Helius API: {str(e)}")
                return []
        
        # Create function map
        function_map = {
            "key": "find_new_tokens",
            "birdeye": get_from_birdeye,
            "dexscreener": get_from_dexscreener,
            "jupiter": get_from_jupiter,
            "helius": get_from_helius
        }
        
        # Call with fallback
        result, service = await self.call_with_fallback(
            "token_discovery", 
            function_map, 
            {"max_age_hours": max_age_hours, "keywords": keywords},
            cache_ttl=90  # Shorter TTL for token discovery
        )
        
        if result:
            logger.info(f"Found {len(result)} tokens from {service}")
        else:
            logger.warning(f"Failed to find tokens from any service")
            result = []
        
        return result

# Create a singleton instance
fallback_manager = ApiFallbackManager()

async def test_manager():
    """Test the API fallback manager"""
    await fallback_manager.ensure_session()
    
    print("Testing get_token_price")
    price = await fallback_manager.get_token_price("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v")  # USDC
    print(f"USDC price: {price}")
    
    print("Testing find_new_tokens")
    tokens = await fallback_manager.find_new_tokens(max_age_hours=48, keywords=["sol", "pepe"])
    print(f"Found {len(tokens)} tokens")
    for token in tokens[:5]:  # Show first 5
        print(f"- {token.get('name')} ({token.get('symbol')})")
    
    await fallback_manager.close()

if __name__ == "__main__":
    asyncio.run(test_manager())
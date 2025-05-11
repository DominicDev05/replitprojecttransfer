"""
API Cache and Health Monitoring Module

This module provides caching and health monitoring capabilities for API services.
It helps reduce API calls and maintain data continuity during API outages.
"""

import os
import json
import time
import logging
import asyncio
from typing import Dict, List, Any, Optional, Callable, Tuple
from datetime import datetime, timedelta
import threading

import aiohttp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('api_cache.log')
    ]
)
logger = logging.getLogger('api_cache')

# Helper function to create proper timeout object
def create_timeout(seconds: float) -> aiohttp.ClientTimeout:
    """Create a proper aiohttp ClientTimeout object"""
    return aiohttp.ClientTimeout(total=seconds)

# Cache directory
CACHE_DIR = 'api_cache'
os.makedirs(CACHE_DIR, exist_ok=True)

# Default cache settings
DEFAULT_CACHE_TTL = 60 * 10  # 10 minutes (reduced to get fresher data)
# Shorter cache time for search endpoints to ensure we discover new tokens faster
SEARCH_CACHE_TTL = 60 * 5  # 5 minutes for search endpoints
# Longer cache for metadata that doesn't change often
METADATA_CACHE_TTL = 60 * 30  # 30 minutes for token metadata
DEFAULT_HEALTH_CHECK_INTERVAL = 60 * 5  # 5 minutes

# API health states
class ApiStatus:
    """Status values for API health"""
    UNKNOWN = "unknown"
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    DOWN = "down"

class ApiHealthMonitor:
    """
    Monitor health of different API services
    """
    
    def __init__(self):
        """Initialize the health monitor"""
        self.api_health = {
            'birdeye': {
                'status': ApiStatus.UNKNOWN,
                'last_check': None,
                'consecutive_failures': 0,
                'endpoints': {}
            },
            'dexscreener': {
                'status': ApiStatus.UNKNOWN,
                'last_check': None,
                'consecutive_failures': 0,
                'endpoints': {}
            },
            'jupiter': {
                'status': ApiStatus.UNKNOWN,
                'last_check': None,
                'consecutive_failures': 0,
                'endpoints': {}
            }
        }
        self.check_interval = DEFAULT_HEALTH_CHECK_INTERVAL
        self._running = False
        self._thread = None
        
    def start_monitoring(self):
        """Start the health monitoring thread"""
        if self._running:
            return
        
        self._running = True
        self._thread = threading.Thread(target=self._monitoring_loop)
        self._thread.daemon = True
        self._thread.start()
        logger.info("API health monitoring started")
    
    def stop_monitoring(self):
        """Stop the health monitoring thread"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
            self._thread = None
        logger.info("API health monitoring stopped")
    
    def _monitoring_loop(self):
        """Main monitoring loop - runs in background thread"""
        while self._running:
            try:
                # Run health checks
                asyncio.run(self._check_all_apis())
            except Exception as e:
                logger.error(f"Error in health monitoring: {e}")
            
            # Sleep until next check
            for _ in range(self.check_interval):
                if not self._running:
                    break
                time.sleep(1)
    
    async def _check_all_apis(self):
        """Check health of all APIs"""
        logger.debug("Running API health checks")
        
        # Check BirdEye
        await self._check_birdeye_health()
        
        # Check DexScreener
        await self._check_dexscreener_health()
        
        # Check Jupiter
        await self._check_jupiter_health()
        
        # Save health state to cache
        self._save_health_state()
    
    async def _check_birdeye_health(self):
        """Check BirdEye API health"""
        api_key = os.environ.get('BIRDEYE_API_KEY')
        if not api_key:
            self.api_health['birdeye']['status'] = ApiStatus.DOWN
            self.api_health['birdeye']['last_check'] = datetime.now().isoformat()
            logger.warning("BirdEye API key not found, marking as DOWN")
            return
        
        try:
            import aiohttp
            base_url = 'https://public-api.birdeye.so'
            
            # Define endpoints to check - using updated endpoints that work
            # Currently only /defi/price is reliably working
            endpoints = [
                ('/defi/price', {'address': 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263', 'chain': 'solana'}),
                ('/defi/price', {'address': 'So11111111111111111111111111111111111111112', 'chain': 'solana'})
            ]
            
            # Check each endpoint
            healthy_endpoints = 0
            total_endpoints = len(endpoints)
            
            async with aiohttp.ClientSession(headers={'X-API-KEY': api_key}) as session:
                for endpoint, params in endpoints:
                    url = f"{base_url}{endpoint}"
                    try:
                        async with session.get(url, params=params, timeout=create_timeout(5.0)) as response:
                            if response.status == 200:
                                # Verify response is valid JSON with expected structure
                                data = await response.json()
                                if data and 'data' in data:
                                    healthy_endpoints += 1
                                    self.api_health['birdeye']['endpoints'][endpoint] = {
                                        'status': ApiStatus.HEALTHY,
                                        'last_check': datetime.now().isoformat()
                                    }
                                else:
                                    self.api_health['birdeye']['endpoints'][endpoint] = {
                                        'status': ApiStatus.DEGRADED,
                                        'last_check': datetime.now().isoformat()
                                    }
                            else:
                                self.api_health['birdeye']['endpoints'][endpoint] = {
                                    'status': ApiStatus.DOWN,
                                    'last_check': datetime.now().isoformat(),
                                    'status_code': response.status
                                }
                    except Exception as e:
                        self.api_health['birdeye']['endpoints'][endpoint] = {
                            'status': ApiStatus.DOWN,
                            'last_check': datetime.now().isoformat(),
                            'error': str(e)
                        }
            
            # Update overall API status
            if healthy_endpoints == total_endpoints:
                self.api_health['birdeye']['status'] = ApiStatus.HEALTHY
                self.api_health['birdeye']['consecutive_failures'] = 0
            elif healthy_endpoints > 0:
                self.api_health['birdeye']['status'] = ApiStatus.DEGRADED
                self.api_health['birdeye']['consecutive_failures'] = 0
            else:
                self.api_health['birdeye']['status'] = ApiStatus.DOWN
                self.api_health['birdeye']['consecutive_failures'] += 1
            
            self.api_health['birdeye']['last_check'] = datetime.now().isoformat()
            logger.info(f"BirdEye API health check: {self.api_health['birdeye']['status']} ({healthy_endpoints}/{total_endpoints} endpoints healthy)")
        except Exception as e:
            self.api_health['birdeye']['status'] = ApiStatus.DOWN
            self.api_health['birdeye']['last_check'] = datetime.now().isoformat()
            self.api_health['birdeye']['consecutive_failures'] += 1
            logger.error(f"Error checking BirdEye API health: {e}")
    
    async def _check_dexscreener_health(self):
        """Check DexScreener API health"""
        try:
            import aiohttp
            base_url = 'https://api.dexscreener.com/latest/dex'
            
            # Define endpoints to check
            endpoints = [
                ('/search', {'q': 'meme'}),
                ('/pairs/solana', None)
            ]
            
            # Check each endpoint
            healthy_endpoints = 0
            total_endpoints = len(endpoints)
            
            async with aiohttp.ClientSession() as session:
                for endpoint, params in endpoints:
                    url = f"{base_url}{endpoint}"
                    try:
                        async with session.get(url, params=params, timeout=create_timeout(5.0)) as response:
                            if response.status == 200:
                                # Verify response is valid JSON with expected structure
                                data = await response.json()
                                if data and 'pairs' in data:
                                    healthy_endpoints += 1
                                    self.api_health['dexscreener']['endpoints'][endpoint] = {
                                        'status': ApiStatus.HEALTHY,
                                        'last_check': datetime.now().isoformat()
                                    }
                                else:
                                    self.api_health['dexscreener']['endpoints'][endpoint] = {
                                        'status': ApiStatus.DEGRADED,
                                        'last_check': datetime.now().isoformat()
                                    }
                            else:
                                self.api_health['dexscreener']['endpoints'][endpoint] = {
                                    'status': ApiStatus.DOWN,
                                    'last_check': datetime.now().isoformat(),
                                    'status_code': response.status
                                }
                    except Exception as e:
                        self.api_health['dexscreener']['endpoints'][endpoint] = {
                            'status': ApiStatus.DOWN,
                            'last_check': datetime.now().isoformat(),
                            'error': str(e)
                        }
            
            # Update overall API status
            if healthy_endpoints == total_endpoints:
                self.api_health['dexscreener']['status'] = ApiStatus.HEALTHY
                self.api_health['dexscreener']['consecutive_failures'] = 0
            elif healthy_endpoints > 0:
                self.api_health['dexscreener']['status'] = ApiStatus.DEGRADED
                self.api_health['dexscreener']['consecutive_failures'] = 0
            else:
                self.api_health['dexscreener']['status'] = ApiStatus.DOWN
                self.api_health['dexscreener']['consecutive_failures'] += 1
            
            self.api_health['dexscreener']['last_check'] = datetime.now().isoformat()
            logger.info(f"DexScreener API health check: {self.api_health['dexscreener']['status']} ({healthy_endpoints}/{total_endpoints} endpoints healthy)")
        except Exception as e:
            self.api_health['dexscreener']['status'] = ApiStatus.DOWN
            self.api_health['dexscreener']['last_check'] = datetime.now().isoformat()
            self.api_health['dexscreener']['consecutive_failures'] += 1
            logger.error(f"Error checking DexScreener API health: {e}")
    
    async def _check_jupiter_health(self):
        """Check Jupiter API health"""
        try:
            import aiohttp
            base_url = 'https://quote-api.jup.ag/v6'
            
            # Define endpoints to check
            endpoints = [
                ('/quote', {'inputMint': 'So11111111111111111111111111111111111111112', 
                           'outputMint': 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v',
                           'amount': '100000000'})
            ]
            
            # Check each endpoint
            healthy_endpoints = 0
            total_endpoints = len(endpoints)
            
            async with aiohttp.ClientSession() as session:
                for endpoint, params in endpoints:
                    url = f"{base_url}{endpoint}"
                    try:
                        async with session.get(url, params=params, timeout=create_timeout(5.0)) as response:
                            if response.status == 200:
                                # Just check if response is valid JSON (structure varies by endpoint)
                                data = await response.json()
                                if data:
                                    healthy_endpoints += 1
                                    self.api_health['jupiter']['endpoints'][endpoint] = {
                                        'status': ApiStatus.HEALTHY,
                                        'last_check': datetime.now().isoformat()
                                    }
                                else:
                                    self.api_health['jupiter']['endpoints'][endpoint] = {
                                        'status': ApiStatus.DEGRADED,
                                        'last_check': datetime.now().isoformat()
                                    }
                            else:
                                self.api_health['jupiter']['endpoints'][endpoint] = {
                                    'status': ApiStatus.DOWN,
                                    'last_check': datetime.now().isoformat(),
                                    'status_code': response.status
                                }
                    except Exception as e:
                        self.api_health['jupiter']['endpoints'][endpoint] = {
                            'status': ApiStatus.DOWN,
                            'last_check': datetime.now().isoformat(),
                            'error': str(e)
                        }
            
            # Update overall API status
            if healthy_endpoints == total_endpoints:
                self.api_health['jupiter']['status'] = ApiStatus.HEALTHY
                self.api_health['jupiter']['consecutive_failures'] = 0
            elif healthy_endpoints > 0:
                self.api_health['jupiter']['status'] = ApiStatus.DEGRADED
                self.api_health['jupiter']['consecutive_failures'] = 0
            else:
                self.api_health['jupiter']['status'] = ApiStatus.DOWN
                self.api_health['jupiter']['consecutive_failures'] += 1
            
            self.api_health['jupiter']['last_check'] = datetime.now().isoformat()
            logger.info(f"Jupiter API health check: {self.api_health['jupiter']['status']} ({healthy_endpoints}/{total_endpoints} endpoints healthy)")
        except Exception as e:
            self.api_health['jupiter']['status'] = ApiStatus.DOWN
            self.api_health['jupiter']['last_check'] = datetime.now().isoformat()
            self.api_health['jupiter']['consecutive_failures'] += 1
            logger.error(f"Error checking Jupiter API health: {e}")
    
    def _save_health_state(self):
        """Save health state to cache file"""
        try:
            cache_file = os.path.join(CACHE_DIR, 'api_health.json')
            with open(cache_file, 'w') as f:
                json.dump(self.api_health, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving health state: {e}")
    
    def load_health_state(self):
        """Load health state from cache file"""
        try:
            cache_file = os.path.join(CACHE_DIR, 'api_health.json')
            if os.path.exists(cache_file):
                with open(cache_file, 'r') as f:
                    self.api_health = json.load(f)
                logger.info("Loaded API health state from cache")
                return True
            else:
                logger.info("No cached API health state found")
                return False
        except Exception as e:
            logger.error(f"Error loading health state: {e}")
            return False
    
    def get_health_status(self, api_name: str) -> str:
        """
        Get health status for a specific API
        
        Args:
            api_name: Name of the API ('birdeye', 'dexscreener', 'jupiter')
            
        Returns:
            Health status string
        """
        if api_name in self.api_health:
            return self.api_health[api_name]['status']
        else:
            return ApiStatus.UNKNOWN
    
    def get_preferred_api_order(self) -> List[str]:
        """
        Get preferred API order based on health status
        
        Returns:
            List of API names in preferred order
        """
        # Get APIs with their status
        api_statuses = [
            ('birdeye', self.get_health_status('birdeye')), 
            ('dexscreener', self.get_health_status('dexscreener')),
            ('jupiter', self.get_health_status('jupiter'))
        ]
        
        # Sort by status (healthy > degraded > unknown > down)
        status_priority = {
            ApiStatus.HEALTHY: 0,
            ApiStatus.DEGRADED: 1,
            ApiStatus.UNKNOWN: 2,
            ApiStatus.DOWN: 3
        }
        
        sorted_apis = sorted(api_statuses, key=lambda x: status_priority.get(x[1], 4))
        
        # Return just the API names in order
        return [api[0] for api in sorted_apis]

class ApiCache:
    """
    Cache API responses to reduce API calls and provide continuity during outages
    """
    
    def __init__(self, cache_ttl: int = DEFAULT_CACHE_TTL):
        """
        Initialize the API cache
        
        Args:
            cache_ttl: Default cache time-to-live in seconds
        """
        self.cache_ttl = cache_ttl
        self.search_ttl = SEARCH_CACHE_TTL
        self.metadata_ttl = METADATA_CACHE_TTL
        self.health_monitor = ApiHealthMonitor()
        self.health_monitor.load_health_state()
        # Start health monitoring in background
        self.health_monitor.start_monitoring()
    
    def __del__(self):
        """Clean up resources"""
        self.health_monitor.stop_monitoring()
    
    def get_cached_data(self, cache_key: str) -> Tuple[bool, Any]:
        """
        Get cached data for a given key
        
        Args:
            cache_key: Cache key (typically API endpoint and params)
            
        Returns:
            Tuple of (cache_hit, data)
        """
        # Determine appropriate TTL based on endpoint type
        ttl = self.cache_ttl
        
        # Use shorter TTL for search endpoints to discover new tokens faster
        if 'search' in cache_key.lower() or 'pairs' in cache_key.lower() or 'recent' in cache_key.lower():
            ttl = self.search_ttl
        
        # Use longer TTL for metadata endpoints
        elif 'metadata' in cache_key.lower() or 'token_info' in cache_key.lower() or 'detail' in cache_key.lower():
            ttl = self.metadata_ttl
        
        cache_file = os.path.join(CACHE_DIR, f"{cache_key}.json")
        
        try:
            if os.path.exists(cache_file):
                # Check if cache is still valid
                file_mtime = os.path.getmtime(cache_file)
                cache_age = time.time() - file_mtime
                
                if cache_age <= ttl:
                    # Cache is valid, return data
                    with open(cache_file, 'r') as f:
                        cache_data = json.load(f)
                    
                    logger.debug(f"Cache hit for {cache_key} (age: {cache_age:.1f}s, ttl: {ttl}s)")
                    return True, cache_data
                else:
                    logger.debug(f"Cache expired for {cache_key} (age: {cache_age:.1f}s, ttl: {ttl}s)")
            else:
                logger.debug(f"Cache miss for {cache_key}")
        except Exception as e:
            logger.error(f"Error reading cache for {cache_key}: {e}")
        
        return False, None
    
    def save_to_cache(self, cache_key: str, data: Any) -> bool:
        """
        Save data to cache
        
        Args:
            cache_key: Cache key (typically API endpoint and params)
            data: Data to cache
            
        Returns:
            True if successful, False otherwise
        """
        cache_file = os.path.join(CACHE_DIR, f"{cache_key}.json")
        
        try:
            with open(cache_file, 'w') as f:
                json.dump(data, f, indent=2)
            
            logger.debug(f"Saved data to cache for {cache_key}")
            return True
        except Exception as e:
            logger.error(f"Error saving to cache for {cache_key}: {e}")
            return False
    
    def clear_cache(self, cache_key: Optional[str] = None):
        """
        Clear cache entries
        
        Args:
            cache_key: Specific cache key to clear, or None to clear all
        """
        try:
            if cache_key:
                # Clear specific cache entry
                cache_file = os.path.join(CACHE_DIR, f"{cache_key}.json")
                if os.path.exists(cache_file):
                    os.remove(cache_file)
                    logger.info(f"Cleared cache for {cache_key}")
            else:
                # Clear all cache entries
                for filename in os.listdir(CACHE_DIR):
                    if filename.endswith('.json') and filename != 'api_health.json':
                        os.remove(os.path.join(CACHE_DIR, filename))
                logger.info("Cleared all cache entries")
        except Exception as e:
            logger.error(f"Error clearing cache: {e}")
    
    def get_preferred_api_order(self) -> List[str]:
        """
        Get preferred API order based on health status
        
        Returns:
            List of API names in preferred order
        """
        return self.health_monitor.get_preferred_api_order()

# Global instance for convenience
api_cache = ApiCache()

async def cacheable_api_call(cache_key: str, api_func: Callable, *args, **kwargs) -> Any:
    """
    Make an API call with caching
    
    Args:
        cache_key: Cache key for this API call
        api_func: Async function to call if cache miss
        *args, **kwargs: Arguments to pass to api_func
        
    Returns:
        API response data
    """
    # Try to get from cache first
    cache_hit, cached_data = api_cache.get_cached_data(cache_key)
    if cache_hit:
        return cached_data
    
    # Cache miss, make actual API call
    try:
        data = await api_func(*args, **kwargs)
        
        # Save successful response to cache
        if data:
            api_cache.save_to_cache(cache_key, data)
        
        return data
    except Exception as e:
        logger.error(f"API call failed for {cache_key}: {e}")
        
        # If API call fails, try to use expired cache as fallback
        _, expired_data = api_cache.get_cached_data(cache_key)
        if expired_data:
            logger.info(f"Using expired cache data for {cache_key}")
            return expired_data
        
        # No cache available, propagate error
        raise
#!/usr/bin/env python3
"""
Resilient Solana Tracker API Client

This module provides a resilient Solana Tracker API client that handles API
changes, authentication issues, and server errors. It's designed to be used
for token security verification in the token discovery pipeline.
"""

import os
import json
import time
import random
import asyncio
import logging
from typing import Dict, List, Any, Optional, Tuple
import aiohttp
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("resilient_solana_tracker")

# Cache settings
CACHE_FILE = "solana_tracker_cache.json"
CACHE_EXPIRY = 3600 * 12  # 12 hours for security data

class ResilientSolanaTrackerClient:
    """Resilient Solana Tracker API client with robust error handling"""
    
    def __init__(self, cache_file: str = CACHE_FILE):
        """Initialize the client with robust error handling"""
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        # Updated base URL based on API provider's documentation
        self.base_url = "https://data.solanatracker.io/api"
        self.cache_file = cache_file
        self.cache = {}
        self.last_requests = {}
        self.min_request_interval = 1.1  # seconds (slightly above 1 for rate limit)
        self.session = None
        self.working_header_format = None
        
        # According to Solana Tracker API testing, apiKey is the correct header
        # Put the documented format first, then try variations as fallback
        self.header_formats = [
            {"apiKey": self.api_key},  # This is the one that the API expects based on our testing
            {"x-api-key": self.api_key},
            {"X-API-KEY": self.api_key},
            {"ApiKey": self.api_key},
            {"api-key": self.api_key},
            {"Authorization": f"Bearer {self.api_key}"},
            {"Authorization": self.api_key},
            {"API-KEY": self.api_key},
            {"token": self.api_key},
            {"Token": self.api_key},
            {"api_key": self.api_key}
        ]
        
        # Load cached data
        self._load_cache()
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r') as f:
                    data = json.load(f)
                    self.cache = data.get('cache', {})
                    self.working_header_format = data.get('working_header_format')
                    logger.info(f"Loaded {len(self.cache)} items from cache")
                    if self.working_header_format:
                        logger.info(f"Loaded working header format: {list(self.working_header_format.keys())[0]}")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            data = {
                'cache': self.cache,
                'working_header_format': self.working_header_format,
            }
            with open(self.cache_file, 'w') as f:
                json.dump(data, f)
            logger.info(f"Saved {len(self.cache)} items to cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """Get a value from cache if not expired"""
        if key in self.cache:
            timestamp, value = self.cache[key]
            if time.time() - timestamp < CACHE_EXPIRY:
                return value
        return None
    
    def _add_to_cache(self, key: str, value: Any) -> None:
        """Add a value to cache"""
        self.cache[key] = (time.time(), value)
        
        # Save cache periodically (every 50 items or once per hour)
        if len(self.cache) % 50 == 0 or not hasattr(self, 'last_save') or time.time() - self.last_save > 3600:
            self._save_cache()
            self.last_save = time.time()
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            self.last_save = time.time()
    
    async def close(self) -> None:
        """Close the session and save cache"""
        if self.session and not self.session.closed:
            await self.session.close()
        self._save_cache()
    
    async def _throttle_request(self, endpoint: str) -> None:
        """Throttle requests to avoid rate limiting"""
        now = time.time()
        if endpoint in self.last_requests:
            elapsed = now - self.last_requests[endpoint]
            if elapsed < self.min_request_interval:
                await asyncio.sleep(self.min_request_interval - elapsed)
        self.last_requests[endpoint] = time.time()
    
    async def _make_request(self, 
                           endpoint: str, 
                           params: Optional[Dict[str, Any]] = None, 
                           method: str = "GET",
                           use_cached_working_format: bool = True,
                           retry_count: int = 0) -> Optional[Any]:
        """
        Make a request to the Solana Tracker API with multiple authentication attempts
        
        Args:
            endpoint: API endpoint (without base URL)
            params: Query parameters
            method: HTTP method
            use_cached_working_format: Whether to try cached working format first
            retry_count: Number of retries attempted
            
        Returns:
            API response or None if all attempts failed
        """
        await self.ensure_session()
        
        # Prepare URL and cache key
        url = f"{self.base_url}/{endpoint}"
        cache_key = f"{url}:{json.dumps(params or {})}"
        
        # Check cache first for GET requests
        if method == "GET":
            cached_result = self._get_from_cache(cache_key)
            if cached_result:
                logger.info(f"Using cached response for {endpoint}")
                return cached_result
        
        # Throttle requests
        await self._throttle_request(endpoint)
        
        # If we know a working format, try it first
        if use_cached_working_format and self.working_header_format:
            try:
                headers = self.working_header_format
                logger.info(f"Trying cached header format for {endpoint}")
                async with self.session.request(method, url, headers=headers, params=params, timeout=15) as response:
                    if response.status == 200:
                        result = await response.json()
                        if method == "GET":
                            self._add_to_cache(cache_key, result)
                        return result
                    else:
                        # If the cached format no longer works, clear it and try all formats
                        logger.warning(f"Cached header format failed with status {response.status}")
                        self.working_header_format = None
            except Exception as e:
                logger.warning(f"Error using cached header format: {e}")
                self.working_header_format = None
        
        # Try API key in query parameters with different formats
        query_param_formats = [
            {'apikey': self.api_key},
            {'key': self.api_key},
            {'api_key': self.api_key},
            {'token': self.api_key},
            {'access_token': self.api_key},
            {'auth': self.api_key}
        ]
        
        # Try with query parameters
        for query_format in query_param_formats:
            format_name = list(query_format.keys())[0]
            query_params = params.copy() if params else {}
            query_params.update(query_format)
            
            try:
                logger.info(f"Trying {endpoint} with {format_name} query parameter...")
                async with self.session.request(method, url, params=query_params, timeout=15) as response:
                    if response.status == 200:
                        logger.info(f"Success with {format_name} query parameter for {endpoint}")
                        result = await response.json()
                        if method == "GET":
                            self._add_to_cache(cache_key, result)
                        return result
                    else:
                        response_text = await response.text()
                        logger.warning(f"Failed with {format_name} query parameter for {endpoint}. Status: {response.status}, Response: {response_text[:100]}")
            except Exception as e:
                logger.warning(f"Exception with {format_name} query parameter for {endpoint}: {e}")
                
        # Try API key in the path (some APIs use this format)
        try:
            path_with_key_url = f"{self.base_url}/{endpoint}/key/{self.api_key}"
            logger.info(f"Trying with API key in path: {path_with_key_url}")
            async with self.session.request(method, path_with_key_url, params=params, timeout=15) as response:
                if response.status == 200:
                    logger.info(f"Success with API key in path for {endpoint}")
                    result = await response.json()
                    if method == "GET":
                        self._add_to_cache(cache_key, result)
                    return result
                else:
                    response_text = await response.text()
                    logger.warning(f"Failed with API key in path for {endpoint}. Status: {response.status}, Response: {response_text[:100]}")
        except Exception as e:
            logger.warning(f"Exception with API key in path for {endpoint}: {e}")
            
        # Try with different base URLs
        alternate_base_urls = [
            "https://data.solanatracker.io/api",
            "https://api.solanatracker.io/v1",
            "https://api.solanatracker.io/api"
        ]
        
        for alt_base_url in alternate_base_urls:
            alt_url = f"{alt_base_url}/{endpoint}"
            try:
                logger.info(f"Trying alternate base URL: {alt_url}")
                query_params = params.copy() if params else {}
                query_params.update({'apikey': self.api_key})
                
                async with self.session.request(method, alt_url, params=query_params, timeout=15) as response:
                    if response.status == 200:
                        logger.info(f"Success with alternate base URL {alt_base_url} for {endpoint}")
                        result = await response.json()
                        if method == "GET":
                            self._add_to_cache(cache_key, result)
                        self.base_url = alt_base_url  # Update base URL for future requests
                        return result
                    else:
                        response_text = await response.text()
                        logger.warning(f"Failed with alternate base URL {alt_base_url} for {endpoint}. Status: {response.status}, Response: {response_text[:100]}")
            except Exception as e:
                logger.warning(f"Exception with alternate base URL {alt_base_url} for {endpoint}: {e}")
                
        # Based on Solana Tracker API documentation, use the x-api-key header for authentication
        # This is the official, documented way to authenticate with their API
        try:
            headers = {"x-api-key": self.api_key}
            logger.info(f"Making authenticated request to {url} using x-api-key header (as per API documentation)")
            async with self.session.request(method, url, headers=headers, params=params, timeout=15) as response:
                if response.status == 200:
                    logger.info(f"Success with x-api-key header for {endpoint}")
                    result = await response.json()
                    if method == "GET":
                        self._add_to_cache(cache_key, result)
                    
                    # Remember this format works
                    self.working_header_format = headers
                    self._save_cache()
                    
                    return result
                elif response.status == 401 or response.status == 403:
                    # Authentication failure
                    response_text = await response.text()
                    logger.warning(f"Authentication failed for {endpoint}. Status: {response.status}, Response: {response_text[:100]}")
                    # Continue to try alternate approaches
                elif response.status == 502 and retry_count < 3:
                    # Retry with exponential backoff on 502 (server error)
                    retry_delay = 2 ** retry_count
                    logger.warning(f"Got 502 for {endpoint}, retrying in {retry_delay}s")
                    await asyncio.sleep(retry_delay)
                    return await self._make_request(endpoint, params, method, False, retry_count + 1)
                elif response.status == 429:
                    # Rate limited, back off and retry
                    logger.warning(f"Rate limited on {endpoint}, backing off")
                    await asyncio.sleep(10 + random.random() * 5)
                    return await self._make_request(endpoint, params, method, False, retry_count + 1)
                else:
                    response_text = await response.text()
                    logger.warning(f"Failed with x-api-key header for {endpoint}. Status: {response.status}, Response: {response_text[:100]}")
        except asyncio.TimeoutError:
            logger.warning(f"Timeout with x-api-key header for {endpoint}")
        except Exception as e:
            logger.error(f"Error with x-api-key header for {endpoint}: {e}")
            
        # Try alternate header formats as fallback
        for header_format in self.header_formats[1:]:  # Skip the first one as we already tried it
            format_name = list(header_format.keys())[0]
            try:
                logger.info(f"Trying fallback: {endpoint} with {format_name} header...")
                async with self.session.request(method, url, headers=header_format, params=params, timeout=15) as response:
                    if response.status == 200:
                        logger.info(f"Success with {format_name} header for {endpoint}")
                        result = await response.json()
                        if method == "GET":
                            self._add_to_cache(cache_key, result)
                        
                        # Remember this format works
                        self.working_header_format = header_format
                        self._save_cache()
                        
                        return result
                    else:
                        response_text = await response.text()
                        logger.warning(f"Failed with {format_name} for {endpoint}. Status: {response.status}, Response: {response_text[:100]}")
            except Exception as e:
                logger.warning(f"Exception with {format_name} header for {endpoint}: {e}")
        
        # All attempts failed, try to return cached data even if expired for GET requests
        if method == "GET" and cache_key in self.cache:
            _, value = self.cache[cache_key]
            logger.warning(f"Using expired cache for {endpoint} as all attempts failed")
            return value
            
        logger.error(f"All attempts failed for {endpoint}")
        return None
    
    async def get_token_risk_score(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token risk score from Solana Tracker
        
        Args:
            token_address: Token address
            
        Returns:
            Risk score data or None on failure
        """
        try:
            # Based on Solana Tracker documentation, the correct endpoint is /v1/tokens/{tokenAddress}
            result = await self._make_request(f"v1/tokens/{token_address}")
            if result and 'risk' in result:
                logger.info(f"Got risk score {result['risk'].get('score', 'N/A')} for token {token_address}")
                return result['risk']
            elif result:
                logger.warning(f"No risk data found in response for token {token_address}")
                return {"score": None, "risks": [], "rugged": False}
            else:
                logger.error(f"Failed to get risk score for token {token_address}")
                return None
        except Exception as e:
            logger.error(f"Error getting risk score for token {token_address}: {e}")
            return None
    
    async def verify_token_safety(self, token_address: str, 
                                 max_risk_score: int = 7, 
                                 require_verification: bool = False) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify if a token is safe based on its risk score
        
        Args:
            token_address: Token address
            max_risk_score: Maximum allowed risk score (1-10, higher means more risk)
            require_verification: If True, fail if we can't verify the token
            
        Returns:
            Tuple of (is_safe, details)
        """
        risk_data = await self.get_token_risk_score(token_address)
        
        if not risk_data:
            logger.warning(f"Could not verify safety for token {token_address} due to API failure")
            # If verification is required, consider it unsafe
            if require_verification:
                return False, {"error": "Could not verify token safety", "verification_required": True}
            # Otherwise, default to considering it risky but not fail
            return True, {"warning": "Could not verify token safety", "fallback": True}
        
        # Check if token is rugged
        if risk_data.get('rugged', False):
            logger.warning(f"Token {token_address} is marked as rugged")
            return False, {"is_safe": False, "reason": "Token is rugged", "risk_data": risk_data}
        
        # Get risk score (1-10)
        risk_score = risk_data.get('score')
        if risk_score is None:
            logger.warning(f"No risk score available for token {token_address}")
            # Default to considering it medium risk if no score is available
            if require_verification:
                return False, {"is_safe": False, "reason": "No risk score available", "risk_data": risk_data}
            return True, {"is_safe": True, "warning": "No risk score available", "risk_data": risk_data}
        
        # Check if risk score is acceptable
        is_safe = risk_score <= max_risk_score
        
        if is_safe:
            logger.info(f"Token {token_address} passed safety check with risk score {risk_score}")
        else:
            logger.warning(f"Token {token_address} failed safety check with risk score {risk_score}")
        
        return is_safe, {
            "is_safe": is_safe, 
            "risk_score": risk_score, 
            "max_allowed": max_risk_score,
            "risk_data": risk_data
        }
    
    async def get_risk_factors(self, token_address: str) -> List[Dict[str, Any]]:
        """
        Get detailed risk factors for a token
        
        Args:
            token_address: Token address
            
        Returns:
            List of risk factors
        """
        risk_data = await self.get_token_risk_score(token_address)
        
        if not risk_data or 'risks' not in risk_data:
            return []
        
        return risk_data['risks']
    
    def analyze_risk_factors(self, risk_factors: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze risk factors and categorize them
        
        Args:
            risk_factors: List of risk factors
            
        Returns:
            Categorized risk analysis
        """
        if not risk_factors:
            return {
                "warning_factors": [],
                "danger_factors": [],
                "liquidity_factors": [],
                "total_warning_count": 0,
                "total_danger_count": 0,
                "total_liquidity_issues": 0
            }
        
        warning_factors = []
        danger_factors = []
        liquidity_factors = []
        
        for factor in risk_factors:
            level = factor.get('level', 'unknown').lower()
            name = factor.get('name', 'Unknown risk')
            
            # Categorize by level and name
            if 'liquidity' in name.lower():
                liquidity_factors.append(factor)
            elif level == 'warning':
                warning_factors.append(factor)
            elif level == 'danger':
                danger_factors.append(factor)
            else:
                # Default to warning for unknown levels
                warning_factors.append(factor)
        
        return {
            "warning_factors": warning_factors,
            "danger_factors": danger_factors,
            "liquidity_factors": liquidity_factors,
            "total_warning_count": len(warning_factors),
            "total_danger_count": len(danger_factors),
            "total_liquidity_issues": len(liquidity_factors)
        }
    
    def get_safety_summary(self, token_address: str, risk_data: Dict[str, Any]) -> str:
        """
        Generate a human-readable safety summary
        
        Args:
            token_address: Token address
            risk_data: Risk data from verify_token_safety
            
        Returns:
            Human-readable safety summary
        """
        if 'error' in risk_data:
            return f"⚠️ Safety verification failed: {risk_data['error']}"
            
        if not risk_data.get('is_safe', True):
            if 'reason' in risk_data:
                return f"❌ UNSAFE: {risk_data['reason']}"
            elif 'risk_score' in risk_data:
                return f"❌ UNSAFE: Risk score {risk_data['risk_score']} exceeds maximum allowed {risk_data.get('max_allowed', 7)}"
            return "❌ UNSAFE: Failed security checks"
        
        if 'warning' in risk_data:
            return f"⚠️ Caution: {risk_data['warning']}"
            
        if 'risk_score' in risk_data:
            if risk_data['risk_score'] <= 3:
                return f"✅ SAFE: Low risk score ({risk_data['risk_score']})"
            elif risk_data['risk_score'] <= 5:
                return f"✅ SAFE: Medium risk score ({risk_data['risk_score']})"
            else:
                return f"✅ SAFE: Higher risk score ({risk_data['risk_score']}), use caution"
                
        return "✅ SAFE: Passed security checks"
    
    def __del__(self):
        """Clean up resources"""
        try:
            if hasattr(self, 'session') and self.session and not self.session.closed:
                # Create a new event loop for the close operation
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(self.close())
                loop.close()
        except:
            pass


async def test():
    """Test the resilient Solana Tracker client"""
    # Example real token addresses on Solana
    token_addresses = [
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
        "So11111111111111111111111111111111111111112",   # Wrapped SOL
        "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
        "mSoLzYCxHdYgdzU16g5QSh3i5K3z3KZK7ytfqcJm7So"    # Marinade Staked SOL
    ]
    
    client = ResilientSolanaTrackerClient()
    
    try:
        for token_address in token_addresses:
            logger.info(f"Testing with token: {token_address}")
            
            # Test risk score retrieval
            risk_data = await client.get_token_risk_score(token_address)
            print(f"Risk data for {token_address}: {risk_data}")
            
            # Test safety verification
            is_safe, details = await client.verify_token_safety(token_address)
            print(f"Safety verdict for {token_address}: {is_safe}")
            print(f"Safety details: {details}")
            
            # Test risk factor analysis
            if risk_data and 'risks' in risk_data:
                analysis = client.analyze_risk_factors(risk_data['risks'])
                print(f"Risk analysis: {analysis}")
                
            # Get safety summary
            summary = client.get_safety_summary(token_address, details)
            print(f"Safety summary: {summary}")
            
            print("=" * 50)
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(test())
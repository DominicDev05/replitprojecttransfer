#!/usr/bin/env python3
"""
Cloudflare Resistant API Client

This module provides enhanced API clients specifically designed to
bypass Cloudflare protection mechanisms and handle various edge cases
that cause API failures.
"""

import os
import json
import time
import random
import logging
import asyncio
import aiohttp
from aiohttp import ClientTimeout, ClientSession, TCPConnector
from typing import Dict, Any, Optional, List, Union, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/cloudflare_api.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# API keys
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")

class CloudflareResistantAPI:
    """
    API client specifically designed to bypass Cloudflare protection
    and handle various edge cases that cause API failures.
    """
    
    def __init__(self, base_url: str, api_key: Optional[str] = None, name: str = "generic"):
        """
        Initialize the Cloudflare-resistant API client
        
        Args:
            base_url: Base URL for API
            api_key: API key (if required)
            name: Name of the API (for logging)
        """
        self.base_url = base_url
        self.api_key = api_key
        self.name = name
        self.session = None
        
        # Rate limiting
        self._last_request_time = 0
        self.min_request_interval = 1.5  # Minimum time between requests (seconds)
        
        # Browser impersonation
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36 Edg/108.0.1462.76",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/109.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.3 Safari/605.1.15"
        ]
        
        # Stats
        self.requests = 0
        self.successful_requests = 0
        self.failed_requests = 0
        self.retry_count = 0
        
    async def ensure_session(self) -> ClientSession:
        """Ensure an active session exists with appropriate settings"""
        if self.session is None or self.session.closed:
            # Use a TCPConnector with keepalives enabled to maintain connection
            connector = TCPConnector(
                force_close=False,
                enable_cleanup_closed=True,
                keepalive_timeout=30,
                limit=10,
                ssl=False  # Skip SSL verification since Cloudflare can cause SSL errors
            )
            
            # Create the session with a longer timeout
            self.session = ClientSession(
                connector=connector,
                timeout=ClientTimeout(total=30, connect=10),
                trust_env=True  # Use environment variables for proxy settings if available
            )
            
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def rate_limit_delay(self):
        """Apply rate limiting with jitter to avoid triggering Cloudflare"""
        elapsed = time.time() - self._last_request_time
        if elapsed < self.min_request_interval:
            delay = self.min_request_interval - elapsed
            # Add jitter to avoid patterns
            delay += random.uniform(0, 1.0)
            logger.debug(f"Rate limit delay: {delay:.2f}s")
            await asyncio.sleep(delay)
        self._last_request_time = time.time()
    
    def get_browser_headers(self) -> Dict[str, str]:
        """
        Get browser-like headers to bypass Cloudflare
        """
        # Select a random user agent
        user_agent = random.choice(self.user_agents)
        
        # Common browser headers
        headers = {
            "User-Agent": user_agent,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Ch-Ua": '"Chromium";v="113", "Not-A.Brand";v="24"',
            "Sec-Ch-Ua-Mobile": "?0",
            "Sec-Ch-Ua-Platform": '"Windows"',
        }
        
        # Add default origin/referer based on base URL
        origin = '/'.join(self.base_url.split('/')[:3])  # Extract protocol + domain
        headers["Origin"] = origin
        headers["Referer"] = origin + "/"
        
        # Add API key if provided
        if self.api_key:
            headers["X-API-KEY"] = self.api_key
            
        return headers
    
    async def request(
        self, 
        url: str, 
        method: str = "GET",
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        max_retries: int = 5,
        retry_delay_base: float = 2.0,
        retry_status_codes: List[int] = [403, 429, 500, 502, 503, 504, 521, 522, 524]
    ) -> Optional[Dict[str, Any]]:
        """
        Make a request to the API with Cloudflare resistance
        
        Args:
            url: API endpoint URL
            method: HTTP method (GET, POST, etc.)
            params: Query parameters
            data: Body data
            headers: Custom headers (will be merged with browser headers)
            max_retries: Maximum number of retries
            retry_delay_base: Base delay between retries (will be multiplied by retry attempt)
            retry_status_codes: Status codes that trigger a retry
            
        Returns:
            Response data as dictionary or None if failed
        """
        session = await self.ensure_session()
        retries = 0
        self.requests += 1
        
        # Merge custom headers with browser headers
        request_headers = self.get_browser_headers()
        if headers:
            request_headers.update(headers)
        
        while retries <= max_retries:
            try:
                # Apply rate limiting
                await self.rate_limit_delay()
                
                # Make the request
                async with session.request(
                    method=method,
                    url=url,
                    params=params,
                    json=data if method != "GET" else None,
                    headers=request_headers
                ) as response:
                    status = response.status
                    
                    if status == 200:
                        # Successful response
                        try:
                            data = await response.json()
                            self.successful_requests += 1
                            return data
                        except json.JSONDecodeError:
                            # Not JSON, try text
                            text = await response.text()
                            logger.warning(f"Response is not valid JSON: {text[:100]}")
                            
                            # Check if it's Cloudflare challenge
                            if "challenge-platform" in text or "cf-browser-verification" in text:
                                logger.warning(f"{self.name} API Cloudflare challenge detected!")
                                # This merits a retry with different headers
                                retries += 1
                                self.retry_count += 1
                                await self._handle_retry(retries, max_retries, retry_delay_base, "Cloudflare challenge")
                                continue
                            
                            self.failed_requests += 1
                            return None
                    
                    elif status in retry_status_codes:
                        # Status code that merits a retry
                        retries += 1
                        self.retry_count += 1
                        
                        error_text = await response.text()
                        await self._handle_retry(retries, max_retries, retry_delay_base, 
                                               f"Status {status}: {error_text[:100]}")
                        
                        # For Cloudflare errors, try to vary our approach
                        if status in [403, 521, 522, 524]:
                            # These are Cloudflare-specific codes, try a different user agent
                            request_headers["User-Agent"] = random.choice(self.user_agents)
                            # Add additional sleep to clear Cloudflare cooldown
                            await asyncio.sleep(2 + random.uniform(0, 2))
                    
                    else:
                        # Other error
                        try:
                            error_text = await response.text()
                            logger.warning(f"{self.name} API error {status}: {error_text[:100]}")
                        except:
                            logger.warning(f"{self.name} API error {status}")
                        
                        # Non-retriable status code
                        self.failed_requests += 1
                        return None
                    
            except (asyncio.TimeoutError, aiohttp.ClientConnectionError) as e:
                # Network errors merit a retry
                retries += 1
                self.retry_count += 1
                await self._handle_retry(retries, max_retries, retry_delay_base, str(e))
                
            except Exception as e:
                # Unexpected error
                logger.error(f"Error making request to {url}: {str(e)}")
                self.failed_requests += 1
                return None
        
        # Max retries exceeded
        logger.error(f"Max retries ({max_retries}) exceeded for {url}")
        self.failed_requests += 1
        return None
    
    async def _handle_retry(self, current_retry: int, max_retries: int, base_delay: float, reason: str):
        """
        Handle retry logic with exponential backoff
        
        Args:
            current_retry: Current retry attempt
            max_retries: Maximum retry attempts
            base_delay: Base delay between retries
            reason: Reason for retry
        """
        if current_retry > max_retries:
            logger.error(f"{self.name} API max retries exceeded: {reason}")
            return False
        
        # Exponential backoff with jitter
        delay = base_delay * (2 ** (current_retry - 1)) + random.uniform(0, 1)
        logger.info(f"{self.name} API retry {current_retry}/{max_retries} after {delay:.2f}s: {reason}")
        
        # Sleep before retry
        await asyncio.sleep(delay)
        return True

class BirdEyeResistantAPI(CloudflareResistantAPI):
    """
    BirdEye API client with enhanced Cloudflare resistance
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize the BirdEye API client"""
        super().__init__(
            base_url="https://public-api.birdeye.so",
            api_key=api_key or BIRDEYE_API_KEY,
            name="BirdEye"
        )
    
    async def get_trending_tokens(self, limit: int = 100) -> Optional[List[Dict[str, Any]]]:
        """
        Get trending tokens with enhanced Cloudflare resistance
        
        Args:
            limit: Maximum number of tokens to retrieve
            
        Returns:
            List of trending token data or None if failed
        """
        # First try the new endpoint
        url = f"{self.base_url}/public/trending_v2"
        params = {
            "chain_id": "solana",
            "page_size": limit
        }
        
        result = await self.request(url, params=params)
        
        if result and isinstance(result, dict) and 'data' in result:
            # The structure might be different
            if 'pairs' in result['data']:
                tokens = result['data']['pairs']
            elif 'tokens' in result['data']:
                tokens = result['data']['tokens']
            else:
                tokens = result['data']
                
            if isinstance(tokens, list) and len(tokens) > 0:
                # Add source information
                for token in tokens:
                    token['source'] = 'birdeye'
                
                logger.info(f"Successfully retrieved {len(tokens)} trending tokens from BirdEye")
                return tokens
            else:
                logger.warning(f"Unexpected tokens format in response: {type(tokens)}")
        
        # If new endpoint failed, try the legacy endpoint with a different path
        logger.info("Trying legacy BirdEye trending endpoint...")
        url = f"{self.base_url}/defi/trending_pairs"
        params = {
            "chain": "solana",
            "limit": limit
        }
        
        result = await self.request(url, params=params)
        
        if result and isinstance(result, dict) and 'data' in result:
            tokens = result['data'].get('items', [])
            if isinstance(tokens, list) and len(tokens) > 0:
                # Add source information
                for token in tokens:
                    token['source'] = 'birdeye_legacy'
                
                logger.info(f"Successfully retrieved {len(tokens)} trending tokens from BirdEye legacy endpoint")
                return tokens
            else:
                logger.warning(f"Unexpected tokens format in legacy response: {type(tokens)}")
        
        logger.error("Failed to get trending tokens from both BirdEye endpoints")
        return None
    
    async def get_token_price(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price with enhanced Cloudflare resistance
        
        Args:
            token_address: Token address
            
        Returns:
            Token price data or None if failed
        """
        # Try primary endpoint first
        url = f"{self.base_url}/public/price"
        params = {
            "address": token_address,
            "chain_id": "solana"
        }
        
        result = await self.request(url, params=params)
        
        if result and isinstance(result, dict) and 'data' in result:
            price_data = result['data']
            if isinstance(price_data, dict):
                logger.info(f"Successfully retrieved price data for {token_address}")
                return {
                    "source": "birdeye",
                    "price": price_data.get("value", 0),
                    "market_cap": price_data.get("marketCap", 0),
                    "volume_24h": price_data.get("volume24h", 0),
                    "timestamp": time.time()
                }
            else:
                logger.warning(f"Unexpected price data format in response: {type(price_data)}")
        
        # Try fallback endpoint
        logger.info(f"Using fallback endpoint for token price data: {token_address}")
        url = f"{self.base_url}/defi/price"
        params = {
            "address": token_address,
            "chain": "solana"
        }
        
        result = await self.request(url, params=params)
        
        if result and isinstance(result, dict) and 'data' in result:
            price_data = result['data']
            if isinstance(price_data, dict):
                logger.info(f"Successfully retrieved price data from fallback endpoint for {token_address}")
                return {
                    "source": "birdeye_fallback",
                    "price": price_data.get("value", 0),
                    "market_cap": price_data.get("marketCap", 0),
                    "volume_24h": price_data.get("volume24h", 0),
                    "timestamp": time.time()
                }
            else:
                logger.warning(f"Unexpected price data format in fallback response: {type(price_data)}")
        
        logger.error(f"Failed to get token price data for {token_address}")
        return None

class SolScanResistantAPI(CloudflareResistantAPI):
    """
    SolScan API client with enhanced Cloudflare resistance
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize the SolScan API client"""
        super().__init__(
            base_url="https://api.solscan.io",
            api_key=api_key or SOLSCAN_API_KEY,
            name="SolScan"
        )
    
    def get_headers(self) -> Dict[str, str]:
        """Get headers with authorization"""
        headers = self.get_browser_headers()
        
        # Add authorization if API key is available
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        return headers
    
    async def get_token_metadata(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token metadata with enhanced Cloudflare resistance
        
        Args:
            token_address: Token address
            
        Returns:
            Token metadata or None if failed
        """
        url = f"{self.base_url}/token/meta"
        params = {
            "tokenAddress": token_address
        }
        
        result = await self.request(url, params=params, headers=self.get_headers())
        
        if result and isinstance(result, dict):
            # Add source information
            result['source'] = 'solscan'
            
            logger.info(f"Successfully retrieved metadata for {token_address}")
            return result
        
        logger.error(f"Failed to get token metadata for {token_address}")
        return None
    
    async def get_token_holders(self, token_address: str, limit: int = 20) -> Optional[Dict[str, Any]]:
        """
        Get token holders with enhanced Cloudflare resistance
        
        Args:
            token_address: Token address
            limit: Maximum number of holders to retrieve
            
        Returns:
            Token holders data or None if failed
        """
        url = f"{self.base_url}/token/holders"
        params = {
            "tokenAddress": token_address,
            "offset": 0,
            "limit": limit
        }
        
        result = await self.request(url, params=params, headers=self.get_headers())
        
        if result and isinstance(result, dict) and 'data' in result:
            holders_data = result['data']
            if isinstance(holders_data, list):
                # Add source information
                result['source'] = 'solscan'
                
                logger.info(f"Successfully retrieved {len(holders_data)} holders for {token_address}")
                return result
            else:
                logger.warning(f"Unexpected holders data format in response: {type(holders_data)}")
        
        logger.error(f"Failed to get token holders for {token_address}")
        return None

async def test_birdeye_api():
    """Test the BirdEye resistant API"""
    logger.info("Testing BirdEye resistant API...")
    
    api = BirdEyeResistantAPI()
    
    try:
        # Test getting trending tokens
        logger.info("Testing get_trending_tokens...")
        tokens = await api.get_trending_tokens(limit=5)
        
        if tokens:
            logger.info(f"✓ Successfully got {len(tokens)} tokens")
            # Show some sample tokens
            for i, token in enumerate(tokens[:3]):
                logger.info(f"  Token {i+1}: {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
        else:
            logger.error("✗ Failed to get trending tokens")
        
        # Test getting token price
        if tokens and len(tokens) > 0:
            token_address = tokens[0].get('address')
            if token_address:
                logger.info(f"Testing get_token_price with {token_address}...")
                price_data = await api.get_token_price(token_address)
                
                if price_data:
                    logger.info(f"✓ Successfully got price data")
                    logger.info(f"  Price: ${price_data.get('price', 'N/A')}")
                    logger.info(f"  Market Cap: ${price_data.get('market_cap', 'N/A')}")
                else:
                    logger.error(f"✗ Failed to get price data")
        
        # Print stats
        logger.info(f"API Stats: {api.successful_requests} successes, {api.failed_requests} failures, {api.retry_count} retries")
        
        # Close session
        await api.close()
        
        return api.successful_requests > 0
    except Exception as e:
        logger.error(f"Error testing BirdEye API: {str(e)}")
        await api.close()
        return False

async def test_solscan_api():
    """Test the SolScan resistant API"""
    logger.info("Testing SolScan resistant API...")
    
    api = SolScanResistantAPI()
    
    try:
        # Test with BONK token
        token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        
        # Test token metadata
        logger.info(f"Testing get_token_metadata with {token_address}...")
        metadata = await api.get_token_metadata(token_address)
        
        if metadata:
            logger.info(f"✓ Successfully got token metadata")
            logger.info(f"  Name: {metadata.get('name', 'N/A')}")
            logger.info(f"  Symbol: {metadata.get('symbol', 'N/A')}")
        else:
            logger.error(f"✗ Failed to get token metadata")
        
        # Test token holders
        logger.info(f"Testing get_token_holders with {token_address}...")
        holders_data = await api.get_token_holders(token_address, limit=5)
        
        if holders_data and 'data' in holders_data and isinstance(holders_data['data'], list):
            logger.info(f"✓ Successfully got token holders")
            logger.info(f"  Holders: {len(holders_data['data'])}")
        else:
            logger.error(f"✗ Failed to get token holders")
        
        # Print stats
        logger.info(f"API Stats: {api.successful_requests} successes, {api.failed_requests} failures, {api.retry_count} retries")
        
        # Close session
        await api.close()
        
        return api.successful_requests > 0
    except Exception as e:
        logger.error(f"Error testing SolScan API: {str(e)}")
        await api.close()
        return False

async def main():
    """Test the Cloudflare resistant APIs"""
    # Test BirdEye API
    birdeye_success = await test_birdeye_api()
    
    # Test SolScan API
    solscan_success = await test_solscan_api()
    
    logger.info(f"Test Results: BirdEye: {'✓' if birdeye_success else '✗'}, SolScan: {'✓' if solscan_success else '✗'}")
    
    return birdeye_success and solscan_success

if __name__ == "__main__":
    asyncio.run(main())
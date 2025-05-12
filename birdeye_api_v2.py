#!/usr/bin/env python3
"""
BirdEye API v2 Integration

This module provides access to the latest BirdEye API v2 endpoints
based on the current API documentation. All previous endpoints
have been replaced with these new ones.
"""

import os
import json
import time
import random
import logging
import asyncio
import aiohttp
from aiohttp import ClientTimeout, ClientSession
from typing import Dict, Any, Optional, List, Union

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# BirdEye API configuration based on updated documentation
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
BIRDEYE_BASE_URL = "https://api.birdeye.com"  # Updated API base URL

# Endpoints based on current v2 API
TOKEN_PRICE_ENDPOINT = f"{BIRDEYE_BASE_URL}/v2/market/token/price"
NEW_TOKENS_ENDPOINT = f"{BIRDEYE_BASE_URL}/v2/token/solana/new"
TRENDING_ENDPOINT = f"{BIRDEYE_BASE_URL}/v2/markets/trending"
TOKEN_INFO_ENDPOINT = f"{BIRDEYE_BASE_URL}/v2/token/solana/info"


class BirdEyeAPIv2:
    """BirdEye API v2 client with improved reliability"""
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize the BirdEye API client"""
        self.api_key = api_key or BIRDEYE_API_KEY
        self.session = None
        self._last_request_time = 0
        self.min_request_interval = 1.0  # Minimum time between requests in seconds
        self.success_count = 0
        self.error_count = 0
        self.retry_count = 0
        
    async def ensure_session(self) -> ClientSession:
        """Ensure an active session exists"""
        if self.session is None or self.session.closed:
            # Initialize session with more browser-like defaults
            timeout = ClientTimeout(total=30)
            self.session = ClientSession(timeout=timeout)
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    def get_headers(self) -> Dict[str, str]:
        """
        Get headers for BirdEye API requests
        """
        headers = {
            # Use X-API-KEY as per documentation
            "X-API-KEY": self.api_key,
            # Browser-like headers to prevent 403 errors
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Origin": "https://birdeye.so",
            "Referer": "https://birdeye.so/",
            "Sec-Fetch-Dest": "empty", 
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "cross-site",
            "DNT": "1",
            "Connection": "keep-alive"
        }
        return headers
    
    async def rate_limit_delay(self):
        """
        Implement rate limiting to avoid 429 errors
        """
        elapsed = time.time() - self._last_request_time
        if elapsed < self.min_request_interval:
            delay = self.min_request_interval - elapsed
            # Add jitter to avoid thundering herd problem
            delay += random.uniform(0, 0.5)
            logger.debug(f"Rate limit delay: {delay:.2f}s")
            await asyncio.sleep(delay)
        self._last_request_time = time.time()
    
    async def request(
        self, 
        url: str, 
        params: Optional[Dict[str, Any]] = None,
        max_retries: int = 3,
        retry_delay: float = 2.0
    ) -> Optional[Dict[str, Any]]:
        """
        Make a request to the BirdEye API with retry logic
        
        Args:
            url: API endpoint URL
            params: Query parameters
            max_retries: Maximum number of retries
            retry_delay: Delay between retries in seconds
            
        Returns:
            Response data as dictionary or None if failed
        """
        session = await self.ensure_session()
        retries = 0
        
        while retries <= max_retries:
            try:
                # Apply rate limiting
                await self.rate_limit_delay()
                
                # Make the request with proper headers
                headers = self.get_headers()
                
                async with session.get(url, params=params, headers=headers, allow_redirects=True) as response:
                    status = response.status
                    
                    # Log the request details for debugging
                    logger.debug(f"Request URL: {url}")
                    logger.debug(f"Request params: {params}")
                    logger.debug(f"Response status: {status}")
                    
                    if status == 200:
                        # Successful response
                        try:
                            data = await response.json()
                            self.success_count += 1
                            return data
                        except aiohttp.ContentTypeError as e:
                            # Handle non-JSON responses
                            text = await response.text()
                            logger.error(f"Failed to parse JSON: {str(e)}. Response: {text[:100]}")
                            retries += 1
                            if retries > max_retries:
                                self.error_count += 1
                                return None
                            await asyncio.sleep(retry_delay)
                    elif status in [301, 302, 307, 308]:
                        # Handle redirects manually if needed
                        redirect_url = response.headers.get('Location')
                        logger.info(f"Redirected to: {redirect_url}")
                        url = redirect_url
                        retries += 1
                        if retries > max_retries:
                            self.error_count += 1
                            return None
                        await asyncio.sleep(0.5)  # Short delay before following redirect
                    elif status == 429:
                        # Rate limited - exponential backoff
                        logger.warning(f"Rate limited (429). Retrying after delay.")
                        retries += 1
                        self.retry_count += 1
                        if retries > max_retries:
                            logger.error(f"Max retries exceeded for {url}")
                            self.error_count += 1
                            return None
                        
                        # Exponential backoff with jitter
                        sleep_time = retry_delay * (2 ** retries) + random.uniform(0, 1)
                        logger.info(f"Retry {retries}/{max_retries} after {sleep_time:.2f}s")
                        await asyncio.sleep(sleep_time)
                    else:
                        # Other errors
                        try:
                            error_text = await response.text()
                            logger.warning(f"API error {status}: {error_text[:200]}")
                        except:
                            logger.warning(f"API error {status}")
                        
                        retries += 1
                        self.retry_count += 1
                        if retries > max_retries:
                            logger.error(f"Max retries exceeded for {url}")
                            self.error_count += 1
                            return None
                        
                        # Retry with backoff
                        sleep_time = retry_delay + random.uniform(0, 1)
                        logger.info(f"Retry {retries}/{max_retries} after {sleep_time:.2f}s")
                        await asyncio.sleep(sleep_time)
                
            except asyncio.TimeoutError:
                logger.warning(f"Request timeout for {url}")
                retries += 1
                self.retry_count += 1
                if retries > max_retries:
                    logger.error(f"Max retries exceeded for {url}")
                    self.error_count += 1
                    return None
                
                # Retry with backoff
                sleep_time = retry_delay + random.uniform(0, 1)
                logger.info(f"Retry {retries}/{max_retries} after {sleep_time:.2f}s")
                await asyncio.sleep(sleep_time)
                
            except Exception as e:
                logger.error(f"Error making request to {url}: {str(e)}")
                retries += 1
                self.retry_count += 1
                if retries > max_retries:
                    logger.error(f"Max retries exceeded for {url}")
                    self.error_count += 1
                    return None
                
                # Retry with backoff
                sleep_time = retry_delay + random.uniform(0, 1)
                logger.info(f"Retry {retries}/{max_retries} after {sleep_time:.2f}s")
                await asyncio.sleep(sleep_time)
        
        return None
    
    async def get_new_tokens(self, limit: int = 100) -> Optional[List[Dict[str, Any]]]:
        """
        Get new tokens from BirdEye
        
        Args:
            limit: Maximum number of tokens to retrieve
            
        Returns:
            List of new token data or None if failed
        """
        params = {
            "limit": limit
        }
        
        result = await self.request(NEW_TOKENS_ENDPOINT, params)
        
        if result and isinstance(result, dict) and 'data' in result:
            tokens = result['data']
            if isinstance(tokens, list):
                logger.info(f"Successfully retrieved {len(tokens)} new tokens from BirdEye")
                return tokens
            else:
                logger.error(f"Unexpected tokens format in response: {type(tokens)}")
        
        return None
    
    async def get_trending_tokens(self, limit: int = 100) -> Optional[List[Dict[str, Any]]]:
        """
        Get trending tokens from BirdEye
        
        Args:
            limit: Maximum number of tokens to retrieve
            
        Returns:
            List of trending token data or None if failed
        """
        params = {
            "chain": "solana",
            "limit": limit
        }
        
        result = await self.request(TRENDING_ENDPOINT, params)
        
        if result and isinstance(result, dict) and 'data' in result:
            # The structure might be different for trending tokens
            if 'markets' in result['data']:
                tokens = result['data']['markets']
            else:
                tokens = result['data']
                
            if isinstance(tokens, list):
                logger.info(f"Successfully retrieved {len(tokens)} trending tokens from BirdEye")
                return tokens
            else:
                logger.error(f"Unexpected tokens format in response: {type(tokens)}")
        
        return None
    
    async def get_token_price(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price information from BirdEye
        
        Args:
            token_address: Token address
            
        Returns:
            Token price data or None if failed
        """
        params = {
            "address": token_address,
            "chain": "solana"
        }
        
        result = await self.request(TOKEN_PRICE_ENDPOINT, params)
        
        if result and isinstance(result, dict) and 'data' in result:
            price_data = result['data']
            if isinstance(price_data, dict):
                logger.info(f"Successfully retrieved price data for {token_address}")
                return price_data
            else:
                logger.warning(f"Unexpected price data format in response: {type(price_data)}")
        
        return None
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information from BirdEye
        
        Args:
            token_address: Token address
            
        Returns:
            Token info or None if failed
        """
        params = {
            "address": token_address
        }
        
        result = await self.request(TOKEN_INFO_ENDPOINT, params)
        
        if result and isinstance(result, dict) and 'data' in result:
            token_info = result['data']
            if isinstance(token_info, dict):
                logger.info(f"Successfully retrieved token info for {token_address}")
                return token_info
            else:
                logger.warning(f"Unexpected token info format in response: {type(token_info)}")
        
        return None

async def test_birdeye_api():
    """Test the BirdEye API v2"""
    logger.info("Testing BirdEye API v2...")
    
    # Check if API key is available
    if not BIRDEYE_API_KEY:
        logger.error("BirdEye API key not found. Please set the BIRDEYE_API_KEY environment variable.")
        return False
    
    api = BirdEyeAPIv2()
    
    try:
        # Test getting new tokens
        logger.info("Testing get_new_tokens...")
        tokens = await api.get_new_tokens(limit=5)
        if tokens:
            logger.info(f"✓ Successfully got {len(tokens)} new tokens")
            # Show some sample tokens
            for i, token in enumerate(tokens[:3]):
                logger.info(f"  Token {i+1}: {token.get('symbol', 'Unknown')} - {token.get('address', 'Unknown')}")
        else:
            logger.error("✗ Failed to get new tokens")
        
        # Test getting trending tokens
        logger.info("Testing get_trending_tokens...")
        trending = await api.get_trending_tokens(limit=5)
        if trending:
            logger.info(f"✓ Successfully got {len(trending)} trending tokens")
            # Show some sample trending tokens
            for i, token in enumerate(trending[:3]):
                logger.info(f"  Trending {i+1}: {token.get('symbol', 'Unknown')} - {token.get('address', 'Unknown')}")
        else:
            logger.error("✗ Failed to get trending tokens")
        
        # Test getting token price
        logger.info("Testing get_token_price...")
        # Test with BONK token address
        token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        price_data = await api.get_token_price(token_address)
        if price_data:
            logger.info(f"✓ Successfully got price data for {token_address}")
            logger.info(f"  Price: ${price_data.get('price', 'N/A')}")
        else:
            logger.error(f"✗ Failed to get price data for {token_address}")
        
        # Print stats
        logger.info(f"API Stats: {api.success_count} successes, {api.error_count} errors, {api.retry_count} retries")
        
        # Close session
        await api.close()
        
        return api.success_count > 0 and api.error_count == 0
    except Exception as e:
        logger.error(f"Error testing BirdEye API: {str(e)}")
        await api.close()
        return False

if __name__ == "__main__":
    asyncio.run(test_birdeye_api())
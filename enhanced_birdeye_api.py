#!/usr/bin/env python3
"""
Enhanced BirdEye API Integration

This module provides improved BirdEye API access with proper retry logic,
rate limiting, and error handling to ensure maximum reliability.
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

# BirdEye API configuration
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
BIRDEYE_BASE_URL = "https://public-api.birdeye.so"

# Endpoints
TOKENLIST_ENDPOINT = f"{BIRDEYE_BASE_URL}/public/tokenlist"  # Token list endpoint
TRENDING_TOKENS_ENDPOINT = f"{BIRDEYE_BASE_URL}/public/trending_v2"  # Trending tokens endpoint for Solana
TOKEN_INFO_ENDPOINT = f"{BIRDEYE_BASE_URL}/public/price"  # Token price endpoint
FALLBACK_TOKEN_ENDPOINT = f"{BIRDEYE_BASE_URL}/defi/price"  # Fallback token endpoint
TOKEN_METADATA_ENDPOINT = f"{BIRDEYE_BASE_URL}/public/tokenlist"  # Token metadata endpoint


class BirdEyeAPI:
    """Enhanced BirdEye API client with improved reliability"""
    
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
            self.session = ClientSession()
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
            "X-API-KEY": self.api_key,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "accept": "application/json",
            "Origin": "https://birdeye.so",
            "Referer": "https://birdeye.so/"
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
                
                # Set timeout explicitly 
                timeout = ClientTimeout(total=30)
                
                async with session.get(url, params=params, headers=headers, timeout=timeout) as response:
                    status = response.status
                    
                    if status == 200:
                        # Successful response
                        data = await response.json()
                        self.success_count += 1
                        return data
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
                            logger.warning(f"API error {status}: {error_text[:100]}")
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
    
    async def get_all_tokens(self, limit: int = 100) -> Optional[List[Dict[str, Any]]]:
        """
        Get all tokens from BirdEye
        
        Args:
            limit: Maximum number of tokens to retrieve
            
        Returns:
            List of token data or None if failed
        """
        params = {
            "chain_id": "solana",
            "page_size": limit
        }
        
        result = await self.request(TOKENLIST_ENDPOINT, params)
        
        if result and isinstance(result, dict) and 'data' in result:
            tokens = result['data'].get('tokens', [])
            if isinstance(tokens, list):
                logger.info(f"Successfully retrieved {len(tokens)} tokens from BirdEye")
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
            "chain_id": "solana",
            "page_size": limit
        }
        
        result = await self.request(TRENDING_TOKENS_ENDPOINT, params)
        
        if result and isinstance(result, dict) and 'data' in result:
            # The structure might be different for trending tokens
            if 'pairs' in result['data']:
                tokens = result['data']['pairs']
            elif 'tokens' in result['data']:
                tokens = result['data']['tokens']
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
        
        # Try primary endpoint first
        result = await self.request(TOKEN_INFO_ENDPOINT, params)
        
        if result and isinstance(result, dict) and 'data' in result:
            price_data = result['data']
            if isinstance(price_data, dict):
                logger.info(f"Successfully retrieved price data for {token_address}")
                return price_data
            else:
                logger.warning(f"Unexpected price data format in response: {type(price_data)}")
        
        # Try fallback endpoint
        logger.info(f"Using fallback endpoint for token price data: {token_address}")
        result = await self.request(FALLBACK_TOKEN_ENDPOINT, params)
        
        if result and isinstance(result, dict) and 'data' in result:
            price_data = result['data']
            if isinstance(price_data, dict):
                logger.info(f"Successfully retrieved price data from fallback endpoint for {token_address}")
                return price_data
            else:
                logger.warning(f"Unexpected price data format in fallback response: {type(price_data)}")
        
        logger.error(f"Failed to get token price data for {token_address}")
        return None
    
    async def get_token_metadata(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token metadata from BirdEye
        
        Args:
            token_address: Token address
            
        Returns:
            Token metadata or None if failed
        """
        params = {
            "address": token_address,
            "chain": "solana"
        }
        
        result = await self.request(TOKEN_METADATA_ENDPOINT, params)
        
        if result and isinstance(result, dict) and 'data' in result:
            metadata = result['data']
            if isinstance(metadata, dict):
                logger.info(f"Successfully retrieved metadata for {token_address}")
                return metadata
            else:
                logger.warning(f"Unexpected metadata format in response: {type(metadata)}")
        
        logger.error(f"Failed to get token metadata for {token_address}")
        return None
    
    async def search_tokens_by_name(self, query: str, limit: int = 20) -> Optional[List[Dict[str, Any]]]:
        """
        Search tokens by name or symbol
        
        This is a convenience method that searches through all tokens
        
        Args:
            query: Search query (token name or symbol)
            limit: Maximum number of results to return
            
        Returns:
            List of matching token data or None if failed
        """
        all_tokens = await self.get_all_tokens(limit=500)  # Get a larger set to search through
        
        if not all_tokens:
            return None
        
        # Filter tokens by name or symbol matching the query
        query = query.lower()
        matching_tokens = [
            token for token in all_tokens 
            if query in token.get('name', '').lower() or query in token.get('symbol', '').lower()
        ]
        
        # Limit results
        matching_tokens = matching_tokens[:limit]
        
        logger.info(f"Found {len(matching_tokens)} tokens matching '{query}'")
        return matching_tokens

async def test_birdeye_api():
    """Test the enhanced BirdEye API"""
    logger.info("Testing enhanced BirdEye API...")
    
    # Check if API key is available
    if not BIRDEYE_API_KEY:
        logger.error("BirdEye API key not found. Please set the BIRDEYE_API_KEY environment variable.")
        return False
    
    api = BirdEyeAPI()
    
    try:
        # Test getting all tokens
        logger.info("Testing get_all_tokens...")
        tokens = await api.get_all_tokens(limit=10)
        if tokens:
            logger.info(f"✓ Successfully got {len(tokens)} tokens")
            # Show some sample tokens
            for i, token in enumerate(tokens[:3]):
                logger.info(f"  Token {i+1}: {token.get('symbol')} - {token.get('name')}")
        else:
            logger.error("✗ Failed to get tokens")
        
        # Test getting trending tokens
        logger.info("Testing get_trending_tokens...")
        trending = await api.get_trending_tokens(limit=10)
        if trending:
            logger.info(f"✓ Successfully got {len(trending)} trending tokens")
            # Show some sample trending tokens
            for i, token in enumerate(trending[:3]):
                logger.info(f"  Trending {i+1}: {token.get('symbol')} - {token.get('address')}")
        else:
            logger.error("✗ Failed to get trending tokens")
        
        # Test getting token price
        logger.info("Testing get_token_price...")
        # Test with BONK token address
        token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        price_data = await api.get_token_price(token_address)
        if price_data:
            logger.info(f"✓ Successfully got price data for {token_address}")
            logger.info(f"  Price: ${price_data.get('value', 'N/A')}")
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
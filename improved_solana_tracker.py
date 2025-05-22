#!/usr/bin/env python3
"""
Improved Solana Tracker Discovery

This module provides an improved token discovery system using the
Solana Tracker API with proper endpoint handling and rate limiting.
"""

import os
import time
import json
import asyncio
import logging
import random
from datetime import datetime
from typing import Dict, Any, List, Optional, Set

import aiohttp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("improved_solana_tracker")

class ImprovedSolanaTrackerDiscovery:
    """
    Improved token discovery using Solana Tracker API.
    """
    
    def __init__(self):
        """Initialize the discovery system"""
        # Correct API URL from error message
        self.base_url = "https://data.solanatracker.io"
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        
        if not self.api_key:
            logger.warning("SOLANA_TRACKER_API_KEY not found in environment! API access will fail.")
        else:
            logger.info("SOLANA_TRACKER_API_KEY found in environment")
            
        self.session = None
        self.discovery_queue = []
        self.processed_tokens = set()
        self.token_cache = {}
        self.last_cache_save = 0
        self.cache_file = "improved_solana_tracker_cache.json"
        self.processed_tokens_file = "improved_solana_tracker_processed.json"
        self._load_token_cache()
        self._load_processed_tokens()
    
    def _load_token_cache(self) -> None:
        """Load token cache from file"""
        try:
            with open(self.cache_file, "r") as f:
                self.token_cache = json.load(f)
            logger.info(f"Loaded {len(self.token_cache)} items from token cache")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No valid token cache found, starting fresh")
            self.token_cache = {}
    
    def _save_token_cache(self) -> None:
        """Save token cache to file"""
        current_time = time.time()
        if current_time - self.last_cache_save < 60:
            return
        
        with open(self.cache_file, "w") as f:
            json.dump(self.token_cache, f)
        
        self.last_cache_save = current_time
        logger.info(f"Saved token cache")
    
    def _load_processed_tokens(self) -> None:
        """Load processed tokens from file"""
        try:
            with open(self.processed_tokens_file, "r") as f:
                self.processed_tokens = set(json.load(f))
            logger.info(f"Loaded {len(self.processed_tokens)} processed tokens")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No processed tokens file found, starting fresh")
            self.processed_tokens = set()
    
    def _save_processed_tokens(self) -> None:
        """Save processed tokens to file"""
        with open(self.processed_tokens_file, "w") as f:
            json.dump(list(self.processed_tokens), f)
        logger.info(f"Saved {len(self.processed_tokens)} processed tokens")
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            headers = {
                "Accept": "application/json",
                "User-Agent": "SolanaTrackerDiscovery/1.0"
            }
            
            if self.api_key:
                # Try both header formats since we're not sure which one the API expects
                headers["Authorization"] = f"Bearer {self.api_key}"
                headers["X-API-KEY"] = self.api_key
                
            self.session = aiohttp.ClientSession(headers=headers)
            logger.info("Created new API session")
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
        logger.info("Closed API session")
    
    async def discover_tokens(self, criteria: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Discover tokens from Solana Tracker API based on criteria.
        
        Args:
            criteria: Discovery criteria
            
        Returns:
            List of discovered tokens
        """
        # Default criteria - relaxed to find more tokens
        if criteria is None:
            criteria = {
                "max_age_hours": 168,  # 7 days
                "min_market_cap": 10000,
                "max_market_cap": 25000000,
                "min_volume_5m": 500,
                "min_liquidity": 1000
            }
        
        logger.info(f"Criteria: {criteria}")
        
        # Ensure session
        await self.ensure_session()
        
        # Try all discovery methods and combine results
        all_tokens = []
        
        # Method 1: Latest tokens
        latest_tokens = await self._get_latest_tokens()
        if latest_tokens:
            all_tokens.extend(latest_tokens)
        
        # Method 2: Trending tokens
        trending_tokens = await self._get_trending_tokens()
        if trending_tokens:
            all_tokens.extend(trending_tokens)
        
        # Method 3: Search by criteria
        search_tokens = await self._search_tokens_by_criteria(criteria)
        if search_tokens:
            all_tokens.extend(search_tokens)
            
        # Filter out duplicates by address
        unique_tokens = {}
        for token in all_tokens:
            address = token.get('address')
            if address and address not in unique_tokens and address not in self.processed_tokens:
                # Filter by criteria
                if self._matches_criteria(token, criteria):
                    unique_tokens[address] = token
        
        # Extract values
        discovered_tokens = list(unique_tokens.values())
        
        logger.info(f"Discovered {len(discovered_tokens)} tokens matching criteria")
        return discovered_tokens
    
    async def get_next_token(self) -> Optional[Dict[str, Any]]:
        """
        Get the next token for processing.
        
        Returns:
            Token data or None if no tokens available
        """
        # If queue is empty, try to discover more tokens
        if not self.discovery_queue:
            tokens = await self.discover_tokens()
            self.discovery_queue.extend(tokens)
        
        # Get next token from queue
        if self.discovery_queue:
            token = self.discovery_queue.pop(0)
            token_address = token.get('address', '')
            logger.info(f"Selected token for processing: {token.get('symbol', 'Unknown')} ({token_address})")
            return token
        
        logger.warning("No tokens available for processing")
        return None
    
    def mark_token_processed(self, token_address: str) -> None:
        """
        Mark a token as processed.
        
        Args:
            token_address: Token address
        """
        if token_address:
            self.processed_tokens.add(token_address)
            self._save_processed_tokens()
            logger.info(f"Marked token {token_address} as processed")
    
    def _matches_criteria(self, token: Dict[str, Any], criteria: Dict[str, Any]) -> bool:
        """
        Check if a token matches the criteria.
        
        Args:
            token: Token data
            criteria: Discovery criteria
            
        Returns:
            Whether the token matches the criteria
        """
        # Check market cap
        market_cap = token.get('market_cap', 0)
        min_market_cap = criteria.get('min_market_cap', 0)
        max_market_cap = criteria.get('max_market_cap', float('inf'))
        if market_cap < min_market_cap or market_cap > max_market_cap:
            return False
        
        # Check age
        created_at = token.get('created_at', 0)
        max_age_hours = criteria.get('max_age_hours', 72)
        if created_at > 0:
            age_hours = (time.time() - created_at) / 3600
            if age_hours > max_age_hours:
                return False
        
        # Check volume
        volume_5m = token.get('volume_5m', 0)
        min_volume_5m = criteria.get('min_volume_5m', 0)
        if volume_5m < min_volume_5m:
            return False
        
        # Check liquidity
        liquidity = token.get('liquidity_usd', 0)
        min_liquidity = criteria.get('min_liquidity', 0)
        if liquidity < min_liquidity:
            return False
        
        return True
    
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None, 
                          max_retries: int = 5) -> Optional[Any]:
        """
        Make a request to the Solana Tracker API with improved retry logic and rate limit handling.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            max_retries: Maximum number of retries (increased to 5)
            
        Returns:
            Response data or None on failure
        """
        await self.ensure_session()
        
        url = f"{self.base_url}{endpoint}"
        logger.info(f"Making request to Solana Tracker API: {url}")
        
        # Use the correct header format from documentation:
        # "Include your API Key in the x-api-key header with each API call"
        headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # Add delay between requests to avoid rate limiting
        await asyncio.sleep(2)  # Always wait 2 seconds between requests
        
        for attempt in range(max_retries):
            try:
                # Use proper header format for authentication
                async with self.session.get(url, params=params, headers=headers) as response:
                    if response.status == 200:
                        return await response.json()
                    elif response.status == 429:  # Rate limit
                        # Use exponential backoff with jitter for rate limiting
                        wait_time = min(30, 5 * (2 ** attempt)) + random.uniform(1, 3)
                        logger.warning(f"Rate limited, waiting {wait_time:.1f}s before retry (attempt {attempt+1}/{max_retries})")
                        await asyncio.sleep(wait_time)
                    else:
                        text = await response.text()
                        logger.error(f"Solana Tracker API error: {response.status} - {text}")
                        if attempt < max_retries - 1:
                            # For other errors, wait a bit before retrying
                            wait_time = random.uniform(3, 6) * (attempt + 1)
                            logger.info(f"Retrying in {wait_time:.1f}s (attempt {attempt+1}/{max_retries})")
                            await asyncio.sleep(wait_time)
                        else:
                            return None
            except Exception as e:
                logger.error(f"Error making request to Solana Tracker API: {e}")
                if attempt < max_retries - 1:
                    # Use exponential backoff for connection errors
                    wait_time = random.uniform(3, 6) * (2 ** attempt)
                    logger.info(f"Connection error, retrying in {wait_time:.1f}s (attempt {attempt+1}/{max_retries})")
                    await asyncio.sleep(wait_time)
        
        return None
    
    async def _get_latest_tokens(self) -> List[Dict[str, Any]]:
        """
        Get latest tokens from Solana Tracker API.
        
        Returns:
            List of latest tokens
        """
        logger.info("Discovering latest tokens from Solana Tracker API")
        
        try:
            data = await self._make_request("/tokens/latest")
            if not data:
                return []
            
            # Check if data is a list or has a data field
            tokens = data if isinstance(data, list) else data.get('data', [])
            
            logger.info(f"Got {len(tokens)} latest tokens")
            
            # Convert to our token format
            formatted_tokens = []
            for token in tokens:
                formatted = self._format_token(token)
                if formatted:
                    formatted_tokens.append(formatted)
            
            return formatted_tokens
        except Exception as e:
            logger.error(f"Error discovering latest tokens: {e}")
            return []
    
    async def _get_trending_tokens(self) -> List[Dict[str, Any]]:
        """
        Get trending tokens from Solana Tracker API.
        
        Returns:
            List of trending tokens
        """
        logger.info("Discovering trending tokens from Solana Tracker API")
        
        try:
            data = await self._make_request("/tokens/trending")
            if not data:
                return []
            
            # Check if data is a list or has a data field
            tokens = data if isinstance(data, list) else data.get('data', [])
            
            logger.info(f"Got {len(tokens)} trending tokens")
            
            # Convert to our token format
            formatted_tokens = []
            for token in tokens:
                formatted = self._format_token(token)
                if formatted:
                    formatted_tokens.append(formatted)
            
            return formatted_tokens
        except Exception as e:
            logger.error(f"Error discovering trending tokens: {e}")
            return []
    
    async def _search_tokens_by_criteria(self, criteria: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Search for tokens by criteria using Solana Tracker API.
        
        Args:
            criteria: Discovery criteria
            
        Returns:
            List of tokens matching criteria
        """
        logger.info("Searching for tokens by criteria from Solana Tracker API")
        
        # Use a more robust approach that will avoid rate limits
        # The API is most reliable with simple parameters
        current_time = int(time.time() * 1000)  # Current time in milliseconds
        hours_ago = criteria.get("max_age_hours", 48)
        time_threshold = current_time - (hours_ago * 3600 * 1000)  # Convert hours to milliseconds
        
        # Keep it simple with minimal parameters to avoid errors
        params = {
            "createdAfter": time_threshold,
            "limit": 50  # Lower the limit to avoid rate limits
        }
        
        # Log the exact parameters we're sending
        logger.info(f"Searching with criteria: {params}")
        
        try:
            # FIXED: Use the correct tokens/search endpoint
            data = await self._make_request("/tokens/search", params)
            if not data:
                logger.warning("No data returned from tokens/search endpoint")
                return []
            
            # Check if data is a list or has a data field
            tokens = data if isinstance(data, list) else data.get('data', [])
            
            if not tokens:
                logger.warning("No tokens found in search response")
                # Try to log the full response to understand the format
                logger.debug(f"Full response: {data}")
                return []
                
            logger.info(f"Got {len(tokens)} tokens from search API that match our criteria")
            
            # Convert to our token format
            formatted_tokens = []
            for token in tokens:
                formatted = self._format_token(token)
                if formatted:
                    # Only apply minimal filtering here - age is most important
                    age_hours = formatted.get('age_hours', 999)
                    if age_hours <= criteria.get('max_age_hours', 48):
                        formatted_tokens.append(formatted)
            
            # Log found tokens with details
            logger.info(f"Successfully found {len(formatted_tokens)} tokens within the age limit")
            
            if formatted_tokens:
                for i, token in enumerate(formatted_tokens[:5]):  # Log first 5 tokens
                    logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')}) - Age: {token.get('age_hours', 'Unknown'):.1f} hours, Liquidity: ${token.get('liquidity_usd', 0):,.2f}")
            
            return formatted_tokens
        except Exception as e:
            logger.error(f"Error searching for tokens: {e}")
            logger.error(f"Exception details: {str(e)}")
            return []
    
    def _format_token(self, token_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Format token data to our standard format.
        
        Args:
            token_data: Token data from API
            
        Returns:
            Formatted token data or None if invalid
        """
        try:
            # Log the full token data for debugging
            logger.debug(f"Raw token data: {json.dumps(token_data, indent=2)}")
            
            # Extract data based on the actual API response structure
            address = token_data.get('address')
            if not address:
                address = token_data.get('tokenAddress')
            if not address:
                address = token_data.get('mintAddress')
            if not address:
                return None
            
            # Get token name and symbol
            name = token_data.get('name')
            if not name:
                name = token_data.get('tokenName', 'Unknown')
            
            symbol = token_data.get('symbol')
            if not symbol:
                symbol = token_data.get('tokenSymbol', 'UNK')
            
            # Get creation time
            created_at_ms = token_data.get('createdAt')
            if not created_at_ms:
                created_at_ms = token_data.get('mintTimestamp')
            created_at = created_at_ms / 1000 if created_at_ms else time.time()
            
            # Get financial metrics
            market_cap = token_data.get('marketCap', 0)
            if not market_cap:
                market_cap = token_data.get('fdv', 0)  # Fully diluted valuation
            
            # Ensure market cap is numeric
            try:
                market_cap = float(market_cap)
            except (ValueError, TypeError):
                market_cap = 0
            
            # Calculate or get price
            price = token_data.get('price', 0)
            if not price:
                price = token_data.get('priceUsd', 0)
            
            # Ensure price is numeric
            try:
                price = float(price)
            except (ValueError, TypeError):
                price = 0
            
            # Get supply info
            supply = token_data.get('totalSupply', 0)
            if not supply:
                supply = token_data.get('supply', 0)
            
            # Get volume
            volume_24h = token_data.get('volume24h', 0)
            if not volume_24h:
                volume_24h = token_data.get('volume', 0)
            
            # Get liquidity
            liquidity = token_data.get('liquidity', 0)
            if not liquidity:
                liquidity = token_data.get('liquidityUsd', 0)
            
            # Calculate derived values
            volume_1h = volume_24h / 24 if volume_24h else 0
            volume_5m = volume_1h / 12 if volume_1h else 0
            
            # Check if we have market cap, if not calculate it from price and supply
            if market_cap == 0 and price > 0 and supply > 0:
                market_cap = price * supply
            
            # Format token with all possible fields
            formatted_token = {
                "address": address,
                "name": name,
                "symbol": symbol,
                "price": price,
                "market_cap": market_cap,
                "circulating_supply": supply,
                "volume_24h": volume_24h,
                "volume_1h": volume_1h,
                "volume_5m": volume_5m,
                "liquidity_usd": liquidity,
                "created_at": created_at,
                "age_hours": (time.time() - created_at) / 3600,
                "chain_id": "solana",
                "discovered_at": time.time()
            }
            
            # Log the formatted token for debugging
            logger.debug(f"Formatted token: {json.dumps(formatted_token, indent=2)}")
            
            return formatted_token
            
        except Exception as e:
            logger.error(f"Error formatting token data: {e}")
            return None

async def test_discovery():
    """Test the improved Solana Tracker discovery"""
    discovery = ImprovedSolanaTrackerDiscovery()
    
    try:
        print("\nTesting Improved Solana Tracker Discovery...")
        
        # Discover tokens
        tokens = await discovery.discover_tokens()
        
        print(f"\nDiscovered {len(tokens)} tokens")
        
        # Show details for first few tokens
        for i, token in enumerate(tokens[:3]):
            print(f"\nToken {i+1}: {token['name']} ({token['symbol']})")
            print(f"Address: {token['address']}")
            print(f"Market Cap: ${token['market_cap']:,}")
            print(f"Age: {token['age_hours']:.1f} hours")
            print(f"Volume (5min): ${token['volume_5m']:,.2f}")
        
        # Get next token for processing
        print("\nGetting next token for processing...")
        token = await discovery.get_next_token()
        
        if token:
            print(f"Selected token: {token['name']} ({token['symbol']})")
            print(f"Address: {token['address']}")
            
            # Mark as processed
            discovery.mark_token_processed(token['address'])
            print(f"Marked token as processed")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(test_discovery())
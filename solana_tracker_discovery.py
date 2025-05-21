#!/usr/bin/env python3
"""
Solana Tracker API-based Token Discovery System

This module uses the Solana Tracker API to discover promising tokens based on
filter criteria rather than keywords.
"""

import os
import json
import time
import random
import logging
import asyncio
import aiohttp
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("solana_tracker_discovery.log")
    ]
)
logger = logging.getLogger("solana_tracker")

# Create necessary directories
os.makedirs("data", exist_ok=True)

# Constants
TOKENS_CACHE_FILE = "data/soltracker_tokens.json"
PROCESSED_TOKENS_FILE = "data/soltracker_processed.json"
API_BASE_URL = "https://data.solanatracker.io"
API_KEY = os.environ.get("SOLANA_TRACKER_API_KEY")

class SolanaTrackerDiscovery:
    """
    Token discovery system using Solana Tracker API with filtering criteria.
    """
    
    def __init__(self):
        """Initialize the discovery system"""
        # Filter criteria
        self.criteria = {
            "max_age_hours": 72,  # Maximum age in hours
            "min_market_cap": 30000,  # Minimum market cap in USD
            "max_market_cap": 15000000,  # Maximum market cap in USD
            "min_volume_5m": 1000,  # Minimum 5-minute volume in USD (estimated)
            "min_liquidity": 5000  # Minimum liquidity in USD
        }
        
        # Session for API requests
        self.session = None
        
        # Token tracking
        self.discovered_tokens = {}
        self.processed_tokens = set()
        self.discovery_queue = []
        
        # Load cached data
        self._load_cache()
        
        logger.info("Initialized SolanaTrackerDiscovery")
        logger.info(f"Criteria: {self.criteria}")
    
    def _load_cache(self):
        """Load cached token data"""
        try:
            # Load discovered tokens
            if os.path.exists(TOKENS_CACHE_FILE):
                with open(TOKENS_CACHE_FILE, "r") as f:
                    self.discovered_tokens = json.load(f)
                    logger.info(f"Loaded {len(self.discovered_tokens)} discovered tokens")
            
            # Load processed tokens
            if os.path.exists(PROCESSED_TOKENS_FILE):
                with open(PROCESSED_TOKENS_FILE, "r") as f:
                    self.processed_tokens = set(json.load(f))
                    logger.info(f"Loaded {len(self.processed_tokens)} processed tokens")
            
            # Build discovery queue from discovered tokens
            self.discovery_queue = [token for address, token in self.discovered_tokens.items() 
                                   if address not in self.processed_tokens]
            
            # Sort by newest first
            self.discovery_queue.sort(key=lambda t: t.get("created_at", 0), reverse=True)
            
            logger.info(f"Built discovery queue with {len(self.discovery_queue)} tokens")
        
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            # Initialize empty if there's an error
            self.discovered_tokens = {}
            self.processed_tokens = set()
            self.discovery_queue = []
    
    def _save_cache(self):
        """Save token data to cache"""
        try:
            # Save discovered tokens
            with open(TOKENS_CACHE_FILE, "w") as f:
                json.dump(self.discovered_tokens, f, indent=2)
            
            # Save processed tokens
            with open(PROCESSED_TOKENS_FILE, "w") as f:
                json.dump(list(self.processed_tokens), f, indent=2)
            
            logger.info("Saved token cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def mark_token_as_processed(self, token_address: str):
        """
        Mark a token as processed
        
        Args:
            token_address: Token address to mark as processed
        """
        if token_address in self.discovered_tokens and token_address not in self.processed_tokens:
            self.processed_tokens.add(token_address)
            
            # Remove from discovery queue
            self.discovery_queue = [t for t in self.discovery_queue if t.get("address") != token_address]
            
            self._save_cache()
            logger.info(f"Marked token {token_address} as processed")
    
    async def ensure_session(self):
        """Ensure API session is initialized"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                headers={"x-api-key": API_KEY if API_KEY else ""}
            )
            logger.info("Created new API session")
    
    async def close(self):
        """Close API session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed API session")
    
    async def discover_latest_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover latest tokens from Solana Tracker API
        
        Returns:
            List of discovered tokens
        """
        logger.info("Discovering latest tokens from Solana Tracker API")
        
        try:
            await self.ensure_session()
            
            url = f"{API_BASE_URL}/tokens/latest"
            
            logger.info(f"Making request to Solana Tracker API: {url}")
            async with self.session.get(url) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Solana Tracker API error: {response.status} - {error_text}")
                    return []
                
                data = await response.json()
                # Check if the response is already a list of tokens 
                if isinstance(data, list):
                    tokens = data
                else:
                    # Otherwise extract tokens from the response object
                    tokens = data.get("tokens", [])
                
                logger.info(f"Got {len(tokens)} latest tokens from Solana Tracker API")
                
                # Filter and format tokens
                filtered_tokens = self.filter_and_format_tokens(tokens, "latest_tokens")
                logger.info(f"Filtered to {len(filtered_tokens)} tokens matching criteria")
                
                return filtered_tokens
                
        except Exception as e:
            logger.error(f"Error discovering latest tokens: {e}")
            return []
    
    async def discover_trending_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover trending tokens from Solana Tracker API
        
        Returns:
            List of discovered tokens
        """
        logger.info("Discovering trending tokens from Solana Tracker API")
        
        try:
            await self.ensure_session()
            
            url = f"{API_BASE_URL}/tokens/trending"
            
            logger.info(f"Making request to Solana Tracker API: {url}")
            async with self.session.get(url) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Solana Tracker API error: {response.status} - {error_text}")
                    return []
                
                data = await response.json()
                # Check if the response is already a list of tokens
                if isinstance(data, list):
                    tokens = data
                else:
                    # Otherwise extract tokens from the response object
                    tokens = data.get("tokens", [])
                
                logger.info(f"Got {len(tokens)} trending tokens from Solana Tracker API")
                
                # Filter and format tokens
                filtered_tokens = self.filter_and_format_tokens(tokens, "trending_tokens")
                logger.info(f"Filtered to {len(filtered_tokens)} tokens matching criteria")
                
                return filtered_tokens
                
        except Exception as e:
            logger.error(f"Error discovering trending tokens: {e}")
            return []
    
    async def search_tokens_by_criteria(self) -> List[Dict[str, Any]]:
        """
        Search for tokens matching our criteria using the search endpoint
        
        Returns:
            List of discovered tokens
        """
        logger.info("Searching for tokens by criteria from Solana Tracker API")
        
        try:
            await self.ensure_session()
            
            # Calculate timestamp for max age
            max_age_timestamp = int((datetime.now() - timedelta(hours=self.criteria["max_age_hours"])).timestamp() * 1000)
            
            # Set up search parameters
            params = {
                "createdAfter": max_age_timestamp,
                "minLiquidity": self.criteria["min_liquidity"],
                "minMarketCap": self.criteria["min_market_cap"],
                "maxMarketCap": self.criteria["max_market_cap"],
                "limit": 50,
                "sort": "createdAt:desc"
            }
            
            url = f"{API_BASE_URL}/search"
            
            logger.info(f"Making request to Solana Tracker API: {url} with params: {params}")
            async with self.session.get(url, params=params) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Solana Tracker API error: {response.status} - {error_text}")
                    return []
                
                data = await response.json()
                # Check if the response is already a list of tokens
                if isinstance(data, list):
                    tokens = data
                else:
                    # Otherwise extract tokens from the response object
                    tokens = data.get("tokens", [])
                
                logger.info(f"Got {len(tokens)} tokens from search API")
                
                # Filter and format tokens
                filtered_tokens = self.filter_and_format_tokens(tokens, "search_api")
                logger.info(f"Filtered to {len(filtered_tokens)} tokens matching criteria")
                
                return filtered_tokens
                
        except Exception as e:
            logger.error(f"Error searching tokens by criteria: {e}")
            return []
    
    def filter_and_format_tokens(self, tokens: List[Dict[str, Any]], source: str) -> List[Dict[str, Any]]:
        """
        Filter tokens based on criteria and format them
        
        Args:
            tokens: List of tokens from Solana Tracker API
            source: Source of tokens (for tracking)
            
        Returns:
            List of filtered and formatted tokens
        """
        filtered_tokens = []
        
        for token in tokens:
            # Extract basic token info
            token_address = token.get("tokenAddress")
            
            # Skip if no address
            if not token_address:
                continue
                
            # Skip if already processed
            if token_address in self.processed_tokens:
                continue
            
            # Extract timestamp (convert from milliseconds to seconds)
            created_at = token.get("createdAt", 0) / 1000 if token.get("createdAt") else 0
            
            # Calculate token age in hours
            age_hours = (time.time() - created_at) / 3600 if created_at > 0 else 999
            
            # Extract metrics
            market_cap = 0
            price_usd = 0
            liquidity_usd = 0
            volume_24h = 0
            
            if "marketCap" in token:
                if isinstance(token["marketCap"], dict) and "usd" in token["marketCap"]:
                    market_cap = token["marketCap"]["usd"]
                elif isinstance(token["marketCap"], (int, float)):
                    market_cap = token["marketCap"]
            
            if "price" in token:
                if isinstance(token["price"], dict) and "usd" in token["price"]:
                    price_usd = token["price"]["usd"]
                elif isinstance(token["price"], (int, float)):
                    price_usd = token["price"]
            
            if "liquidity" in token:
                if isinstance(token["liquidity"], dict) and "usd" in token["liquidity"]:
                    liquidity_usd = token["liquidity"]["usd"]
                elif isinstance(token["liquidity"], (int, float)):
                    liquidity_usd = token["liquidity"]
            
            # Extract volume info - structure may vary by endpoint
            if "volume" in token:
                if isinstance(token["volume"], dict) and "h24" in token["volume"]:
                    volume_24h = token["volume"]["h24"]
                elif isinstance(token["volume"], dict) and "usd" in token["volume"]:
                    volume_24h = token["volume"]["usd"]
                elif isinstance(token["volume"], (int, float)):
                    volume_24h = token["volume"]
            
            # Estimate 5min volume (roughly 1/288th of 24h)
            volume_5m = volume_24h / 288
            
            # Basic token info
            symbol = token.get("symbol", "")
            name = token.get("name", symbol)
            
            # Apply filtering criteria
            if (
                age_hours <= self.criteria["max_age_hours"] and
                market_cap >= self.criteria["min_market_cap"] and
                market_cap <= self.criteria["max_market_cap"] and
                volume_5m >= self.criteria["min_volume_5m"] and
                liquidity_usd >= self.criteria["min_liquidity"]
            ):
                # Format token in standardized structure
                formatted_token = {
                    "address": token_address,
                    "symbol": symbol,
                    "name": name,
                    "price": price_usd,
                    "market_cap": market_cap,
                    "volume_24h": volume_24h,
                    "volume_5m": volume_5m,
                    "liquidity_usd": liquidity_usd,
                    "created_at": created_at,
                    "age_hours": age_hours,
                    "deployer": token.get("deployer", ""),
                    "discovery_source": f"solana_tracker_{source}",
                    "discovery_time": time.time()
                }
                
                filtered_tokens.append(formatted_token)
        
        return filtered_tokens
    
    async def discover_tokens(self, force: bool = False) -> List[Dict[str, Any]]:
        """
        Discover tokens from all available sources
        
        Args:
            force: Force discovery even if there are already tokens in the queue
            
        Returns:
            List of discovered tokens
        """
        # Skip discovery if we already have tokens in the queue and not forcing
        if self.discovery_queue and not force:
            logger.info(f"Using {len(self.discovery_queue)} tokens from existing queue")
            return list(self.discovered_tokens.values())
        
        # Get tokens from various sources with delays to avoid rate limits
        latest_tokens = await self.discover_latest_tokens()
        await asyncio.sleep(1.5)  # Delay to respect rate limits
        
        trending_tokens = await self.discover_trending_tokens()
        await asyncio.sleep(1.5)  # Delay to respect rate limits
        
        search_tokens = await self.search_tokens_by_criteria()
        
        # Combine all tokens
        all_tokens = []
        all_tokens.extend(latest_tokens)
        all_tokens.extend(trending_tokens)
        all_tokens.extend(search_tokens)
        
        # Process discovered tokens
        new_count = 0
        for token in all_tokens:
            address = token.get("address")
            if address and address not in self.discovered_tokens and address not in self.processed_tokens:
                self.discovered_tokens[address] = token
                self.discovery_queue.append(token)
                new_count += 1
        
        # Sort discovery queue by age (newest first)
        self.discovery_queue.sort(key=lambda t: t.get("created_at", 0), reverse=True)
        
        # Save cache
        self._save_cache()
        
        logger.info(f"Discovered {new_count} new tokens, {len(self.discovery_queue)} in queue")
        return list(self.discovered_tokens.values())
    
    async def get_next_token(self) -> Optional[Dict[str, Any]]:
        """
        Get the next token for processing
        
        Returns:
            Next token or None if no tokens available
        """
        # Check if discovery queue is empty
        if not self.discovery_queue:
            logger.info("Discovery queue empty, running discovery")
            await self.discover_tokens()
        
        # If still empty, no tokens available
        if not self.discovery_queue:
            logger.warning("No tokens available for processing")
            return None
        
        # Get random token from the top 30% of the queue (biased toward newest)
        queue_size = len(self.discovery_queue)
        selection_size = max(1, int(queue_size * 0.3))
        
        token_index = random.randint(0, selection_size - 1) if selection_size > 1 else 0
        selected_token = self.discovery_queue.pop(token_index)
        
        logger.info(f"Selected token {selected_token['symbol']} from discovery queue (position {token_index+1}/{queue_size})")
        return selected_token

async def main():
    """Test the Solana Tracker discovery system"""
    discovery = SolanaTrackerDiscovery()
    
    try:
        # Discover tokens
        tokens = await discovery.discover_tokens(force=True)
        
        # Print token info
        print(f"Discovered {len(tokens)} tokens total")
        
        # Print a few tokens for inspection
        for i, token in enumerate(tokens[:5]):
            print(f"\nToken {i+1}:")
            print(f"  Symbol: {token.get('symbol', 'Unknown')}")
            print(f"  Name: {token.get('name', 'Unknown')}")
            print(f"  Address: {token.get('address', 'Unknown')}")
            print(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
            print(f"  Volume 5m: ${token.get('volume_5m', 0):,.2f}")
            print(f"  Age: {token.get('age_hours', 0):.1f} hours")
            print(f"  Created: {datetime.fromtimestamp(token.get('created_at', 0))}")
            print(f"  Source: {token.get('discovery_source', 'Unknown')}")
        
        # Test getting next token
        print("\nGetting next token...")
        next_token = await discovery.get_next_token()
        if next_token:
            print(f"Next token: {next_token['symbol']} ({next_token['name']})")
        else:
            print("No next token available")
    
    finally:
        # Clean up
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())
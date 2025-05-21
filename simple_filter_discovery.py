#!/usr/bin/env python3
"""
Simple Filter-Based Token Discovery System

This implements a basic version of the filter-based discovery
approach that doesn't rely on complex adaptive clients.
"""

import os
import json
import time
import random
import logging
import asyncio
import aiohttp
from typing import Dict, List, Any, Optional
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("filter_discovery.log")
    ]
)
logger = logging.getLogger("simple_discovery")

# Create necessary directories
os.makedirs("data", exist_ok=True)

# Constants
TOKENS_CACHE_FILE = "data/discovered_tokens.json"
PROCESSED_TOKENS_FILE = "data/processed_tokens.json"

class SimpleFilterDiscovery:
    """
    Simple implementation of filter-based token discovery
    that doesn't rely on complex adaptive clients.
    """
    
    def __init__(self):
        """Initialize the simple filter discovery system"""
        # Filter criteria
        self.criteria = {
            "max_age_hours": 72,  # Maximum age in hours
            "min_market_cap": 30000,  # Minimum market cap in USD
            "max_market_cap": 15000000,  # Maximum market cap in USD
            "min_volume_5m": 1000,  # Minimum 5-minute volume in USD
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
        
        logger.info("Initialized SimpleFilterDiscovery")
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
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        """Close API session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def discover_tokens_from_dexscreener(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from DexScreener API
        
        Returns:
            List of discovered tokens
        """
        logger.info("Discovering tokens from DexScreener")
        
        try:
            await self.ensure_session()
            
            # Get recent pairs from DexScreener
            url = "https://api.dexscreener.com/latest/dex/pairs/solana"
            params = {
                "q": "meme",  # Search for meme tokens 
                "sort": "liquidity:desc",
                "limit": 50
            }
            
            logger.info(f"Making request to DexScreener API: {url}")
            async with self.session.get(url, params=params) as response:
                if response.status != 200:
                    logger.error(f"DexScreener API error: {response.status}")
                    return []
                
                data = await response.json()
                
                pairs = data.get("pairs", [])
                logger.info(f"Got {len(pairs)} pairs from DexScreener")
                
                # Extract token data from pairs
                tokens = []
                for pair in pairs:
                    # Extract base token (the token paired with SOL/USDC)
                    base_token = pair.get("baseToken", {})
                    quote_token = pair.get("quoteToken", {})
                    
                    # Skip if base token is a stablecoin or major token
                    if base_token.get("symbol", "").lower() in ["usdc", "usdt", "sol"]:
                        continue
                    
                    # Get token data
                    token_address = base_token.get("address")
                    if not token_address:
                        continue
                    
                    # Skip if already processed
                    if token_address in self.processed_tokens:
                        continue
                    
                    # Extract token metrics
                    price_usd = float(pair.get("priceUsd", 0))
                    liquidity_usd = float(pair.get("liquidity", {}).get("usd", 0))
                    volume_usd_24h = float(pair.get("volume", {}).get("h24", 0))
                    
                    # Estimate 5min volume (roughly 1/288th of 24h)
                    volume_5m = volume_usd_24h / 288
                    
                    # Get created timestamp
                    created_at = pair.get("pairCreatedAt", 0) / 1000  # Convert from ms to seconds
                    
                    # Calculate token age in hours
                    age_hours = (time.time() - created_at) / 3600 if created_at > 0 else 999
                    
                    # Calculate market cap (if available)
                    market_cap = 0
                    if "fdv" in pair:
                        market_cap = float(pair.get("fdv", 0))
                    
                    # Apply filtering criteria
                    if (
                        age_hours <= self.criteria["max_age_hours"] and
                        market_cap >= self.criteria["min_market_cap"] and
                        market_cap <= self.criteria["max_market_cap"] and
                        volume_5m >= self.criteria["min_volume_5m"] and
                        liquidity_usd >= self.criteria["min_liquidity"]
                    ):
                        token = {
                            "address": token_address,
                            "symbol": base_token.get("symbol", ""),
                            "name": base_token.get("name", base_token.get("symbol", "")),
                            "price": price_usd,
                            "market_cap": market_cap,
                            "volume_5m": volume_5m,
                            "liquidity_usd": liquidity_usd,
                            "created_at": created_at,
                            "age_hours": age_hours,
                            "dex": pair.get("dexId", "Unknown"),
                            "discovery_source": "dexscreener",
                            "discovery_time": time.time()
                        }
                        
                        tokens.append(token)
                
                logger.info(f"Found {len(tokens)} tokens matching criteria")
                return tokens
                
        except Exception as e:
            logger.error(f"Error discovering tokens from DexScreener: {e}")
            return []
    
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
        
        # Get tokens from various sources
        dexscreener_tokens = await self.discover_tokens_from_dexscreener()
        
        # Combine all tokens
        all_tokens = []
        all_tokens.extend(dexscreener_tokens)
        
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
    """Test the simple filter discovery system"""
    discovery = SimpleFilterDiscovery()
    
    try:
        # Discover tokens
        tokens = await discovery.discover_tokens(force=True)
        
        # Print token info
        for i, token in enumerate(tokens[:5]):
            print(f"Token {i+1}:")
            print(f"  Symbol: {token.get('symbol', 'Unknown')}")
            print(f"  Name: {token.get('name', 'Unknown')}")
            print(f"  Address: {token.get('address', 'Unknown')}")
            print(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
            print(f"  Volume 5m: ${token.get('volume_5m', 0):,.2f}")
            print(f"  Age: {token.get('age_hours', 0):.1f} hours")
            print(f"  Created: {datetime.fromtimestamp(token.get('created_at', 0))}")
            print(f"  Source: {token.get('discovery_source', 'Unknown')}")
            print()
        
        # Test getting next token
        print("Getting next token...")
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
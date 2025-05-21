#!/usr/bin/env python3
"""
Filter-Based Token Discovery System

This module provides a queue-based discovery system that:
1. Finds all tokens matching our criteria (age, market cap, volume)
2. Randomly selects one token that hasn't been processed before
3. Tracks processed tokens to avoid duplicates

Usage:
    discovery = FilterBasedDiscovery()
    token = await discovery.get_next_token()
"""

import os
import json
import time
import random
import logging
import asyncio
from typing import Dict, List, Any, Optional, Set
import aiohttp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("filter_discovery")

# Constants
DEXSCREENER_API_URL = "https://api.dexscreener.com/latest/dex"
PROCESSED_TOKENS_FILE = "data/processed_tokens.json"
DISCOVERED_TOKENS_FILE = "data/discovered_tokens.json"
MAX_AGE_HOURS = 72
MIN_MARKET_CAP = 30000  # $30K - Lowered from $50K
MAX_MARKET_CAP = 15000000  # $15M - Increased from $10M 
MIN_VOLUME_5M = 1000  # $1K - Lowered from $2K

class FilterBasedDiscovery:
    """
    Queue-based token discovery system that finds tokens based on 
    filtering criteria rather than keywords.
    """
    
    def __init__(self):
        """Initialize the discovery system"""
        self.session = None
        self.processed_tokens = set()
        self.discovered_tokens = {}
        self.last_discovery_time = 0
        self.discovery_interval = 300  # 5 minutes between full discoveries
        self.last_min_timestamp = 0  # Timestamp for the newest token from last run
        
        # Create data directory if it doesn't exist
        os.makedirs(os.path.dirname(PROCESSED_TOKENS_FILE), exist_ok=True)
        
        # Load processed tokens list
        self._load_processed_tokens()
        self._load_discovered_tokens()
    
    def _load_processed_tokens(self) -> None:
        """Load the list of tokens we've already processed"""
        try:
            if os.path.exists(PROCESSED_TOKENS_FILE):
                with open(PROCESSED_TOKENS_FILE, 'r') as f:
                    data = json.load(f)
                    self.processed_tokens = set(data.get("processed_tokens", []))
                    # Load timestamp of last discovery if available
                    self.last_min_timestamp = data.get("last_min_timestamp", 0)
                logger.info(f"Loaded {len(self.processed_tokens)} processed tokens")
                if self.last_min_timestamp > 0:
                    timestamp_date = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.last_min_timestamp))
                    logger.info(f"Will look for tokens newer than {timestamp_date}")
        except Exception as e:
            logger.error(f"Error loading processed tokens: {e}")
            self.processed_tokens = set()
            self.last_min_timestamp = 0
    
    def _save_processed_tokens(self) -> None:
        """Save the list of tokens we've already processed"""
        try:
            with open(PROCESSED_TOKENS_FILE, 'w') as f:
                json.dump({
                    "processed_tokens": list(self.processed_tokens),
                    "last_updated": time.time(),
                    "last_min_timestamp": self.last_min_timestamp
                }, f)
            logger.info(f"Saved {len(self.processed_tokens)} processed tokens")
        except Exception as e:
            logger.error(f"Error saving processed tokens: {e}")
    
    def _load_discovered_tokens(self) -> None:
        """Load previously discovered tokens that haven't been processed yet"""
        try:
            if os.path.exists(DISCOVERED_TOKENS_FILE):
                with open(DISCOVERED_TOKENS_FILE, 'r') as f:
                    self.discovered_tokens = json.load(f)
                logger.info(f"Loaded {len(self.discovered_tokens)} discovered tokens")
        except Exception as e:
            logger.error(f"Error loading discovered tokens: {e}")
            self.discovered_tokens = {}
    
    def _save_discovered_tokens(self) -> None:
        """Save tokens we've discovered but haven't processed yet"""
        try:
            with open(DISCOVERED_TOKENS_FILE, 'w') as f:
                json.dump(self.discovered_tokens, f)
            logger.info(f"Saved {len(self.discovered_tokens)} discovered tokens")
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {e}")
    
    def mark_token_as_processed(self, token_address: str) -> None:
        """
        Mark a token as processed so we don't select it again
        
        Args:
            token_address: The token address to mark as processed
        """
        if token_address and token_address not in self.processed_tokens:
            self.processed_tokens.add(token_address)
            
            # Remove from discovered tokens if it's there
            if token_address in self.discovered_tokens:
                del self.discovered_tokens[token_address]
                
            # Save both files
            self._save_processed_tokens()
            self._save_discovered_tokens()
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
    
    async def close(self) -> None:
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def discover_tokens(self, force: bool = False) -> Dict[str, Dict[str, Any]]:
        """
        Discover tokens that match our criteria
        
        Args:
            force: Force a new discovery even if it hasn't been long enough
                  since the last one
                  
        Returns:
            Dictionary of token addresses to token data
        """
        current_time = time.time()
        
        # Check if we should do a new discovery
        if not force and current_time - self.last_discovery_time < self.discovery_interval:
            logger.info("Using cached discovered tokens (discovery interval not reached)")
            return self.discovered_tokens
        
        logger.info("Starting new token discovery with filtering criteria")
        
        # Ensure session is active
        await self.ensure_session()
        
        # Clear the current discovered tokens
        self.discovered_tokens = {}
        
        # Track the newest token timestamp
        newest_token_timestamp = 0
        
        # Get tokens using multiple approaches
        await self._discover_tokens_from_recent_pairs()
        await self._discover_tokens_from_new_pairs()
        
        # Find the newest token timestamp
        for token_address, token_data in self.discovered_tokens.items():
            created_at = token_data.get("created_at", 0)
            if created_at > newest_token_timestamp:
                newest_token_timestamp = created_at
        
        # Update timestamp for next discovery run
        if newest_token_timestamp > 0:
            self.last_min_timestamp = newest_token_timestamp
            timestamp_date = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(newest_token_timestamp))
            logger.info(f"Next discovery will look for tokens newer than {timestamp_date}")
        
        # Update last discovery time
        self.last_discovery_time = current_time
        
        # Save discovered tokens and processed tokens (to save timestamp)
        self._save_discovered_tokens()
        self._save_processed_tokens()
        
        logger.info(f"Discovered {len(self.discovered_tokens)} tokens matching criteria")
        return self.discovered_tokens
    
    async def _discover_tokens_from_recent_pairs(self) -> None:
        """Discover tokens from recent pairs endpoint"""
        try:
            # Make browser-like headers
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
                "Accept": "application/json",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://dexscreener.com/",
                "Origin": "https://dexscreener.com"
            }
            
            # Get recent pairs from Solana - try multiple approaches
            endpoints = [
                f"{DEXSCREENER_API_URL}/pairs/solana/recent",
                f"{DEXSCREENER_API_URL}/pairs/solana",
                f"{DEXSCREENER_API_URL}/pairs/trending"
            ]
            
            for url in endpoints:
                async with self.session.get(url, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        
                        logger.info(f"Found {len(pairs)} pairs from endpoint {url}")
                        
                        # Process each pair
                        for pair in pairs:
                            if pair.get("chainId") == "solana":  # Ensure we only process Solana tokens
                                token = self._create_token_from_pair(pair)
                                if token:
                                    # Add to discovered tokens if it passes criteria and isn't processed
                                    self.discovered_tokens[token["address"]] = token
                    else:
                        logger.error(f"Failed to get pairs from {url}: {response.status}")
                        
            # Try to get pairs by DEX (specific to Solana)
            solana_dexes = ["raydium", "orca", "jupiter", "meteora"]
            for dex in solana_dexes:
                url = f"{DEXSCREENER_API_URL}/dex/solana/{dex}"
                async with self.session.get(url, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        
                        logger.info(f"Found {len(pairs)} pairs from DEX {dex}")
                        
                        # Process each pair
                        for pair in pairs:
                            token = self._create_token_from_pair(pair)
                            if token:
                                # Add to discovered tokens if it passes criteria and isn't processed
                                self.discovered_tokens[token["address"]] = token
                    else:
                        logger.error(f"Failed to get pairs from DEX {dex}: {response.status}")
        
        except Exception as e:
            logger.error(f"Error discovering tokens from recent pairs: {e}")
    
    async def _discover_tokens_from_new_pairs(self) -> None:
        """Discover tokens using searches targeted at finding new tokens"""
        try:
            # Make browser-like headers
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
                "Accept": "application/json",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://dexscreener.com/",
                "Origin": "https://dexscreener.com"
            }
            
            # Search queries that often reveal new tokens
            search_queries = [
                # Original queries
                "solana new token",
                "solana launch",
                "solana launch today",
                "solana trending",
                "new sol",
                "sol new",
                
                # New specific queries based on screenshot tokens
                "solana meme",
                "solana ai",
                "solana meta",
                "solana peanut",
                "solana app",
                "solana coin",
                "solana jelly",
                "solana news",
                "solana alpha",
                "solana time",
                "solana play",
                "solana rat",
                "solana pig",
                "solana signal",
                "solana app",
                "solana happy",
                "solana stable",
                "solana group"
            ]
            
            # Try to get top pairs (limited to Solana)
            try:
                url = f"{DEXSCREENER_API_URL}/pairs/solana/gainers"
                async with self.session.get(url, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        
                        logger.info(f"Found {len(pairs)} pairs from gainers")
                        
                        for pair in pairs:
                            token = self._create_token_from_pair(pair)
                            if token:
                                self.discovered_tokens[token["address"]] = token
            except Exception as e:
                logger.error(f"Error getting gainers: {e}")
                
            # Try to get newest pairs directly
            try:
                url = f"{DEXSCREENER_API_URL}/pairs/solana/newest"
                async with self.session.get(url, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        
                        logger.info(f"Found {len(pairs)} pairs from newest endpoint")
                        
                        for pair in pairs:
                            token = self._create_token_from_pair(pair)
                            if token:
                                self.discovered_tokens[token["address"]] = token
            except Exception as e:
                logger.error(f"Error getting newest pairs: {e}")
                
            # Try each search query
            for query in search_queries:
                url = f"{DEXSCREENER_API_URL}/search?q={query}"
                
                async with self.session.get(url, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        
                        logger.info(f"Found {len(pairs)} pairs from search '{query}'")
                        
                        # Process each pair (filter for Solana)
                        for pair in pairs:
                            if pair.get("chainId") == "solana":
                                token = self._create_token_from_pair(pair)
                                if token:
                                    # Add to discovered tokens if it passes criteria and isn't processed
                                    self.discovered_tokens[token["address"]] = token
                    else:
                        logger.error(f"Failed to search for '{query}': {response.status}")
                        
            # Try top volume pairs
            try:
                url = f"{DEXSCREENER_API_URL}/pairs/solana/volume"
                async with self.session.get(url, headers=headers) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        
                        logger.info(f"Found {len(pairs)} pairs from volume endpoint")
                        
                        for pair in pairs:
                            token = self._create_token_from_pair(pair)
                            if token:
                                self.discovered_tokens[token["address"]] = token
            except Exception as e:
                logger.error(f"Error getting volume-sorted pairs: {e}")
                
        except Exception as e:
            logger.error(f"Error discovering tokens from searches: {e}")
    
    def _create_token_from_pair(self, pair: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Create a token data dictionary from a DexScreener pair if it matches our criteria
        
        Args:
            pair: The pair data from DexScreener
            
        Returns:
            Token data dictionary or None if it doesn't match criteria
        """
        try:
            # Extract base token info
            base_token = pair.get("baseToken", {})
            if not base_token or not base_token.get("address"):
                return None
            
            token_address = base_token.get("address")
            
            # Skip if we've already processed this token
            if token_address in self.processed_tokens:
                return None
            
            # Skip if we already have this token in discovered tokens
            if token_address in self.discovered_tokens:
                return None
            
            # Get creation time
            created_at = pair.get("pairCreatedAt", 0)
            if not created_at:
                return None
            
            created_at = created_at / 1000  # Convert from milliseconds
            
            # Check if token is newer than our last discovery run's newest token
            if self.last_min_timestamp > 0 and created_at <= self.last_min_timestamp:
                # Only apply this filter if we have a previous timestamp and we're looking for newer tokens
                # We still want to keep all tokens that match criteria in the initial discovery
                if len(self.discovered_tokens) > 3:  # Only skip if we already have some tokens
                    logger.debug(f"Token {base_token.get('symbol')} older than last run's newest token")
                    return None
            
            # Check token age
            current_time = time.time()
            age_hours = (current_time - created_at) / 3600
            
            if age_hours > MAX_AGE_HOURS:
                logger.debug(f"Token {base_token.get('symbol')} too old: {age_hours:.1f} hours")
                return None
            
            # Get market cap
            market_cap = float(pair.get("fdv", 0))
            
            # Check market cap
            if market_cap < MIN_MARKET_CAP:
                logger.debug(f"Token {base_token.get('symbol')} market cap too low: ${market_cap:,.0f}")
                return None
            
            if market_cap > MAX_MARKET_CAP:
                logger.debug(f"Token {base_token.get('symbol')} market cap too high: ${market_cap:,.0f}")
                return None
            
            # Get volume data
            volume_data = pair.get("volume", {})
            volume_5m = 0
            
            if isinstance(volume_data, dict):
                volume_5m = float(volume_data.get("m5", 0))
                if volume_5m == 0:
                    volume_5m = float(volume_data.get("h24", 0)) / 288  # Estimate from 24h
            
            # Check 5min volume
            if volume_5m < MIN_VOLUME_5M:
                logger.debug(f"Token {base_token.get('symbol')} 5min volume too low: ${volume_5m:,.0f}")
                return None
            
            # Create token data
            token = {
                "address": token_address,
                "name": base_token.get("name", "Unknown"),
                "symbol": base_token.get("symbol", "UNK"),
                "market_cap": market_cap,
                "price": float(base_token.get("priceUsd", 0)),
                "volume_5m": volume_5m,
                "created_at": created_at,
                "discovered_at": current_time,
                "liquidity_usd": float(pair.get("liquidity", {}).get("usd", 0)),
                "dex": pair.get("dexId", "unknown"),
                "pair_address": pair.get("pairAddress", ""),
                "chain_id": pair.get("chainId", "solana")
            }
            
            logger.info(f"Found token that matches criteria: {token['symbol']} (${token['address']}) - "
                      f"Age: {age_hours:.1f}h, MC: ${market_cap:,.0f}, Vol: ${volume_5m:,.0f}")
            
            return token
            
        except Exception as e:
            logger.error(f"Error creating token from pair: {e}")
            return None
    
    async def get_next_token(self) -> Optional[Dict[str, Any]]:
        """
        Get the next unprocessed token from the discovery system
        
        Returns:
            Token data or None if no tokens are available
        """
        # Discover tokens if needed
        tokens = await self.discover_tokens()
        
        if not tokens:
            logger.warning("No tokens available for processing")
            return None
        
        # Get list of unprocessed tokens
        unprocessed_tokens = [addr for addr in tokens.keys() if addr not in self.processed_tokens]
        
        if not unprocessed_tokens:
            logger.warning("All discovered tokens have been processed")
            return None
        
        # Randomly select a token
        random_address = random.choice(unprocessed_tokens)
        selected_token = tokens.get(random_address)
        
        if selected_token:
            logger.info(f"Selected token for processing: {selected_token['symbol']} ({selected_token['address']})")
        
        return selected_token

async def test_discovery():
    """Test the filter-based discovery system"""
    discovery = FilterBasedDiscovery()
    
    try:
        # Discover tokens
        logger.info("Discovering tokens...")
        tokens = await discovery.discover_tokens(force=True)
        
        logger.info(f"Discovered {len(tokens)} tokens total")
        
        # Get a token for processing
        logger.info("Getting a token for processing...")
        token = await discovery.get_next_token()
        
        if token:
            logger.info(f"Selected token: {token['symbol']} ({token['name']})")
            logger.info(f"Market Cap: ${token['market_cap']:,.0f}")
            logger.info(f"5min Volume: ${token['volume_5m']:,.0f}")
            logger.info(f"Age: {(time.time() - token['created_at']) / 3600:.1f} hours")
            
            # Mark as processed
            logger.info(f"Marking token as processed: {token['address']}")
            discovery.mark_token_as_processed(token['address'])
            
            # Get another token
            logger.info("Getting another token...")
            token2 = await discovery.get_next_token()
            
            if token2:
                logger.info(f"Selected second token: {token2['symbol']} ({token2['name']})")
                logger.info(f"Market Cap: ${token2['market_cap']:,.0f}")
                logger.info(f"5min Volume: ${token2['volume_5m']:,.0f}")
                logger.info(f"Age: {(time.time() - token2['created_at']) / 3600:.1f} hours")
            else:
                logger.info("No more tokens available")
        else:
            logger.info("No tokens available for processing")
    
    finally:
        await discovery.close()

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(test_discovery())
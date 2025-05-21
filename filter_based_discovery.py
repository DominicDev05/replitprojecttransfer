#!/usr/bin/env python3
"""
Filter-Based Token Discovery System

This module implements a token discovery approach that uses filtering criteria
rather than keywords to find promising tokens on Solana.

Key features:
1. Configurable filtering criteria (age, market cap, volume, etc.)
2. Multi-source discovery (uses multiple data sources)
3. Token tracking to avoid duplicate processing
4. Automatic timestamp-based prioritization of newer tokens
"""

import os
import json
import time
import random
import logging
import asyncio
from typing import Dict, List, Any, Optional, Set
from datetime import datetime

# Import API clients
from adaptive_dexscreener_client import AdaptiveDexScreenerClient
from adaptive_birdeye_client import AdaptiveBirdEyeClient
from adaptive_jupiter_client import AdaptiveJupiterClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/filter_discovery.log")
    ]
)
logger = logging.getLogger("filter_discovery")

# Create necessary directories
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)
os.makedirs("token_cache", exist_ok=True)

# Constants
DISCOVERY_CACHE_FILE = "token_cache/discovery_cache.json"
PROCESSED_TOKENS_FILE = "token_cache/processed_tokens.json"
DISCOVERED_TOKENS_FILE = "token_cache/discovered_tokens.json"

class FilterBasedDiscovery:
    """
    Filter-based token discovery system that finds promising tokens
    based on configurable criteria rather than keywords.
    """
    
    def __init__(self):
        """Initialize the filter-based discovery system"""
        # Initialize API clients
        self.dexscreener = AdaptiveDexScreenerClient()
        self.birdeye = AdaptiveBirdEyeClient()
        self.jupiter = AdaptiveJupiterClient()
        
        # Discovery criteria
        self.criteria = {
            "max_age_hours": 72,  # Maximum age in hours
            "min_market_cap": 30000,  # Minimum market cap in USD (lowered from 50K)
            "max_market_cap": 15000000,  # Maximum market cap in USD (raised from 10M)
            "min_volume_5m": 1000,  # Minimum 5-minute volume in USD (lowered from 2K)
            "min_liquidity": 5000  # Minimum liquidity in USD
        }
        
        # Token tracking
        self.discovered_tokens = {}  # Maps token address to token data
        self.processed_tokens = set()  # Set of processed token addresses
        self.discovery_timestamp = 0  # Last discovery timestamp
        
        # Discovery queue (for token-by-token processing)
        self.discovery_queue = []
        
        # Load cached data
        self._load_cache()
        
        logger.info("Initialized FilterBasedDiscovery")
        logger.info(f"Discovery criteria: {self.criteria}")
    
    def _load_cache(self):
        """Load cached discovery data"""
        try:
            # Load discovered tokens
            if os.path.exists(DISCOVERED_TOKENS_FILE):
                with open(DISCOVERED_TOKENS_FILE, "r") as f:
                    self.discovered_tokens = json.load(f)
                logger.info(f"Loaded {len(self.discovered_tokens)} discovered tokens from cache")
            
            # Load processed tokens
            if os.path.exists(PROCESSED_TOKENS_FILE):
                with open(PROCESSED_TOKENS_FILE, "r") as f:
                    self.processed_tokens = set(json.load(f))
                logger.info(f"Loaded {len(self.processed_tokens)} processed tokens from cache")
            
            # Load discovery metadata
            if os.path.exists(DISCOVERY_CACHE_FILE):
                with open(DISCOVERY_CACHE_FILE, "r") as f:
                    cache = json.load(f)
                    self.discovery_timestamp = cache.get("timestamp", 0)
                logger.info(f"Loaded discovery cache (timestamp: {self.discovery_timestamp})")
            
        except Exception as e:
            logger.error(f"Error loading discovery cache: {e}")
    
    def _save_cache(self):
        """Save discovery data to cache"""
        try:
            # Save discovery metadata
            with open(DISCOVERY_CACHE_FILE, "w") as f:
                json.dump({
                    "timestamp": self.discovery_timestamp,
                    "criteria": self.criteria,
                    "tokens_count": len(self.discovered_tokens)
                }, f, indent=2)
            
            # Save discovered tokens
            with open(DISCOVERED_TOKENS_FILE, "w") as f:
                json.dump(self.discovered_tokens, f, indent=2)
            
            # Save processed tokens
            with open(PROCESSED_TOKENS_FILE, "w") as f:
                json.dump(list(self.processed_tokens), f, indent=2)
            
            # logger.info("Saved discovery cache")
            
        except Exception as e:
            logger.error(f"Error saving discovery cache: {e}")
    
    def mark_token_as_processed(self, token_address: str):
        """
        Mark a token as processed so it won't be returned again
        
        Args:
            token_address: Token address to mark as processed
        """
        if token_address in self.discovered_tokens:
            if token_address not in self.processed_tokens:
                self.processed_tokens.add(token_address)
                # Remove from discovery queue if present
                self.discovery_queue = [t for t in self.discovery_queue if t["address"] != token_address]
                self._save_cache()
                # logger.info(f"Marked token {token_address} as processed")
    
    async def ensure_sessions(self):
        """Ensure all API client sessions are initialized"""
        if hasattr(self.dexscreener, 'ensure_session'):
            await self.dexscreener.ensure_session()
        if hasattr(self.birdeye, 'ensure_session'):
            await self.birdeye.ensure_session()
        if hasattr(self.jupiter, 'ensure_session'):
            await self.jupiter.ensure_session()
    
    async def close(self):
        """Close all API client sessions"""
        if hasattr(self.dexscreener, 'close'):
            await self.dexscreener.close()
        if hasattr(self.birdeye, 'close'):
            await self.birdeye.close()
        if hasattr(self.jupiter, 'close'):
            await self.jupiter.close()
    
    async def _discover_with_dexscreener(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using DexScreener
        
        Returns:
            List of discovered tokens
        """
        try:
            await self.ensure_sessions()
            
            logger.info("Discovering new tokens with DexScreener")
            
            # Get recent tokens from DexScreener
            tokens = await self.dexscreener.get_recent_tokens()
            
            if not tokens:
                logger.warning("DexScreener returned no tokens")
                return []
            
            logger.info(f"DexScreener returned {len(tokens)} tokens")
            
            # Filter tokens based on criteria
            filtered_tokens = []
            
            for token in tokens:
                try:
                    # Extract token data
                    address = token.get("address")
                    
                    # Skip if already processed
                    if address in self.processed_tokens:
                        continue
                    
                    # Skip if already discovered
                    if address in self.discovered_tokens:
                        continue
                    
                    # Extract token metrics
                    price = token.get("price", 0)
                    market_cap = token.get("market_cap", 0)
                    volume_5m = token.get("volume_5m", 0)
                    liquidity = token.get("liquidity_usd", 0)
                    created_at = token.get("created_at", 0)
                    
                    # Calculate token age in hours
                    current_time = time.time()
                    age_hours = (current_time - created_at) / 3600 if created_at > 0 else 999
                    
                    # Apply filtering criteria
                    if (
                        address and
                        age_hours <= self.criteria["max_age_hours"] and
                        market_cap >= self.criteria["min_market_cap"] and
                        market_cap <= self.criteria["max_market_cap"] and
                        volume_5m >= self.criteria["min_volume_5m"] and
                        liquidity >= self.criteria["min_liquidity"]
                    ):
                        # Add discovery metadata
                        token["discovery_source"] = "dexscreener"
                        token["discovery_time"] = current_time
                        token["age_hours"] = age_hours
                        
                        filtered_tokens.append(token)
                except Exception as e:
                    logger.error(f"Error filtering DexScreener token: {e}")
            
            logger.info(f"Filtered {len(filtered_tokens)} tokens from DexScreener matching criteria")
            return filtered_tokens
            
        except Exception as e:
            logger.error(f"Error discovering tokens with DexScreener: {e}")
            return []
    
    async def _discover_with_birdeye(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using BirdEye
        
        Returns:
            List of discovered tokens
        """
        try:
            await self.ensure_sessions()
            
            logger.info("Discovering new tokens with BirdEye")
            
            # Get recent tokens from BirdEye - check if method exists
            if hasattr(self.birdeye, 'find_new_tokens'):
                tokens = await self.birdeye.find_new_tokens(max_age_hours=self.criteria["max_age_hours"])
            elif hasattr(self.birdeye, 'search_tokens'):
                # Fallback to search_tokens with common meme terms
                search_terms = ["meme", "pepe", "doge", "cat", "ai", "elon", "sol"]
                all_tokens = []
                for term in search_terms:
                    results = await self.birdeye.search_tokens(term)
                    if results:
                        all_tokens.extend(results)
                tokens = all_tokens
            else:
                logger.warning("BirdEye client does not support token discovery methods")
                tokens = []
            
            if not tokens:
                logger.warning("BirdEye returned no tokens")
                return []
            
            logger.info(f"BirdEye returned {len(tokens)} tokens")
            
            # Filter tokens based on criteria
            filtered_tokens = []
            
            for token in tokens:
                try:
                    # Extract token data
                    address = token.get("address")
                    
                    # Skip if already processed
                    if address in self.processed_tokens:
                        continue
                    
                    # Skip if already discovered
                    if address in self.discovered_tokens:
                        continue
                    
                    # Extract token metrics
                    market_cap = token.get("market_cap", 0)
                    volume_5m = token.get("volume_5m", 0)
                    liquidity = token.get("liquidity_usd", 0)
                    created_at = token.get("created_at", 0)
                    
                    # Calculate token age in hours
                    current_time = time.time()
                    age_hours = (current_time - created_at) / 3600 if created_at > 0 else 999
                    
                    # Apply filtering criteria
                    if (
                        address and
                        age_hours <= self.criteria["max_age_hours"] and
                        market_cap >= self.criteria["min_market_cap"] and
                        market_cap <= self.criteria["max_market_cap"] and
                        volume_5m >= self.criteria["min_volume_5m"] and
                        liquidity >= self.criteria["min_liquidity"]
                    ):
                        # Add discovery metadata
                        token["discovery_source"] = "birdeye"
                        token["discovery_time"] = current_time
                        token["age_hours"] = age_hours
                        
                        filtered_tokens.append(token)
                except Exception as e:
                    logger.error(f"Error filtering BirdEye token: {e}")
            
            logger.info(f"Filtered {len(filtered_tokens)} tokens from BirdEye matching criteria")
            return filtered_tokens
            
        except Exception as e:
            logger.error(f"Error discovering tokens with BirdEye: {e}")
            return []
    
    async def _discover_with_jupiter(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using Jupiter
        
        Returns:
            List of discovered tokens
        """
        try:
            await self.ensure_sessions()
            
            logger.info("Discovering new tokens with Jupiter")
            
            # Get recent tokens from Jupiter - check if method exists
            tokens = []
            if hasattr(self.jupiter, 'get_recent_tokens'):
                tokens = await self.jupiter.get_recent_tokens()
            else:
                logger.warning("Jupiter client does not support get_recent_tokens method")
                # Try any other available methods
                if hasattr(self.jupiter, 'get_tokens'):
                    tokens = await self.jupiter.get_tokens()
                elif hasattr(self.jupiter, 'search_tokens'):
                    # Fallback to search with common meme terms
                    search_terms = ["meme", "sol", "coin", "ai"]
                    all_tokens = []
                    for term in search_terms:
                        results = await self.jupiter.search_tokens(term)
                        if results:
                            all_tokens.extend(results)
                    tokens = all_tokens
            
            if not tokens:
                logger.warning("Jupiter returned no tokens")
                return []
            
            logger.info(f"Jupiter returned {len(tokens)} tokens")
            
            # Filter tokens based on criteria
            filtered_tokens = []
            
            for token in tokens:
                try:
                    # Extract token data
                    address = token.get("address")
                    
                    # Skip if already processed
                    if address in self.processed_tokens:
                        continue
                    
                    # Skip if already discovered
                    if address in self.discovered_tokens:
                        continue
                    
                    # Extract token metrics
                    market_cap = token.get("market_cap", 0)
                    volume_5m = token.get("volume_5m", 0)
                    liquidity = token.get("liquidity_usd", 0)
                    created_at = token.get("created_at", 0)
                    
                    # Calculate token age in hours
                    current_time = time.time()
                    age_hours = (current_time - created_at) / 3600 if created_at > 0 else 999
                    
                    # Apply filtering criteria
                    if (
                        address and
                        age_hours <= self.criteria["max_age_hours"] and
                        market_cap >= self.criteria["min_market_cap"] and
                        market_cap <= self.criteria["max_market_cap"] and
                        volume_5m >= self.criteria["min_volume_5m"] and
                        liquidity >= self.criteria["min_liquidity"]
                    ):
                        # Add discovery metadata
                        token["discovery_source"] = "jupiter"
                        token["discovery_time"] = current_time
                        token["age_hours"] = age_hours
                        
                        filtered_tokens.append(token)
                except Exception as e:
                    logger.error(f"Error filtering Jupiter token: {e}")
            
            logger.info(f"Filtered {len(filtered_tokens)} tokens from Jupiter matching criteria")
            return filtered_tokens
            
        except Exception as e:
            logger.error(f"Error discovering tokens with Jupiter: {e}")
            return []
    
    async def discover_tokens(self, force: bool = False) -> List[Dict[str, Any]]:
        """
        Discover tokens from multiple sources based on filtering criteria
        
        Args:
            force: Force discovery even if it was recently done
            
        Returns:
            List of discovered tokens
        """
        current_time = time.time()
        
        # Check if we need to perform discovery (at least 5 minutes since last)
        if not force and current_time - self.discovery_timestamp < 300:
            logger.info("Skipping discovery, was done recently")
            return list(self.discovered_tokens.values())
        
        logger.info("Starting token discovery with filter-based approach")
        
        # Get tokens from each source
        dexscreener_tokens = await self._discover_with_dexscreener()
        birdeye_tokens = await self._discover_with_birdeye()
        jupiter_tokens = await self._discover_with_jupiter()
        
        all_tokens = []
        all_tokens.extend(dexscreener_tokens)
        all_tokens.extend(birdeye_tokens)
        all_tokens.extend(jupiter_tokens)
        
        # Remove duplicates by address
        unique_tokens = {}
        for token in all_tokens:
            address = token.get("address")
            if address and address not in unique_tokens:
                unique_tokens[address] = token
        
        logger.info(f"Discovered {len(unique_tokens)} unique tokens in total")
        
        # Add to discovered tokens
        for address, token in unique_tokens.items():
            if address not in self.discovered_tokens and address not in self.processed_tokens:
                self.discovered_tokens[address] = token
                
                # Add to discovery queue if not already there
                if not any(t.get("address") == address for t in self.discovery_queue):
                    self.discovery_queue.append(token)
        
        # Sort discovery queue by age (newest first)
        self.discovery_queue.sort(key=lambda t: t.get("created_at", 0), reverse=True)
        
        # Update discovery timestamp
        self.discovery_timestamp = current_time
        
        # Save cache
        self._save_cache()
        
        logger.info(f"Token discovery complete: {len(self.discovered_tokens)} total discovered, {len(self.discovery_queue)} in queue")
        return list(self.discovered_tokens.values())
    
    async def get_next_token(self) -> Optional[Dict[str, Any]]:
        """
        Get the next token for processing
        
        Returns:
            Next token or None if no tokens available
        """
        # Check if discovery queue is empty - run discovery if needed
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

async def test_discovery():
    """Test the filter-based discovery system"""
    discovery = FilterBasedDiscovery()
    
    try:
        # Discover tokens
        tokens = await discovery.discover_tokens(force=True)
        
        logger.info(f"Discovered {len(tokens)} tokens")
        
        # Get tokens one by one
        tokens_processed = 0
        while tokens_processed < 5:
            token = await discovery.get_next_token()
            
            if not token:
                logger.warning("No more tokens available")
                break
            
            # Print token info
            logger.info(f"Token {tokens_processed+1}: {token['symbol']} ({token['name']})")
            logger.info(f"  Address: {token['address']}")
            logger.info(f"  Price: ${token.get('price', 0)}")
            logger.info(f"  Market Cap: ${token.get('market_cap', 0):,.0f}")
            logger.info(f"  Volume (5m): ${token.get('volume_5m', 0):,.0f}")
            logger.info(f"  Age: {token.get('age_hours', 0):.1f} hours")
            logger.info(f"  Discovery Source: {token.get('discovery_source', 'unknown')}")
            
            # Mark as processed
            discovery.mark_token_as_processed(token['address'])
            
            tokens_processed += 1
        
    finally:
        await discovery.close()

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(test_discovery())
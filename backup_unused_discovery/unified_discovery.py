#!/usr/bin/env python3
"""
Unified Solana Token Discovery

This module provides a unified approach to Solana token discovery
using multiple sources (Solana Tracker, DexScreener, BirdEye)
with automatic fallback and error handling.
"""

import os
import time
import json
import asyncio
import logging
import random
from datetime import datetime
from typing import Dict, Any, List, Optional

import aiohttp

# Import our improved Solana Tracker
from improved_solana_tracker import ImprovedSolanaTrackerDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='unified_discovery.log'
)
logger = logging.getLogger("unified_discovery")

# Add console output
console = logging.StreamHandler()
console.setLevel(logging.INFO)
console.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
logger.addHandler(console)

class UnifiedDiscovery:
    """
    Unified token discovery system using multiple sources.
    """
    
    def __init__(self):
        """Initialize the unified discovery system"""
        self.solana_tracker = ImprovedSolanaTrackerDiscovery()
        self.processed_tokens = set()
        self.processed_tokens_file = "unified_processed_tokens.json"
        self.token_cache_file = "unified_token_cache.json"
        self.token_cache = {}
        self.last_cache_save = 0
        self.discovery_queue = []
        
        # Default discovery criteria
        self.default_criteria = {
            "max_age_hours": 168,  # Less than 7 days old (more lenient)
            "min_market_cap": 10000,  # At least $10K market cap (lower threshold)
            "max_market_cap": 20000000,  # Up to $20M market cap (higher ceiling)
            "min_volume_5m": 100,  # At least $100 5-min volume (lower threshold)
            "min_liquidity": 2000,  # At least $2K liquidity (lower threshold)
        }
        
        # Load cached data
        self._load_processed_tokens()
        self._load_token_cache()
    
    def _load_processed_tokens(self):
        """Load processed tokens from file"""
        try:
            with open(self.processed_tokens_file, "r") as f:
                self.processed_tokens = set(json.load(f))
            logger.info(f"Loaded {len(self.processed_tokens)} processed tokens")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No processed tokens file found, starting fresh")
            self.processed_tokens = set()
    
    def _save_processed_tokens(self):
        """Save processed tokens to file"""
        with open(self.processed_tokens_file, "w") as f:
            json.dump(list(self.processed_tokens), f)
        logger.info(f"Saved {len(self.processed_tokens)} processed tokens")
    
    def _load_token_cache(self):
        """Load token cache from file"""
        try:
            with open(self.token_cache_file, "r") as f:
                self.token_cache = json.load(f)
            logger.info(f"Loaded {len(self.token_cache)} cached tokens")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No token cache found, starting fresh")
            self.token_cache = {}
    
    def _save_token_cache(self):
        """Save token cache to file"""
        current_time = time.time()
        if current_time - self.last_cache_save < 60:
            return
        
        with open(self.token_cache_file, "w") as f:
            json.dump(self.token_cache, f)
        
        self.last_cache_save = current_time
        logger.info(f"Saved {len(self.token_cache)} cached tokens")
    
    async def discover_tokens(self, criteria: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Discover tokens using available discovery methods.
        
        Args:
            criteria: Discovery criteria (optional)
            
        Returns:
            List of discovered tokens
        """
        # Use default criteria if none provided
        if criteria is None:
            criteria = self.default_criteria.copy()
        
        logger.info(f"Starting token discovery with criteria: {criteria}")
        all_tokens = []
        unique_tokens = {}
        
        # Try discovery with Solana Tracker
        try:
            logger.info("Using Solana Tracker for discovery...")
            tracker_tokens = await self.solana_tracker.discover_tokens(criteria)
            logger.info(f"Found {len(tracker_tokens)} tokens via Solana Tracker")
            all_tokens.extend(tracker_tokens)
        except Exception as e:
            logger.error(f"Error with Solana Tracker discovery: {e}")
        
        # TODO: Add more discovery methods here (DexScreener, BirdEye, etc.)
        
        # Process and filter tokens
        for token in all_tokens:
            address = token.get('address')
            if not address:
                continue
                
            # Skip already processed tokens
            if address in self.processed_tokens:
                continue
                
            # Filter by criteria
            if self._matches_criteria(token, criteria):
                # Add to unique tokens, prioritizing newer discoveries for duplicates
                if address not in unique_tokens or token.get('discovered_at', 0) > unique_tokens[address].get('discovered_at', 0):
                    unique_tokens[address] = token
        
        # Update token cache
        for address, token in unique_tokens.items():
            self.token_cache[address] = token
        
        self._save_token_cache()
        
        # Convert to list
        discovered_tokens = list(unique_tokens.values())
        
        # Add to discovery queue
        self.discovery_queue.extend(discovered_tokens)
        
        logger.info(f"Discovered {len(discovered_tokens)} unique new tokens")
        return discovered_tokens
    
    def _matches_criteria(self, token: Dict[str, Any], criteria: Dict[str, Any]) -> bool:
        """
        Check if a token matches the discovery criteria.
        
        Args:
            token: Token data
            criteria: Discovery criteria
            
        Returns:
            Whether the token matches the criteria
        """
        # Market cap criteria
        market_cap = token.get('market_cap', 0)
        min_market_cap = criteria.get('min_market_cap', 0)
        max_market_cap = criteria.get('max_market_cap', float('inf'))
        if market_cap < min_market_cap or market_cap > max_market_cap:
            return False
        
        # Age criteria
        created_at = token.get('created_at', 0)
        max_age_hours = criteria.get('max_age_hours', 72)
        if created_at > 0:
            age_hours = (time.time() - created_at) / 3600
            if age_hours > max_age_hours:
                return False
        
        # Volume criteria
        volume_5m = token.get('volume_5m', 0)
        min_volume_5m = criteria.get('min_volume_5m', 0)
        if volume_5m < min_volume_5m:
            return False
        
        # Liquidity criteria
        liquidity = token.get('liquidity_usd', 0)
        min_liquidity = criteria.get('min_liquidity', 0)
        if liquidity < min_liquidity:
            return False
        
        return True
    
    async def get_next_token(self) -> Optional[Dict[str, Any]]:
        """
        Get the next token for processing.
        
        Returns:
            Token data or None if no tokens available
        """
        # If queue is empty, try to discover more tokens
        if not self.discovery_queue:
            await self.discover_tokens()
        
        # Get next token from queue
        if self.discovery_queue:
            token = self.discovery_queue.pop(0)
            address = token.get('address', '')
            
            # Mark as processed so we don't re-discover it
            if address:
                self.processed_tokens.add(address)
                self._save_processed_tokens()
            
            logger.info(f"Selected token for processing: {token.get('symbol', 'Unknown')} ({address})")
            return token
        
        logger.warning("No tokens available for processing")
        return None
    
    async def close(self):
        """Close all resources"""
        await self.solana_tracker.close()
        logger.info("Closed all resources")

async def test_unified_discovery():
    """Test the unified discovery system"""
    discovery = UnifiedDiscovery()
    
    try:
        print("\n===== TESTING UNIFIED DISCOVERY =====\n")
        
        # Discover tokens
        print("Discovering tokens...")
        tokens = await discovery.discover_tokens()
        
        if tokens:
            print(f"\nDiscovered {len(tokens)} tokens that match our criteria:")
            
            # Show the top 5 tokens
            for i, token in enumerate(tokens[:5]):
                print(f"\nToken {i+1}: {token['name']} ({token['symbol']})")
                print(f"Address: {token['address']}")
                print(f"Market Cap: ${token['market_cap']:,.2f}")
                print(f"Price: ${token['price']:,.10f}")
                print(f"Age: {token['age_hours']:.1f} hours")
                print(f"Volume (24h): ${token['volume_24h']:,.2f}")
            
            # Save to file for inspection
            with open("discovered_tokens_unified.json", "w") as f:
                json.dump(tokens, f, indent=2)
                print(f"\nSaved all {len(tokens)} tokens to discovered_tokens_unified.json")
            
            # Test getting tokens one by one for processing
            print("\nGetting next token for processing:")
            token = await discovery.get_next_token()
            if token:
                print(f"Next token: {token['name']} ({token['symbol']})")
                print(f"Address: {token['address']}")
            
        else:
            print("No tokens found matching our criteria.")
    
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(test_unified_discovery())
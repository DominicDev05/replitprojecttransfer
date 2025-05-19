"""
Rate-Limited Token Discovery

This module provides a token discovery system that respects API rate limits
while still finding new tokens through intelligent querying strategies.
"""

import os
import json
import time
import asyncio
import logging
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("rate_limited_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("rate_limited_discovery")

# Create data directories
os.makedirs("data/token_tracking", exist_ok=True)

class TokenSearch:
    """
    Rate-limited token discovery that respects API limits.
    """
    
    def __init__(self):
        """Initialize the token search system"""
        # Token tracking
        self.tracked_tokens_file = "data/token_tracking/tracked_tokens.json"
        self.tracked_tokens = {}
        self.tracked_addresses = set()
        self.discovery_times = {}
        
        # API rate limiting
        self.query_timestamps = []
        self.max_queries_per_minute = 20
        self.query_window = 60  # seconds
        self.backoff_time = 0
        self.retries = 0
        self.max_retries = 3
        
        # Search configuration
        self.search_queries = [
            # Various timed queries for recent tokens
            "solana new token",
            "solana recent launch",
            "solana fair launch",
            "solana trending", 
            "solana pump token",
            "solana memecoin",
            
            # Exchange-specific queries
            "raydium new listing",
            "jupiter new token",
            "orca new pool",
            
            # Theme-based queries
            "solana meme token",
            "solana cat token",
            "solana dog token",
            "solana elon token",
            "solana pepe token",
            
            # Narrative-based queries
            "solana airdrop token",
            "solana staking token"
        ]
        
        # Token filters
        self.filter_criteria = {
            "market_cap": {
                "min": 20000,   # Reduced from $40K to $20K
                "max": 15000000  # $15M unchanged
            },
            "volume": {
                "min_5min": 500,  # Reduced from $2K to $500
            },
            "age": {
                "max_hours": 96  # Increased from 72 to 96 hours
            }
        }
        
        # Load tracked tokens
        self._load_tracked_tokens()
        
        logger.info("Rate-limited token discovery initialized")
    
    def _load_tracked_tokens(self):
        """Load tracked tokens from file"""
        try:
            if os.path.exists(self.tracked_tokens_file):
                with open(self.tracked_tokens_file, "r") as f:
                    data = json.load(f)
                    
                    self.tracked_tokens = data.get("tokens", {})
                    self.discovery_times = data.get("times", {})
                    
                    # Build address set for faster checking
                    self.tracked_addresses = set(self.tracked_tokens.keys())
                    
                logger.info(f"Loaded {len(self.tracked_tokens)} tracked tokens")
            else:
                logger.info("No tracked tokens file found, starting fresh")
        except Exception as e:
            logger.error(f"Error loading tracked tokens: {e}")
    
    def _save_tracked_tokens(self):
        """Save tracked tokens to file"""
        try:
            data = {
                "tokens": self.tracked_tokens,
                "times": self.discovery_times
            }
            
            with open(self.tracked_tokens_file, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info(f"Saved {len(self.tracked_tokens)} tracked tokens")
        except Exception as e:
            logger.error(f"Error saving tracked tokens: {e}")
    
    def track_token(self, token: Dict[str, Any]) -> bool:
        """
        Track a token.
        
        Args:
            token: Token data
            
        Returns:
            True if token is newly tracked, False if already tracked
        """
        address = token.get("address")
        
        if not address:
            logger.warning("Token missing address, cannot track")
            return False
            
        is_new = address not in self.tracked_addresses
        now = time.time()
        
        # Update tracking data
        self.tracked_tokens[address] = token
        self.tracked_addresses.add(address)
        
        # Set discovery time if not already set
        if address not in self.discovery_times:
            self.discovery_times[address] = now
            
        # Save if token is new
        if is_new:
            self._save_tracked_tokens()
            
        return is_new
    
    def is_token_new(self, token_address: str, hours: int = 24) -> bool:
        """
        Check if a token is recently discovered (within specified hours).
        
        Args:
            token_address: Token address
            hours: Hours threshold
            
        Returns:
            True if token is new
        """
        if token_address not in self.discovery_times:
            return True
            
        threshold = time.time() - (hours * 3600)
        first_seen = self.discovery_times.get(token_address, 0)
        
        return first_seen >= threshold
    
    def get_new_tokens(self, hours: int = 24) -> List[Dict[str, Any]]:
        """
        Get tokens discovered within the specified hours.
        
        Args:
            hours: Hours threshold
            
        Returns:
            List of recently discovered tokens
        """
        threshold = time.time() - (hours * 3600)
        new_tokens = []
        
        for address, discovery_time in self.discovery_times.items():
            if discovery_time >= threshold:
                token = self.tracked_tokens.get(address)
                if token:
                    new_tokens.append(token)
                    
        return new_tokens
    
    async def can_query_api(self) -> bool:
        """
        Check if we can query the API without exceeding rate limits.
        
        Returns:
            True if we can query, False if we need to wait
        """
        now = time.time()
        
        # Remove timestamps outside the window
        self.query_timestamps = [t for t in self.query_timestamps if now - t <= self.query_window]
        
        # Check if we're in backoff period
        if self.backoff_time > now:
            logger.info(f"In backoff period, waiting until {datetime.fromtimestamp(self.backoff_time)}")
            await asyncio.sleep(1)  # Short sleep to avoid busy-waiting
            return False
            
        # Check if we've hit the rate limit
        if len(self.query_timestamps) >= self.max_queries_per_minute:
            oldest = min(self.query_timestamps)
            wait_time = self.query_window - (now - oldest) + 1  # Add 1 second buffer
            
            logger.info(f"Rate limit reached ({len(self.query_timestamps)} queries in the last minute), waiting {wait_time:.1f}s")
            
            # Set backoff time
            self.backoff_time = now + wait_time
            
            await asyncio.sleep(1)  # Short sleep to avoid busy-waiting
            return False
            
        # We can make a query
        return True
    
    def record_query(self):
        """Record a query timestamp"""
        self.query_timestamps.append(time.time())
    
    def record_success(self):
        """Record a successful API query"""
        self.retries = 0  # Reset retry counter
    
    def record_error(self, status_code: int) -> int:
        """
        Record an API error and calculate backoff time.
        
        Args:
            status_code: HTTP status code
            
        Returns:
            Backoff time in seconds
        """
        now = time.time()
        
        # Increment retry counter
        self.retries += 1
        
        # Calculate backoff time based on status code
        if status_code == 429:  # Rate limit exceeded
            # Exponential backoff for rate limits
            backoff = min(60 * 2 ** self.retries, 900)  # Max 15 minutes
            logger.warning(f"Rate limit (429) exceeded, backing off for {backoff}s")
        elif status_code >= 500:  # Server error
            # Linear backoff for server errors
            backoff = min(30 * self.retries, 300)  # Max 5 minutes
            logger.warning(f"Server error ({status_code}), backing off for {backoff}s")
        else:  # Other errors
            # Small backoff for other errors
            backoff = min(5 * self.retries, 60)  # Max 1 minute
            logger.warning(f"API error ({status_code}), backing off for {backoff}s")
            
        # Set backoff time
        self.backoff_time = now + backoff
        
        return backoff
    
    def filter_token(self, token: Dict[str, Any]) -> bool:
        """
        Filter token by criteria.
        
        Args:
            token: Token data
            
        Returns:
            True if token meets criteria, False otherwise
        """
        try:
            # Extract token data
            market_cap = float(token.get("market_cap", 0))
            volume_5m = float(token.get("_parsed_volume_5m", 0))
            age_hours = float(token.get("age_hours", 0))
            
            # Apply filters
            if market_cap < self.filter_criteria["market_cap"]["min"]:
                return False
                
            if market_cap > self.filter_criteria["market_cap"]["max"]:
                return False
                
            if volume_5m < self.filter_criteria["volume"]["min_5min"]:
                return False
                
            if age_hours > self.filter_criteria["age"]["max_hours"]:
                return False
                
            return True
            
        except Exception as e:
            logger.error(f"Error filtering token: {e}")
            return False
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new tokens using rate-limited API queries.
        
        Returns:
            List of discovered tokens
        """
        from optimized_dex_discovery import OptimizedDexDiscovery
        
        # Initialize DexScreener client
        dex_discovery = OptimizedDexDiscovery()
        await dex_discovery.ensure_session()
        
        discovered_tokens = []
        discovered_addresses = set()
        
        try:
            # Random shuffle queries to avoid always hitting the same endpoints
            queries = list(self.search_queries)
            random.shuffle(queries)
            
            # Process each query
            for query in queries:
                # Check if we can query the API
                while not await self.can_query_api():
                    await asyncio.sleep(1)
                    
                try:
                    # Record query
                    self.record_query()
                    
                    # Make request with retry handling
                    max_retries = 3
                    for attempt in range(max_retries):
                        try:
                            logger.info(f"Querying with search term: '{query}'")
                            
                            # Use the keyword to find tokens
                            tokens = await dex_discovery.find_new_tokens(
                                max_age_hours=self.filter_criteria["age"]["max_hours"],
                                keywords=[query]
                            )
                            
                            # Record success
                            self.record_success()
                            
                            break
                        except Exception as e:
                            if attempt < max_retries - 1:
                                # Calculate backoff time (gradually increasing)
                                backoff = 2 ** attempt
                                logger.warning(f"Error on attempt {attempt+1}/{max_retries}: {e}. Retrying in {backoff}s...")
                                await asyncio.sleep(backoff)
                            else:
                                logger.error(f"Failed after {max_retries} attempts for query '{query}': {e}")
                                tokens = []
                    
                    # Process tokens
                    logger.info(f"Found {len(tokens)} tokens with query '{query}'")
                    
                    # Filter and track tokens
                    for token in tokens:
                        # Extract token address
                        address = token.get("address")
                        
                        if not address or address in discovered_addresses:
                            continue
                            
                        # Apply filter criteria
                        if self.filter_token(token):
                            # Track the token
                            is_new = self.track_token(token)
                            
                            # Add to discovered tokens
                            discovered_tokens.append(token)
                            discovered_addresses.add(address)
                            
                            # Log new token
                            if is_new:
                                logger.info(f"Discovered new token: {token.get('symbol')} ({token.get('name')})")
                                logger.info(f"  Market Cap: ${token.get('market_cap', 0):,.2f}, 5min Volume: ${token.get('_parsed_volume_5m', 0):,.2f}")
                    
                except Exception as e:
                    logger.error(f"Error processing query '{query}': {e}")
                    
                # Add a small delay between queries to be nice to the API
                await asyncio.sleep(1)
                    
        finally:
            # Close session
            await dex_discovery.close()
            
        return discovered_tokens
    
    def get_token_stats(self) -> Dict[str, Any]:
        """
        Get token discovery statistics.
        
        Returns:
            Dictionary with statistics
        """
        # Calculate time thresholds
        now = time.time()
        last_hour = now - 3600
        last_day = now - 86400
        last_week = now - 604800
        
        # Count tokens by age
        tokens_1h = 0
        tokens_24h = 0
        tokens_7d = 0
        
        for discovery_time in self.discovery_times.values():
            if discovery_time >= last_hour:
                tokens_1h += 1
            if discovery_time >= last_day:
                tokens_24h += 1
            if discovery_time >= last_week:
                tokens_7d += 1
                
        return {
            "total_tracked": len(self.tracked_tokens),
            "discovered_1h": tokens_1h,
            "discovered_24h": tokens_24h,
            "discovered_7d": tokens_7d,
            "filter_criteria": self.filter_criteria
        }
        
# Global instance
token_search = TokenSearch()

async def discover_new_tokens() -> List[Dict[str, Any]]:
    """
    Discover new tokens using rate-limited queries.
    
    Returns:
        List of newly discovered tokens
    """
    return await token_search.discover_tokens()

async def get_token_stats() -> Dict[str, Any]:
    """
    Get token discovery statistics.
    
    Returns:
        Dictionary with statistics
    """
    return token_search.get_token_stats()

async def get_recently_discovered_tokens(hours: int = 24) -> List[Dict[str, Any]]:
    """
    Get tokens discovered within the specified hours.
    
    Args:
        hours: Hours threshold
        
    Returns:
        List of recently discovered tokens
    """
    return token_search.get_new_tokens(hours)

async def main():
    """Main entry point"""
    try:
        # Discover new tokens
        logger.info("Starting rate-limited token discovery...")
        discovered_tokens = await discover_new_tokens()
        
        print(f"Discovered {len(discovered_tokens)} tokens")
        
        # Print token stats
        stats = await get_token_stats()
        print("\nToken Statistics:")
        print(f"Total tracked tokens: {stats['total_tracked']}")
        print(f"Discovered in last hour: {stats['discovered_1h']}")
        print(f"Discovered in last 24 hours: {stats['discovered_24h']}")
        print(f"Discovered in last 7 days: {stats['discovered_7d']}")
        
        # Print first few tokens
        recent_tokens = await get_recently_discovered_tokens(24)
        print(f"\nRecent tokens (last 24h): {len(recent_tokens)}")
        
        for token in recent_tokens[:5]:
            print(f"Token: {token.get('symbol')} ({token.get('name')})")
            print(f"  Address: {token.get('address')}")
            print(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
            print(f"  Volume 5m: ${token.get('_parsed_volume_5m', 0):,.2f}")
            print(f"  Age: {token.get('age_hours', 0):.1f} hours")
            print()
        
    except Exception as e:
        logger.error(f"Error in main: {e}")

if __name__ == "__main__":
    asyncio.run(main())
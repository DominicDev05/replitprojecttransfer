#!/usr/bin/env python3
"""
Enhanced Token Discovery System

This module provides a solution for the inefficient Jupiter filtering
by integrating DexScreener filters for age, market cap, and liquidity.

Key features:
1. Multi-source token discovery (Jupiter + DexScreener)
2. Efficient filtering by age, market cap, and liquidity
3. Smart token scoring and prioritization
4. Progressive loading to avoid processing all tokens at once
"""

import os
import time
import json
import asyncio
import logging
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="enhanced_discovery.log",
    filemode="a"
)
logger = logging.getLogger("enhanced_discovery")

# Constants
MEMECOIN_KEYWORDS = [
    "pepe", "doge", "shib", "cat", "dog", "moon", "ai", "elon", "based", 
    "meme", "wojak", "chad", "inu", "coin", "sol", "solana", "trump", "biden",
    "floki", "shiba", "crypto", "kitty", "pussy", "booba", "boob", "ass", "butt"
]

# Age constants (in hours)
MAX_AGE = 48  # Maximum age for tokens
AGE_VERY_NEW = 6  # Very new tokens (< 6 hours)
AGE_NEW = 12  # New tokens (< 12 hours)
AGE_RECENT = 24  # Recent tokens (< 24 hours)

# Market cap constants (in USD)
MIN_MARKET_CAP = 10000  # Minimum market cap ($10K)
MAX_MARKET_CAP = 10000000  # Maximum market cap ($10M)
TARGET_MARKET_CAP = 100000  # Target market cap ($100K)

# Liquidity constants (in USD)
MIN_LIQUIDITY = 5000  # Minimum liquidity ($5K)
TARGET_LIQUIDITY = 20000  # Target liquidity ($20K)

# Asset directory
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

class EnhancedTokenDiscovery:
    """
    Enhanced token discovery system that integrates Jupiter with DexScreener
    for more efficient filtering by age, market cap, and liquidity.
    """
    
    def __init__(self):
        """Initialize the enhanced token discovery system"""
        # Output files
        self.tokens_file = os.path.join(DATA_DIR, "memecoin_candidates.json")
        self.stats_file = os.path.join(DATA_DIR, "discovery_stats.json")
        
        # Cache for discovered tokens
        self.known_tokens = set()
        self.discovered_tokens = []
        self.token_addresses_to_metadata = {}
        
        # Stats
        self.stats = {
            "last_run": None,
            "tokens_processed": 0,
            "tokens_discovered": 0,
            "jupiter_tokens": 0,
            "dexscreener_tokens": 0,
            "tokens_by_age": {
                "very_new": 0,  # < 6h
                "new": 0,       # < 12h
                "recent": 0,    # < 24h
                "older": 0      # < 48h
            },
            "tokens_by_market_cap": {
                "micro": 0,     # < $50K
                "small": 0,     # $50K - $250K
                "medium": 0,    # $250K - $1M
                "large": 0      # > $1M
            }
        }
        
        # Load previous state
        self._load_previous_state()
    
    def _load_previous_state(self):
        """Load the previous state from disk"""
        # Load discovered tokens
        try:
            if os.path.exists(self.tokens_file):
                with open(self.tokens_file, "r") as f:
                    data = json.load(f)
                    
                    if "tokens" in data and isinstance(data["tokens"], list):
                        self.discovered_tokens = data["tokens"]
                        
                        # Build address set for quick lookup
                        for token in self.discovered_tokens:
                            addr = token.get("address")
                            if addr:
                                self.known_tokens.add(addr)
                                self.token_addresses_to_metadata[addr] = token
                        
                        logger.info(f"Loaded {len(self.discovered_tokens)} previously discovered tokens")
        except Exception as e:
            logger.error(f"Error loading discovered tokens: {e}")
        
        # Load stats
        try:
            if os.path.exists(self.stats_file):
                with open(self.stats_file, "r") as f:
                    self.stats = json.load(f)
                    logger.info(f"Loaded discovery stats, last run: {self.stats.get('last_run')}")
        except Exception as e:
            logger.error(f"Error loading stats: {e}")
    
    def _save_discovered_tokens(self):
        """Save discovered tokens to disk"""
        try:
            with open(self.tokens_file, "w") as f:
                json.dump({"tokens": self.discovered_tokens}, f, indent=2)
            
            logger.info(f"Saved {len(self.discovered_tokens)} discovered tokens")
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {e}")
    
    def _save_stats(self):
        """Save stats to disk"""
        try:
            # Update last run timestamp
            self.stats["last_run"] = datetime.now().isoformat()
            
            with open(self.stats_file, "w") as f:
                json.dump(self.stats, f, indent=2)
            
            logger.info(f"Saved discovery stats")
        except Exception as e:
            logger.error(f"Error saving stats: {e}")
    
    def _filter_by_keywords(self, token: Dict[str, Any]) -> bool:
        """
        Check if token matches memecoin keywords.
        
        Args:
            token: Token data
            
        Returns:
            True if token matches keywords, False otherwise
        """
        name = token.get("name", "").lower() if token.get("name") else ""
        symbol = token.get("symbol", "").lower() if token.get("symbol") else ""
        
        return any(keyword in name or keyword in symbol for keyword in MEMECOIN_KEYWORDS)
    
    def _filter_by_age(self, token: Dict[str, Any], max_age_hours: int = MAX_AGE) -> Tuple[bool, Optional[float]]:
        """
        Check if token is within the maximum age.
        Also returns the age in hours if available.
        
        Args:
            token: Token data
            max_age_hours: Maximum age in hours
            
        Returns:
            Tuple of (passes_filter, age_in_hours)
        """
        # Different sources have different timestamp fields
        timestamp_fields = ["created_at", "pairCreatedAt", "createAt", "listedSince", "createdAt"]
        
        # Try to find a valid timestamp
        timestamp = None
        for field in timestamp_fields:
            if field in token and token[field]:
                timestamp = token[field]
                break
        
        if not timestamp:
            # If no timestamp, we can't determine age
            return True, None
        
        # Convert timestamp to seconds if needed
        try:
            if isinstance(timestamp, str):
                if timestamp.isdigit():
                    timestamp = int(timestamp)
                else:
                    # Try ISO format
                    timestamp = datetime.fromisoformat(timestamp).timestamp()
            
            # Normalize to seconds if in milliseconds
            if timestamp > 1000000000000:  # Timestamps after 2001 in milliseconds
                timestamp = timestamp / 1000
            
            # Calculate age in hours
            age_hours = (time.time() - timestamp) / 3600
            
            # Update age stats
            if age_hours < AGE_VERY_NEW:
                self.stats["tokens_by_age"]["very_new"] += 1
            elif age_hours < AGE_NEW:
                self.stats["tokens_by_age"]["new"] += 1
            elif age_hours < AGE_RECENT:
                self.stats["tokens_by_age"]["recent"] += 1
            else:
                self.stats["tokens_by_age"]["older"] += 1
            
            return age_hours <= max_age_hours, age_hours
            
        except Exception as e:
            logger.error(f"Error parsing timestamp: {e} for timestamp {timestamp}")
            return True, None
    
    def _filter_by_market_cap(
        self, 
        token: Dict[str, Any], 
        min_market_cap: float = MIN_MARKET_CAP,
        max_market_cap: float = MAX_MARKET_CAP
    ) -> Tuple[bool, Optional[float]]:
        """
        Check if token is within the market cap range.
        Also returns the market cap if available.
        
        Args:
            token: Token data
            min_market_cap: Minimum market cap
            max_market_cap: Maximum market cap
            
        Returns:
            Tuple of (passes_filter, market_cap)
        """
        # Different sources have different market cap fields
        market_cap_fields = ["market_cap", "fdv", "fullyDilutedValuation", "marketCap"]
        
        # Try to find a valid market cap
        market_cap = None
        for field in market_cap_fields:
            if field in token and token[field] and token[field] != "0":
                try:
                    market_cap = float(token[field])
                    break
                except:
                    continue
        
        if not market_cap:
            # Try to calculate from price and supply
            try:
                price = token.get("price") or token.get("priceUsd")
                supply = token.get("supply") or token.get("totalSupply")
                
                if price and supply:
                    price = float(price)
                    supply = float(supply)
                    market_cap = price * supply
            except:
                pass
        
        if not market_cap:
            # If no market cap, we can't filter
            return True, None
        
        # Update market cap stats
        if market_cap < 50000:
            self.stats["tokens_by_market_cap"]["micro"] += 1
        elif market_cap < 250000:
            self.stats["tokens_by_market_cap"]["small"] += 1
        elif market_cap < 1000000:
            self.stats["tokens_by_market_cap"]["medium"] += 1
        else:
            self.stats["tokens_by_market_cap"]["large"] += 1
        
        return min_market_cap <= market_cap <= max_market_cap, market_cap
    
    def _filter_by_liquidity(
        self, 
        token: Dict[str, Any], 
        min_liquidity: float = MIN_LIQUIDITY
    ) -> Tuple[bool, Optional[float]]:
        """
        Check if token has the minimum liquidity.
        Also returns the liquidity if available.
        
        Args:
            token: Token data
            min_liquidity: Minimum liquidity
            
        Returns:
            Tuple of (passes_filter, liquidity)
        """
        # Different sources have different liquidity fields
        liquidity_fields = ["liquidity", "liquidityUsd", "tvl"]
        
        # Try to find a valid liquidity
        liquidity = None
        for field in liquidity_fields:
            if field in token and token[field] and token[field] != "0":
                try:
                    # Handle nested structures
                    if isinstance(token[field], dict) and "usd" in token[field]:
                        liquidity = float(token[field]["usd"])
                    else:
                        liquidity = float(token[field])
                    break
                except:
                    continue
        
        if not liquidity:
            # If no liquidity, we can't filter
            return True, None
        
        return liquidity >= min_liquidity, liquidity
    
    def _calculate_token_score(
        self, 
        token: Dict[str, Any],
        age_hours: Optional[float] = None,
        market_cap: Optional[float] = None,
        liquidity: Optional[float] = None
    ) -> float:
        """
        Calculate a score for the token based on various factors.
        Higher score means better memecoin candidate.
        
        Args:
            token: Token data
            age_hours: Age in hours (optional, will be calculated if not provided)
            market_cap: Market cap (optional, will be calculated if not provided)
            liquidity: Liquidity (optional, will be calculated if not provided)
            
        Returns:
            Score (0-100)
        """
        score = 50.0  # Start with a neutral score
        
        # Keyword matching (up to +20 points)
        name = token.get("name", "").lower() if token.get("name") else ""
        symbol = token.get("symbol", "").lower() if token.get("symbol") else ""
        
        keyword_count = sum(1 for keyword in MEMECOIN_KEYWORDS if keyword in name or keyword in symbol)
        score += min(20, keyword_count * 5)
        
        # Age score (newer is better, up to +25 points)
        if age_hours is None:
            _, age_hours = self._filter_by_age(token)
        
        if age_hours is not None:
            if age_hours < AGE_VERY_NEW:  # Very new (< 6h)
                score += 25
            elif age_hours < AGE_NEW:  # New (< 12h)
                score += 20
            elif age_hours < AGE_RECENT:  # Recent (< 24h)
                score += 15
            else:  # Older but still within MAX_AGE
                score += 5
        
        # Market cap score (closer to target is better, up to +15 points)
        if market_cap is None:
            _, market_cap = self._filter_by_market_cap(token)
        
        if market_cap is not None:
            # Calculate distance from target (normalized)
            distance = abs(market_cap - TARGET_MARKET_CAP) / TARGET_MARKET_CAP
            market_cap_score = max(0, 15 - (distance * 10))
            score += market_cap_score
        
        # Liquidity score (higher is better, up to +15 points)
        if liquidity is None:
            _, liquidity = self._filter_by_liquidity(token)
        
        if liquidity is not None:
            if liquidity >= TARGET_LIQUIDITY:
                score += 15
            else:
                score += 15 * (liquidity / TARGET_LIQUIDITY)
        
        # Symbol quality (up to +10 points)
        if symbol:
            # Short symbols are good
            if len(symbol) <= 4:
                score += 5
            
            # All caps are common for memecoins
            if symbol.isupper():
                score += 5
        
        # Cap at 100
        return min(100, score)
    
    async def process_token_batch(
        self, 
        tokens: List[Dict[str, Any]], 
        source: str
    ) -> List[Dict[str, Any]]:
        """
        Process a batch of tokens with our filtering pipeline.
        
        Args:
            tokens: List of tokens to process
            source: Source of tokens ("jupiter" or "dexscreener")
            
        Returns:
            List of discovered memecoin candidates
        """
        candidates = []
        total_tokens = len(tokens)
        logger.info(f"Processing {total_tokens} tokens from {source}")
        
        # Track source in stats
        if source == "jupiter":
            self.stats["jupiter_tokens"] += total_tokens
        elif source == "dexscreener":
            self.stats["dexscreener_tokens"] += total_tokens
        
        # Update total processed tokens
        self.stats["tokens_processed"] += total_tokens
        
        # Prioritize by keywords first (to avoid processing all tokens)
        # This is efficient since it doesn't require API calls
        keyword_filtered = []
        for token in tokens:
            # Skip known tokens
            address = token.get("address")
            if not address or address in self.known_tokens:
                continue
            
            # Check keywords
            if self._filter_by_keywords(token):
                keyword_filtered.append(token)
        
        logger.info(f"Found {len(keyword_filtered)} tokens matching memecoin keywords")
        
        # Process each remaining token with full filter pipeline
        for token in keyword_filtered:
            # Add source info if not present
            if "source" not in token:
                token["source"] = source
            
            # Check age (most efficient filter to apply first)
            age_filter, age_hours = self._filter_by_age(token)
            if not age_filter:
                continue
            
            # Check market cap next
            market_cap_filter, market_cap = self._filter_by_market_cap(token)
            if not market_cap_filter:
                continue
            
            # Check liquidity last
            liquidity_filter, liquidity = self._filter_by_liquidity(token)
            if not liquidity_filter:
                continue
            
            # Calculate score
            score = self._calculate_token_score(token, age_hours, market_cap, liquidity)
            token["discovery_score"] = score
            
            # Save additional metadata for filtering
            if age_hours is not None:
                token["age_hours"] = age_hours
            if market_cap is not None:
                token["calculated_market_cap"] = market_cap
            if liquidity is not None:
                token["calculated_liquidity"] = liquidity
            
            # Add discovery timestamp
            token["discovered_at"] = time.time()
            
            # Add to candidates
            candidates.append(token)
            
            # Add to known tokens to avoid duplicates
            self.known_tokens.add(token["address"])
            self.token_addresses_to_metadata[token["address"]] = token
        
        # Update discovered count
        self.stats["tokens_discovered"] += len(candidates)
        
        logger.info(f"Discovered {len(candidates)} new memecoin candidates from {source}")
        return candidates
    
    async def load_jupiter_tokens(self) -> List[Dict[str, Any]]:
        """
        Load tokens from Jupiter.
        
        Returns:
            List of tokens
        """
        import aiohttp
        
        jupiter_url = "https://token.jup.ag/strict"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(jupiter_url, timeout=30) as response:
                    if response.status != 200:
                        logger.error(f"Error loading Jupiter tokens: {response.status}")
                        return []
                    
                    tokens = await response.json()
                    logger.info(f"Loaded {len(tokens)} tokens from Jupiter")
                    return tokens
        except Exception as e:
            logger.error(f"Error loading Jupiter tokens: {e}")
            return []
    
    async def run_discovery(self):
        """
        Run the token discovery process.
        Focusing exclusively on DexScreener for high-quality tokens with better filtering.
        """
        logger.info("Starting focused DexScreener token discovery")
        
        try:
            # Import DexScreener client here to avoid circular imports
            from robust_dexscreener import dex_client
            
            # Get DexScreener tokens specifically for memecoins
            logger.info("Loading memecoin candidates from DexScreener")
            dex_candidates = await dex_client.discover_memecoin_candidates()
            
            if dex_candidates:
                # Process DexScreener tokens
                processed_dex_candidates = await self.process_token_batch(dex_candidates, "dexscreener")
                self.discovered_tokens.extend(processed_dex_candidates)
                
                # Log discovery details
                logger.info(f"Discovered {len(processed_dex_candidates)} new memecoin candidates from DexScreener")
            else:
                logger.warning("No candidates returned from DexScreener - check API access")
            
            # Sort discovered tokens by score (highest first)
            self.discovered_tokens.sort(key=lambda x: x.get("discovery_score", 0), reverse=True)
            
            # Save results
            self._save_discovered_tokens()
            self._save_stats()
            
            logger.info(f"Discovery completed. Found {len(self.discovered_tokens)} total memecoin candidates.")
            
            # Return the top candidates
            return self.discovered_tokens[:25]  # Return top 25
            
        except Exception as e:
            logger.error(f"Error in discovery: {e}")
            import traceback
            logger.error(traceback.format_exc())
            return []

# For testing
async def test_discovery():
    """Test the enhanced token discovery"""
    discovery = EnhancedTokenDiscovery()
    candidates = await discovery.run_discovery()
    
    print(f"Found {len(candidates)} memecoin candidates")
    
    # Print top 10 candidates
    for i, token in enumerate(candidates[:10]):
        print(f"\n{i+1}. {token.get('symbol')} ({token.get('name')})")
        print(f"   Address: {token.get('address')}")
        print(f"   Score: {token.get('discovery_score', 0):.1f}")
        print(f"   Age: {token.get('age_hours', 'Unknown')} hours")
        print(f"   Market Cap: ${token.get('calculated_market_cap', 'Unknown')}")
        print(f"   Liquidity: ${token.get('calculated_liquidity', 'Unknown')}")
        print(f"   Source: {token.get('source')}")

if __name__ == "__main__":
    asyncio.run(test_discovery())
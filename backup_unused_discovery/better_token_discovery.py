"""
Better Token Discovery System

This module provides an improved token discovery system that better identifies
truly new tokens by using smarter search queries and tracking discovered tokens.
"""

import os
import json
import time
import asyncio
import logging
import random
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("better_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("better_discovery")

# Create data directories
os.makedirs("data/keyword_tracking", exist_ok=True)
os.makedirs("data/discovered_tokens", exist_ok=True)

class KeywordManager:
    """
    Manages keywords for token discovery with smart rotation and tracking.
    """
    
    def __init__(self):
        """Initialize the keyword manager"""
        self.keywords_file = "data/keyword_tracking/smart_keywords.json"
        
        self.keywords = {
            "trending": [],     # High-priority trending keywords (check every hour)
            "regular": [],      # Regular keywords (check every 12 hours)
            "baseline": []      # Baseline keywords (check every 48 hours)
        }
        
        self.keyword_last_used = {}  # Track when keywords were last used
        self.keyword_success = {}    # Track keyword success in finding tokens
        
        self._load_keywords()
    
    def _load_keywords(self):
        """Load keywords from file"""
        try:
            if os.path.exists(self.keywords_file):
                with open(self.keywords_file, "r") as f:
                    data = json.load(f)
                    
                    self.keywords = data.get("keywords", self.keywords)
                    self.keyword_last_used = data.get("last_used", {})
                    self.keyword_success = data.get("success", {})
                    
                logger.info(f"Loaded {sum(len(kw) for kw in self.keywords.values())} keywords")
            else:
                logger.info("No keyword file found, using defaults")
                self._initialize_default_keywords()
        except Exception as e:
            logger.error(f"Error loading keywords: {e}")
            self._initialize_default_keywords()
    
    def _initialize_default_keywords(self):
        """Initialize with default keywords"""
        self.keywords = {
            "trending": [
                "solana new", "solana trending", "solana hype", 
                "memecoin", "solana memecoin", "solana viral",
                "solana degen", "solana launch", "new launch solana",
                "sol gem", "sol memecoin", "sol viral"
            ],
            "regular": [
                "solana token", "pump", "moon", "meme", "new token",
                "cat token", "dog token", "pepe token", "elon token",
                "solana doge", "solana cat", "solana ape", "solana airdrop"
            ],
            "baseline": [
                "token", "crypto", "coin", "sol", "solana",
                "meme", "degen", "gem", "next", "100x", "viral"
            ]
        }
        
        self._save_keywords()
    
    def _save_keywords(self):
        """Save keywords to file"""
        try:
            data = {
                "keywords": self.keywords,
                "last_used": self.keyword_last_used,
                "success": self.keyword_success
            }
            
            with open(self.keywords_file, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info("Saved keyword tracking data")
        except Exception as e:
            logger.error(f"Error saving keywords: {e}")
    
    def add_keyword(self, keyword: str, category: str = "regular") -> bool:
        """
        Add a new keyword.
        
        Args:
            keyword: Keyword to add
            category: Keyword category (trending, regular, baseline)
            
        Returns:
            True if keyword was added, False if already exists
        """
        normalized = keyword.lower().strip()
        
        # Check if keyword already exists in any category
        for cat in self.keywords:
            if normalized in self.keywords[cat]:
                # If keyword exists in another category but should be trending,
                # move it to trending
                if category == "trending" and cat != "trending":
                    self.keywords[cat].remove(normalized)
                    self.keywords["trending"].append(normalized)
                    self._save_keywords()
                    logger.info(f"Moved keyword '{normalized}' from {cat} to trending")
                    return True
                else:
                    return False
        
        # Add new keyword
        self.keywords[category].append(normalized)
        self.keyword_last_used[normalized] = 0  # Never used
        self.keyword_success[normalized] = 0    # No success yet
        
        self._save_keywords()
        logger.info(f"Added new keyword '{normalized}' to {category} category")
        
        return True
    
    def add_keywords(self, keywords: List[str], category: str = "regular") -> int:
        """
        Add multiple keywords.
        
        Args:
            keywords: List of keywords to add
            category: Keyword category (trending, regular, baseline)
            
        Returns:
            Number of keywords added
        """
        added = 0
        for keyword in keywords:
            if self.add_keyword(keyword, category):
                added += 1
                
        return added
    
    def get_next_keywords(self, count: int = 10) -> List[str]:
        """
        Get the next batch of keywords to use, prioritizing those not used recently.
        
        Args:
            count: Number of keywords to return
            
        Returns:
            List of keywords to use
        """
        now = time.time()
        
        # Define time thresholds for each category
        thresholds = {
            "trending": 3600,       # 1 hour
            "regular": 43200,       # 12 hours
            "baseline": 172800      # 48 hours
        }
        
        keywords_with_score = []
        
        # Score keywords based on their category and last used time
        for category, keywords in self.keywords.items():
            threshold = thresholds[category]
            
            for keyword in keywords:
                last_used = self.keyword_last_used.get(keyword, 0)
                time_since_used = now - last_used
                
                # Calculate score - higher score means higher priority
                if time_since_used >= threshold:
                    # Category priority multiplier
                    category_multiplier = 3 if category == "trending" else (2 if category == "regular" else 1)
                    
                    # Success factor (0.5 to 1.5) - more successful keywords get higher priority
                    success = self.keyword_success.get(keyword, 0)
                    success_factor = 0.5 + min(success, 10) / 10
                    
                    # Time factor - longer since last used gets higher priority
                    time_factor = min(time_since_used / threshold, 5)  # Cap at 5x
                    
                    score = category_multiplier * success_factor * time_factor
                    
                    keywords_with_score.append((keyword, score))
        
        # Sort by score (descending)
        keywords_with_score.sort(key=lambda x: x[1], reverse=True)
        
        # Return top keywords
        selected_keywords = [k[0] for k in keywords_with_score[:count]]
        
        # Update last used time for selected keywords
        for keyword in selected_keywords:
            self.keyword_last_used[keyword] = now
            
        self._save_keywords()
        
        return selected_keywords
    
    def record_keyword_success(self, keyword: str, found_count: int):
        """
        Record success rate for a keyword.
        
        Args:
            keyword: Keyword used
            found_count: Number of tokens found
        """
        normalized = keyword.lower().strip()
        
        self.keyword_success[normalized] = self.keyword_success.get(normalized, 0) + found_count
        self._save_keywords()
    
    def generate_trending_keywords(self) -> List[str]:
        """
        Generate new trending keywords based on current trends.
        
        Returns:
            List of new trending keywords
        """
        # Twitter trending topics (to be updated regularly)
        trending_terms = [
            "solana", "meme", "pepe", "kong", "dogwifhat", "doge", "wojak", "airdrop",
            "shiba", "cat", "floki", "bonk", "inu", "gme", "amc", "elon", "punk", "ape",
            "moon", "pump", "lambo", "gem", "launch", "presale", "airdrop", "mint",
            "nft", "defi", "yield", "staking", "farming", "memecoin", "shitcoin",
            "based", "telegram", "fair", "safu", "early", "100x", "1000x", "bitcoin",
            "ethereum", "binance", "coinbase", "ftx", "trading", "investing", "wallet"
        ]
        
        # Get random terms
        random_terms = random.sample(trending_terms, min(20, len(trending_terms)))
        
        # Generate keyword combinations
        keywords = []
        
        # Add simple keywords
        keywords.extend(random_terms)
        
        # Add combinations with "solana"
        for term in random_terms:
            keywords.append(f"solana {term}")
        
        # Add combinations with "token"
        for term in random_terms:
            keywords.append(f"{term} token")
            
        # Add special combinations
        special_prefixes = ["new", "viral", "trending", "next"]
        for prefix in special_prefixes:
            for term in random_terms[:5]:  # Just use a few terms
                keywords.append(f"{prefix} {term}")
        
        # Remove duplicates and limit length
        unique_keywords = list(set(keywords))
        
        # Add new keywords to manager
        added = self.add_keywords(unique_keywords, "trending")
        
        logger.info(f"Generated {len(unique_keywords)} trending keywords, added {added} new ones")
        
        return unique_keywords


class TokenTracker:
    """
    Tracks discovered tokens to avoid duplicates and identify truly new ones.
    """
    
    def __init__(self):
        """Initialize the token tracker"""
        self.tracked_tokens_file = "data/discovered_tokens/tracked_tokens.json"
        
        self.tracked_tokens = {}      # address -> token data
        self.discovery_times = {}     # address -> first discovery time
        self.discovery_counts = {}    # address -> discovery count
        
        self.new_token_threshold = 24 * 60 * 60  # 24 hours
        
        self._load_tokens()
    
    def _load_tokens(self):
        """Load tracked tokens from file"""
        try:
            if os.path.exists(self.tracked_tokens_file):
                with open(self.tracked_tokens_file, "r") as f:
                    data = json.load(f)
                    
                    self.tracked_tokens = data.get("tokens", {})
                    self.discovery_times = data.get("times", {})
                    self.discovery_counts = data.get("counts", {})
                    
                logger.info(f"Loaded {len(self.tracked_tokens)} tracked tokens")
            else:
                logger.info("No tracked tokens file found, starting fresh")
        except Exception as e:
            logger.error(f"Error loading tracked tokens: {e}")
    
    def _save_tokens(self):
        """Save tracked tokens to file"""
        try:
            data = {
                "tokens": self.tracked_tokens,
                "times": self.discovery_times,
                "counts": self.discovery_counts
            }
            
            with open(self.tracked_tokens_file, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info("Saved tracked tokens data")
        except Exception as e:
            logger.error(f"Error saving tracked tokens: {e}")
    
    def is_token_new(self, token_address: str) -> bool:
        """
        Check if a token is new (discovered in the last 24 hours).
        
        Args:
            token_address: Token address
            
        Returns:
            True if token is new
        """
        if token_address not in self.discovery_times:
            return True
            
        first_seen = self.discovery_times.get(token_address, 0)
        return (time.time() - first_seen) <= self.new_token_threshold
    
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
            
        is_new = address not in self.tracked_tokens
        now = time.time()
        
        # Update tracking data
        self.tracked_tokens[address] = token
        
        # Set discovery time if not already set
        if address not in self.discovery_times:
            self.discovery_times[address] = now
            
        # Increment discovery count
        self.discovery_counts[address] = self.discovery_counts.get(address, 0) + 1
        
        # Save if token is new
        if is_new:
            self._save_tokens()
            
        return is_new
    
    def get_truly_new_tokens(self) -> List[Dict[str, Any]]:
        """
        Get tokens discovered within the last 24 hours.
        
        Returns:
            List of new tokens
        """
        threshold = time.time() - self.new_token_threshold
        new_tokens = []
        
        for address, discovery_time in self.discovery_times.items():
            if discovery_time >= threshold:
                token = self.tracked_tokens.get(address)
                if token:
                    new_tokens.append(token)
                    
        return new_tokens
    
    def get_discovery_stats(self) -> Dict[str, Any]:
        """
        Get token discovery statistics.
        
        Returns:
            Dictionary with discovery statistics
        """
        one_hour = time.time() - 3600
        one_day = time.time() - 86400
        three_days = time.time() - 259200
        
        tokens_1h = 0
        tokens_24h = 0
        tokens_72h = 0
        
        for discovery_time in self.discovery_times.values():
            if discovery_time >= one_hour:
                tokens_1h += 1
            if discovery_time >= one_day:
                tokens_24h += 1
            if discovery_time >= three_days:
                tokens_72h += 1
                
        return {
            "total_tracked": len(self.tracked_tokens),
            "discovered_1h": tokens_1h,
            "discovered_24h": tokens_24h,
            "discovered_72h": tokens_72h
        }


class BetterTokenDiscovery:
    """
    Better token discovery system that uses enhanced search techniques.
    """
    
    def __init__(self):
        """Initialize the better token discovery system"""
        # Components
        self.keyword_manager = KeywordManager()
        self.token_tracker = TokenTracker()
        
        # Filtering criteria - lowered volume requirement to catch more tokens
        self.filter_criteria = {
            "market_cap": {
                "min": 40000,   # $40K minimum market cap
                "max": 15000000  # $15M maximum market cap
            },
            "volume": {
                "min_5min": 1000,  # $1K minimum 5-minute volume (reduced from $2K)
            },
            "age": {
                "max_hours": 72  # Maximum 72 hours age
            }
        }
        
        logger.info("Better token discovery initialized")
    
    async def discover_new_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover truly new tokens using optimized approaches.
        
        Returns:
            List of newly discovered tokens
        """
        from optimized_dex_discovery import OptimizedDexDiscovery
        
        logger.info("Starting improved token discovery to find truly new tokens...")
        
        # Get next batch of keywords to use
        keywords = self.keyword_manager.get_next_keywords(15)
        logger.info(f"Using {len(keywords)} smart-selected keywords for discovery")
        
        # Initialize DexScreener client
        dex_discovery = OptimizedDexDiscovery()
        await dex_discovery.ensure_session()
        
        # Track results for each keyword
        keyword_results = {}
        
        truly_new_tokens = []
        all_discovered_tokens = []
        
        try:
            # Query for each keyword
            for keyword in keywords:
                try:
                    logger.info(f"Searching for tokens with keyword: '{keyword}'")
                    
                    # Use the search endpoint with the keyword
                    tokens = await dex_discovery.find_new_tokens(
                        max_age_hours=self.filter_criteria["age"]["max_hours"],
                        keywords=[keyword]
                    )
                    
                    # Track how many tokens we found for this keyword
                    keyword_results[keyword] = len(tokens)
                    
                    # Log result
                    logger.info(f"Found {len(tokens)} tokens with keyword '{keyword}'")
                    
                    # Apply filters for market cap and volume
                    filtered_tokens = []
                    for token in tokens:
                        # Extract token data
                        market_cap = float(token.get("market_cap", 0))
                        volume_5m = float(token.get("_parsed_volume_5m", 0))
                        
                        # Apply filters
                        if (market_cap >= self.filter_criteria["market_cap"]["min"] and 
                            market_cap <= self.filter_criteria["market_cap"]["max"] and
                            volume_5m >= self.filter_criteria["volume"]["min_5min"]):
                            filtered_tokens.append(token)
                    
                    logger.info(f"After filtering: {len(filtered_tokens)} tokens match criteria")
                    
                    # Check which tokens are truly new
                    for token in filtered_tokens:
                        # Extract token address
                        address = token.get("address")
                        
                        if not address:
                            continue
                            
                        # Track token in our tracker
                        is_newly_tracked = self.token_tracker.track_token(token)
                        
                        # Add to discovered tokens
                        all_discovered_tokens.append(token)
                        
                        # Check if token is truly new
                        if is_newly_tracked:
                            # Add to new tokens list
                            truly_new_tokens.append(token)
                            logger.info(f"Discovered truly new token: {token.get('symbol')} ({token.get('name')})")
                except Exception as e:
                    logger.error(f"Error discovering tokens with keyword '{keyword}': {e}")
            
            # Update keyword success rates
            for keyword, found_count in keyword_results.items():
                self.keyword_manager.record_keyword_success(keyword, found_count)
            
            # Generate new trending keywords
            self.keyword_manager.generate_trending_keywords()
            
            # Get discovery stats
            stats = self.token_tracker.get_discovery_stats()
            logger.info(f"Discovery stats: {stats['discovered_1h']} tokens in last hour, {stats['discovered_24h']} in last 24 hours")
            
        finally:
            # Close session
            await dex_discovery.close()
        
        return truly_new_tokens
    
    def get_discovery_summary(self) -> Dict[str, Any]:
        """
        Get a summary of token discovery statistics.
        
        Returns:
            Dictionary with discovery summary
        """
        # Get token discovery stats
        token_stats = self.token_tracker.get_discovery_stats()
        
        # Get keyword stats
        keyword_counts = {
            category: len(keywords)
            for category, keywords in self.keyword_manager.keywords.items()
        }
        
        return {
            "token_stats": token_stats,
            "keyword_counts": keyword_counts,
            "filter_criteria": self.filter_criteria
        }


# Initialize global instance
better_discovery = BetterTokenDiscovery()

async def discover_new_tokens() -> List[Dict[str, Any]]:
    """
    Discover new tokens using the better discovery system.
    
    Returns:
        List of newly discovered tokens
    """
    return await better_discovery.discover_new_tokens()

async def test_discovery():
    """Test the better token discovery"""
    try:
        # Discover new tokens
        new_tokens = await better_discovery.discover_new_tokens()
        
        print(f"Discovered {len(new_tokens)} truly new tokens")
        
        # Print the first few tokens
        for token in new_tokens[:5]:
            print(f"Token: {token.get('symbol')} ({token.get('name')})")
            print(f"  Address: {token.get('address')}")
            print(f"  Market Cap: ${token.get('market_cap')}")
            print(f"  5-min Volume: ${token.get('_parsed_volume_5m')}")
            print(f"  Age: {token.get('age_hours')} hours")
            print()
            
        # Get discovery summary
        summary = better_discovery.get_discovery_summary()
        print("Discovery Summary:")
        print(f"Total tracked tokens: {summary['token_stats']['total_tracked']}")
        print(f"New tokens in last 24h: {summary['token_stats']['discovered_24h']}")
        print(f"Keywords: {summary['keyword_counts']}")
        
    except Exception as e:
        logger.error(f"Error in test discovery: {e}")

if __name__ == "__main__":
    asyncio.run(test_discovery())
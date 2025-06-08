#!/usr/bin/env python3
"""
Continuous Token Discovery Script

This script ensures continuous token discovery even when other pipeline components
fail. It will keep running and discovering tokens in the background.
"""

import os
import sys
import json
import time
import asyncio
import logging
import random
import traceback
import subprocess
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("continuous_discovery.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("continuous_discovery")

# Constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
JUPITER_API_URL = "https://token.jup.ag/all"
BIRDEYE_API_URL = "https://public-api.birdeye.so/defi/token_list"
DISCOVERY_INTERVAL = 300  # 5 minutes
MAX_TOKEN_AGE_HOURS = 48
MAX_CACHE_AGE = 86400  # 1 day in seconds
KEYWORDS_FILE = os.path.join(DATA_DIR, "keywords.json")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

class ContinuousDiscovery:
    """
    Continuous token discovery class that keeps running regardless of API issues.
    """
    
    def __init__(self):
        """Initialize the continuous discovery process."""
        self.discovered_tokens = set()
        self.last_discovery_time = 0
        self.api_key = os.environ.get("BIRDEYE_API_KEY")
        self.keywords = self._load_keywords()
        self.running = False
        self.cache = {}
        self.cache_timestamps = {}
        
        # Load previously discovered tokens
        self._load_tokens()
        
    def _load_tokens(self):
        """Load discovered tokens from file."""
        try:
            if os.path.exists(TOKENS_FILE):
                with open(TOKENS_FILE, "r") as f:
                    data = json.load(f)
                    self.discovered_tokens = set(data.get("tokens", []))
                    self.last_discovery_time = data.get("last_discovery", 0)
                logger.info(f"Loaded {len(self.discovered_tokens)} previously discovered tokens")
        except Exception as e:
            logger.error(f"Error loading tokens: {e}")
    
    def _save_tokens(self):
        """Save discovered tokens to file."""
        try:
            data = {
                "tokens": list(self.discovered_tokens),
                "last_discovery": self.last_discovery_time,
                "count": len(self.discovered_tokens),
                "timestamp": time.time()
            }
            with open(TOKENS_FILE, "w") as f:
                json.dump(data, f, indent=2)
            logger.info(f"Saved {len(self.discovered_tokens)} discovered tokens")
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")
    
    def _load_keywords(self):
        """Load keywords from file or generate default ones."""
        try:
            if os.path.exists(KEYWORDS_FILE):
                with open(KEYWORDS_FILE, "r") as f:
                    data = json.load(f)
                    keywords = data.get("keywords", [])
                    if keywords:
                        logger.info(f"Loaded {len(keywords)} keywords from file")
                        return keywords
        except Exception as e:
            logger.error(f"Error loading keywords: {e}")
        
        # Default keywords if file doesn't exist or is empty
        default_keywords = [
            "pepe", "doge", "shib", "cat", "dog", "moon", "ai", "elon", "based", 
            "meme", "wojak", "chad", "inu", "coin", "sol", "solana", "trump", "biden",
            "rare", "frog", "king", "queen", "baby", "god", "diamond", "gold", "silver",
            "rocket", "space", "galaxy", "star", "mars", "turtle", "bunny", "rabbit",
            "punk", "ape", "monkey", "chimp", "gorilla", "lion", "tiger", "wolf",
            "pizza", "burger", "tendies", "fish", "chicken", "noodle", "ramen", "sushi",
            "dragon", "phoenix", "bear", "bull", "whale", "shark", "dolphin", "crab",
            "panda", "koala", "penguin", "duck", "goose", "eagle", "falcon", "hawk",
            "banana", "apple", "orange", "grape", "cherry", "berry", "melon", "lemon",
            "token", "chain", "block", "crypto", "nft", "defi", "swap", "stake",
            "farm", "yield", "safe", "moon", "mars", "pluto", "jupiter", "saturn",
            "venus", "uranus", "neptune", "mercury", "earth", "orbit", "cosmic",
            "legend", "saga", "epic", "myth", "hero", "villain", "wizard", "witch",
            "magic", "spell", "potion", "scroll", "quest", "journey", "adventure",
            "castle", "kingdom", "empire", "realm", "world", "universe", "dimension"
        ]
        logger.info(f"Using {len(default_keywords)} default keywords")
        return default_keywords
    
    def _save_keywords(self):
        """Save keywords to file."""
        try:
            data = {
                "keywords": self.keywords,
                "count": len(self.keywords),
                "timestamp": time.time()
            }
            with open(KEYWORDS_FILE, "w") as f:
                json.dump(data, f, indent=2)
            logger.info(f"Saved {len(self.keywords)} keywords")
        except Exception as e:
            logger.error(f"Error saving keywords: {e}")
    
    def _get_random_keywords(self, count=5):
        """Get random keywords."""
        if not self.keywords:
            return []
        
        # Get random keywords
        return random.sample(self.keywords, min(count, len(self.keywords)))
    
    def _generate_keyword(self):
        """Generate a new keyword."""
        if not self.keywords:
            return None
        
        # Generate a new keyword by combining two existing keywords
        keyword1 = random.choice(self.keywords)
        keyword2 = random.choice(self.keywords)
        
        # Ensure they're different
        while keyword1 == keyword2 and len(self.keywords) > 1:
            keyword2 = random.choice(self.keywords)
        
        # Combine keywords
        new_keyword = f"{keyword1}{keyword2}"
        
        return new_keyword
    
    def _add_keyword(self, keyword):
        """Add a keyword to the list."""
        if keyword and keyword not in self.keywords:
            self.keywords.append(keyword)
            self._save_keywords()
            logger.info(f"Added new keyword: {keyword}")
            return True
        return False
    
    async def _get_cached(self, key, fetch_func, max_age=MAX_CACHE_AGE):
        """Get cached data or fetch it."""
        current_time = time.time()
        
        # Check if data is in cache and not expired
        if key in self.cache and current_time - self.cache_timestamps.get(key, 0) < max_age:
            logger.info(f"Using cached data for {key}")
            return self.cache[key]
        
        # Fetch data
        try:
            logger.info(f"Fetching fresh data for {key}")
            data = await fetch_func()
            
            # Update cache
            if data:
                self.cache[key] = data
                self.cache_timestamps[key] = current_time
                logger.info(f"Updated cache for {key}")
            
            return data
        except Exception as e:
            logger.error(f"Error fetching data for {key}: {e}")
            logger.error(traceback.format_exc())
            
            # Return cached data if available, even if expired
            if key in self.cache:
                logger.warning(f"Using expired cached data for {key}")
                return self.cache[key]
            
            return None
    
    async def _fetch_jupiter_tokens(self):
        """Fetch tokens from Jupiter."""
        import aiohttp
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(JUPITER_API_URL, timeout=60) as response:
                    if response.status != 200:
                        logger.error(f"Error fetching Jupiter token list: {response.status}")
                        return []
                    
                    return await response.json()
        except Exception as e:
            logger.error(f"Error fetching Jupiter token list: {e}")
            return []
    
    async def _fetch_birdeye_tokens(self):
        """Fetch tokens from BirdEye."""
        import aiohttp
        
        if not self.api_key:
            logger.warning("BirdEye API key not found")
            return []
        
        try:
            headers = {"x-api-key": self.api_key}
            async with aiohttp.ClientSession() as session:
                async with session.get(BIRDEYE_API_URL, headers=headers, timeout=60) as response:
                    if response.status != 200:
                        logger.error(f"Error fetching BirdEye token list: {response.status}")
                        return []
                    
                    data = await response.json()
                    return data.get("data", [])
        except Exception as e:
            logger.error(f"Error fetching BirdEye token list: {e}")
            return []
    
    async def discover_tokens(self):
        """Discover new tokens from various sources."""
        # Update last discovery time
        self.last_discovery_time = time.time()
        
        # Get random keywords
        keywords = self._get_random_keywords(5)
        logger.info(f"Using keywords: {keywords}")
        
        # Generate a new keyword
        new_keyword = self._generate_keyword()
        if new_keyword:
            self._add_keyword(new_keyword)
        
        # Get tokens from Jupiter
        jupiter_tokens = await self._get_cached("jupiter", self._fetch_jupiter_tokens)
        
        # Filter Jupiter tokens
        if jupiter_tokens:
            jupiter_tokens = self._filter_tokens(jupiter_tokens, keywords, max_age=MAX_TOKEN_AGE_HOURS)
            logger.info(f"Found {len(jupiter_tokens)} filtered tokens from Jupiter")
        
        # Get tokens from BirdEye
        birdeye_tokens = await self._get_cached("birdeye", self._fetch_birdeye_tokens)
        
        # Filter BirdEye tokens
        if birdeye_tokens:
            birdeye_tokens = self._filter_tokens(birdeye_tokens, keywords, max_age=MAX_TOKEN_AGE_HOURS)
            logger.info(f"Found {len(birdeye_tokens)} filtered tokens from BirdEye")
        
        # Combine tokens
        all_tokens = []
        if jupiter_tokens:
            all_tokens.extend(jupiter_tokens)
        if birdeye_tokens:
            all_tokens.extend(birdeye_tokens)
        
        # Filter out duplicates
        token_addresses = set()
        unique_tokens = []
        
        for token in all_tokens:
            address = token.get("address")
            if not address:
                continue
            
            if address not in token_addresses and address not in self.discovered_tokens:
                token_addresses.add(address)
                unique_tokens.append(token)
        
        # Add token addresses to discovered tokens
        old_count = len(self.discovered_tokens)
        self.discovered_tokens.update(token_addresses)
        new_count = len(self.discovered_tokens) - old_count
        
        logger.info(f"Added {new_count} new tokens, total: {len(self.discovered_tokens)}")
        
        # Save tokens
        self._save_tokens()
        
        return unique_tokens
    
    def _filter_tokens(self, tokens, keywords, max_age=48):
        """Filter tokens by age and keywords."""
        filtered_tokens = []
        total_tokens = len(tokens)
        
        # Counters for tracking filter effectiveness
        count_no_address = 0
        count_already_discovered = 0
        count_keyword_filtered = 0
        count_kept = 0
        
        cutoff_time = time.time() - (max_age * 3600)
        
        # Create token set for quicker lookup
        token_addresses = set()
        
        for token in tokens:
            # Skip tokens without address
            address = token.get("address")
            if not address:
                count_no_address += 1
                continue
            
            # Check if already discovered (quick lookup)
            if address in self.discovered_tokens:
                count_already_discovered += 1
                continue
            
            # Check if duplicate in current batch
            if address in token_addresses:
                continue
                
            token_addresses.add(address)
            
            # Filter by keywords if provided
            if keywords:
                name = token.get("name", "").lower() if token.get("name") else ""
                symbol = token.get("symbol", "").lower() if token.get("symbol") else ""
                
                if not any(kw.lower() in name or kw.lower() in symbol for kw in keywords):
                    count_keyword_filtered += 1
                    continue
            
            # Add token
            filtered_tokens.append(token)
            count_kept += 1
        
        # Log filter stats
        logger.info(f"Token filtering stats:")
        logger.info(f"  Total input tokens: {total_tokens}")
        logger.info(f"  No address: {count_no_address}")
        logger.info(f"  Already discovered: {count_already_discovered}")
        logger.info(f"  Filtered by keywords: {count_keyword_filtered}")
        logger.info(f"  Tokens kept: {count_kept}")
        
        return filtered_tokens
    
    async def run(self):
        """Run the discovery process."""
        self.running = True
        
        try:
            while self.running:
                try:
                    # Check if it's time to run discovery
                    current_time = time.time()
                    if current_time - self.last_discovery_time >= DISCOVERY_INTERVAL:
                        logger.info("Running token discovery")
                        new_tokens = await self.discover_tokens()
                        logger.info(f"Discovery complete, found {len(new_tokens)} new tokens")
                        
                        # Write latest tokens to a separate file for easy access
                        if new_tokens:
                            try:
                                data = {
                                    "tokens": new_tokens,
                                    "count": len(new_tokens),
                                    "timestamp": time.time()
                                }
                                with open(os.path.join(DATA_DIR, "latest_tokens.json"), "w") as f:
                                    json.dump(data, f, indent=2)
                                logger.info(f"Saved {len(new_tokens)} latest tokens")
                            except Exception as e:
                                logger.error(f"Error saving latest tokens: {e}")
                        
                        # Log heartbeat to show we're still running
                        with open("discovery_heartbeat.txt", "w") as f:
                            f.write(datetime.now().isoformat())
                    
                    # Log activity every minute to show we're alive
                    if int(current_time) % 60 == 0:
                        logger.info("Discovery process heartbeat")
                    
                    # Sleep for a bit with periodic checks
                    for _ in range(6):  # 6 checks x 10 seconds = 60 seconds
                        if not self.running:
                            break
                        await asyncio.sleep(10)
                        
                except Exception as e:
                    logger.error(f"Error in discovery loop: {e}")
                    logger.error(traceback.format_exc())
                    # Don't exit the main loop, just wait and try again
                    await asyncio.sleep(60)
        
        except asyncio.CancelledError:
            logger.info("Discovery process cancelled")
            self.running = False
        except Exception as e:
            logger.error(f"Fatal error in discovery process: {e}")
            logger.error(traceback.format_exc())
            self.running = False
            
            # Try to restart ourselves by executing the same script
            try:
                logger.info("Attempting to restart discovery process")
                cmd = [sys.executable, os.path.abspath(__file__)]
                subprocess.Popen(
                    cmd,
                    stdout=open("discovery_restart.log", "w"),
                    stderr=subprocess.STDOUT,
                )
            except Exception as restart_error:
                logger.error(f"Failed to restart: {restart_error}")

async def main():
    """Main entry point."""
    logger.info("Starting continuous token discovery")
    
    discovery = ContinuousDiscovery()
    
    try:
        await discovery.run()
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, stopping")

if __name__ == "__main__":
    # Run the discovery process
    asyncio.run(main())
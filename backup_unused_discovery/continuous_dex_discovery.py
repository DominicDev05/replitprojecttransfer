#!/usr/bin/env python3
"""
Continuous DexScreener Discovery Bot

This script runs continuously 24/7 to discover new memecoin candidates
using our enhanced DexScreener-only approach.
"""

import os
import sys
import json
import time
import asyncio
import logging
import random
import traceback
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("continuous_dex.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("continuous_dex")

# Constants
DISCOVERY_INTERVAL = 900  # 15 minutes
HEALTH_CHECK_INTERVAL = 300  # 5 minutes
MAX_AGE_HOURS = 48
MIN_MARKET_CAP = 10000
MAX_MARKET_CAP = 10000000
MIN_LIQUIDITY = 5000
DATA_DIR = "data"

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Memecoin keywords
MEMECOIN_KEYWORDS = [
    "pepe", "doge", "shib", "cat", "dog", "moon", "ai", "elon", "based", 
    "meme", "wojak", "chad", "inu", "coin", "sol", "solana", "trump", "biden",
    "floki", "shiba", "crypto", "kitty"
]

class ContinuousDexDiscovery:
    """Continuous DexScreener discovery bot"""
    
    def __init__(self):
        """Initialize the discovery bot"""
        self.discovered_tokens = set()
        self.token_data = {}
        self.last_discovery_time = 0
        self.last_health_check_time = 0
        self.running = False
        
        # Stats
        self.stats = {
            "last_run": None,
            "total_discoveries": 0,
            "total_tokens_found": 0,
            "memecoin_candidates": 0,
            "discovery_runs": 0,
            "health_checks": 0,
            "api_issues_fixed": 0
        }
        
        # Load previous state
        self._load_previous_tokens()
        self._load_stats()
    
    def _load_previous_tokens(self):
        """Load previously discovered tokens"""
        try:
            token_file = os.path.join(DATA_DIR, "memecoin_candidates.json")
            if os.path.exists(token_file):
                with open(token_file, "r") as f:
                    data = json.load(f)
                    tokens = data.get("tokens", [])
                    
                    for token in tokens:
                        addr = token.get("address")
                        if addr:
                            self.discovered_tokens.add(addr)
                            self.token_data[addr] = token
                    
                    logger.info(f"Loaded {len(self.discovered_tokens)} previously discovered tokens")
        except Exception as e:
            logger.error(f"Error loading previous tokens: {e}")
    
    def _load_stats(self):
        """Load statistics"""
        try:
            stats_file = os.path.join(DATA_DIR, "dex_stats.json")
            if os.path.exists(stats_file):
                with open(stats_file, "r") as f:
                    self.stats = json.load(f)
                    logger.info(f"Loaded stats, last run: {self.stats.get('last_run')}")
        except Exception as e:
            logger.error(f"Error loading stats: {e}")
    
    def _save_tokens(self):
        """Save discovered tokens"""
        try:
            token_file = os.path.join(DATA_DIR, "memecoin_candidates.json")
            
            # Convert token data to list
            tokens = list(self.token_data.values())
            
            # Sort by discovery score (if available) or liquidity
            tokens.sort(
                key=lambda x: x.get("discovery_score", 0) or float(x.get("liquidity", 0) or 0),
                reverse=True
            )
            
            with open(token_file, "w") as f:
                json.dump({"tokens": tokens}, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} tokens to {token_file}")
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")
    
    def _save_stats(self):
        """Save statistics"""
        try:
            stats_file = os.path.join(DATA_DIR, "dex_stats.json")
            
            # Update last run timestamp
            self.stats["last_run"] = datetime.now().isoformat()
            
            with open(stats_file, "w") as f:
                json.dump(self.stats, f, indent=2)
                
            logger.info(f"Saved stats to {stats_file}")
        except Exception as e:
            logger.error(f"Error saving stats: {e}")
    
    async def ensure_dexscreener_works(self):
        """Ensure DexScreener API is working"""
        try:
            # Import the DexScreener fixer
            from dex_force_work import DexScreenerFixer
            
            fixer = DexScreenerFixer()
            try:
                logger.info("Testing DexScreener API...")
                working = await fixer.test_api()
                
                if not working:
                    logger.warning("DexScreener API not working, attempting to fix...")
                    success = await fixer.fix_dexscreener()
                    
                    if success:
                        logger.info("Successfully fixed DexScreener API")
                        self.stats["api_issues_fixed"] += 1
                    else:
                        logger.error("Failed to fix DexScreener API")
                else:
                    logger.info("DexScreener API is working properly")
                
                self.last_health_check_time = time.time()
                self.stats["health_checks"] += 1
                return working
                
            finally:
                await fixer.close()
                
        except Exception as e:
            logger.error(f"Error ensuring DexScreener works: {e}")
            logger.error(traceback.format_exc())
            return False
    
    async def discover_new_tokens(self):
        """Discover new tokens from DexScreener"""
        # Update discovery time
        self.last_discovery_time = time.time()
        self.stats["discovery_runs"] += 1
        
        try:
            import requests
            
            logger.info("Starting DexScreener token discovery...")
            
            # Use multiple search terms for better coverage
            all_tokens = []
            search_terms = ["meme", "pepe", "doge", "ai", "sol"]
            random.shuffle(search_terms)
            
            for term in search_terms[:3]:  # Limit to 3 terms per run to avoid rate limits
                logger.info(f"Searching for '{term}'...")
                
                # Set browser-like headers to avoid Cloudflare blocks
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    "Accept": "application/json",
                    "Accept-Language": "en-US,en;q=0.9",
                    "Referer": "https://dexscreener.com/",
                    "Origin": "https://dexscreener.com"
                }
                
                r = requests.get(f'https://api.dexscreener.com/latest/dex/search?q={term}', headers=headers)
                
                if r.status_code == 200:
                    pairs = r.json().get("pairs", [])
                    logger.info(f"Found {len(pairs)} pairs matching '{term}'")
                    
                    # Process pairs to extract tokens
                    for pair in pairs:
                        if pair.get("chainId") == "solana":
                            base_token = pair.get("baseToken", {})
                            
                            token = {
                                "address": base_token.get("address"),
                                "name": base_token.get("name"),
                                "symbol": base_token.get("symbol"),
                                "price": pair.get("priceUsd"),
                                "price_change_24h": pair.get("priceChange", {}).get("h24"),
                                "liquidity": pair.get("liquidity", {}).get("usd"),
                                "volume_24h": pair.get("volume", {}).get("h24"),
                                "market_cap": pair.get("fdv"),
                                "created_at": pair.get("pairCreatedAt"),
                                "dex_id": pair.get("dexId"),
                                "source": "dexscreener",
                                "discovery_time": datetime.now().isoformat()
                            }
                            
                            if token["address"]:
                                all_tokens.append(token)
                                
                # Add a small delay between requests to avoid rate limits
                await asyncio.sleep(random.uniform(1.0, 3.0))
            
            # Log discovery count
            logger.info(f"Found {len(all_tokens)} total tokens")
            self.stats["total_tokens_found"] += len(all_tokens)
            
            # Filter tokens
            new_memecoins = await self._filter_tokens(all_tokens)
            logger.info(f"Discovered {len(new_memecoins)} new memecoin candidates")
            
            # Add to discovered tokens
            for token in new_memecoins:
                addr = token.get("address")
                self.discovered_tokens.add(addr)
                self.token_data[addr] = token
            
            self.stats["memecoin_candidates"] += len(new_memecoins)
            
            # Log total tokens discovered
            logger.info(f"Total tokens discovered so far: {len(self.discovered_tokens)}")
            
            # Save state
            self._save_tokens()
            self._save_stats()
            
            # Return discovered tokens
            return new_memecoins
            
        except Exception as e:
            logger.error(f"Error discovering tokens: {e}")
            logger.error(traceback.format_exc())
            return []
    
    async def _filter_tokens(self, tokens):
        """Filter tokens by memecoin criteria"""
        filtered_tokens = []
        
        for token in tokens:
            # Skip already discovered tokens
            addr = token.get("address")
            if addr in self.discovered_tokens:
                continue
            
            # Check memecoin keywords
            name = token.get("name", "").lower()
            symbol = token.get("symbol", "").lower()
            
            if not any(kw in name or kw in symbol for kw in MEMECOIN_KEYWORDS):
                continue
            
            # Check age if available
            created_at = token.get("created_at")
            if created_at:
                try:
                    # Handle different timestamp formats
                    if isinstance(created_at, str) and created_at.isdigit():
                        created_at = int(created_at)
                    
                    # Convert to seconds if in milliseconds
                    if created_at > 1000000000000:
                        created_at = created_at / 1000
                    
                    # Calculate age in hours
                    age_hours = (time.time() - created_at) / 3600
                    
                    # Skip if too old
                    if age_hours > MAX_AGE_HOURS:
                        continue
                    
                    # Add age in hours for reference
                    token["age_hours"] = age_hours
                    
                except:
                    pass
            
            # Check market cap
            market_cap = token.get("market_cap")
            if market_cap:
                try:
                    market_cap = float(market_cap)
                    
                    # Skip if outside our target range
                    if market_cap < MIN_MARKET_CAP or market_cap > MAX_MARKET_CAP:
                        continue
                except:
                    pass
            
            # Check liquidity
            liquidity = token.get("liquidity")
            if liquidity:
                try:
                    liquidity = float(liquidity)
                    
                    # Skip if liquidity is too low
                    if liquidity < MIN_LIQUIDITY:
                        continue
                except:
                    pass
            
            # Calculate discovery score (0-100)
            score = 50.0  # Default score
            
            # Bump score for exact keyword matches
            direct_matches = sum(1 for kw in ["meme", "pepe", "doge"] if kw in name or kw in symbol)
            score += direct_matches * 10
            
            # Adjust for market cap (prefer smaller caps)
            if market_cap:
                if market_cap < 50000:
                    score += 15
                elif market_cap < 100000:
                    score += 10
                elif market_cap < 500000:
                    score += 5
            
            # Adjust for age (prefer newer tokens)
            if "age_hours" in token:
                age_hours = token["age_hours"]
                if age_hours < 6:
                    score += 20
                elif age_hours < 12:
                    score += 15
                elif age_hours < 24:
                    score += 10
                elif age_hours < 36:
                    score += 5
            
            # Adjust for liquidity (prefer higher liquidity)
            if liquidity:
                if liquidity > 50000:
                    score += 10
                elif liquidity > 20000:
                    score += 5
            
            # Add score to token
            token["discovery_score"] = min(100, score)
            
            # Add to filtered tokens
            filtered_tokens.append(token)
        
        return filtered_tokens
    
    async def run(self):
        """Run the continuous discovery bot"""
        self.running = True
        logger.info("Starting continuous DexScreener discovery bot")
        
        try:
            while self.running:
                current_time = time.time()
                
                # Check if it's time for a health check
                if current_time - self.last_health_check_time >= HEALTH_CHECK_INTERVAL:
                    logger.info("Running DexScreener health check...")
                    await self.ensure_dexscreener_works()
                
                # Check if it's time for discovery
                if current_time - self.last_discovery_time >= DISCOVERY_INTERVAL:
                    logger.info("Running token discovery...")
                    new_tokens = await self.discover_new_tokens()
                    
                    if new_tokens:
                        logger.info(f"Discovered {len(new_tokens)} new memecoin candidates")
                        
                        # Log top 3 new tokens
                        sorted_tokens = sorted(new_tokens, key=lambda x: x.get("discovery_score", 0), reverse=True)
                        
                        for i, token in enumerate(sorted_tokens[:3]):
                            logger.info(f"New candidate {i+1}: {token.get('symbol')} ({token.get('name')})")
                            logger.info(f"   Score: {token.get('discovery_score', 0)}, Price: ${token.get('price', 'N/A')}")
                            logger.info(f"   Market Cap: ${token.get('market_cap', 'N/A')}, Liquidity: ${token.get('liquidity', 'N/A')}")
                
                # Calculate sleep time until next check
                next_health_check = self.last_health_check_time + HEALTH_CHECK_INTERVAL
                next_discovery = self.last_discovery_time + DISCOVERY_INTERVAL
                next_check = min(next_health_check, next_discovery)
                
                sleep_time = max(1, next_check - time.time())
                logger.info(f"Sleeping for {sleep_time:.1f}s until next check")
                await asyncio.sleep(sleep_time)
                
        except asyncio.CancelledError:
            logger.info("Discovery bot cancelled")
        except Exception as e:
            logger.error(f"Error in discovery bot: {e}")
            logger.error(traceback.format_exc())
        finally:
            self.running = False
            logger.info("Discovery bot stopped")

async def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Continuous DexScreener Discovery Bot")
    parser.add_argument("--discovery-interval", type=int, default=900, help="Discovery interval in seconds")
    parser.add_argument("--health-interval", type=int, default=300, help="Health check interval in seconds")
    args = parser.parse_args()
    
    global DISCOVERY_INTERVAL, HEALTH_CHECK_INTERVAL
    DISCOVERY_INTERVAL = args.discovery_interval
    HEALTH_CHECK_INTERVAL = args.health_interval
    
    discovery_bot = ContinuousDexDiscovery()
    await discovery_bot.run()

if __name__ == "__main__":
    asyncio.run(main())

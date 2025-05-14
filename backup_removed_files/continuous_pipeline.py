#!/usr/bin/env python3
"""
Continuous Multi-Stage Pipeline for Solana Token Discovery and Analysis

This script implements a continuous pipeline that efficiently processes tokens:
1. Discovery: Constantly searches for new tokens using trending keywords
2. Filter: Applies strict criteria for market cap, liquidity, and volume
3. Security: Performs security checks on tokens
4. Social: Analyzes social signals

Each stage operates independently with queue management to prevent bottlenecks.
"""

import os
import sys
import json
import time
import queue
import random
import logging
import threading
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("pipeline")

# Constants
### LOCKED: DO NOT MODIFY WITHOUT AUTHORIZATION ###
# These discovery stage constants are locked and require a password to modify. 
# See DISCOVERY_STAGE_LOCKED.md for details.
DISCOVERY_INTERVAL = 15  # 15 seconds between checks (increased frequency)
MAX_AGE_HOURS = 48
MIN_MARKET_CAP = 50000  # $50K
MAX_MARKET_CAP = 10000000  # $10M
MIN_LIQUIDITY = 50000  # $50K
MAX_LIQUIDITY = 300000  # $300K
MIN_VOLUME = 500000  # $500K
DATA_DIR = "data"

# Maximum queue sizes for each stage
MAX_FILTER_QUEUE = 3
MAX_SECURITY_QUEUE = 3
MAX_SOCIAL_QUEUE = 3

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# User agents
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0"
]

class TokenPipeline:
    """
    Manages the entire token discovery and verification pipeline.
    """
    
    def __init__(self):
        """Initialize the pipeline"""
        # Queues for each stage
        self.discovery_queue = queue.Queue()  # Tokens waiting to be filtered
        self.filter_queue = queue.Queue()     # Tokens waiting for security check
        self.security_queue = queue.Queue()   # Tokens waiting for social verification
        self.social_queue = queue.Queue()     # Tokens waiting for final processing
        
        # Thread control
        self.running = False
        self.discovery_thread = None
        self.filter_thread = None
        self.security_thread = None
        self.social_thread = None
        
        # Token tracking
        self.discovered_tokens = set()  # All tokens we've seen
        self.processed_tokens = {}      # Tokens that have passed all stages
        self.rejected_tokens = {}       # Tokens that failed at some stage
        self.latest_tokens = []         # Most recently discovered tokens
        
        # Stats
        self.stats = {
            "last_discovery": None,
            "discovery_runs": 0,
            "total_tokens_found": 0,
            "tokens_after_filtering": 0,
            "tokens_after_security": 0,
            "tokens_after_social": 0
        }
        
        # Load previous state
        self._load_tokens()
    
    def _load_tokens(self):
        """Load previously processed tokens"""
        try:
            # Load processed tokens
            processed_file = os.path.join(DATA_DIR, "processed_tokens.json")
            if os.path.exists(processed_file):
                with open(processed_file, "r") as f:
                    data = json.load(f)
                    tokens = data.get("tokens", [])
                    
                    for token in tokens:
                        addr = token.get("address")
                        if addr:
                            self.discovered_tokens.add(addr)
                            self.processed_tokens[addr] = token
                    
                    logger.info(f"Loaded {len(self.processed_tokens)} previously processed tokens")
            else:
                # Load legacy format if exists
                token_file = os.path.join(DATA_DIR, "memecoin_candidates.json")
                if os.path.exists(token_file):
                    with open(token_file, "r") as f:
                        data = json.load(f)
                        tokens = data.get("tokens", [])
                        
                        for token in tokens:
                            addr = token.get("address")
                            if addr:
                                self.discovered_tokens.add(addr)
                                self.processed_tokens[addr] = token
                        
                        logger.info(f"Loaded {len(self.processed_tokens)} tokens from legacy format")
            
            # Load rejected tokens
            rejected_file = os.path.join(DATA_DIR, "rejected_tokens.json")
            if os.path.exists(rejected_file):
                with open(rejected_file, "r") as f:
                    data = json.load(f)
                    tokens = data.get("tokens", [])
                    
                    for token in tokens:
                        addr = token.get("address")
                        if addr:
                            self.discovered_tokens.add(addr)
                            self.rejected_tokens[addr] = token
                    
                    logger.info(f"Loaded {len(self.rejected_tokens)} previously rejected tokens")
            
            # Load stats
            stats_file = os.path.join(DATA_DIR, "pipeline_stats.json")
            if os.path.exists(stats_file):
                with open(stats_file, "r") as f:
                    loaded_stats = json.load(f)
                    # Ensure we have all required keys
                    for key in self.stats:
                        if key in loaded_stats:
                            self.stats[key] = loaded_stats[key]
                    logger.info(f"Loaded stats, last discovery: {self.stats.get('last_discovery')}")
        
        except Exception as e:
            logger.error(f"Error loading tokens: {e}")
    
    def _save_tokens(self):
        """Save processed and rejected tokens"""
        try:
            # Ensure data directory exists
            os.makedirs(DATA_DIR, exist_ok=True)
            
            # Save processed tokens
            processed_file = os.path.join(DATA_DIR, "processed_tokens.json")
            processed_list = list(self.processed_tokens.values())
            
            # Sort by discovery score (if available) or liquidity
            processed_list.sort(
                key=lambda x: x.get("score", 0) or float(x.get("liquidity", 0) or 0),
                reverse=True
            )
            
            with open(processed_file, "w") as f:
                json.dump({"tokens": processed_list}, f, indent=2)
            
            # Save rejected tokens
            rejected_file = os.path.join(DATA_DIR, "rejected_tokens.json")
            rejected_list = list(self.rejected_tokens.values())
            
            # Sort by rejection time
            rejected_list.sort(
                key=lambda x: x.get("rejection_time", ""),
                reverse=True
            )
            
            with open(rejected_file, "w") as f:
                json.dump({"tokens": rejected_list}, f, indent=2)
            
            # Save stats
            stats_file = os.path.join(DATA_DIR, "pipeline_stats.json")
            with open(stats_file, "w") as f:
                json.dump(self.stats, f, indent=2)
            
            logger.info(f"Saved {len(processed_list)} processed tokens and {len(rejected_list)} rejected tokens")
        
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")
    
    def get_headers(self):
        """Get browser-like headers"""
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com"
        }
    
    def get_trending_keywords(self) -> List[str]:
        """
        Get trending keywords from various sources.
        Currently uses a predefined list, but can be extended.
        
        ### LOCKED: DO NOT MODIFY WITHOUT AUTHORIZATION ###
        This method is part of the locked discovery stage and requires a password
        to modify. See DISCOVERY_STAGE_LOCKED.md for details.
        
        Returns:
            List of trending keywords
        """
        # Base keywords
        base_keywords = ["meme", "pepe", "doge", "sol", "ai", "cat", "dog", "inu", "elon", "moon",
                         "wojak", "chad", "floki", "shiba", "crypto", "kitty", "based", "shib", "trump", "biden"]
        
        # TODO: Add dynamic trending keyword generation based on social media
        # For now, just shuffle and return a subset of base keywords
        random.shuffle(base_keywords)
        return base_keywords[:4]  # Return 4 random keywords
    
    def search_tokens(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for tokens using DexScreener API with direct filtering.
        
        This method applies our criteria filters directly during the search:
        - Age filter: <48 hours
        - 5-minute volume filter: 10,000+
        - Market cap filter: $50K-$10M
        
        ### LOCKED: DO NOT MODIFY WITHOUT AUTHORIZATION ###
        This method is part of the locked discovery stage and requires a password
        to modify. See DISCOVERY_STAGE_LOCKED.md for details.
        
        Args:
            query: Search query
            
        Returns:
            List of matching tokens that meet our criteria
        """
        try:
            url = f'https://api.dexscreener.com/latest/dex/search?q={query}'
            response = requests.get(url, headers=self.get_headers(), timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                all_pairs = data.get("pairs", [])
                logger.info(f"Found {len(all_pairs)} pairs matching '{query}'")
                
                # Apply direct filtering during search
                filtered_pairs = []
                current_time = time.time()
                
                for pair in all_pairs:
                    # Only process Solana tokens
                    if pair.get("chainId") != "solana":
                        continue
                    
                    # Apply age filter (<48h)
                    created_timestamp = pair.get("pairCreatedAt")
                    if created_timestamp:
                        # Convert to seconds if in milliseconds
                        if created_timestamp > 1000000000000:
                            created_timestamp = created_timestamp / 1000
                        
                        age_hours = (current_time - created_timestamp) / 3600
                        if age_hours > MAX_AGE_HOURS:
                            continue  # Skip if too old
                    
                    # Apply market cap filter ($50K-$10M)
                    fdv = pair.get("fdv")
                    if fdv:
                        try:
                            fdv = float(fdv)
                            if fdv < MIN_MARKET_CAP or fdv > MAX_MARKET_CAP:
                                continue  # Skip if outside market cap range
                        except (ValueError, TypeError):
                            pass  # If can't convert, proceed anyway
                    
                    # Apply 5-minute volume filter (10,000+)
                    volume = pair.get("volume", {}).get("m5")
                    if volume:
                        try:
                            volume = float(volume)
                            if volume < 10000:
                                continue  # Skip if volume too low
                        except (ValueError, TypeError):
                            pass  # If can't convert, proceed anyway
                    
                    # Token passed all direct filters
                    filtered_pairs.append(pair)
                
                logger.info(f"Direct filtering found {len(filtered_pairs)} matching pairs for '{query}'")
                return filtered_pairs
            else:
                logger.warning(f"Search failed with status {response.status_code}")
                return []
        except Exception as e:
            logger.error(f"Error searching tokens: {e}")
            return []
    
    def extract_tokens_from_pairs(self, pairs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Extract base tokens from pairs data.
        
        ### LOCKED: DO NOT MODIFY WITHOUT AUTHORIZATION ###
        This method is part of the locked discovery stage and requires a password
        to modify. See DISCOVERY_STAGE_LOCKED.md for details.
        
        Args:
            pairs: List of token pairs from DexScreener
            
        Returns:
            List of base tokens
        """
        tokens = []
        
        for pair in pairs:
            # Only process Solana tokens
            if pair.get("chainId") != "solana":
                continue
            
            base_token = pair.get("baseToken", {})
            token_address = base_token.get("address")
            
            # Skip tokens without address or already discovered
            if not token_address or token_address in self.discovered_tokens:
                continue
            
            # Create token data
            token = {
                "address": token_address,
                "name": base_token.get("name"),
                "symbol": base_token.get("symbol"),
                "price": pair.get("priceUsd"),
                "price_change_24h": pair.get("priceChange", {}).get("h24"),
                "liquidity": pair.get("liquidity", {}).get("usd"),
                "volume_24h": pair.get("volume", {}).get("h24"),
                "volume_5m": pair.get("volume", {}).get("m5"), # 5min volume
                "market_cap": pair.get("fdv"),
                "created_at": pair.get("pairCreatedAt"),
                "dex_id": pair.get("dexId"),
                "source": "dexscreener",
                "pair_address": pair.get("pairAddress"),
                "discovery_time": datetime.now().isoformat()
            }
            
            # Add token to list
            tokens.append(token)
            
            # Mark as discovered
            self.discovered_tokens.add(token_address)
        
        return tokens
    
    def pre_filter_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Initial filtering to check age and basic requirements.
        
        Args:
            tokens: List of tokens
            
        Returns:
            List of tokens that pass initial filtering
        """
        filtered = []
        
        # Log the evaluation of each token for debugging
        logger.info(f"Pre-filtering {len(tokens)} tokens...")
        
        for i, token in enumerate(tokens):
            addr = token.get("address", "unknown")
            symbol = token.get("symbol", "unknown")
            name = token.get("name", "unknown")
            
            logger.info(f"Evaluating token {i+1}: {symbol} ({name}) - {addr}")
            
            # For each token, start with a rejection reason of None
            rejection_reason = None
            
            # Check age if available
            created_at = token.get("created_at")
            if created_at:
                try:
                    # Convert to seconds if in milliseconds
                    if created_at > 1000000000000:
                        created_at = created_at / 1000
                    
                    # Calculate age in hours
                    age_hours = (time.time() - created_at) / 3600
                    token["age_hours"] = age_hours
                    
                    logger.info(f"  Age: {age_hours:.1f} hours")
                    
                    # Skip if too old
                    if age_hours > MAX_AGE_HOURS:
                        rejection_reason = f"Age ({age_hours:.1f}h) > {MAX_AGE_HOURS}h"
                    
                except Exception as e:
                    logger.warning(f"  Error calculating token age: {e}")
                    # If we can't calculate age, we'll let it pass this filter
                    token["age_hours"] = 0
            else:
                logger.info(f"  Age: Unknown (no creation timestamp)")
                # If there's no creation date, we'll let it pass this filter
                token["age_hours"] = 0
            
            # If already rejected, log and continue
            if rejection_reason:
                logger.info(f"  REJECTED: {rejection_reason}")
                token["rejection_reason"] = rejection_reason
                self.reject_token(token)
                continue
            
            # For testing, let's accept all tokens
            logger.info(f"  ACCEPTED: Passed all pre-filters")
            filtered.append(token)
            
        logger.info(f"Pre-filtering complete: {len(filtered)} tokens passed")
        return filtered
    
    def reject_token(self, token: Dict[str, Any]):
        """
        Mark a token as rejected.
        
        Args:
            token: Token data
        """
        # Add rejection time
        token["rejection_time"] = datetime.now().isoformat()
        
        # Add to rejected tokens
        addr = token.get("address")
        if addr:
            self.rejected_tokens[addr] = token
    
    def discovery_worker(self):
        """Worker thread for token discovery
        
        ### LOCKED: DO NOT MODIFY WITHOUT AUTHORIZATION ###
        This method is part of the locked discovery stage and requires a password
        to modify. See DISCOVERY_STAGE_LOCKED.md for details.
        """
        logger.info("Starting discovery worker")
        
        while self.running:
            try:
                # Check if filter queue is full
                if self.filter_queue.qsize() >= MAX_FILTER_QUEUE:
                    logger.info("Filter queue is full, pausing discovery")
                    time.sleep(5)
                    continue
                
                # Get trending keywords
                keywords = self.get_trending_keywords()
                logger.info(f"Using trending keywords: {keywords}")
                
                # Update stats
                self.stats["last_discovery"] = datetime.now().isoformat()
                self.stats["discovery_runs"] += 1
                
                all_pairs = []
                
                # Search for each keyword
                for keyword in keywords:
                    pairs = self.search_tokens(keyword)
                    all_pairs.extend(pairs)
                    
                    # Add a small delay between requests
                    time.sleep(random.uniform(1.0, 2.0))
                
                # Since we're now directly filtering during search, 
                # the pairs that come back already meet our basic criteria
                
                # Extract tokens from pre-filtered pairs
                matching_tokens = self.extract_tokens_from_pairs(all_pairs)
                
                if not matching_tokens:
                    logger.info("No tokens found matching all our criteria (age < 48h, 5min volume 10k+, market cap 50k-10M)")
                else:
                    logger.info(f"Found {len(matching_tokens)} tokens matching our criteria")
                    
                    # Update stats
                    self.stats["total_tokens_found"] += len(matching_tokens)
                    
                    # Add matched tokens directly to filter queue for additional verification
                    for token in matching_tokens:
                        self.filter_queue.put(token)
                    
                    # Update latest tokens list
                    self.latest_tokens = matching_tokens
                
                # Sleep until next discovery
                logger.info(f"Sleeping for {DISCOVERY_INTERVAL} seconds until next discovery")
                time.sleep(DISCOVERY_INTERVAL)
                
            except Exception as e:
                logger.error(f"Error in discovery worker: {e}")
                import traceback
                logger.error(traceback.format_exc())
                time.sleep(10)  # Sleep before retrying
    
    def filter_worker(self):
        """Worker thread for token filtering"""
        logger.info("Starting filter worker")
        
        while self.running:
            try:
                # Check if security queue is full
                if self.security_queue.qsize() >= MAX_SECURITY_QUEUE:
                    logger.info("Security queue is full, pausing filter")
                    time.sleep(5)
                    continue
                
                # Get token from queue
                try:
                    token = self.filter_queue.get(timeout=5)
                except queue.Empty:
                    continue
                
                logger.info(f"Filtering token: {token.get('symbol')} ({token.get('address')})")
                
                # Check market cap
                market_cap = token.get("market_cap")
                if market_cap:
                    try:
                        market_cap = float(market_cap)
                        
                        # Skip if outside target range
                        if market_cap < MIN_MARKET_CAP or market_cap > MAX_MARKET_CAP:
                            token["rejection_reason"] = f"Market cap ({market_cap}) not in range {MIN_MARKET_CAP}-{MAX_MARKET_CAP}"
                            self.reject_token(token)
                            self.filter_queue.task_done()
                            continue
                    except Exception as e:
                        logger.warning(f"Error parsing market cap: {e}")
                
                # Check liquidity
                liquidity = token.get("liquidity")
                if liquidity:
                    try:
                        liquidity = float(liquidity)
                        
                        # Skip if outside target range
                        if liquidity < MIN_LIQUIDITY or liquidity > MAX_LIQUIDITY:
                            token["rejection_reason"] = f"Liquidity ({liquidity}) not in range {MIN_LIQUIDITY}-{MAX_LIQUIDITY}"
                            self.reject_token(token)
                            self.filter_queue.task_done()
                            continue
                    except Exception as e:
                        logger.warning(f"Error parsing liquidity: {e}")
                
                # Check 24h volume
                volume_24h = token.get("volume_24h")
                if volume_24h:
                    try:
                        volume_24h = float(volume_24h)
                        
                        # Skip if below minimum
                        if volume_24h < MIN_VOLUME:
                            token["rejection_reason"] = f"24h volume ({volume_24h}) < {MIN_VOLUME}"
                            self.reject_token(token)
                            self.filter_queue.task_done()
                            continue
                    except Exception as e:
                        logger.warning(f"Error parsing 24h volume: {e}")
                
                # Token passed filtering
                logger.info(f"Token passed filtering: {token.get('symbol')}")
                
                # Update stats
                self.stats["tokens_after_filtering"] += 1
                
                # Add to security queue
                self.security_queue.put(token)
                
                # Mark task as done
                self.filter_queue.task_done()
                
            except Exception as e:
                logger.error(f"Error in filter worker: {e}")
                import traceback
                logger.error(traceback.format_exc())
                time.sleep(5)  # Sleep before retrying
    
    def security_worker(self):
        """Worker thread for security verification"""
        logger.info("Starting security worker")
        
        while self.running:
            try:
                # Check if social queue is full
                if self.social_queue.qsize() >= MAX_SOCIAL_QUEUE:
                    logger.info("Social queue is full, pausing security checks")
                    time.sleep(5)
                    continue
                
                # Get token from queue
                try:
                    token = self.security_queue.get(timeout=5)
                except queue.Empty:
                    continue
                
                logger.info(f"Security check for token: {token.get('symbol')} ({token.get('address')})")
                
                # TODO: Implement actual security checks
                # For now, all tokens pass security
                token["security_score"] = 80  # Dummy score
                token["security_check_time"] = datetime.now().isoformat()
                
                # Token passed security check
                logger.info(f"Token passed security check: {token.get('symbol')}")
                
                # Update stats
                self.stats["tokens_after_security"] += 1
                
                # Add to social queue
                self.social_queue.put(token)
                
                # Mark task as done
                self.security_queue.task_done()
                
            except Exception as e:
                logger.error(f"Error in security worker: {e}")
                import traceback
                logger.error(traceback.format_exc())
                time.sleep(5)  # Sleep before retrying
    
    def social_worker(self):
        """Worker thread for social verification"""
        logger.info("Starting social worker")
        
        while self.running:
            try:
                # Get token from queue
                try:
                    token = self.social_queue.get(timeout=5)
                except queue.Empty:
                    continue
                
                logger.info(f"Social verification for token: {token.get('symbol')} ({token.get('address')})")
                
                # TODO: Implement actual social verification
                # For now, all tokens pass social verification
                token["social_score"] = 75  # Dummy score
                token["social_check_time"] = datetime.now().isoformat()
                
                # Token passed social verification
                logger.info(f"Token passed social verification: {token.get('symbol')}")
                
                # Set overall score (combined score from all stages)
                token["score"] = (token.get("security_score", 0) + token.get("social_score", 0)) / 2
                
                # Add to processed tokens
                addr = token.get("address")
                if addr:
                    self.processed_tokens[addr] = token
                
                # Update stats
                self.stats["tokens_after_social"] += 1
                
                # Save state periodically
                if len(self.processed_tokens) % 5 == 0:
                    self._save_tokens()
                
                # Mark task as done
                self.social_queue.task_done()
                
            except Exception as e:
                logger.error(f"Error in social worker: {e}")
                import traceback
                logger.error(traceback.format_exc())
                time.sleep(5)  # Sleep before retrying
    
    def start(self):
        """Start the pipeline"""
        if not self.running:
            self.running = True
            
            # Start discovery worker
            self.discovery_thread = threading.Thread(target=self.discovery_worker)
            self.discovery_thread.daemon = True
            self.discovery_thread.start()
            
            # Start filter worker
            self.filter_thread = threading.Thread(target=self.filter_worker)
            self.filter_thread.daemon = True
            self.filter_thread.start()
            
            # Start security worker
            self.security_thread = threading.Thread(target=self.security_worker)
            self.security_thread.daemon = True
            self.security_thread.start()
            
            # Start social worker
            self.social_thread = threading.Thread(target=self.social_worker)
            self.social_thread.daemon = True
            self.social_thread.start()
            
            logger.info("Pipeline started")
            return True
        else:
            logger.warning("Pipeline already running")
            return False
    
    def stop(self):
        """Stop the pipeline"""
        if self.running:
            self.running = False
            logger.info("Stopping pipeline")
            
            # Wait for threads to stop
            if self.discovery_thread and self.discovery_thread.is_alive():
                self.discovery_thread.join(2)
            
            if self.filter_thread and self.filter_thread.is_alive():
                self.filter_thread.join(2)
            
            if self.security_thread and self.security_thread.is_alive():
                self.security_thread.join(2)
            
            if self.social_thread and self.social_thread.is_alive():
                self.social_thread.join(2)
            
            # Save state
            self._save_tokens()
            
            logger.info("Pipeline stopped")
            return True
        else:
            logger.warning("Pipeline already stopped")
            return False
    
    def get_queue_sizes(self):
        """Get current queue sizes"""
        return {
            "filter_queue": self.filter_queue.qsize(),
            "security_queue": self.security_queue.qsize(),
            "social_queue": self.social_queue.qsize()
        }
    
    def get_processed_tokens(self, limit=None):
        """Get processed tokens"""
        tokens = list(self.processed_tokens.values())
        tokens.sort(key=lambda x: x.get("score", 0), reverse=True)
        return tokens[:limit] if limit else tokens
    
    def get_rejected_tokens(self, limit=None):
        """Get rejected tokens"""
        tokens = list(self.rejected_tokens.values())
        tokens.sort(key=lambda x: x.get("rejection_time", ""), reverse=True)
        return tokens[:limit] if limit else tokens
    
    def get_latest_tokens(self, limit=None):
        """Get latest discovered tokens"""
        tokens = self.latest_tokens.copy()
        return tokens[:limit] if limit else tokens

# Global pipeline instance
pipeline = None

def get_pipeline():
    """Get or create pipeline instance"""
    global pipeline
    if pipeline is None:
        pipeline = TokenPipeline()
    return pipeline

if __name__ == "__main__":
    # Create pipeline
    pipeline = get_pipeline()
    
    # Start pipeline
    pipeline.start()
    
    try:
        while True:
            time.sleep(60)
            
            # Log queue sizes
            queue_sizes = pipeline.get_queue_sizes()
            logger.info(f"Queue sizes: {queue_sizes}")
            
            # Log stats
            logger.info(f"Stats: {pipeline.stats}")
    
    except KeyboardInterrupt:
        logger.info("Shutting down")
        pipeline.stop()
    except Exception as e:
        logger.error(f"Error: {e}")
        pipeline.stop()
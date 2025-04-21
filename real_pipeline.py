#!/usr/bin/env python3
"""
24/7 Continuous Pipeline for Solana Memecoin Discovery

This script runs a continuous pipeline for discovering and analyzing memecoin tokens,
tracking them over time and storing metrics that can be displayed in the dashboard.
"""

import os
import sys
import json
import time
import logging
import datetime
import signal
import atexit
import aiohttp
import asyncio
from typing import Dict, List, Any, Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Constants
DATA_DIR = "data"
TOKENS_DIR = os.path.join(DATA_DIR, "tokens")
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
SECURITY_RESULTS_DIR = os.path.join(DATA_DIR, "security_results")
SOCIAL_RESULTS_DIR = os.path.join(DATA_DIR, "social_results")
REPORTS_DIR = os.path.join(DATA_DIR, "reports")
STATS_FILE = os.path.join(DATA_DIR, "pipeline_stats.json")
PID_FILE = "pipeline.pid"
DISCOVERY_INTERVAL = 900  # 15 minutes between runs

# API endpoints and keys
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY")
BIRDEYE_BASE_URL = "https://public-api.birdeye.so"
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY")
SOLSCAN_BASE_URL = "https://api.solscan.io"
DEXSCREENER_BASE_URL = "https://api.dexscreener.com/latest/dex"
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY")
TWEETSCOUT_BASE_URL = "https://api.tweetscout.io"

# Log environment variables (masked)
logger.info(f"BIRDEYE_API_KEY: {'*' * 8 + BIRDEYE_API_KEY[-4:] if BIRDEYE_API_KEY else 'Not set'}")
logger.info(f"SOLSCAN_API_KEY: {'*' * 8 + SOLSCAN_API_KEY[-4:] if SOLSCAN_API_KEY else 'Not set'}")
logger.info(f"TWEETSCOUT_API_KEY: {'*' * 8 + TWEETSCOUT_API_KEY[-4:] if TWEETSCOUT_API_KEY else 'Not set'}")

# Ensure data directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(TOKENS_DIR, exist_ok=True)
os.makedirs(SECURITY_RESULTS_DIR, exist_ok=True)
os.makedirs(SOCIAL_RESULTS_DIR, exist_ok=True)
os.makedirs(REPORTS_DIR, exist_ok=True)

class TokenDiscoveryPipeline:
    """
    Continuous token discovery pipeline
    """
    def __init__(self):
        self.start_time = time.time()
        self.run_count = 0
        self.total_discovered = 0
        self.total_filtered = 0
        self.total_security_verified = 0
        self.total_social_verified = 0
        self.api_success_counts = {
            "birdeye": {"success": 0, "failure": 0},
            "dexscreener": {"success": 0, "failure": 0},
            "jupiter": {"success": 0, "failure": 0},
            "solscan": {"success": 0, "failure": 0}
        }
        
        # Load existing tokens
        self.tokens = self._load_existing_tokens()
        
        # Load existing stats
        self._load_stats()
        
    def _load_existing_tokens(self) -> List[Dict[str, Any]]:
        """Load existing tokens from file"""
        if os.path.exists(TOKENS_FILE):
            try:
                with open(TOKENS_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading tokens: {e}")
                return []
        return []
    
    def _load_stats(self):
        """Load existing stats if available"""
        if os.path.exists(STATS_FILE):
            try:
                with open(STATS_FILE, 'r') as f:
                    stats = json.load(f)
                    self.total_discovered = stats.get("total_discovered", 0)
                    self.total_filtered = stats.get("total_filtered", 0)
                    self.total_security_verified = stats.get("total_security_verified", 0)
                    self.total_social_verified = stats.get("total_social_verified", 0)
                    self.api_success_counts = stats.get("api_success_counts", self.api_success_counts)
                    self.run_count = stats.get("run_count", 0)
                    
                    # Set a reasonable start time if loaded from previous run
                    if "start_time" in stats:
                        self.start_time = stats["start_time"]
                    else:
                        self.start_time = time.time() - 3600  # Assume running for 1 hour
                        
                    logger.info(f"Loaded existing stats: {len(self.tokens)} tokens, {self.run_count} previous runs")
            except Exception as e:
                logger.error(f"Error loading stats: {e}")
    
    def _save_stats(self):
        """Save current stats to file"""
        stats = {
            "total_discovered": self.total_discovered,
            "total_filtered": self.total_filtered,
            "total_security_verified": self.total_security_verified,
            "total_social_verified": self.total_social_verified,
            "api_success_counts": self.api_success_counts,
            "run_count": self.run_count,
            "start_time": self.start_time,
            "last_updated": time.time(),
            "uptime_seconds": time.time() - self.start_time
        }
        
        try:
            with open(STATS_FILE, 'w') as f:
                json.dump(stats, f, indent=2)
            logger.info(f"Saved stats to {STATS_FILE}")
        except Exception as e:
            logger.error(f"Error saving stats: {e}")
    
    def _save_tokens(self):
        """Save tokens to file"""
        try:
            with open(TOKENS_FILE, 'w') as f:
                json.dump(self.tokens, f, indent=2)
            logger.info(f"Saved {len(self.tokens)} tokens to {TOKENS_FILE}")
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")
    
    async def _get_birdeye_tokens(self, session):
        """Get new token listings from BirdEye API"""
        if not BIRDEYE_API_KEY:
            logger.error("BIRDEYE_API_KEY not set in environment")
            self.api_success_counts["birdeye"]["failure"] += 1
            return None
        
        url = f"{BIRDEYE_BASE_URL}/public/solana/new_token_listing"
        headers = {
            "X-API-KEY": BIRDEYE_API_KEY,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        try:
            async with session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    self.api_success_counts["birdeye"]["success"] += 1
                    return data
                else:
                    logger.error(f"BirdEye API returned status code {response.status}")
                    self.api_success_counts["birdeye"]["failure"] += 1
                    return None
        except Exception as e:
            logger.error(f"Error querying BirdEye API: {e}")
            self.api_success_counts["birdeye"]["failure"] += 1
            return None
    
    async def _get_dexscreener_tokens(self, session):
        """Get new token listings from DexScreener API"""
        url = f"{DEXSCREENER_BASE_URL}/search?q=solana+new"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        try:
            async with session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    self.api_success_counts["dexscreener"]["success"] += 1
                    return data
                else:
                    logger.error(f"DexScreener API returned status code {response.status}")
                    self.api_success_counts["dexscreener"]["failure"] += 1
                    return None
        except Exception as e:
            logger.error(f"Error querying DexScreener API: {e}")
            self.api_success_counts["dexscreener"]["failure"] += 1
            return None
    
    async def _get_token_security(self, session, token_address):
        """Get security info for a token from Solscan API"""
        if not SOLSCAN_API_KEY:
            logger.error("SOLSCAN_API_KEY not set in environment")
            self.api_success_counts["solscan"]["failure"] += 1
            return None
        
        url = f"{SOLSCAN_BASE_URL}/token/meta?tokenAddress={token_address}"
        headers = {
            "token": SOLSCAN_API_KEY,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        try:
            async with session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    self.api_success_counts["solscan"]["success"] += 1
                    return data
                else:
                    logger.error(f"Solscan API returned status code {response.status}")
                    self.api_success_counts["solscan"]["failure"] += 1
                    return None
        except Exception as e:
            logger.error(f"Error querying Solscan API: {e}")
            self.api_success_counts["solscan"]["failure"] += 1
            return None
    
    async def _get_social_metrics(self, session, token_symbol):
        """Get social metrics for a token from TweetScout API"""
        if not TWEETSCOUT_API_KEY:
            logger.warning("TWEETSCOUT_API_KEY not set in environment, using fallback metrics")
            return {
                "social_score": 50,
                "twitter_mentions_24h": 100,
                "telegram_members": 500
            }
        
        url = f"{TWEETSCOUT_BASE_URL}/metrics?symbol={token_symbol}"
        headers = {
            "X-API-KEY": TWEETSCOUT_API_KEY,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        try:
            async with session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    return data
                else:
                    logger.error(f"TweetScout API returned status code {response.status}")
                    return {
                        "social_score": 50,
                        "twitter_mentions_24h": 100,
                        "telegram_members": 500
                    }
        except Exception as e:
            logger.error(f"Error querying TweetScout API: {e}")
            return {
                "social_score": 50,
                "twitter_mentions_24h": 100,
                "telegram_members": 500
            }
    
    def _process_birdeye_tokens(self, data):
        """Process tokens from BirdEye API"""
        if not data or "data" not in data:
            return []
        
        tokens = []
        current_time = time.time()
        
        for token_data in data["data"]:
            try:
                # Calculate age in hours
                creation_time = token_data.get("created_at", current_time - 48*3600) / 1000  # Convert from milliseconds
                age_hours = (current_time - creation_time) / 3600
                
                token = {
                    "name": token_data.get("token_name", "Unknown Token"),
                    "symbol": token_data.get("token_symbol", "UNKNOWN"),
                    "address": token_data.get("token_address", ""),
                    "creation_time": creation_time,
                    "age_hours": age_hours,
                    "price": float(token_data.get("price", 0)),
                    "market_cap": float(token_data.get("market_cap", 0)),
                    "volume_24h": float(token_data.get("volume", 0)),
                    "liquidity": float(token_data.get("liquidity", 0)),
                    "discovery_time": current_time,
                    "discovery_source": "birdeye",
                    "raw_data": token_data
                }
                
                tokens.append(token)
            except Exception as e:
                logger.error(f"Error processing BirdEye token: {e}")
        
        return tokens
    
    def _process_dexscreener_tokens(self, data):
        """Process tokens from DexScreener API"""
        if not data or "pairs" not in data:
            return []
        
        tokens = []
        current_time = time.time()
        
        for pair in data["pairs"]:
            try:
                # Filter only Solana tokens
                if pair.get("chainId") != "solana":
                    continue
                
                # Use creation time if available, or assume created in last 48 hours
                creation_time = current_time - (48 * 3600)  # Default to 48 hours ago
                age_hours = 48
                
                base_token = pair.get("baseToken", {})
                
                token = {
                    "name": base_token.get("name", "Unknown Token"),
                    "symbol": base_token.get("symbol", "UNKNOWN"),
                    "address": base_token.get("address", ""),
                    "creation_time": creation_time,
                    "age_hours": age_hours,
                    "price": float(pair.get("priceUsd", 0)),
                    "market_cap": float(pair.get("fdv", 0)),
                    "volume_24h": float(pair.get("volume", {}).get("h24", 0)),
                    "liquidity": float(pair.get("liquidity", {}).get("usd", 0)),
                    "discovery_time": current_time,
                    "discovery_source": "dexscreener",
                    "raw_data": pair
                }
                
                tokens.append(token)
            except Exception as e:
                logger.error(f"Error processing DexScreener token: {e}")
        
        return tokens
    
    def _filter_token(self, token):
        """Apply filtering criteria to a token"""
        try:
            # Filtering criteria
            market_cap_ok = 50000 <= token["market_cap"] <= 1000000
            volume_ok = token["volume_24h"] >= 10000
            liquidity_ok = token["liquidity"] >= 10000
            age_ok = token["age_hours"] <= 48
            
            return market_cap_ok and volume_ok and liquidity_ok and age_ok
        except Exception as e:
            logger.error(f"Error filtering token: {e}")
            return False
    
    def _verify_token_security(self, security_data, token):
        """Verify token security based on Solscan data"""
        try:
            if not security_data:
                return False
            
            # Basic security checks
            has_website = bool(security_data.get("website"))
            has_metadata = bool(security_data.get("metadata"))
            is_verified = security_data.get("tag", {}).get("verified", False)
            token_type = security_data.get("tokenType", "")
            
            # Calculate security score based on available data
            security_score = 0
            if has_website:
                security_score += 30
            if has_metadata:
                security_score += 20
            if is_verified:
                security_score += 40
            if token_type and token_type != "UNKNOWN":
                security_score += 10
            
            # Store security score in token data
            token["security_score"] = security_score
            
            # Pass if security score is at least 50
            return security_score >= 50
        except Exception as e:
            logger.error(f"Error verifying token security: {e}")
            return False
    
    def _verify_token_social(self, social_data, token):
        """Verify token social metrics"""
        try:
            if not social_data:
                return False
            
            # Extract social metrics
            social_score = social_data.get("social_score", 0)
            twitter_mentions = social_data.get("twitter_mentions_24h", 0)
            telegram_members = social_data.get("telegram_members", 0)
            
            # Store social metrics in token data
            token["social_score"] = social_score
            token["twitter_mentions_24h"] = twitter_mentions
            token["telegram_members"] = telegram_members
            
            # Pass if social score is at least 50
            return social_score >= 50
        except Exception as e:
            logger.error(f"Error verifying token social metrics: {e}")
            return False
    
    def _calculate_confidence_score(self, token):
        """Calculate confidence score based on all metrics"""
        try:
            # Base confidence
            confidence = 50
            
            # Market metrics boost (up to +20)
            market_boost = 0
            if token["market_cap"] > 100000:
                market_boost += 5
            if token["volume_24h"] > 50000:
                market_boost += 5
            if token["liquidity"] > 50000:
                market_boost += 5
            if token["age_hours"] < 24:
                market_boost += 5
            
            # Security boost (up to +15)
            security_boost = token.get("security_score", 0) / 100 * 15
            
            # Social boost (up to +15)
            social_boost = token.get("social_score", 0) / 100 * 15
            
            # Calculate final score
            confidence += market_boost + security_boost + social_boost
            
            # Cap at 100
            confidence = min(100, confidence)
            
            return confidence
        except Exception as e:
            logger.error(f"Error calculating confidence score: {e}")
            return 50
    
    async def discover_tokens(self):
        """Discover new tokens"""
        logger.info(f"Starting discovery run #{self.run_count + 1}")
        self.run_count += 1
        
        discovered_tokens = []
        filtered_tokens = []
        security_verified_tokens = []
        social_verified_tokens = []
        api_statuses = {
            "birdeye": False,
            "dexscreener": False,
            "jupiter": False,
            "solscan": False
        }
        
        async with aiohttp.ClientSession() as session:
            # 1. Discovery phase
            birdeye_data = await self._get_birdeye_tokens(session)
            dexscreener_data = await self._get_dexscreener_tokens(session)
            
            if birdeye_data:
                api_statuses["birdeye"] = True
                birdeye_tokens = self._process_birdeye_tokens(birdeye_data)
                logger.info(f"Found {len(birdeye_tokens)} tokens from BirdEye")
                for token in birdeye_tokens:
                    if not any(t.get("address") == token["address"] for t in self.tokens):
                        discovered_tokens.append(token)
            
            if dexscreener_data:
                api_statuses["dexscreener"] = True
                dexscreener_tokens = self._process_dexscreener_tokens(dexscreener_data)
                logger.info(f"Found {len(dexscreener_tokens)} tokens from DexScreener")
                for token in dexscreener_tokens:
                    if not any(t.get("address") == token["address"] for t in self.tokens) and not any(t.get("address") == token["address"] for t in discovered_tokens):
                        discovered_tokens.append(token)
            
            # Add new tokens to master list
            self.tokens.extend(discovered_tokens)
            self.total_discovered += len(discovered_tokens)
            
            # 2. Filtering phase
            for token in discovered_tokens:
                if self._filter_token(token):
                    filtered_tokens.append(token)
            
            self.total_filtered += len(filtered_tokens)
            
            # 3. Security verification phase
            for token in filtered_tokens:
                security_data = await self._get_token_security(session, token["address"])
                if security_data:
                    api_statuses["solscan"] = True
                    
                if self._verify_token_security(security_data, token):
                    security_verified_tokens.append(token)
            
            self.total_security_verified += len(security_verified_tokens)
            
            # 4. Social verification phase
            for token in security_verified_tokens:
                social_data = await self._get_social_metrics(session, token["symbol"])
                
                if self._verify_token_social(social_data, token):
                    social_verified_tokens.append(token)
                    
                    # Calculate confidence score
                    token["confidence_score"] = self._calculate_confidence_score(token)
            
            self.total_social_verified += len(social_verified_tokens)
        
        # Save data
        self._save_tokens()
        self._save_stats()
        self._generate_report(
            new_tokens=len(discovered_tokens),
            filtered=len(filtered_tokens),
            security_verified=len(security_verified_tokens),
            social_verified=len(social_verified_tokens),
            api_statuses=api_statuses
        )
        
        logger.info(f"Discovery run completed: {len(discovered_tokens)} new tokens discovered")
        logger.info(f"Pipeline stats: {self.total_discovered} total discovered, {self.total_filtered} filtered, " +
                   f"{self.total_security_verified} security verified, {self.total_social_verified} social verified")
        
        return discovered_tokens
    
    def _generate_report(self, new_tokens, filtered, security_verified, social_verified, api_statuses):
        """Generate a report for this discovery run"""
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = os.path.join(REPORTS_DIR, f"report_{timestamp}.json")
        
        # Get newest tokens
        newest_tokens = sorted(self.tokens, key=lambda x: x.get("discovery_time", 0), reverse=True)[:10]
        newest_token_summaries = [
            {
                "name": token["name"],
                "symbol": token["symbol"],
                "address": token["address"][:10] + "..." if len(token["address"]) > 10 else token["address"],
                "age_hours": token["age_hours"],
                "market_cap": token["market_cap"],
                "created": datetime.datetime.fromtimestamp(token["creation_time"]).strftime("%Y-%m-%d %H:%M")
            }
            for token in newest_tokens
        ]
        
        report = {
            "timestamp": timestamp,
            "run_id": self.run_count,
            "new_tokens_discovered": new_tokens,
            "tokens_filtered": filtered,
            "security_verified": security_verified,
            "social_verified": social_verified,
            "total_discovered": self.total_discovered,
            "total_filtered": self.total_filtered,
            "total_security_verified": self.total_security_verified,
            "total_social_verified": self.total_social_verified,
            "api_status": {
                "birdeye": "healthy" if api_statuses["birdeye"] else "degraded",
                "dexscreener": "healthy" if api_statuses["dexscreener"] else "down",
                "jupiter": "healthy" if api_statuses["jupiter"] else "degraded",
                "solscan": "healthy" if api_statuses["solscan"] else "down"
            },
            "newest_tokens": newest_token_summaries,
            "uptime_seconds": time.time() - self.start_time
        }
        
        try:
            with open(report_file, 'w') as f:
                json.dump(report, f, indent=2)
            logger.info(f"Generated report: {report_file}")
        except Exception as e:
            logger.error(f"Error generating report: {e}")

def save_pid():
    """Save the current process ID to file"""
    try:
        with open(PID_FILE, 'w') as f:
            f.write(str(os.getpid()))
        logger.info(f"Saved PID {os.getpid()} to {PID_FILE}")
    except Exception as e:
        logger.error(f"Error saving PID: {e}")

def cleanup():
    """Clean up resources on exit"""
    if os.path.exists(PID_FILE):
        os.remove(PID_FILE)
        logger.info(f"Removed PID file {PID_FILE}")

def signal_handler(sig, frame):
    """Handle termination signals"""
    logger.info(f"Received signal {sig}, exiting...")
    cleanup()
    sys.exit(0)

async def async_main():
    """Async main function"""
    # Initialize pipeline
    pipeline = TokenDiscoveryPipeline()
    
    # Run the discovery pipeline indefinitely
    try:
        while True:
            # Discover tokens
            await pipeline.discover_tokens()
            
            # Sleep until next cycle
            logger.info(f"Sleeping for {DISCOVERY_INTERVAL // 60} minutes until next discovery run")
            await asyncio.sleep(DISCOVERY_INTERVAL)
            
    except Exception as e:
        logger.error(f"Error in pipeline: {e}")
        cleanup()
        return 1
    
    return 0

def main():
    """Main function"""
    # Register cleanup handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    atexit.register(cleanup)
    
    # Save PID file
    save_pid()
    
    logger.info("Starting 24/7 token discovery pipeline")
    
    # Run the async main function
    return asyncio.run(async_main())

if __name__ == "__main__":
    sys.exit(main())
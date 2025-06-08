#!/usr/bin/env python3
"""
Improved Discovery Bot

This module integrates all token discovery sources into a unified system
with enhanced data extraction and proper market data formatting.
"""

import os
import time
import json
import asyncio
import logging
from typing import Dict, Any, List, Optional, Set

# Import our enhanced token formatter
from enhanced_token_formatter import token_formatter

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("improved_discovery_bot")

class ImprovedDiscoveryBot:
    """
    Improved token discovery bot with enhanced data formatting.
    """
    
    def __init__(self):
        """Initialize the discovery bot"""
        self.solana_tracker_api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        self.tweetscout_api_key = os.environ.get("TWEETSCOUT_API_KEY")
        
        # Log API key status
        if self.solana_tracker_api_key:
            logger.info("SOLANA_TRACKER_API_KEY found in environment")
        else:
            logger.warning("SOLANA_TRACKER_API_KEY not found in environment")
            
        if self.tweetscout_api_key:
            logger.info("TWEETSCOUT_API_KEY found in environment")
        else:
            logger.warning("TWEETSCOUT_API_KEY not found in environment")
        
        # Create data directory
        os.makedirs('data', exist_ok=True)
        
        # Discovery settings - adjusted to match more tokens
        self.settings = {
            "max_age_hours": 48,  # Changed to 48 hours (2 days) to focus on newer tokens
            "min_market_cap": 10000,  # Lower threshold to catch more tokens
            "max_market_cap": 25000000,  # Higher ceiling
            "min_volume_5m": 500,  # Lower volume requirement
            "min_liquidity": 1000,  # Lower liquidity requirement
            "discovery_interval": 30  # seconds
        }
        
        # Token storage
        self.discovered_tokens = []
        self.processed_token_addresses = set()
        self.discovery_file = "data/discovered_tokens.json"
        self.processed_file = "data/processed_tokens.json"
        
        # Load existing data
        self._load_discovered_tokens()
        self._load_processed_tokens()
    
    def _load_discovered_tokens(self) -> None:
        """Load discovered tokens from file"""
        try:
            with open(self.discovery_file, 'r') as f:
                self.discovered_tokens = json.load(f)
            logger.info(f"Loaded {len(self.discovered_tokens)} discovered tokens")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No discovered tokens file found, starting fresh")
            self.discovered_tokens = []
    
    def _save_discovered_tokens(self) -> None:
        """Save discovered tokens to file"""
        with open(self.discovery_file, 'w') as f:
            json.dump(self.discovered_tokens, f, indent=2)
        logger.info(f"Saved {len(self.discovered_tokens)} discovered tokens")
    
    def _load_processed_tokens(self) -> None:
        """Load processed token addresses from file"""
        try:
            with open(self.processed_file, 'r') as f:
                self.processed_token_addresses = set(json.load(f))
            logger.info(f"Loaded {len(self.processed_token_addresses)} processed token addresses")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No processed tokens file found, starting fresh")
            self.processed_token_addresses = set()
    
    def _save_processed_tokens(self) -> None:
        """Save processed token addresses to file"""
        with open(self.processed_file, 'w') as f:
            json.dump(list(self.processed_token_addresses), f)
        logger.info(f"Saved {len(self.processed_token_addresses)} processed token addresses")
    
    def mark_token_processed(self, token_address: str) -> None:
        """
        Mark a token as processed.
        
        Args:
            token_address: Token address
        """
        if token_address:
            self.processed_token_addresses.add(token_address)
            self._save_processed_tokens()
            logger.info(f"Marked token {token_address} as processed")
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from all sources.
        
        Returns:
            List of discovered tokens
        """
        logger.info("Starting token discovery from all sources")
        
        try:
            # Load discovery modules dynamically to reduce dependencies
            # This allows the bot to work even if some modules are missing
            discovered_tokens = []
            
            # Try DexScreener
            try:
                from adaptive_dexscreener_client import AdaptiveDexScreenerClient
                dexscreener_client = AdaptiveDexScreenerClient()
                dexscreener_tokens = await dexscreener_client.find_new_tokens(
                    max_age_hours=self.settings["max_age_hours"]
                )
                
                # Format tokens
                for token in dexscreener_tokens:
                    formatted_token = token_formatter.format_token(token, "dexscreener")
                    if self._token_matches_criteria(formatted_token):
                        discovered_tokens.append(formatted_token)
                
                logger.info(f"Found {len(dexscreener_tokens)} tokens from DexScreener")
                await dexscreener_client.close()
            except Exception as e:
                logger.error(f"Error discovering tokens from DexScreener: {e}")
            
            # Try BirdEye
            try:
                from adaptive_birdeye_client import AdaptiveBirdEyeClient
                birdeye_client = AdaptiveBirdEyeClient()
                birdeye_tokens = await birdeye_client.find_new_tokens(
                    max_age_hours=self.settings["max_age_hours"]
                )
                
                # Format tokens
                for token in birdeye_tokens:
                    formatted_token = token_formatter.format_token(token, "birdeye")
                    if self._token_matches_criteria(formatted_token):
                        discovered_tokens.append(formatted_token)
                
                logger.info(f"Found {len(birdeye_tokens)} tokens from BirdEye")
                await birdeye_client.close()
            except Exception as e:
                logger.error(f"Error discovering tokens from BirdEye: {e}")
            
            # Try Solana Tracker
            try:
                from improved_solana_tracker import ImprovedSolanaTrackerDiscovery
                solana_tracker = ImprovedSolanaTrackerDiscovery()
                
                # Use our specific criteria
                criteria = {
                    "max_age_hours": self.settings["max_age_hours"],
                    "min_market_cap": self.settings["min_market_cap"],
                    "max_market_cap": self.settings["max_market_cap"],
                    "min_volume_5m": self.settings["min_volume_5m"],
                    "min_liquidity": self.settings["min_liquidity"]
                }
                
                solana_tracker_tokens = await solana_tracker.discover_tokens(criteria)
                
                # Format tokens
                for token in solana_tracker_tokens:
                    formatted_token = token_formatter.format_token(token, "solanatracker")
                    if self._token_matches_criteria(formatted_token):
                        discovered_tokens.append(formatted_token)
                
                logger.info(f"Found {len(solana_tracker_tokens)} tokens from Solana Tracker")
                await solana_tracker.close()
            except Exception as e:
                logger.error(f"Error discovering tokens from Solana Tracker: {e}")
            
            # Filter out duplicates and already processed tokens
            unique_tokens = []
            seen_addresses = set()
            
            for token in discovered_tokens:
                address = token.get("address")
                if address and address not in seen_addresses and address not in self.processed_token_addresses:
                    seen_addresses.add(address)
                    unique_tokens.append(token)
            
            logger.info(f"Found {len(unique_tokens)} unique new tokens")
            
            # Add to our discovered tokens
            self.discovered_tokens.extend(unique_tokens)
            self._save_discovered_tokens()
            
            return unique_tokens
        except Exception as e:
            logger.error(f"Error in token discovery: {e}")
            return []
    
    def _token_matches_criteria(self, token: Dict[str, Any]) -> bool:
        """
        Check if a token matches the discovery criteria.
        
        Args:
            token: Token data
            
        Returns:
            Whether the token matches the criteria
        """
        try:
            # Check market cap
            market_cap = token.get("market_cap", 0)
            if market_cap < self.settings["min_market_cap"] or market_cap > self.settings["max_market_cap"]:
                return False
            
            # Check age
            age_hours = token.get("age_hours", 0)
            if age_hours > self.settings["max_age_hours"]:
                return False
            
            # Check volume
            volume_5m = token.get("volume_5m", 0)
            if volume_5m < self.settings["min_volume_5m"]:
                return False
            
            # Check liquidity
            liquidity = token.get("liquidity_usd", 0)
            if liquidity < self.settings["min_liquidity"]:
                return False
            
            return True
        except Exception as e:
            logger.error(f"Error checking token criteria: {e}")
            return False
    
    async def run_discovery_loop(self):
        """Run the discovery loop continuously"""
        logger.info("Starting discovery loop")
        
        try:
            while True:
                start_time = time.time()
                
                # Discover tokens
                new_tokens = await self.discover_tokens()
                logger.info(f"Discovered {len(new_tokens)} new tokens in this cycle")
                
                # Calculate next run time
                elapsed_time = time.time() - start_time
                wait_time = max(1, self.settings["discovery_interval"] - elapsed_time)
                
                logger.info(f"Waiting {wait_time:.1f} seconds until next discovery cycle")
                await asyncio.sleep(wait_time)
        except KeyboardInterrupt:
            logger.info("Discovery loop stopped by user")
        except Exception as e:
            logger.error(f"Error in discovery loop: {e}")
            logger.info("Discovery loop stopped due to error")

async def main():
    """Main entry point"""
    print("\n===== IMPROVED DISCOVERY BOT =====")
    print("This bot discovers tokens from multiple sources with enhanced data formatting")
    print("Press Ctrl+C to stop\n")
    
    discovery_bot = ImprovedDiscoveryBot()
    await discovery_bot.run_discovery_loop()

if __name__ == "__main__":
    asyncio.run(main())
#!/usr/bin/env python3
"""
Simple Token Discovery Script

This script runs a simplified token discovery process that doesn't rely on
external dependencies or complex architecture.
"""

import os
import sys
import json
import time
import asyncio
import logging
import aiohttp
import traceback
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="simple_discovery.log"
)
logger = logging.getLogger("simple_discovery")

# Constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
JUPITER_API_URL = "https://token.jup.ag/all"
BIRDEYE_API_URL = "https://public-api.birdeye.so/defi/token_list"
DISCOVERY_INTERVAL = 900  # 15 minutes
MAX_TOKEN_AGE_HOURS = 48

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

class SimpleDiscovery:
    """
    Simple token discovery class that doesn't rely on complex dependencies.
    """
    
    def __init__(self):
        """Initialize the simple discovery process."""
        self.session = None
        self.discovered_tokens = set()
        self.last_discovery_time = 0
        self.api_key = os.environ.get("BIRDEYE_API_KEY")
        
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
                "count": len(self.discovered_tokens)
            }
            with open(TOKENS_FILE, "w") as f:
                json.dump(data, f, indent=2)
            logger.info(f"Saved {len(self.discovered_tokens)} discovered tokens")
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")
    
    async def ensure_session(self):
        """Ensure we have an aiohttp session."""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            logger.info("Created new aiohttp session")
    
    async def close(self):
        """Close the aiohttp session."""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed aiohttp session")
    
    async def discover_tokens(self):
        """Discover new tokens from various sources."""
        # Update last discovery time
        self.last_discovery_time = time.time()
        
        # Get tokens from Jupiter
        jupiter_tokens = await self._get_jupiter_tokens()
        jupiter_count = len(jupiter_tokens)
        logger.info(f"Found {jupiter_count} tokens from Jupiter")
        
        # Add tokens to discovered tokens
        old_count = len(self.discovered_tokens)
        self.discovered_tokens.update(jupiter_tokens)
        new_count = len(self.discovered_tokens) - old_count
        
        logger.info(f"Added {new_count} new tokens, total: {len(self.discovered_tokens)}")
        
        # Save tokens
        self._save_tokens()
        
        return new_count
    
    async def _get_jupiter_tokens(self) -> Set[str]:
        """Get tokens from Jupiter."""
        tokens = set()
        
        await self.ensure_session()
        
        try:
            # Fetch token list
            logger.info("Fetching Jupiter token list")
            async with self.session.get(JUPITER_API_URL, timeout=60) as response:
                if response.status != 200:
                    logger.error(f"Error fetching Jupiter token list: {response.status}")
                    return tokens
                
                # Parse token list
                token_list = await response.json()
                
                # Filter tokens by age
                cutoff_time = time.time() - (MAX_TOKEN_AGE_HOURS * 3600)
                for token in token_list:
                    # Get token address
                    token_address = token.get("address")
                    if not token_address:
                        continue
                    
                    # Filter by creation time if available
                    created_at = token.get("created_at")
                    if created_at and float(created_at) / 1000 < cutoff_time:
                        continue
                    
                    # Add token address
                    tokens.add(token_address)
                
                logger.info(f"Found {len(tokens)} potential new tokens from Jupiter")
                
        except Exception as e:
            logger.error(f"Error fetching Jupiter token list: {e}")
            logger.error(traceback.format_exc())
        
        return tokens
    
    async def run(self):
        """Run the discovery process."""
        try:
            while True:
                # Check if it's time to run discovery
                current_time = time.time()
                if current_time - self.last_discovery_time >= DISCOVERY_INTERVAL:
                    logger.info("Running token discovery")
                    new_tokens = await self.discover_tokens()
                    logger.info(f"Discovery complete, found {new_tokens} new tokens")
                
                # Sleep for a bit
                await asyncio.sleep(60)
        
        except asyncio.CancelledError:
            logger.info("Discovery process cancelled")
        except Exception as e:
            logger.error(f"Error in discovery process: {e}")
            logger.error(traceback.format_exc())
        finally:
            await self.close()

async def main():
    """Main entry point."""
    logger.info("Starting simple token discovery")
    
    discovery = SimpleDiscovery()
    
    try:
        await discovery.run()
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, stopping")
    finally:
        await discovery.close()
        logger.info("Discovery process stopped")

if __name__ == "__main__":
    # Run the discovery process
    asyncio.run(main())
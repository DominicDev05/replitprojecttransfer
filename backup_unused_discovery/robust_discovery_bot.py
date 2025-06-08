#!/usr/bin/env python3
"""
Robust Discovery Bot

A resilient token discovery bot that automatically recovers from errors
and provides detailed logging.
"""

import os
import time
import json
import asyncio
import logging
import traceback
from datetime import datetime
from typing import Dict, Any, List, Optional

# Configure logging
os.makedirs('logs', exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='logs/robust_bot.log'
)
logger = logging.getLogger("robust_bot")

# Add console handler
console = logging.StreamHandler()
console.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
console.setFormatter(formatter)
logger.addHandler(console)

class SolanaTrackerClient:
    """Client for the Solana Tracker API"""
    
    def __init__(self):
        """Initialize the client"""
        import aiohttp
        self.session = None
        self.base_url = "https://data.solanatracker.io"
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        import aiohttp
        if self.session is None or self.session.closed:
            headers = {
                "Accept": "application/json",
                "User-Agent": "SolanaDiscovery/1.0"
            }
            
            if self.api_key:
                # Add API key to headers
                headers["Authorization"] = f"Bearer {self.api_key}"
                headers["X-API-KEY"] = self.api_key
            
            self.session = aiohttp.ClientSession(headers=headers)
            logger.info("SolanaTracker: Created new session")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("SolanaTracker: Closed session")
    
    async def get_trending_tokens(self):
        """Get trending tokens"""
        await self.ensure_session()
        
        url = f"{self.base_url}/tokens/trending"
        logger.info(f"SolanaTracker: Requesting trending tokens from {url}")
        
        try:
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    tokens = data if isinstance(data, list) else data.get('data', [])
                    logger.info(f"SolanaTracker: Got {len(tokens)} trending tokens")
                    return tokens
                elif response.status == 429:
                    logger.warning("SolanaTracker: Rate limited, waiting 5s")
                    await asyncio.sleep(5)
                    return []
                else:
                    logger.error(f"SolanaTracker: API error {response.status}")
                    return []
        except Exception as e:
            logger.error(f"SolanaTracker: Error: {e}")
            return []

class DexScreenerClient:
    """Client for the DexScreener API"""
    
    def __init__(self):
        """Initialize the client"""
        import aiohttp
        self.session = None
        self.base_url = "https://api.dexscreener.com/latest"
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        import aiohttp
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(headers={
                "Accept": "application/json",
                "User-Agent": "SolanaDiscovery/1.0"
            })
            logger.info("DexScreener: Created new session")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("DexScreener: Closed session")
    
    async def search_tokens(self, query):
        """Search for tokens"""
        await self.ensure_session()
        
        url = f"{self.base_url}/dex/search?q={query}"
        logger.info(f"DexScreener: Searching for tokens with query: {query}")
        
        try:
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    pairs = data.get("pairs", [])
                    logger.info(f"DexScreener: Found {len(pairs)} pairs")
                    return pairs
                else:
                    logger.error(f"DexScreener: API error {response.status}")
                    return []
        except Exception as e:
            logger.error(f"DexScreener: Error: {e}")
            return []

class TokenDiscoveryBot:
    """Robust token discovery bot"""
    
    def __init__(self):
        """Initialize the bot"""
        self.solana_tracker = SolanaTrackerClient()
        self.dex_screener = DexScreenerClient()
        
        self.discovered_tokens = []
        self.processed_tokens = set()
        
        # Create data directory
        os.makedirs('data', exist_ok=True)
    
    def _load_processed_tokens(self):
        """Load processed tokens from file"""
        try:
            with open('data/processed_tokens.json', 'r') as f:
                self.processed_tokens = set(json.load(f))
            logger.info(f"Loaded {len(self.processed_tokens)} processed tokens")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No processed tokens file found, starting fresh")
            self.processed_tokens = set()
    
    def _save_processed_tokens(self):
        """Save processed tokens to file"""
        with open('data/processed_tokens.json', 'w') as f:
            json.dump(list(self.processed_tokens), f)
    
    def _save_discovered_tokens(self):
        """Save discovered tokens to file"""
        with open('data/discovered_tokens.json', 'w') as f:
            json.dump(self.discovered_tokens, f, indent=2)
    
    def _format_token(self, token_data, source):
        """Format token data"""
        try:
            # Get address
            address = None
            
            if source == "SolanaTracker":
                address = token_data.get('address')
                if not address:
                    address = token_data.get('tokenAddress')
                
                name = token_data.get('name', 'Unknown')
                symbol = token_data.get('symbol', 'UNK')
                
            elif source == "DexScreener":
                base_token = token_data.get('baseToken', {})
                address = base_token.get('address')
                
                name = base_token.get('name', 'Unknown')
                symbol = base_token.get('symbol', 'UNK')
            
            if not address:
                return None
            
            # Create formatted token data
            return {
                "address": address,
                "name": name,
                "symbol": symbol,
                "source": source,
                "raw_data": token_data,
                "discovered_at": time.time()
            }
            
        except Exception as e:
            logger.error(f"Error formatting token from {source}: {e}")
            return None
    
    async def discover_tokens(self):
        """Discover tokens from all sources"""
        logger.info("Starting token discovery")
        
        all_tokens = []
        
        # Get tokens from Solana Tracker
        try:
            trending_tokens = await self.solana_tracker.get_trending_tokens()
            
            for token_data in trending_tokens:
                token = self._format_token(token_data, "SolanaTracker")
                if token:
                    all_tokens.append(token)
        except Exception as e:
            logger.error(f"Error with Solana Tracker: {e}")
        
        # Get tokens from DexScreener
        try:
            search_terms = ["solana new", "sol meme", "sol launch"]
            
            for term in search_terms:
                token_pairs = await self.dex_screener.search_tokens(term)
                
                for token_data in token_pairs:
                    token = self._format_token(token_data, "DexScreener")
                    if token:
                        all_tokens.append(token)
        except Exception as e:
            logger.error(f"Error with DexScreener: {e}")
        
        # Filter out duplicates and already processed tokens
        unique_tokens = {}
        
        for token in all_tokens:
            address = token.get('address')
            if address and address not in self.processed_tokens:
                unique_tokens[address] = token
        
        # Add to discovered tokens
        self.discovered_tokens = list(unique_tokens.values())
        
        # Save to file
        self._save_discovered_tokens()
        
        logger.info(f"Discovered {len(self.discovered_tokens)} new tokens")
        return self.discovered_tokens
    
    async def process_tokens(self):
        """Process discovered tokens"""
        logger.info(f"Processing {len(self.discovered_tokens)} tokens")
        
        for token in self.discovered_tokens:
            address = token.get('address')
            symbol = token.get('symbol', 'Unknown')
            
            try:
                logger.info(f"Processing token: {symbol} ({address})")
                
                # Mark as processed
                self.processed_tokens.add(address)
                
                # Your actual processing logic would go here
                # For example:
                # - Security verification
                # - Social verification
                # - Signal generation
                
                logger.info(f"Successfully processed token: {symbol}")
                
                # Save processed tokens after each successful processing
                self._save_processed_tokens()
                
                # Add a small delay between tokens
                await asyncio.sleep(2)
                
            except Exception as e:
                logger.error(f"Error processing token {symbol}: {e}")
    
    async def run_cycle(self):
        """Run a complete discovery and processing cycle"""
        try:
            # Discover tokens
            await self.discover_tokens()
            
            # Process tokens
            await self.process_tokens()
            
            logger.info("Completed discovery cycle")
            
        except Exception as e:
            logger.error(f"Error in discovery cycle: {e}")
            logger.error(traceback.format_exc())
    
    async def start(self, interval=60):
        """Start the discovery bot"""
        logger.info("Starting robust discovery bot")
        
        try:
            # Load processed tokens
            self._load_processed_tokens()
            
            while True:
                # Run a cycle
                start_time = time.time()
                await self.run_cycle()
                duration = time.time() - start_time
                
                # Wait for next cycle
                wait_time = max(1, interval - duration)
                logger.info(f"Waiting {wait_time:.1f}s for next cycle")
                await asyncio.sleep(wait_time)
                
        except KeyboardInterrupt:
            logger.info("Bot stopped by user")
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            logger.error(traceback.format_exc())
        finally:
            # Clean up
            await self.solana_tracker.close()
            await self.dex_screener.close()
            logger.info("Bot shut down")

async def main():
    """Main entry point"""
    print("\n===== ROBUST SOLANA TOKEN DISCOVERY BOT =====")
    print("Starting the discovery system")
    print("Press Ctrl+C to stop\n")
    
    bot = TokenDiscoveryBot()
    await bot.start(interval=30)  # Run cycle every 30 seconds

if __name__ == "__main__":
    asyncio.run(main())
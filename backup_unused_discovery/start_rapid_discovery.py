#!/usr/bin/env python3
"""
Rapid Token Discovery Starter

This script starts the high-frequency token discovery system that scans
every 30 seconds using diverse keywords from social media trends.
"""

import os
import logging
import asyncio
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("rapid_discovery_starter")

# Import the correct OptimizedDexDiscovery class
from optimized_dex_discovery import OptimizedDexDiscovery

class RapidDiscoverySystem:
    """
    High-frequency token discovery system that scans every 30 seconds
    using diverse keywords from social media trends.
    """
    
    def __init__(self):
        """Initialize the rapid discovery system"""
        self.dex_discovery = OptimizedDexDiscovery()
        self.keywords = []
        self.current_index = 0
        self.running = False
        self.scan_interval = 30  # 30 seconds
        self.last_scan_time = 0
        self.load_keywords()
    
    def load_keywords(self):
        """Load or initialize diverse keywords"""
        # Base keywords with MrLean as requested
        base_keywords = [
            "MrLean",  # User requested keyword
            "solana", "memecoin", "defi", "crypto", "token",
            "viral", "trending", "pump", "nft", "dao",
            "pepe", "shiba", "doge", "moon", "ape",
            "meme", "cat", "dog", "jupiter", "raydium"
        ]
        
        # Initially use these keywords, will update from trends later
        self.keywords = base_keywords
        logger.info(f"Loaded {len(self.keywords)} initial keywords for rapid discovery")
    
    def get_next_keyword(self):
        """Get the next keyword for scanning"""
        if not self.keywords:
            return "solana"
        
        keyword = self.keywords[self.current_index]
        self.current_index = (self.current_index + 1) % len(self.keywords)
        return keyword
    
    async def scan_for_tokens(self):
        """Scan for tokens using the current keyword"""
        keyword = self.get_next_keyword()
        logger.info(f"Rapid discovery scanning with keyword: {keyword}")
        
        try:
            # Use the find_new_tokens method with current keyword
            tokens = await self.dex_discovery.find_new_tokens(
                max_age_hours=72,
                keywords=[keyword]
            )
            
            if tokens:
                logger.info(f"Found {len(tokens)} potential tokens with keyword '{keyword}'")
                # Add code here to forward tokens to the processing pipeline
            else:
                logger.info(f"No tokens found with keyword '{keyword}'")
            
        except Exception as e:
            logger.error(f"Error scanning with keyword '{keyword}': {e}")
    
    async def run(self):
        """Run the rapid discovery system"""
        import time
        self.running = True
        self.last_scan_time = time.time()
        
        logger.info("Starting rapid token discovery system (scanning every 30 seconds)")
        
        while self.running:
            current_time = time.time()
            
            # Scan every 30 seconds
            if current_time - self.last_scan_time >= self.scan_interval:
                self.last_scan_time = current_time
                await self.scan_for_tokens()
            
            # Sleep a bit to avoid busy waiting
            await asyncio.sleep(1)
    
    def stop(self):
        """Stop the rapid discovery system"""
        self.running = False
        logger.info("Stopping rapid token discovery system")

async def main():
    """Run the rapid discovery system"""
    system = RapidDiscoverySystem()
    
    try:
        await system.run()
    except KeyboardInterrupt:
        logger.info("Rapid discovery system stopped by user")
    except Exception as e:
        logger.error(f"Error running rapid discovery system: {e}")
    finally:
        system.stop()

if __name__ == "__main__":
    # Run the rapid discovery system
    asyncio.run(main())
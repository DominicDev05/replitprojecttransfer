#!/usr/bin/env python3
"""
Self-Healing Pipeline

This module integrates the self-healing API system with the token discovery pipeline,
providing a robust and reliable system that can automatically adapt to API changes.

Key features:
1. Self-healing API integration
2. API-agnostic token discovery
3. Continuous monitoring and adaptation
4. Automatic recovery from failures
5. Comprehensive logging and statistics
"""

import os
import json
import time
import asyncio
import logging
import traceback
import signal
from typing import Dict, List, Any, Optional, Set

# Import API integration
from self_healing_api_integration import api_integration

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="pipeline.log"
)
logger = logging.getLogger("self_healing_pipeline")

# Constants
STATS_FILE = "data/pipeline_stats.json"
MAX_TOKEN_AGE_HOURS = 48
DISCOVERY_INTERVAL = 900  # 15 minutes

# Ensure data directory exists
os.makedirs(os.path.dirname(STATS_FILE), exist_ok=True)

class SelfHealingPipeline:
    """
    Self-healing token discovery pipeline that automatically adapts to API changes.
    """
    
    def __init__(self, max_token_age_hours: int = MAX_TOKEN_AGE_HOURS):
        """
        Initialize the self-healing pipeline.
        
        Args:
            max_token_age_hours: Maximum age of tokens to discover (in hours)
        """
        self.max_token_age_hours = max_token_age_hours
        self.running = False
        self.tasks = []
        self.discovered_tokens = set()
        self.stats = {
            "last_run": 0,
            "total_discoveries": 0,
            "total_tokens_found": 0,
            "discoveries": []
        }
        
        # Load stats
        self._load_stats()
    
    def _load_stats(self) -> None:
        """Load stats from file"""
        try:
            if os.path.exists(STATS_FILE):
                with open(STATS_FILE, "r") as f:
                    self.stats = json.load(f)
                logger.info(f"Loaded pipeline stats from {STATS_FILE}")
                
                # Load discovered tokens
                if "discovered_tokens" in self.stats:
                    self.discovered_tokens = set(self.stats["discovered_tokens"])
                    logger.info(f"Loaded {len(self.discovered_tokens)} discovered tokens")
        except Exception as e:
            logger.error(f"Error loading pipeline stats: {e}")
    
    def _save_stats(self) -> None:
        """Save stats to file"""
        try:
            # Add discovered tokens to stats
            self.stats["discovered_tokens"] = list(self.discovered_tokens)
            
            with open(STATS_FILE, "w") as f:
                json.dump(self.stats, f, indent=2)
            logger.info(f"Saved pipeline stats to {STATS_FILE}")
        except Exception as e:
            logger.error(f"Error saving pipeline stats: {e}")
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new tokens.
        
        Returns:
            List of newly discovered tokens
        """
        # Start API integration
        await api_integration.ensure_initialization()
        
        # Generate keywords for discovery
        keywords = self._generate_keywords()
        logger.info(f"Generated {len(keywords)} keywords for discovery")
        
        # Find new tokens
        tokens = await api_integration.find_new_tokens(self.max_token_age_hours, keywords)
        logger.info(f"Found {len(tokens)} tokens")
        
        # Filter out already discovered tokens
        new_tokens = []
        for token in tokens:
            token_address = token.get("address")
            if token_address and token_address not in self.discovered_tokens:
                new_tokens.append(token)
                self.discovered_tokens.add(token_address)
        
        # Update stats
        self.stats["last_run"] = time.time()
        self.stats["total_discoveries"] += 1
        self.stats["total_tokens_found"] += len(new_tokens)
        
        # Add discovery to history
        self.stats["discoveries"].append({
            "timestamp": time.time(),
            "tokens_found": len(new_tokens),
            "total_tokens": len(tokens)
        })
        
        # Keep only the last 100 discoveries
        if len(self.stats["discoveries"]) > 100:
            self.stats["discoveries"] = self.stats["discoveries"][-100:]
        
        # Save stats
        self._save_stats()
        
        return new_tokens
    
    def _generate_keywords(self) -> List[str]:
        """
        Generate keywords for token discovery.
        
        Returns:
            List of keywords
        """
        # Basic keywords
        basic_keywords = [
            "sol", "solana", "bonk", "doge", "shib", "pepe", "moon", "elon", "musk",
            "ape", "chad", "based", "wojak", "frog", "cat", "dog", "monkey", "bird",
            "frog", "pepe", "wojak", "chad", "sigma", "alpha", "based", "ai", "gpt",
            "token", "gem", "diamond", "hands", "hodl", "moon", "mars", "rocket",
            "pump", "dump", "rug", "safe", "money", "rich", "lambo", "yacht", "king",
            "queen", "prince", "princess", "emperor", "god", "jesus", "buddha", "zeus",
            "viral", "trend", "meme", "dank", "lol", "kek", "top", "baby", "daddy",
            "mommy", "viral", "chinese", "monkey", "dao"
        ]
        
        # Generate combined keywords
        combined_keywords = []
        for i, k1 in enumerate(basic_keywords):
            for k2 in basic_keywords[i+1:]:
                if len(combined_keywords) < 50:  # Limit to 50 combined keywords
                    combined_keywords.append(f"{k1}{k2}")
        
        # Combine all keywords
        all_keywords = basic_keywords + combined_keywords
        
        return all_keywords
    
    async def _discovery_task(self) -> None:
        """Periodic task to discover new tokens"""
        while self.running:
            try:
                # Check if it's time to run discovery
                current_time = time.time()
                time_since_last_run = current_time - self.stats["last_run"]
                
                if time_since_last_run >= DISCOVERY_INTERVAL:
                    logger.info("Running token discovery")
                    new_tokens = await self.discover_tokens()
                    logger.info(f"Discovered {len(new_tokens)} new tokens")
                    
                    # Process newly discovered tokens
                    for token in new_tokens:
                        # Process token (e.g., send to a queue for further processing)
                        logger.info(f"New token: {token.get('name')} ({token.get('symbol')})")
                
                # Wait for next discovery
                await asyncio.sleep(60)  # Check every minute
            
            except Exception as e:
                logger.error(f"Error in discovery task: {e}")
                traceback.print_exc()
                await asyncio.sleep(60)  # Wait before retrying
    
    async def start(self) -> None:
        """Start the self-healing pipeline"""
        if self.running:
            return
        
        self.running = True
        
        # Start API integration
        await api_integration.start()
        
        # Start discovery task
        self.tasks = [
            asyncio.create_task(self._discovery_task())
        ]
        
        # Register signal handlers
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, lambda: asyncio.create_task(self.stop()))
        
        logger.info("Self-healing pipeline started")
    
    async def stop(self) -> None:
        """Stop the self-healing pipeline"""
        if not self.running:
            return
        
        self.running = False
        
        # Cancel tasks
        for task in self.tasks:
            task.cancel()
        
        self.tasks = []
        
        # Stop API integration
        await api_integration.stop()
        
        # Save stats
        self._save_stats()
        
        logger.info("Self-healing pipeline stopped")

async def main():
    """Run the self-healing pipeline"""
    pipeline = SelfHealingPipeline()
    
    try:
        await pipeline.start()
        
        # Keep running until interrupted
        while True:
            await asyncio.sleep(1)
    
    except asyncio.CancelledError:
        await pipeline.stop()

if __name__ == "__main__":
    asyncio.run(main())
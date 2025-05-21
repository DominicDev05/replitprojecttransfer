#!/usr/bin/env python3
"""
Token Discovery with Telegram Signals

This script integrates our filter-based discovery with Telegram signal sending
for a complete token discovery and signal pipeline.
"""

import os
import time
import asyncio
import logging
import json
from typing import Dict, Any, Optional

from filter_based_discovery import FilterBasedDiscovery
from simplified_pipeline import TokenPipeline
from enhanced_telegram_sender import telegram_sender

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("discovery_signals")

class TokenDiscoveryWithSignals:
    """
    Integrated token discovery and signal pipeline.
    Discovers tokens, processes them through verification stages,
    and sends signals to Telegram.
    """
    
    def __init__(self):
        """Initialize the discovery and signal pipeline"""
        self.pipeline = TokenPipeline()
    
    async def send_signal_for_stage(self, stage_name: str) -> bool:
        """
        Send a signal for a token in a specific pipeline stage
        
        Args:
            stage_name: Pipeline stage name
            
        Returns:
            Whether a signal was sent
        """
        # Check if there's a token in the specified stage
        token_data = self.pipeline.stages.get(stage_name)
        if not token_data:
            logger.warning(f"No token in {stage_name} stage")
            return False
        
        # Only send signals for tokens that have passed decision stage
        if not token_data.get("signal_worthy", False):
            logger.info(f"Token {token_data.get('symbol', 'Unknown')} not worthy of a signal")
            return False
        
        # Send the signal
        success = telegram_sender.send_signal(token_data)
        
        if success:
            logger.info(f"Signal sent for {token_data.get('symbol', 'Unknown')}")
        else:
            logger.error(f"Failed to send signal for {token_data.get('symbol', 'Unknown')}")
        
        return success
    
    async def run_pipeline_once(self) -> None:
        """Process one step in each stage of the pipeline"""
        # Process each stage in order
        await self.pipeline.discover_new_token()
        await self.pipeline.process_security_verification()
        await self.pipeline.process_social_verification()
        await self.pipeline.process_decision()
        await self.pipeline.process_signal_generation()
        
        # Send signal for a token that just reached the signal generation stage
        await self.send_signal_for_stage("signal_generation")
        
        # Complete the signal processing
        await self.pipeline.complete_signal_processing()
    
    async def run_pipeline(self, iterations: int = -1, interval: float = 30.0) -> None:
        """
        Run the pipeline for a specified number of iterations or indefinitely
        
        Args:
            iterations: Number of iterations to run (-1 for indefinite)
            interval: Time between iterations in seconds
        """
        try:
            iteration = 0
            while iterations == -1 or iteration < iterations:
                iteration += 1
                logger.info(f"Pipeline iteration {iteration}")
                
                # Force discovery occasionally to ensure fresh tokens
                if iteration % 5 == 0:
                    logger.info("Forcing discovery to find new tokens...")
                    await self.pipeline.discovery.discover_tokens(force=True)
                
                # Process one step in the pipeline
                await self.run_pipeline_once()
                
                # Wait between iterations
                logger.info(f"Waiting {interval} seconds before next iteration...")
                await asyncio.sleep(interval)
        finally:
            # Close the discovery session
            await self.pipeline.discovery.close()

async def test_token():
    """Generate a test token for our pipeline"""
    import random
    import os
    
    # Generate a random token
    token_address = f"{os.urandom(16).hex()[:40]}pump"
    
    # Generate basic token data
    symbol = ''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ', k=3))
    names = [
        f"Solana {symbol}",
        f"{symbol} Protocol",
        f"{symbol} Finance",
        f"Solana {symbol} AI",
        f"{symbol} Meme",
        f"Seeker | Solana Mobile",
        f"New Google AI Model"
    ]
    name = random.choice(names)
    
    # Generate market metrics
    market_cap = random.randint(30000, 10000000)
    volume_5m = random.randint(1000, 50000)
    price = random.uniform(0.000001, 0.1)
    liquidity = market_cap * random.uniform(0.1, 0.5)
    
    # Set creation time (1-24 hours ago, weighted toward newer)
    age_hours = random.uniform(1, 24) ** 0.7  # Bias toward newer tokens
    created_at = time.time() - (age_hours * 3600)
    
    # Create token data
    token = {
        "address": token_address,
        "name": name,
        "symbol": symbol,
        "price": price,
        "market_cap": market_cap,
        "volume_5m": volume_5m,
        "liquidity_usd": liquidity,
        "created_at": created_at,
        "discovered_at": time.time(),
        "age_hours": age_hours,
        "dex": random.choice(["raydium", "orca", "meteora", "jupiter"]),
        "security_score": random.randint(60, 95),
        "security_verified": True,
        "security_issues": [],
        "social_score": random.randint(55, 90),
        "social_verified": True,
        "social_mentions": random.randint(5, 30),
        "decision_score": random.randint(55, 85),
        "signal_worthy": True
    }
    
    return token

async def main():
    """Run the token discovery and signal pipeline"""
    # Check for Telegram credentials
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    channel_id = os.environ.get("TELEGRAM_CHANNEL_ID")
    
    if not bot_token:
        logger.warning("TELEGRAM_BOT_TOKEN not found - signals will not be sent")
        logger.warning("Set this environment variable to enable signal sending")
    
    if not channel_id:
        logger.warning("TELEGRAM_CHANNEL_ID not found - using default test channel")
        logger.warning("Set this environment variable to specify your channel")
    
    # Run the continuous pipeline instead of just test mode
    test_mode = False
    
    if test_mode:
        # Generate a test token
        token = await test_token()
        
        # Send the signal
        sender = telegram_sender
        success = sender.send_signal(token)
        
        if success:
            logger.info(f"Test signal sent for {token['symbol']}")
        else:
            logger.error(f"Failed to send test signal for {token['symbol']}")
    else:
        # Create and run the pipeline
        discovery = TokenDiscoveryWithSignals()
        
        # Run pipeline indefinitely with 30 seconds between iterations
        await discovery.run_pipeline(iterations=-1, interval=30.0)

if __name__ == "__main__":
    asyncio.run(main())
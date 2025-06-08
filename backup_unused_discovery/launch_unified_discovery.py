#!/usr/bin/env python3
"""
Unified Discovery System Launcher

This script connects the new unified discovery system
to the main bot pipeline for token processing.
"""

import os
import time
import json
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

# Import our unified discovery system
from final_unified_discovery import UnifiedDiscoverySystem

# Configure logging
# Make sure log directory exists
os.makedirs('logs', exist_ok=True)

# Setup file logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='logs/discovery_bot.log'
)
logger = logging.getLogger("discovery_bot")

# Add console handler
console = logging.StreamHandler()
console.setLevel(logging.INFO)
console.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
logger.addHandler(console)

class DiscoveryBot:
    """
    Bot that continuously discovers and processes tokens.
    """
    
    def __init__(self):
        """Initialize the discovery bot"""
        self.discovery = UnifiedDiscoverySystem()
        self.running = False
        self.cycle_count = 0
        self.stats = {
            "tokens_discovered": 0,
            "tokens_processed": 0,
            "signals_generated": 0,
            "last_discovery": 0
        }
        
        # Configuration
        self.discovery_interval = 30  # seconds
        self.processing_delay = 2  # seconds between processing tokens
    
    async def process_token(self, token: Dict[str, Any]) -> bool:
        """
        Process a token through the pipeline.
        
        Args:
            token: Token data
            
        Returns:
            Whether processing was successful
        """
        try:
            symbol = token.get('symbol', 'Unknown')
            address = token.get('address', '')
            
            logger.info(f"Processing token: {symbol} ({address})")
            
            # In a real integration, this would call your existing pipeline components
            # For example:
            # 1. Security verification
            # security_result = await security_verifier.verify(token)
            
            # 2. Social verification
            # social_result = await social_verifier.verify(token)
            
            # 3. Decision stage
            # decision = await decision_maker.evaluate(token, security_result, social_result)
            
            # 4. Signal generation
            # if decision.generate_signal:
            #     await signal_generator.generate(token, decision)
            
            # For now, we'll just log that we processed it
            logger.info(f"Successfully processed token: {symbol}")
            self.stats["tokens_processed"] += 1
            
            # Add some delay to simulate processing time
            await asyncio.sleep(self.processing_delay)
            
            return True
            
        except Exception as e:
            logger.error(f"Error processing token: {e}")
            return False
    
    async def discovery_cycle(self):
        """Run a complete discovery and processing cycle"""
        logger.info("Starting discovery cycle")
        start_time = time.time()
        
        try:
            # Discover new tokens
            tokens = await self.discovery.discover_tokens()
            self.stats["tokens_discovered"] += len(tokens)
            self.stats["last_discovery"] = time.time()
            
            if tokens:
                logger.info(f"Discovered {len(tokens)} new tokens")
                
                # Process each token
                for token in tokens:
                    success = await self.process_token(token)
                    if not success:
                        logger.warning(f"Failed to process token: {token.get('symbol', 'Unknown')}")
            else:
                logger.info("No new tokens discovered in this cycle")
            
            # Log cycle completion
            duration = time.time() - start_time
            logger.info(f"Completed discovery cycle in {duration:.1f} seconds")
            self.cycle_count += 1
            
        except Exception as e:
            logger.error(f"Error during discovery cycle: {e}")
    
    async def run(self):
        """Run the discovery bot continuously"""
        logger.info("Starting discovery bot")
        self.running = True
        
        try:
            while self.running:
                # Run a discovery cycle
                await self.discovery_cycle()
                
                # Print stats
                logger.info(f"Stats: {self.stats}")
                logger.info(f"Completed {self.cycle_count} discovery cycles")
                
                # Wait for next cycle
                logger.info(f"Waiting {self.discovery_interval} seconds for next cycle")
                await asyncio.sleep(self.discovery_interval)
                
        except KeyboardInterrupt:
            logger.info("Discovery bot stopped by user")
            self.running = False
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            self.running = False
        finally:
            await self.discovery.close()
            logger.info("Discovery bot shut down")
    
    async def start(self):
        """Start the discovery bot"""
        await self.run()

async def main():
    """Main entrypoint"""
    print("\n===== SOLANA TOKEN DISCOVERY BOT =====")
    print("Starting the improved token discovery system")
    print("Press Ctrl+C to stop\n")
    
    bot = DiscoveryBot()
    await bot.start()

if __name__ == "__main__":
    asyncio.run(main())
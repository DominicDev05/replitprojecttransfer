#!/usr/bin/env python3
"""
Resilient Pipeline Runner

This script runs the token discovery pipeline with enhanced error handling
and automatic recovery from failures. It integrates all the improved components
to ensure continuous operation even under API failures.
"""

import os
import sys
import json
import time
import logging
import asyncio
import subprocess
from typing import Dict, Any, List, Optional, Union

from resilient_pipeline_executor import PipelineExecutor
from cloudflare_resistant_api import BirdEyeResistantAPI, SolScanResistantAPI
from integrated_token_api import IntegratedTokenAPI
from api_error_handling import APIErrorHandler
from pipeline_api_integration import PipelineAPIIntegration

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/resilient_pipeline_runner.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Token discovery settings
MAX_TOKENS = 50  # Maximum tokens to discover per run
MAX_AGE_HOURS = 48  # Maximum token age in hours

class TokenDiscoveryPipeline:
    """
    Resilient token discovery pipeline that integrates
    CloudflareResistantAPI and PipelineAPIIntegration
    """
    
    def __init__(self):
        """Initialize the token discovery pipeline"""
        # Initialize the APIs
        self.birdeye_api = BirdEyeResistantAPI()
        self.solscan_api = SolScanResistantAPI()
        
        # Initialize the integrated API
        self.api = PipelineAPIIntegration()
        
        # Stats
        self.discoveries = 0
        self.filtered_tokens = 0
        self.verified_tokens = 0
        
        logger.info("Initialized resilient token discovery pipeline")
    
    async def discover_trending_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover trending tokens with enhanced error resistance
        
        Returns:
            List of discovered tokens
        """
        logger.info(f"Discovering trending tokens (max: {MAX_TOKENS}, age: {MAX_AGE_HOURS}h)")
        
        try:
            # Use the pipeline API integration to get trending tokens
            trending_tokens = await self.api.get_trending_tokens(limit=MAX_TOKENS)
            
            if not trending_tokens:
                # If pipeline integration failed, try direct API call
                logger.warning("Pipeline API failed, trying direct API call")
                birdeye_tokens = await self.birdeye_api.get_trending_tokens(limit=MAX_TOKENS)
                if birdeye_tokens:
                    # Convert to standardized format
                    trending_tokens = []
                    for token in birdeye_tokens:
                        trending_tokens.append({
                            "token_address": token.get("address", ""),
                            "name": token.get("name", "Unknown"),
                            "symbol": token.get("symbol", "Unknown"),
                            "price_usd": token.get("price", 0),
                            "volume_24h_usd": token.get("volume_24h", 0),
                            "liquidity_usd": token.get("liquidity", 0),
                            "source": token.get("source", "birdeye_direct"),
                            "timestamp": time.time()
                        })
            
            discovered_count = len(trending_tokens)
            if discovered_count > 0:
                logger.info(f"Discovered {discovered_count} trending tokens")
                self.discoveries += discovered_count
                
                # Save the discoveries
                await self.save_tokens(trending_tokens, "data/discovered_tokens.json")
            else:
                logger.warning("No trending tokens discovered")
            
            return trending_tokens
        except Exception as e:
            logger.error(f"Error discovering trending tokens: {str(e)}")
            return []
    
    async def filter_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter tokens based on criteria
        
        Args:
            tokens: List of tokens to filter
            
        Returns:
            List of tokens that passed filtering
        """
        if not tokens:
            return []
        
        logger.info(f"Filtering {len(tokens)} tokens")
        
        filtered_tokens = []
        for token in tokens:
            try:
                # Apply filter criteria
                # Market cap between 50k and 10M
                market_cap = token.get("market_cap_usd", 0)
                if market_cap < 50000 or market_cap > 10000000:
                    continue
                
                # Liquidity between 50k and 300k
                liquidity = token.get("liquidity_usd", 0)
                if liquidity < 50000 or liquidity > 300000:
                    continue
                
                # 24h volume above 500k
                volume_24h = token.get("volume_24h_usd", 0)
                if volume_24h < 500000:
                    continue
                
                # If we have creation time, check age
                if "creation_time" in token:
                    creation_time = token["creation_time"]
                    age_hours = (time.time() - creation_time) / 3600
                    
                    if age_hours > MAX_AGE_HOURS:
                        continue
                
                # Token passed all filters
                filtered_tokens.append(token)
            except Exception as e:
                logger.error(f"Error filtering token {token.get('token_address', 'unknown')}: {str(e)}")
        
        filtered_count = len(filtered_tokens)
        if filtered_count > 0:
            logger.info(f"Filtered to {filtered_count} tokens that passed criteria")
            self.filtered_tokens += filtered_count
            
            # Save the filtered tokens
            await self.save_tokens(filtered_tokens, "data/filtered_tokens.json")
        else:
            logger.warning("No tokens passed filtering")
        
        return filtered_tokens
    
    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Verify tokens for security and social signals
        
        Args:
            tokens: List of tokens to verify
            
        Returns:
            List of verified tokens
        """
        if not tokens:
            return []
        
        logger.info(f"Verifying {len(tokens)} tokens")
        
        # Limit batch size for performance
        batch_size = 5
        verified_tokens = []
        
        for i in range(0, len(tokens), batch_size):
            batch = tokens[i:i+batch_size]
            batch_addresses = [token["token_address"] for token in batch if "token_address" in token]
            
            try:
                # Verify batch of tokens
                logger.info(f"Verifying batch of {len(batch_addresses)} tokens")
                verification_results = await self.api.verify_batch_tokens(batch_addresses)
                
                # Process verification results
                for token in batch:
                    token_address = token.get("token_address")
                    if token_address in verification_results:
                        result = verification_results[token_address]
                        
                        # Add verification data to token
                        token["verified"] = result["verified"]
                        token["security_data"] = result["security_data"]
                        token["price_data"] = result["price_data"]
                        
                        # Check if token passed verification
                        if result["verified"]:
                            verified_tokens.append(token)
            except Exception as e:
                logger.error(f"Error verifying batch of tokens: {str(e)}")
        
        verified_count = len(verified_tokens)
        if verified_count > 0:
            logger.info(f"Verified {verified_count} tokens")
            self.verified_tokens += verified_count
            
            # Save the verified tokens
            await self.save_tokens(verified_tokens, "data/verified_tokens.json")
        else:
            logger.warning("No tokens passed verification")
        
        return verified_tokens
    
    async def save_tokens(self, tokens: List[Dict[str, Any]], filename: str) -> bool:
        """
        Save tokens to file
        
        Args:
            tokens: List of tokens to save
            filename: Output filename
            
        Returns:
            Whether the save was successful
        """
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(filename), exist_ok=True)
            
            # Save to file
            with open(filename, "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "count": len(tokens),
                    "tokens": tokens
                }, f, indent=2)
            
            logger.info(f"Saved {len(tokens)} tokens to {filename}")
            return True
        except Exception as e:
            logger.error(f"Error saving tokens to {filename}: {str(e)}")
            return False
    
    async def save_pipeline_stats(self) -> bool:
        """
        Save pipeline statistics to file
        
        Returns:
            Whether the save was successful
        """
        try:
            stats = {
                "timestamp": time.time(),
                "discoveries": {
                    "total": self.discoveries,
                    "latest": 0  # Will be updated with latest run
                },
                "filtered": {
                    "total_passed": self.filtered_tokens,
                    "pass_rate": (self.filtered_tokens / max(1, self.discoveries)) * 100
                },
                "verified": {
                    "total_passed": self.verified_tokens,
                    "pass_rate": (self.verified_tokens / max(1, self.filtered_tokens)) * 100
                }
            }
            
            # Save to file
            with open("data/pipeline_stats.json", "w") as f:
                json.dump(stats, f, indent=2)
            
            logger.info(f"Saved pipeline stats: {self.discoveries} discoveries, "
                       f"{self.filtered_tokens} filtered, {self.verified_tokens} verified")
            return True
        except Exception as e:
            logger.error(f"Error saving pipeline stats: {str(e)}")
            return False
    
    async def run_pipeline(self):
        """
        Run the complete token discovery pipeline
        """
        logger.info("Running token discovery pipeline")
        
        try:
            # Step 1: Discover trending tokens
            trending_tokens = await self.discover_trending_tokens()
            
            # Step 2: Filter tokens
            filtered_tokens = await self.filter_tokens(trending_tokens)
            
            # Step 3: Verify tokens
            verified_tokens = await self.verify_tokens(filtered_tokens)
            
            # Step 4: Save pipeline stats
            await self.save_pipeline_stats()
            
            # Return the verified tokens
            return verified_tokens
        except Exception as e:
            logger.error(f"Error running pipeline: {str(e)}")
            return []
        finally:
            # Close API clients
            try:
                await self.api.close()
                await self.birdeye_api.close()
                await self.solscan_api.close()
            except Exception as e:
                logger.error(f"Error closing API clients: {str(e)}")
    
    def run_telegram_bot(self):
        """
        Start the Telegram bot process
        
        Returns:
            Process object or None if failed
        """
        try:
            # Check if bot script exists
            bot_script = "bot_integration.py"
            if not os.path.exists(bot_script):
                logger.error(f"Bot script {bot_script} not found")
                return None
            
            # Start the bot process
            logger.info("Starting Telegram bot process")
            process = subprocess.Popen(
                [sys.executable, bot_script],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            # Check if process started successfully
            if process.poll() is None:
                logger.info(f"Bot process started with PID {process.pid}")
                
                # Save PID to file
                with open("bot_process.pid", "w") as f:
                    f.write(str(process.pid))
                
                return process
            else:
                stdout, stderr = process.communicate()
                logger.error(f"Bot process failed to start: {stderr.decode('utf-8')}")
                return None
        except Exception as e:
            logger.error(f"Error starting bot process: {str(e)}")
            return None

async def main():
    """
    Main function to initialize and run the resilient pipeline
    """
    pipeline = TokenDiscoveryPipeline()
    
    # Create a pipeline executor
    executor = PipelineExecutor(
        pipeline_func=pipeline.run_pipeline,
        name="token_discovery",
        check_interval=1800,  # Run every 30 minutes
        error_threshold=3,
        retry_delay=300  # 5 minutes
    )
    
    # Start the bot separately
    pipeline.run_telegram_bot()
    
    # Run the pipeline in the background
    pipeline_task = asyncio.create_task(executor.run_forever())
    
    try:
        # Keep the main task running
        while True:
            status = executor.get_status()
            logger.info(f"Pipeline status: Uptime: {status['uptime']:.1f}s, "
                      f"Runs: {status['total_runs']}, "
                      f"Success rate: {status['success_rate']:.1f}%")
            await asyncio.sleep(300)  # Check status every 5 minutes
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, stopping pipeline...")
        executor.running = False
        await pipeline_task
        logger.info("Pipeline stopped")

if __name__ == "__main__":
    asyncio.run(main())
"""
Integrate with Pipeline

This script connects the continuous discovery system to the main pipeline
by feeding discovered tokens directly into the pipeline's input.
"""

import os
import json
import time
import asyncio
import logging
import signal
import sys
from typing import Dict, List, Any, Optional

from trending_keyword_generator import get_trending_keywords, generate_new_keywords
from continuous_token_discovery import run_discovery, get_stats

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("pipeline_integration.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("pipeline_integration")

# Create data directories
os.makedirs("data/pipeline_input", exist_ok=True)

class PipelineIntegrator:
    """
    Integrates continuous discovery with the main pipeline.
    """
    
    def __init__(self):
        """Initialize the pipeline integrator"""
        # File paths
        self.pipeline_input_file = "data/pipeline_input/discovered_tokens.json"
        self.stats_file = "data/pipeline_input/discovery_stats.json"
        
        # State
        self.last_discovery_time = 0
        self.total_discovered = 0
        self.keyword_usage = {}
        
        # Load state
        self._load_state()
        
        logger.info("Pipeline integrator initialized")
    
    def _load_state(self):
        """Load state from file"""
        try:
            if os.path.exists(self.stats_file):
                with open(self.stats_file, "r") as f:
                    stats = json.load(f)
                    
                    self.last_discovery_time = stats.get("last_discovery_time", 0)
                    self.total_discovered = stats.get("total_discovered", 0)
                    self.keyword_usage = stats.get("keyword_usage", {})
                    
                logger.info(f"Loaded state: last discovery time = {self.last_discovery_time}, total discovered = {self.total_discovered}")
        except Exception as e:
            logger.error(f"Error loading state: {e}")
    
    def _save_state(self):
        """Save state to file"""
        try:
            stats = {
                "last_discovery_time": self.last_discovery_time,
                "total_discovered": self.total_discovered,
                "keyword_usage": self.keyword_usage
            }
            
            with open(self.stats_file, "w") as f:
                json.dump(stats, f, indent=2)
                
            logger.info(f"Saved state: last discovery time = {self.last_discovery_time}, total discovered = {self.total_discovered}")
        except Exception as e:
            logger.error(f"Error saving state: {e}")
    
    def _save_to_pipeline(self, tokens: List[Dict[str, Any]]):
        """
        Save tokens to pipeline input file.
        
        Args:
            tokens: List of token dictionaries
        """
        try:
            timestamp = {"timestamp": {"$date": {"$numberLong": str(int(time.time() * 1000))}}}
            
            # Tag tokens with discovery source and priority
            for token in tokens:
                token["source"] = "continuous_discovery"
                token["high_priority"] = True  # Mark as high priority for processing
            
            # Add timestamp
            data = {"tokens": tokens, "metadata": timestamp}
            
            with open(self.pipeline_input_file, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} tokens to pipeline input file")
        except Exception as e:
            logger.error(f"Error saving to pipeline: {e}")
    
    def record_keyword_usage(self, keyword: str, tokens_found: int):
        """
        Record keyword usage.
        
        Args:
            keyword: Keyword used
            tokens_found: Number of tokens found
        """
        self.keyword_usage[keyword] = {
            "last_used": time.time(),
            "tokens_found": tokens_found,
            "usage_count": self.keyword_usage.get(keyword, {}).get("usage_count", 0) + 1
        }
        
        # Save state
        self._save_state()
    
    async def run_cycle(self):
        """
        Run a discovery cycle.
        
        Returns:
            Number of tokens discovered
        """
        # Get fresh keywords - NEVER reuse the same ones
        keywords = get_trending_keywords(30)  # Get 30 keywords at a time
        
        logger.info(f"Running discovery cycle with {len(keywords)} keywords: {', '.join(keywords[:5])}...")
        
        # Run discovery
        discovered_tokens = await run_discovery()
        
        # Record discovery time
        self.last_discovery_time = time.time()
        
        # Update total discovered
        self.total_discovered += len(discovered_tokens)
        
        # Record keyword usage
        for keyword in keywords:
            self.record_keyword_usage(keyword, len(discovered_tokens))
        
        # Save discovered tokens to pipeline
        if discovered_tokens:
            self._save_to_pipeline(discovered_tokens)
        
        # Save state
        self._save_state()
        
        return len(discovered_tokens)

# Global instance
pipeline_integrator = PipelineIntegrator()

async def run_integration_cycle():
    """
    Run an integration cycle.
    
    Returns:
        Number of tokens discovered
    """
    return await pipeline_integrator.run_cycle()

async def integration_loop():
    """Run the integration loop"""
    logger.info("Starting integration loop")
    
    try:
        # Generate initial keywords
        logger.info("Generating initial keywords")
        generate_new_keywords(100)  # Generate 100 initial keywords
        
        # Run forever
        while True:
            try:
                # Run integration cycle
                num_discovered = await run_integration_cycle()
                
                # Get discovery stats
                stats = get_stats()
                
                logger.info(f"Discovery cycle completed: {num_discovered} new tokens discovered")
                logger.info(f"Total discovered: {pipeline_integrator.total_discovered}")
                logger.info(f"Last hour: {stats.get('last_hour', 0)}")
                
                # Sleep for 30 seconds before next cycle
                await asyncio.sleep(30)
                
                # Generate new keywords every 5 minutes
                if time.time() - pipeline_integrator.last_discovery_time >= 300:
                    logger.info("Generating new keywords")
                    generate_new_keywords(30)
                
            except Exception as e:
                logger.error(f"Error in integration cycle: {e}")
                
                # Sleep for a bit before retrying
                await asyncio.sleep(60)
                
    except asyncio.CancelledError:
        logger.info("Integration loop cancelled")
    except Exception as e:
        logger.error(f"Error in integration loop: {e}")

async def run_daemon():
    """Run the integration daemon"""
    # Set up signal handlers
    loop = asyncio.get_event_loop()
    
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, lambda: asyncio.create_task(shutdown()))
    
    # Start integration loop
    task = asyncio.create_task(integration_loop())
    
    async def shutdown():
        logger.info("Shutting down...")
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass
        loop.stop()
    
    try:
        # Run indefinitely
        await asyncio.Future()
    except Exception as e:
        logger.error(f"Error in daemon: {e}")
        await shutdown()

def main():
    """Main entry point"""
    try:
        # Start daemon
        asyncio.run(run_daemon())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received, stopping daemon")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Error in main: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
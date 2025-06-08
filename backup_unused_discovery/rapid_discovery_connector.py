#!/usr/bin/env python3
"""
Rapid Discovery Connector

This module integrates the high-frequency token discovery system with the existing
token discovery pipeline. It scans for new tokens every 30 seconds using diverse
keywords generated from social media trends.
"""

import os
import time
import asyncio
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("rapid_discovery")

# Import TweetScout integration
from tweetscout_integration import TweetScoutKeywordGenerator

# Settings
SCAN_INTERVAL = 30  # 30 seconds

class RapidDiscoveryConnector:
    """
    Connects high-frequency token discovery to the existing token pipeline.
    Scans every 30 seconds with diverse keywords from social trends.
    """
    
    def __init__(self):
        """Initialize the rapid discovery connector"""
        self.keyword_generator = TweetScoutKeywordGenerator()
        self.last_scan = 0
        self.running = False
        self.total_scans = 0
        self.tokens_found = 0
        
        # Get existing discovery components
        from optimized_dex_discovery import OptimizedDexDiscovery
        from ultimate_pipeline import UltimatePipeline
        
        # Initialize discovery components
        self.dex_discovery = OptimizedDexDiscovery()
        
        # Get the singleton pipeline instance
        self.pipeline = None
        try:
            from ultimate_pipeline_adapter import get_pipeline
            self.pipeline = get_pipeline()
            logger.info("Successfully connected to existing pipeline")
        except Exception as e:
            logger.error(f"Error connecting to pipeline: {e}")
    
    async def initialize(self):
        """Initialize the connector"""
        logger.info("Initializing rapid discovery connector...")
        
        # Update keywords initially
        await self.keyword_generator.update_keywords()
        
        logger.info(f"Initial keywords: {', '.join(self.keyword_generator.keywords)}")
    
    async def scan_for_tokens(self):
        """
        Perform a token scan using the current keyword.
        """
        # Get next keyword
        keyword = self.keyword_generator.get_next_keyword()
        
        logger.info(f"Rapid scan #{self.total_scans + 1} with keyword: {keyword}")
        self.total_scans += 1
        
        try:
            # Use the OptimizedDexDiscovery to search for tokens
            tokens = await self.dex_discovery.find_new_tokens(
                max_age_hours=72,
                keywords=[keyword]
            )
            
            if tokens:
                logger.info(f"Found {len(tokens)} potential tokens with keyword '{keyword}'")
                self.tokens_found += len(tokens)
                
                # Forward to pipeline if available
                if self.pipeline:
                    # Process tokens using the appropriate method in the pipeline
                    if hasattr(self.pipeline, 'process_discovered_tokens'):
                        await self.pipeline.process_discovered_tokens(tokens)
                    elif hasattr(self.pipeline, 'process_new_tokens'):
                        await self.pipeline.process_new_tokens(tokens)
                    elif hasattr(self.pipeline, 'add_tokens'):
                        await self.pipeline.add_tokens(tokens)
            else:
                logger.info(f"No new tokens found with keyword '{keyword}'")
            
        except Exception as e:
            logger.error(f"Error scanning for tokens with keyword '{keyword}': {e}")
    
    async def run(self):
        """Run the rapid discovery connector"""
        self.running = True
        
        logger.info("Starting rapid token discovery (scanning every 30 seconds)")
        
        # Initialize
        await self.initialize()
        
        while self.running:
            current_time = time.time()
            
            # Scan every SCAN_INTERVAL seconds
            if current_time - self.last_scan >= SCAN_INTERVAL:
                self.last_scan = current_time
                await self.scan_for_tokens()
            
            # Update keywords from TweetScout if needed
            await self.keyword_generator.update_keywords()
            
            # Sleep a bit to avoid busy waiting
            await asyncio.sleep(1)
            
            # Log stats every 10 minutes
            if self.total_scans > 0 and self.total_scans % 20 == 0:
                logger.info(f"Rapid discovery stats: {self.total_scans} scans, {self.tokens_found} tokens found")
    
    def stop(self):
        """Stop the rapid discovery connector"""
        self.running = False
        logger.info("Stopping rapid token discovery")

# Run as a background task
async def run_rapid_discovery_background():
    """Run the rapid discovery connector as a background task"""
    connector = RapidDiscoveryConnector()
    
    try:
        # Run the connector
        await connector.run()
    except Exception as e:
        logger.error(f"Error running rapid discovery connector: {e}")
    finally:
        # Clean up
        connector.stop()

# Main function
def start_rapid_discovery():
    """Start the rapid discovery connector"""
    logger.info("Starting rapid discovery connector...")
    
    # Create and run the connector in a background task
    loop = asyncio.get_event_loop()
    task = asyncio.ensure_future(run_rapid_discovery_background())
    
    # Return the task for management
    return task

if __name__ == "__main__":
    # For testing
    asyncio.run(run_rapid_discovery_background())
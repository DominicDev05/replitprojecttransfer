#!/usr/bin/env python3
"""
Ultimate Pipeline Adapter

This module adapts the UltimatePipeline to work with the Flask app by providing
a singleton instance and compatible interface with the current implementation.
"""

import os
import sys
import json
import time
import asyncio
import logging
import threading
import traceback
from typing import Dict, List, Any, Optional

from ultimate_pipeline import UltimatePipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("pipeline_adapter.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("pipeline_adapter")

class UltimatePipelineAdapter:
    """
    Adapter for UltimatePipeline to provide compatibility with the Flask app.
    This singleton class wraps the UltimatePipeline to provide the same interface
    as the current implementation.
    """
    
    _instance = None
    _lock = threading.Lock()
    
    @classmethod
    def get_instance(cls):
        """Get the singleton instance of the adapter"""
        with cls._lock:
            if cls._instance is None:
                cls._instance = UltimatePipelineAdapter()
            return cls._instance
    
    def __init__(self):
        """Initialize the adapter"""
        self.pipeline = None
        self.pipeline_thread = None
        self.pipeline_event_loop = None
        self.running = False
        self.initialized = False
        
        logger.info("UltimatePipelineAdapter initialized")
    
    def start(self):
        """Start the pipeline in a separate thread"""
        if self.running:
            logger.warning("Pipeline already running")
            return
        
        logger.info("Starting UltimatePipeline")
        
        # Create a new event loop for the thread
        self.pipeline_event_loop = asyncio.new_event_loop()
        
        # Create and start the pipeline thread
        self.pipeline_thread = threading.Thread(target=self._run_pipeline)
        self.pipeline_thread.daemon = True
        self.pipeline_thread.start()
        
        # Set running flag
        self.running = True
        
        logger.info("UltimatePipeline started")
    
    def stop(self):
        """Stop the pipeline"""
        if not self.running:
            logger.warning("Pipeline not running")
            return
        
        logger.info("Stopping UltimatePipeline")
        
        # Stop the pipeline
        if self.pipeline and self.pipeline_event_loop:
            # Schedule the stop method in the event loop
            asyncio.run_coroutine_threadsafe(self._stop_pipeline(), self.pipeline_event_loop)
            
            # Wait for the thread to finish if it exists
            if self.pipeline_thread:
                self.pipeline_thread.join(timeout=10)
                if self.pipeline_thread.is_alive():
                    logger.warning("Pipeline thread did not exit cleanly, forcing shutdown")
            
            # Clean up
            self.pipeline_thread = None
            self.pipeline_event_loop = None
            self.pipeline = None
        
        # Set running flag
        self.running = False
        
        logger.info("UltimatePipeline stopped")
    
    def _run_pipeline(self):
        """Run the pipeline in a separate thread"""
        try:
            # Set the event loop
            asyncio.set_event_loop(self.pipeline_event_loop)
            
            # Create the pipeline
            self.pipeline = UltimatePipeline()
            
            # Run the pipeline if the event loop exists
            if self.pipeline_event_loop:
                self.pipeline_event_loop.run_until_complete(self.pipeline.run())
            else:
                logger.error("Pipeline event loop is None, cannot run pipeline")
                self.running = False
                return
            
        except Exception as e:
            logger.error(f"Error in pipeline thread: {e}")
            logger.error(traceback.format_exc())
            
            # Set running flag
            self.running = False
    
    async def _stop_pipeline(self):
        """Stop the pipeline asynchronously"""
        if self.pipeline:
            self.pipeline.stop()
    
    def get_processed_tokens(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Get processed tokens.
        
        Args:
            limit: Maximum number of tokens to return
            
        Returns:
            List of processed tokens
        """
        if not self.pipeline:
            return []
        
        # Get tokens from registry
        try:
            # Access the tokens dictionary directly from the registry
            all_tokens = list(self.pipeline.token_registry.tokens.values())
            # Sort by discovery time, newest first
            sorted_tokens = sorted(all_tokens, key=lambda x: x.get('discovery_time', 0) 
                                  if isinstance(x, dict) else 0, reverse=True)
            return sorted_tokens[:limit]
        except Exception as e:
            logger.error(f"Error getting processed tokens: {e}")
            return []
    
    def get_latest_tokens(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get latest tokens.
        
        Args:
            limit: Maximum number of tokens to return
            
        Returns:
            List of latest tokens
        """
        if not self.pipeline:
            return []
        
        # Return the newest tokens based on discovery time
        try:
            return self.get_processed_tokens(limit=limit)
        except Exception as e:
            logger.error(f"Error getting latest tokens: {e}")
            return []
    
    def get_queue_sizes(self) -> Dict[str, int]:
        """
        Get queue sizes.
        
        Returns:
            Dictionary of queue sizes
        """
        if not self.pipeline:
            return {}
        
        # Get queue sizes
        sizes = {}
        for queue_type, queue in self.pipeline.queues.items():
            sizes[queue_type] = queue.qsize()
        
        return sizes
    
    @property
    def stats(self) -> Dict[str, Any]:
        """
        Get pipeline statistics.
        
        Returns:
            Dictionary of pipeline statistics
        """
        if not self.pipeline:
            return {}
        
        return self.pipeline.stats

def get_pipeline() -> UltimatePipelineAdapter:
    """
    Get the pipeline instance.
    
    Returns:
        UltimatePipelineAdapter instance
    """
    return UltimatePipelineAdapter.get_instance()
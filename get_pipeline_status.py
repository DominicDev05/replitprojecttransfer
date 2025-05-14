#!/usr/bin/env python3
"""
Get UltimatePipeline Status

This script gets the status of the UltimatePipeline and prints it to the console.
"""
import json
import logging
import os
import sys

from ultimate_pipeline_adapter import get_pipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)


def main():
    """Main entry point"""
    # Check if the pipeline is running through the PID file
    pipeline_running = False
    try:
        with open('pipeline.pid', 'r') as f:
            pid = int(f.read().strip())
            
        # Check if the process exists
        try:
            os.kill(pid, 0)  # Signal 0 checks if the process exists
            pipeline_running = True
        except ProcessLookupError:
            logger.warning(f"Pipeline process with PID {pid} not found")
            os.remove('pipeline.pid')
    except FileNotFoundError:
        pass
    
    # Get pipeline stats
    pipeline = get_pipeline()
    stats = pipeline.stats()
    
    # Format and print the status
    print(f"Pipeline running: {'Yes' if pipeline_running else 'No'}")
    print(f"Flask adapter connected: {'Yes' if pipeline.pipeline else 'No'}")
    
    if stats:
        print("\nPipeline statistics:")
        for key, value in stats.items():
            print(f"  {key}: {value}")
        
        # Get queue sizes
        queue_sizes = pipeline.get_queue_sizes()
        if queue_sizes:
            print("\nQueue sizes:")
            for queue, size in queue_sizes.items():
                print(f"  {queue}: {size}")
        
        # Get token counts
        processed_tokens = pipeline.get_processed_tokens()
        latest_tokens = pipeline.get_latest_tokens()
        
        print(f"\nProcessed tokens: {len(processed_tokens)}")
        print(f"Latest tokens: {len(latest_tokens)}")
        
        # Show the latest tokens
        if latest_tokens:
            print("\nLatest tokens:")
            for token in latest_tokens[:5]:  # Show first 5
                print(f"  {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')}): ${token.get('price', 'Unknown')}")
    else:
        print("\nNo pipeline statistics available.")


if __name__ == "__main__":
    main()
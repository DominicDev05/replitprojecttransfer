#!/usr/bin/env python3
"""
Start Dynamic Keyword Generator

This script starts the dynamic keyword generator independently
so it can generate keywords even when the main pipeline isn't running.
"""

import asyncio
import argparse
import logging
import sys
import os
from dynamic_keyword_generator import DynamicKeywordGenerator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/keyword_generator.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("keyword_generator_startup")

# Ensure directories exist
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)

async def main():
    """Run the keyword generator"""
    parser = argparse.ArgumentParser(description="Start Dynamic Keyword Generator")
    parser.add_argument("--interval", type=int, default=60, 
                        help="Interval between keyword generation in seconds")
    parser.add_argument("--initial-count", type=int, default=20, 
                        help="Number of initial keywords to generate")
    args = parser.parse_args()
    
    logger.info(f"Starting keyword generator with interval: {args.interval}s")
    logger.info(f"Generating {args.initial_count} initial keywords")
    
    # Initialize generator
    generator = DynamicKeywordGenerator()
    
    # Generate initial keywords
    for i in range(args.initial_count):
        keyword = generator.generate_new_keyword()
        if keyword:
            logger.info(f"Generated initial keyword {i+1}/{args.initial_count}: {keyword}")
    
    # Run the generator continuously
    try:
        await generator.run()
    except KeyboardInterrupt:
        logger.info("Keyword generator stopped by user")
    except Exception as e:
        logger.error(f"Error in keyword generator: {e}")
        raise
    finally:
        logger.info("Keyword generator stopped")

if __name__ == "__main__":
    asyncio.run(main())
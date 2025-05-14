"""
Run the optimized token discovery pipeline

This script runs the improved token discovery pipeline with DexScreener focus
and reports the results.
"""

import asyncio
import json
import logging
import time
from typing import Dict, Any
from datetime import datetime

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger("run_pipeline")

async def run_pipeline():
    """Run the improved token pipeline"""
    from improved_token_pipeline import TokenPipeline
    
    logger.info("Starting optimized token discovery pipeline")
    
    # Track time
    start_time = time.time()
    
    # Create and run the pipeline
    pipeline = TokenPipeline()
    await pipeline.run()
    
    # Calculate elapsed time
    elapsed_time = time.time() - start_time
    elapsed_min = elapsed_time / 60
    
    logger.info(f"Pipeline execution completed in {elapsed_min:.1f} minutes")
    
    # Load and show results
    await show_results()

async def show_results():
    """Show the results of the pipeline"""
    try:
        # Load pipeline stats
        stats_file = "data/pipeline_stats.json"
        with open(stats_file, 'r') as f:
            stats = json.load(f)
        
        # Load discovered tokens
        tokens_file = "discovered_tokens.json"
        try:
            with open(tokens_file, 'r') as f:
                discovered_tokens = json.load(f)
        except:
            discovered_tokens = []
        
        # Load filtered tokens
        filtered_file = "data/filtered_tokens.json"
        try:
            with open(filtered_file, 'r') as f:
                filtered_tokens = json.load(f)
        except:
            filtered_tokens = []
        
        # Report results
        logger.info("=" * 50)
        logger.info("TOKEN DISCOVERY PIPELINE RESULTS")
        logger.info("=" * 50)
        
        logger.info(f"Total discovered tokens: {stats['discoveries']['total']}")
        logger.info(f"Latest batch: {stats['discoveries']['latest']} tokens")
        logger.info(f"Tokens passing filter: {stats['filtered']['total_passed']} ({stats['filtered']['pass_rate']}%)")
        logger.info(f"Tokens passing security verification: {stats['verified']['total_passed']} ({stats['verified']['pass_rate']}%)")
        logger.info(f"Tokens passing social verification: {stats['social_verified']['total_passed']} ({stats['social_verified']['pass_rate']}%)")
        
        # Show some sample tokens
        if discovered_tokens:
            logger.info("\nSample discovered tokens:")
            for i, token in enumerate(discovered_tokens[:5]):
                created_time = datetime.fromtimestamp(token.get('created_at', 0) / 1000) if token.get('created_at') else "Unknown"
                age = token.get('age_hours', "Unknown")
                logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')} - Age: {age}h - Created: {created_time}")
        
        if filtered_tokens:
            logger.info("\nSample filtered tokens:")
            for i, token in enumerate(filtered_tokens[:5]):
                created_time = datetime.fromtimestamp(token.get('created_at', 0) / 1000) if token.get('created_at') else "Unknown"
                age = token.get('age_hours', "Unknown")
                logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')} - Age: {age}h - Created: {created_time}")
        
        logger.info("=" * 50)
        
    except Exception as e:
        logger.error(f"Error showing results: {e}")

if __name__ == "__main__":
    asyncio.run(run_pipeline())
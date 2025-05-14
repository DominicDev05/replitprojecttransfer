#!/usr/bin/env python3
"""
Run Relaxed Pipeline Test

This script runs the pipeline with relaxed filters to see more results.
"""

import os
import sys
import asyncio
import logging
import json
import time
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

try:
    # Import our modules
    from complete_pipeline import DiscoveryPipeline
except ImportError as e:
    logger.error(f"Error importing pipeline: {e}")
    sys.exit(1)

async def run_relaxed_pipeline():
    """
    Run the pipeline with relaxed filters to see more results
    """
    logger.info("Starting relaxed pipeline test...")
    
    # Create pipeline with relaxed configuration
    config = {
        "max_tokens": 5,  # Limit to 5 tokens
        "max_age_hours": None,  # Don't limit by age
        "buy_confidence_threshold": 50,  # Lower threshold
        "min_market_cap": 0,  # Disable market cap filter
        "max_market_cap": float('inf'),  # Disable market cap filter
        "min_liquidity": 0,  # Disable liquidity filter
        "max_liquidity": float('inf'),  # Disable liquidity filter
        "min_social_score": 40,  # Lower social score threshold
        "max_risk_level": 4,  # Allow higher risk
        "min_volume_24h": 0  # Disable volume filter
    }
    
    pipeline = DiscoveryPipeline(config)
    
    # Run the complete pipeline
    report = await pipeline.run_full_pipeline()
    
    # Save report to file
    report_path = "relaxed_pipeline_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    logger.info(f"Report saved to {report_path}")
    
    # Print discovered tokens
    tokens = pipeline.discovered_tokens
    logger.info(f"\nDiscovered {len(tokens)} tokens:")
    for i, token in enumerate(tokens):
        logger.info(f"  {i+1}. {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
    
    # Print buy signals
    buy_signals = pipeline.buy_signals
    logger.info(f"\nGenerated {len(buy_signals)} buy signals:")
    for i, signal in enumerate(buy_signals):
        logger.info(f"  {i+1}. {signal.get('token_symbol', 'Unknown')} at ${signal.get('price', 0):.6f} (Confidence: {signal.get('confidence', 0)}%)")
    
    return report

async def main():
    """Main function"""
    logger.info("Starting relaxed pipeline test...")
    report = await run_relaxed_pipeline()
    logger.info("Relaxed pipeline test completed")

if __name__ == "__main__":
    asyncio.run(main())
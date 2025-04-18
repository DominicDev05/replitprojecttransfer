#!/usr/bin/env python3
"""
Quick Pipeline Test

This script runs the complete token discovery and signal generation pipeline
once with a limited number of tokens to verify functionality.
"""

import asyncio
import logging
import sys
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("quick_test.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("quick_test")

async def main():
    """Run a quick test of the pipeline"""
    try:
        logger.info("Starting quick pipeline test")
        
        # Import the pipeline
        from complete_pipeline import run_complete_pipeline
        
        # Run with limited parameters
        results = await run_complete_pipeline(
            discovery_limit=10,  # Only 10 tokens
            max_age_hours=48,   # Last 48 hours
            min_market_cap=50000,  # $50k minimum
            min_liquidity=25000,   # $25k minimum 
            min_volume=5000,       # $5k minimum
            track_metrics=True
        )
        
        # Log results
        logger.info("===== QUICK TEST RESULTS =====")
        logger.info(f"Tokens discovered: {results.get('tokens_discovered', 0)}")
        logger.info(f"Tokens filtered: {results.get('tokens_filtered', 0)}")
        logger.info(f"Tokens passed security: {results.get('tokens_security_passed', 0)}")
        logger.info(f"Tokens social verified: {results.get('tokens_social_verified', 0)}")
        logger.info(f"Signals generated: {results.get('signals_generated', 0)}")
        logger.info(f"API errors: {results.get('api_errors', 0)}")
        logger.info(f"API fallbacks used: {results.get('api_fallbacks_used', 0)}")
        logger.info(f"Elapsed time: {results.get('elapsed_time', 0):.2f} seconds")
        
        # Show generated signals if any
        if results.get('signals', []):
            logger.info("\nGENERATED SIGNALS:")
            for i, signal in enumerate(results.get('signals', []), 1):
                logger.info(f"Signal {i}:")
                logger.info(f"- Token: {signal.get('token_symbol')} ({signal.get('token_name')})")
                logger.info(f"- Type: {signal.get('signal_type')}")
                logger.info(f"- Confidence: {signal.get('confidence_score')}%")
                logger.info(f"- Market Cap: ${signal.get('market_cap', 0):,.0f}")
                logger.info(f"- Risk Level: {signal.get('risk_level', 'Unknown')}")
                logger.info("---")
        else:
            logger.info("No signals were generated in this test run")
            
        logger.info("Quick test completed successfully")
        
    except Exception as e:
        logger.error(f"Error in quick test: {e}", exc_info=True)

if __name__ == "__main__":
    logger.info("Running quick pipeline test")
    asyncio.run(main())
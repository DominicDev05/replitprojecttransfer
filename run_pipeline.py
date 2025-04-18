"""
Memecoin Discovery Pipeline Runner

This script runs the complete discovery pipeline:
1. Token Discovery
2. Filtering
3. Security Verification
4. Social Verification

Usage:
  python run_pipeline.py            # Run once
  python run_pipeline.py continuous # Run continuously
"""

import asyncio
import sys
import logging
from complete_pipeline import run_pipeline_once, run_continuous_pipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("pipeline_runner")

async def main():
    """Main function to run the pipeline"""
    # Check if "continuous" argument is provided
    continuous_mode = False
    max_tokens = 25
    max_age_hours = 48
    interval_minutes = 30
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "continuous":
            continuous_mode = True
            logger.info("Running in continuous mode")
            
            # Check for additional arguments
            if len(sys.argv) > 2:
                try:
                    interval_minutes = int(sys.argv[2])
                except ValueError:
                    logger.warning(f"Invalid interval value: {sys.argv[2]}. Using default: {interval_minutes} minutes")
        
        elif sys.argv[1].isdigit():
            # If first argument is a number, use it as max_tokens
            max_tokens = int(sys.argv[1])
            logger.info(f"Using custom max tokens: {max_tokens}")
    
    logger.info(f"Pipeline Configuration:")
    logger.info(f"- Max Tokens: {max_tokens}")
    logger.info(f"- Max Age: {max_age_hours} hours")
    
    if continuous_mode:
        logger.info(f"- Run Interval: {interval_minutes} minutes")
        await run_continuous_pipeline(interval_minutes, max_tokens, max_age_hours)
    else:
        logger.info("Running pipeline once")
        results = await run_pipeline_once(max_tokens, max_age_hours)
        
        # Display summary of results
        if "final_signals" in results and results["final_signals"]:
            logger.info("\nFinal Signals Summary:")
            for i, signal in enumerate(results["final_signals"]):
                logger.info(f"Signal #{i+1}: {signal['symbol']} (${signal['price_usd']:.6f})")
                logger.info(f"  - Market Cap: ${signal['market_cap']:.2f}")
                logger.info(f"  - Security Score: {100 - signal['security_score']}/100")
                logger.info(f"  - Social Score: {signal['social_score']}/100")
        else:
            logger.info("No final signals generated in this run")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Pipeline runner stopped by user")
    except Exception as e:
        logger.error(f"Pipeline runner error: {e}", exc_info=True)
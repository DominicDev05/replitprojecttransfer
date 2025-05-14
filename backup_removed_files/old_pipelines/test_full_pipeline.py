#!/usr/bin/env python3
"""
Full Pipeline Test

This script runs a full test of the complete token discovery and signal generation pipeline
and displays detailed metrics for each stage.
"""

import asyncio
import logging
import sys
import time
from datetime import datetime
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("full_pipeline_test.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("full_pipeline_test")

async def main():
    """Run the full pipeline test"""
    try:
        logger.info("====================================")
        logger.info("STARTING FULL PIPELINE TEST")
        logger.info("====================================")
        start_time = time.time()
        
        # Import the pipeline
        from complete_pipeline import run_complete_pipeline
        
        # Run the pipeline
        logger.info("Running complete pipeline...")
        results = await run_complete_pipeline(
            discovery_limit=20,   # Test with 20 tokens
            max_age_hours=48,     # Last 48 hours
            min_market_cap=50000, # $50k minimum
            min_liquidity=25000,  # $25k minimum 
            min_volume=5000,      # $5k minimum
            track_metrics=True
        )
        
        elapsed_time = time.time() - start_time
        logger.info(f"Pipeline completed in {elapsed_time:.2f} seconds")
        
        # Extract metrics
        tokens_discovered = results.get("tokens_discovered", 0)
        tokens_filtered = results.get("tokens_filtered", 0)
        tokens_security_passed = results.get("tokens_security_passed", 0)
        tokens_social_verified = results.get("tokens_social_verified", 0)
        signals_generated = results.get("signals_generated", 0)
        api_errors = results.get("api_errors", 0)
        api_fallbacks_used = results.get("api_fallbacks_used", 0)
        
        # Display metrics summary
        logger.info("\n====================================")
        logger.info("PIPELINE METRICS SUMMARY")
        logger.info("====================================")
        logger.info(f"Tokens discovered:      {tokens_discovered}")
        logger.info(f"Tokens after filtering: {tokens_filtered}")
        logger.info(f"Tokens passed security: {tokens_security_passed}")
        logger.info(f"Tokens social verified: {tokens_social_verified}")
        logger.info(f"Signals generated:      {signals_generated}")
        logger.info(f"API errors encountered: {api_errors}")
        logger.info(f"API fallbacks used:     {api_fallbacks_used}")
        
        # Calculate conversion rates
        if tokens_discovered > 0:
            filter_rate = tokens_filtered / tokens_discovered * 100
            security_rate = tokens_security_passed / tokens_discovered * 100 if tokens_discovered > 0 else 0
            social_rate = tokens_social_verified / tokens_discovered * 100 if tokens_discovered > 0 else 0
            signal_rate = signals_generated / tokens_discovered * 100 if tokens_discovered > 0 else 0
            
            logger.info("\n====================================")
            logger.info("PIPELINE CONVERSION RATES")
            logger.info("====================================")
            logger.info(f"Discovery → Filtering:       {filter_rate:.1f}%")
            logger.info(f"Discovery → Security:        {security_rate:.1f}%")
            logger.info(f"Discovery → Social:          {social_rate:.1f}%")
            logger.info(f"Discovery → Signal:          {signal_rate:.1f}%")
        
        # Display validated tokens
        if 'tokens' in results and results['tokens']:
            logger.info("\n====================================")
            logger.info("VALIDATED TOKENS")
            logger.info("====================================")
            
            for i, token in enumerate(results['tokens'], 1):
                logger.info(f"Token {i}: {token.get('symbol', 'Unknown')} ({token.get('name', 'Unknown')})")
                logger.info(f"  Address:     {token.get('address', 'Unknown')}")
                logger.info(f"  Market Cap:  ${token.get('market_cap', 0):,.0f}")
                logger.info(f"  Liquidity:   ${token.get('liquidity', 0):,.0f}")
                logger.info(f"  Volume 24h:  ${token.get('volume_24h', 0):,.0f}")
                logger.info(f"  Age (hours): {token.get('age_hours', 0):.1f}")
                
                # Show security metrics if available
                security = token.get('security', {})
                if security:
                    logger.info(f"  Risk Level:  {security.get('risk_level', 'Unknown')}")
                    logger.info(f"  Sec. passed: {security.get('passed', False)}")
                
                # Show social metrics if available
                social = token.get('social', {})
                if social:
                    mentions = social.get('mentions', {})
                    trending = social.get('trending', {})
                    logger.info(f"  Mentions:    {mentions.get('total_mentions', 0)}")
                    logger.info(f"  Trending:    {trending.get('is_trending', False)}")
                
                logger.info("")
        
        # Display generated signals
        if 'signals' in results and results['signals']:
            logger.info("\n====================================")
            logger.info("GENERATED SIGNALS")
            logger.info("====================================")
            
            for i, signal in enumerate(results['signals'], 1):
                logger.info(f"Signal {i}: {signal.get('signal_type', 'Unknown')} - {signal.get('token_symbol', 'Unknown')}")
                logger.info(f"  Token:       {signal.get('token_name', 'Unknown')}")
                logger.info(f"  Address:     {signal.get('token_address', 'Unknown')}")
                logger.info(f"  Confidence:  {signal.get('confidence_score', 0)}%")
                logger.info(f"  Price:       ${signal.get('price', 0):,.10f}")
                logger.info(f"  Market Cap:  ${signal.get('market_cap', 0):,.0f}")
                logger.info(f"  Take Profit: ${signal.get('take_profit_target', 0):,.10f}")
                logger.info(f"  Stop Loss:   ${signal.get('stop_loss', 0):,.10f}")
                logger.info(f"  Risk Level:  {signal.get('risk_level', 'Unknown')}")
                
                # Show social metrics if available
                social_metrics = signal.get('social_metrics', {})
                if social_metrics:
                    logger.info(f"  Mentions:    {social_metrics.get('mentions', 0)}")
                    logger.info(f"  Trending:    {social_metrics.get('is_trending', False)}")
                    logger.info(f"  Trend Score: {social_metrics.get('trend_score', 0)}")
                
                logger.info("")
        
        logger.info("====================================")
        logger.info("FULL PIPELINE TEST COMPLETE")
        logger.info("====================================")
        
    except Exception as e:
        logger.error(f"Error in pipeline test: {e}", exc_info=True)

if __name__ == "__main__":
    asyncio.run(main())
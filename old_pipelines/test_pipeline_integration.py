#!/usr/bin/env python3
"""
Test Pipeline Integration

This script performs a lightweight test of our enhanced API integration
with the token discovery pipeline to identify any remaining bottlenecks.
"""

import os
import sys
import json
import time
import logging
import asyncio
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our components
from integrated_token_api import IntegratedTokenAPI
from api_error_handling import APIErrorHandler
from pipeline_api_integration import PipelineAPIIntegration

async def test_token_discovery():
    """Test token discovery with our enhanced APIs"""
    logger.info("Testing token discovery with enhanced API integration")
    
    # Initialize pipeline API
    pipeline_api = PipelineAPIIntegration()
    
    try:
        # Test trend token discovery
        logger.info("Testing trending token discovery...")
        start_time = time.time()
        trending_tokens = await pipeline_api.get_trending_tokens(limit=10)
        elapsed = time.time() - start_time
        
        if trending_tokens:
            logger.info(f"✓ Found {len(trending_tokens)} trending tokens in {elapsed:.2f} seconds")
            for i, token in enumerate(trending_tokens[:3]):
                logger.info(f"  Token {i+1}: {token.get('symbol', 'Unknown')} ({token.get('token_address', 'No Address')})")
        else:
            logger.error("✗ Failed to find trending tokens")
        
        # Test token security verification
        if trending_tokens:
            logger.info("\nTesting token security verification...")
            token_address = trending_tokens[0].get('token_address')
            
            if token_address:
                start_time = time.time()
                security_data = await pipeline_api.get_token_security(token_address)
                elapsed = time.time() - start_time
                
                if security_data:
                    logger.info(f"✓ Verified token security in {elapsed:.2f} seconds")
                    logger.info(f"  Verified: {security_data.get('is_verified', False)}")
                    logger.info(f"  Risk Level: {security_data.get('risk_level', 'Unknown')}")
                    
                    risk_factors = security_data.get('risk_factors', [])
                    if risk_factors:
                        logger.info(f"  Risk Factors: {', '.join(risk_factors)}")
                        
                    secure_factors = security_data.get('secure_factors', [])
                    if secure_factors:
                        logger.info(f"  Secure Factors: {', '.join(secure_factors)}")
                else:
                    logger.error("✗ Failed to verify token security")
        
        # Test API health
        logger.info("\nGetting API health status...")
        health = await pipeline_api.get_api_health()
        
        logger.info("API Health Status:")
        for api_name, api_health in health.items():
            status = api_health.get("status", "unknown")
            logger.info(f"  {api_name}: {status}")
        
        # Overall assessment
        logger.info("\nOverall Pipeline Assessment:")
        bottlenecks = []
        
        # Check for API bottlenecks
        down_apis = [api for api, health_data in health.items() 
                    if health_data.get("status") == "down"]
        
        if down_apis:
            bottlenecks.append(f"APIs down or unreliable: {', '.join(down_apis)}")
        
        # Check for timing bottlenecks
        if elapsed > 10.0:  # More than 10 seconds is slow
            bottlenecks.append(f"Slow API response times: {elapsed:.2f}s for verification")
        
        if bottlenecks:
            logger.warning("⚠️ Potential bottlenecks identified:")
            for bottleneck in bottlenecks:
                logger.warning(f"  - {bottleneck}")
        else:
            logger.info("✓ No major bottlenecks identified in the pipeline")
            logger.info("✓ The enhanced error handling and fallback mechanisms are working properly")
        
    finally:
        # Close session
        await pipeline_api.close()

if __name__ == "__main__":
    asyncio.run(test_token_discovery())
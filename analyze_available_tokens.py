#!/usr/bin/env python3
"""
Analyze Available Tokens

This script analyzes the available tokens without strict filtering to see results.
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
    from unified_token_client import UnifiedTokenClient
except ImportError as e:
    logger.error(f"Error importing UnifiedTokenClient: {e}")
    sys.exit(1)

async def analyze_tokens():
    """
    Analyze available tokens directly without filtering
    """
    logger.info("Starting token analysis...")
    
    # Initialize client
    client = UnifiedTokenClient()
    
    # Discover tokens
    logger.info("Discovering tokens...")
    tokens = await client.discover_tokens(limit=3)
    
    if not tokens:
        logger.error("No tokens discovered")
        return False
    
    logger.info(f"Discovered {len(tokens)} tokens")
    
    # Analyze each token
    results = []
    
    for token in tokens:
        address = token.get("address", "")
        symbol = token.get("symbol", "")
        name = token.get("name", "")
        
        logger.info(f"\nAnalyzing token: {name} ({symbol})")
        
        # Get full analysis
        analysis = await client.analyze_token(address, symbol)
        
        if analysis:
            # Print key results
            logger.info(f"Analysis for {symbol}:")
            logger.info(f"  - Security Risk Level: {analysis['security']['risk_level']}/5")
            logger.info(f"  - Security Warnings: {analysis['security']['warnings']}")
            logger.info(f"  - Social Score: {analysis['social']['social_score']}")
            logger.info(f"  - Social Source: {analysis['social']['data_source']}")
            logger.info(f"  - Confidence: {analysis['confidence_score']}%")
            logger.info(f"  - Should Buy: {analysis['should_buy']}")
            
            # Add to results
            results.append(analysis)
        else:
            logger.error(f"Failed to analyze {symbol}")
    
    # Save results
    output_path = "token_analysis_results.json"
    with open(output_path, "w") as f:
        json.dump(results, f, indent=2)
    
    logger.info(f"\nResults saved to {output_path}")
    
    return True

async def main():
    """Main function"""
    logger.info("Starting token analysis...")
    success = await analyze_tokens()
    logger.info(f"Token analysis {'succeeded' if success else 'failed'}")

if __name__ == "__main__":
    asyncio.run(main())
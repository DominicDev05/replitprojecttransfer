#!/usr/bin/env python3
"""
Test Helius API V1 Integration

This script tests the improved Helius API v1 integration to make sure
it can successfully discover tokens.
"""

import asyncio
import logging
import os
import json
from datetime import datetime
from typing import List, Dict, Any

from alt_data_sources import AlternativeDataSources

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('test_helius_v1')

async def test_helius_v1():
    """Test the Helius v1 API integration"""
    alt_sources = AlternativeDataSources()
    
    try:
        # First test token discovery via the tokens endpoint
        logger.info("Testing Helius v1 /tokens endpoint...")
        tokens = await alt_sources.fetch_from_helius(limit=100)
        
        if tokens:
            logger.info(f"✅ Successfully retrieved {len(tokens)} tokens from Helius v1 API")
            # Print first 3 tokens as sample
            for i, token in enumerate(tokens[:3]):
                logger.info(f"Token {i+1}: {json.dumps(token)}")
        else:
            logger.error("❌ Failed to retrieve tokens from Helius v1 API")
        
        # Test token activities
        logger.info("\nTesting Helius v1 token-events endpoint...")
        activities = await alt_sources.fetch_token_activities()
        
        if activities:
            logger.info(f"✅ Successfully retrieved {len(activities)} token activities from Helius v1 API")
            # Print first activity as sample (limited to prevent log spam)
            logger.info(f"Sample activity: {json.dumps(activities[0])[:200]}...")
        else:
            logger.error("❌ Failed to retrieve token activities from Helius v1 API")
            
        # Finally, test keyword extraction from all sources
        logger.info("\nTesting keyword extraction from alternative sources...")
        keywords = await alt_sources.get_alternative_keywords()
        
        if keywords:
            logger.info(f"✅ Successfully extracted {len(keywords)} keywords from alternative sources")
            # Print sample keywords
            logger.info(f"Sample keywords: {', '.join(keywords[:20])}")
        else:
            logger.error("❌ Failed to extract keywords from alternative sources")
    
    except Exception as e:
        logger.error(f"Error during testing: {str(e)}", exc_info=True)
    
    finally:
        # Clean up
        await alt_sources.close()
        
    return True
            
async def main():
    """Main function"""
    logger.info("Starting Helius v1 API integration test")
    
    start_time = datetime.now()
    await test_helius_v1()
    end_time = datetime.now()
    
    duration = (end_time - start_time).total_seconds()
    logger.info(f"Test completed in {duration:.2f} seconds")

if __name__ == "__main__":
    asyncio.run(main())
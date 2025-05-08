"""
Test Helius API V0 Integration

This script tests the improved Helius API v0 integration to make sure
it can successfully discover tokens.
"""

import asyncio
import logging
import json
from alt_data_sources import AlternativeDataSources

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('test_helius_v0.log')
    ]
)
logger = logging.getLogger('test_helius_v0')

async def test_helius_v0():
    """Test the Helius v0 API integration"""
    logger.info("Testing Helius V0 API integration")
    
    # Create alternative data sources
    alt_sources = AlternativeDataSources()
    
    try:
        # Test fetching token metadata
        tokens = await alt_sources.fetch_from_helius()
        logger.info(f"Fetched {len(tokens)} tokens from Helius token metadata endpoint")
        
        # Print first few tokens
        if tokens:
            for i, token in enumerate(tokens[:5]):
                logger.info(f"Token {i+1}: {json.dumps(token)}")
        
        # Test fetching token activities
        activities = await alt_sources.fetch_token_activities()
        logger.info(f"Fetched {len(activities)} token activities from Helius")
        
        # Test generating keywords
        keywords = await alt_sources.get_alternative_keywords()
        logger.info(f"Generated {len(keywords)} keywords from alternative sources")
        logger.info(f"Sample keywords: {', '.join(keywords[:20])}")
        
        # Clean up resources
        await alt_sources.close()
        
    except Exception as e:
        logger.error(f"Error testing Helius V0 API: {str(e)}")
        raise

async def main():
    """Main function"""
    await test_helius_v0()

if __name__ == "__main__":
    asyncio.run(main())
"""
Test Alternative Data Sources for Token Discovery

This script tests the alternate data sources for token discovery
to verify that they are working as expected.
"""

import asyncio
import json
import logging
from typing import List, Dict, Any

from alt_data_sources import AlternativeDataSources

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('__main__')


async def test_alternative_sources():
    """Test alternative data sources"""
    logger.info("Testing alternative data sources")
    
    alt_sources = AlternativeDataSources()
    
    try:
        # Test Jupiter API
        logger.info("Testing Jupiter API")
        jupiter_data = await alt_sources.fetch_from_jupiter()
        if jupiter_data:
            logger.info(f"Successfully retrieved {len(jupiter_data)} tokens from Jupiter")
            # Sample the first few tokens
            for i, token in enumerate(jupiter_data[:5]):
                logger.info(f"Jupiter Token {i+1}: {token.get('name')} ({token.get('symbol')})")
        else:
            logger.warning("Failed to retrieve tokens from Jupiter")
        
        # Extract Jupiter keywords
        if jupiter_data:
            jupiter_keywords = alt_sources.extract_token_keywords(jupiter_data, 'jupiter')
            logger.info(f"Extracted {len(jupiter_keywords)} keywords from Jupiter")
            logger.info(f"Sample Jupiter keywords: {jupiter_keywords[:10]}")
        
        # Test Helius API
        logger.info("\nTesting Helius API")
        helius_data = await alt_sources.fetch_from_helius(limit=20)
        if helius_data:
            logger.info(f"Successfully retrieved {len(helius_data)} token activities from Helius")
            # Count token transfers
            token_transfers = sum(1 for item in helius_data if 'tokenTransfers' in item)
            logger.info(f"Found {token_transfers} items with token transfers")
        else:
            logger.warning("Failed to retrieve data from Helius")
        
        # Test Helius alternative endpoint
        logger.info("\nTesting Helius alternative endpoint")
        helius_txns = await alt_sources.fetch_token_activities()
        if helius_txns:
            logger.info(f"Successfully retrieved {len(helius_txns)} transactions from Helius")
        else:
            logger.warning("Failed to retrieve transactions from Helius")
            
        # Test the combined alternative keywords
        logger.info("\nTesting combined alternative keywords")
        all_keywords = await alt_sources.get_alternative_keywords()
        logger.info(f"Retrieved {len(all_keywords)} keywords from all alternative sources")
        
        if all_keywords:
            # Display sample keywords
            logger.info("Sample keywords:")
            for i, keyword in enumerate(all_keywords[:15]):
                logger.info(f"Keyword {i+1}: {keyword}")
            
            # Save to file for review
            with open('alt_keywords.json', 'w') as f:
                json.dump(all_keywords, f, indent=2)
            logger.info("Saved keywords to alt_keywords.json")
            
            # Success if we have keywords
            logger.info("\n✅ TEST SUCCESSFUL: Alternative data sources are working")
            return True
        else:
            logger.error("\n❌ TEST FAILED: No keywords retrieved from alternative sources")
            return False
            
    except Exception as e:
        logger.error(f"Error testing alternative sources: {str(e)}")
        return False
    finally:
        await alt_sources.close()


async def main():
    """Main function to run tests"""
    success = await test_alternative_sources()
    logger.info(f"Alternative source testing {'succeeded' if success else 'failed'}")
    

if __name__ == "__main__":
    asyncio.run(main())
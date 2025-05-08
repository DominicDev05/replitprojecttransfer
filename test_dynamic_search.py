"""
Test Dynamic Search Term Generator

This script tests the dynamic search term generator to ensure it correctly
identifies trending keywords from current market activity.
"""

import json
import asyncio
import logging
from dynamic_search_terms import DynamicSearchTermGenerator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('dynamic_search_test.log')
    ]
)
logger = logging.getLogger(__name__)

async def test_dynamic_search():
    """Test the dynamic search term generator"""
    generator = DynamicSearchTermGenerator()
    
    try:
        logger.info("Testing dynamic search term generation...")
        
        # Get search terms
        search_terms = await generator.get_search_terms(limit=50)
        
        logger.info(f"Generated {len(search_terms)} search terms")
        
        # Log the terms
        for i, term in enumerate(search_terms):
            logger.info(f"Term {i+1}: {term}")
        
        # Save to file for review
        with open('dynamic_search_results.json', 'w') as f:
            json.dump({
                'timestamp': generator.last_update_time.isoformat() if generator.last_update_time else None,
                'search_terms': search_terms
            }, f, indent=2)
        
        logger.info("Test completed successfully")
    except Exception as e:
        logger.error(f"Error during test: {e}")
    finally:
        await generator.close()

if __name__ == "__main__":
    asyncio.run(test_dynamic_search())
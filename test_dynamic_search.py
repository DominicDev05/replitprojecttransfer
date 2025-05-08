"""
Test Dynamic Search Term Generator

This script tests the dynamic search term generator to ensure it correctly
identifies trending keywords from current market activity.
"""

import json
import asyncio
import logging
import time
from datetime import datetime
from dynamic_search_terms import DynamicSearchTermGenerator

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,  # Set to DEBUG for more detailed logs
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('dynamic_search_test.log')
    ]
)
logger = logging.getLogger(__name__)

async def test_trending_token_fetch():
    """Test specifically the trending token fetching functionality"""
    generator = DynamicSearchTermGenerator()
    
    try:
        logger.info("=== TESTING TRENDING TOKEN FETCH ===")
        
        # Test DexScreener trending
        logger.info("Fetching trending tokens from DexScreener...")
        dexscreener_pairs = await generator.fetch_dexscreener_trending()
        logger.info(f"DexScreener returned {len(dexscreener_pairs)} trending pairs")
        
        if dexscreener_pairs:
            sample_pairs = dexscreener_pairs[:3]
            logger.info("Sample DexScreener pairs:")
            for i, pair in enumerate(sample_pairs):
                logger.info(f"Pair {i+1}: {pair.get('baseToken', {}).get('name')} / {pair.get('baseToken', {}).get('symbol')}")
        
        # Test BirdEye trending
        logger.info("Fetching trending tokens from BirdEye...")
        birdeye_pairs = await generator.fetch_birdeye_trending()
        logger.info(f"BirdEye returned {len(birdeye_pairs)} trending pairs")
        
        if birdeye_pairs:
            sample_pairs = birdeye_pairs[:3]
            logger.info("Sample BirdEye pairs:")
            for i, pair in enumerate(sample_pairs):
                logger.info(f"Pair {i+1}: {pair.get('name')} / {pair.get('symbol')}")
        
        # Test keyword extraction
        logger.info("Testing keyword extraction...")
        all_keywords = []
        
        for pair in dexscreener_pairs:
            keywords = generator.extract_keywords_from_token(pair)
            all_keywords.extend(keywords)
            
        for pair in birdeye_pairs:
            keywords = generator.extract_keywords_from_token(pair)
            all_keywords.extend(keywords)
            
        logger.info(f"Extracted {len(all_keywords)} keywords in total")
        if all_keywords:
            logger.info(f"Sample keywords: {all_keywords[:20]}")
        
        return {
            "dexscreener_count": len(dexscreener_pairs),
            "birdeye_count": len(birdeye_pairs),
            "keyword_count": len(all_keywords)
        }
    except Exception as e:
        logger.error(f"Error testing trending token fetch: {e}")
        return {
            "dexscreener_count": 0,
            "birdeye_count": 0,
            "keyword_count": 0,
            "error": str(e)
        }
    finally:
        await generator.close()

async def test_dynamic_search():
    """Test the dynamic search term generator"""
    generator = DynamicSearchTermGenerator()
    start_time = time.time()
    
    try:
        logger.info("=== TESTING DYNAMIC SEARCH TERM GENERATION ===")
        
        # Force regeneration by invalidating cache
        generator.last_update_time = None
        
        # Get search terms
        search_terms = await generator.get_search_terms(limit=50)
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        logger.info(f"Generated {len(search_terms)} search terms in {execution_time:.2f} seconds")
        
        # Analyze term quality
        logger.info("Analyzing search term quality:")
        term_lengths = [len(term) for term in search_terms]
        avg_length = sum(term_lengths) / len(term_lengths) if term_lengths else 0
        logger.info(f"- Average term length: {avg_length:.2f} characters")
        logger.info(f"- Shortest term: {min(term_lengths)} characters")
        logger.info(f"- Longest term: {max(term_lengths)} characters")
        
        # Log the terms
        logger.info("Generated search terms:")
        for i, term in enumerate(search_terms):
            logger.info(f"Term {i+1}: {term}")
        
        # Estimate tokens we could discover
        # Assuming we're using 15 search terms per discovery run
        discovery_runs_per_hour = 12  # One run every 5 minutes
        tokens_per_run = 3  # Conservative estimate
        estimated_tokens_per_hour = discovery_runs_per_hour * tokens_per_run
        
        logger.info(f"Estimated token discovery rate: {estimated_tokens_per_hour} tokens per hour")
        logger.info(f"Estimated token discovery rate: {estimated_tokens_per_hour * 24} tokens per day")
        
        # Save to file for review
        with open('dynamic_search_results.json', 'w') as f:
            json.dump({
                'timestamp': datetime.now().isoformat(),
                'execution_time_seconds': execution_time,
                'search_terms': search_terms,
                'stats': {
                    'average_term_length': avg_length,
                    'estimated_tokens_per_hour': estimated_tokens_per_hour
                }
            }, f, indent=2)
        
        logger.info("Test completed successfully")
        return {
            "success": True,
            "term_count": len(search_terms),
            "terms": search_terms,
            "execution_time": execution_time,
            "estimated_tokens_per_hour": estimated_tokens_per_hour
        }
    except Exception as e:
        logger.error(f"Error during test: {e}")
        return {
            "success": False,
            "error": str(e)
        }
    finally:
        await generator.close()

async def main():
    """Run all tests"""
    logger.info("Starting comprehensive dynamic search term tests")
    
    # First test trending token fetching
    trending_results = await test_trending_token_fetch()
    
    # Then test the full generator
    generator_results = await test_dynamic_search()
    
    # Compile full report
    report = {
        "timestamp": datetime.now().isoformat(),
        "trending_fetch_results": trending_results,
        "generator_results": generator_results
    }
    
    # Save complete report
    with open('dynamic_search_full_report.json', 'w') as f:
        json.dump(report, f, indent=2)
    
    logger.info("All tests completed")
    
    # Return success or failure
    if generator_results.get("success", False):
        logger.info("TEST SUCCESSFUL: Dynamic search term generator is working properly")
    else:
        logger.error("TEST FAILED: Dynamic search term generator encountered errors")

if __name__ == "__main__":
    asyncio.run(main())
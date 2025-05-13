#!/usr/bin/env python3
"""
Test Dynamic Keyword Generator

This script tests the dynamic keyword generator by generating
a set of keywords and printing them.
"""

import asyncio
import logging
import sys
from dynamic_keyword_generator import DynamicKeywordGenerator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("keyword_test")

async def main():
    # Initialize generator
    generator = DynamicKeywordGenerator()
    
    # Generate and print 20 keywords
    print("\n=== Generating 20 keywords ===\n")
    for i in range(20):
        keyword = generator.generate_new_keyword()
        print(f"Keyword {i+1}: {keyword}")
    
    # Print active keywords
    print("\n=== Active Keywords ===\n")
    active_keywords = generator.get_active_keywords()
    print(f"Total active keywords: {len(active_keywords)}")
    print(f"Sample keywords: {active_keywords[:10]}")
    
    # Print trending topics
    print("\n=== Trending Topics ===\n")
    print(f"Total trending topics: {len(generator.viral_topics)}")
    print(f"Sample trending topics: {generator.viral_topics[:10]}")
    
    # Test 24-hour cooldown
    print("\n=== Testing 24-hour Cooldown ===\n")
    print(f"Used keywords with timestamps: {generator.used_keywords}")
    
    # Try to add a keyword that's already used
    if generator.used_keywords:
        test_keyword = next(iter(generator.used_keywords.keys()))
        print(f"Trying to add already used keyword '{test_keyword}'...")
        result = generator.add_keyword(test_keyword)
        print(f"Result: {'Added' if result else 'Rejected (as expected)'}")

if __name__ == "__main__":
    asyncio.run(main())
#!/usr/bin/env python3
"""
Test script to fetch dynamic search terms
"""

import asyncio
from dynamic_search_terms import DynamicSearchTermGenerator

async def main():
    generator = DynamicSearchTermGenerator()
    try:
        print("Fetching current trending search terms...")
        terms = await generator.get_search_terms(limit=20)
        
        print("\nCurrent Trending Search Terms:")
        for i, term in enumerate(terms[:20]):
            print(f"{i+1}. {term}")
            
    finally:
        await generator.close()

if __name__ == "__main__":
    asyncio.run(main())
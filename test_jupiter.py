#!/usr/bin/env python3
"""
Test Jupiter Processor

This script tests the Jupiter processor to ensure it can fetch and parse token data correctly.
"""

import asyncio
from streaming_jupiter_processor import StreamingJupiterProcessor

async def test_jupiter():
    """Test the Jupiter processor"""
    processor = StreamingJupiterProcessor()
    
    # Ensure session
    await processor.ensure_session()
    
    try:
        # Fetch token list
        print("Fetching Jupiter token list...")
        success = await processor._fetch_token_list(force_refresh=True)
        print(f"Token list fetch success: {success}")
        
        if success:
            # Read the first few tokens
            print("Parsing tokens...")
            tokens = await processor.get_new_tokens(max_age_hours=48)
            print(f"Found {len(tokens)} tokens")
    finally:
        # Close session
        await processor.close()

if __name__ == "__main__":
    asyncio.run(test_jupiter())
#!/usr/bin/env python3
"""
Test the self-healing API integration
"""

import asyncio
import json
from self_healing_api_integration import api_integration

async def main():
    """Test the self-healing API integration"""
    print("Testing self-healing API integration...")
    
    # Initialize the API integration
    await api_integration.ensure_initialization()
    
    try:
        # Test getting token price
        print("\nTesting token price lookup...")
        token_address = "So11111111111111111111111111111111111111112"  # SOL
        price = await api_integration.get_token_price(token_address)
        print(f"  SOL price: ${price if price is not None else 'Not available'}")
        
        # Test finding new tokens
        print("\nFinding new tokens...")
        new_tokens = await api_integration.find_new_tokens(48, ["sol", "meme"])
        print(f"  Found {len(new_tokens)} new tokens")
        
        # Show the first few tokens
        for i, token in enumerate(new_tokens[:3]):
            print(f"\nToken {i+1}:")
            print(json.dumps(token, indent=2))
    
    finally:
        # Close the API integration
        await api_integration.close()

if __name__ == "__main__":
    asyncio.run(main())
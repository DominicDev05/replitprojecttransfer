#!/usr/bin/env python3
"""
Test security verification with live tokens to see if GoPlus API works
"""

import asyncio
import logging
from fixed_security_verification import verify_token_security

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_live_security():
    """Test security verification with live tokens"""
    
    print("🔍 TESTING LIVE SECURITY VERIFICATION")
    print("=" * 50)
    print()
    
    # Test with some known legitimate tokens
    test_tokens = [
        # SOL token (should be safe)
        ("SOL", "So11111111111111111111111111111111111111112"),
        # USDC (should be safe)
        ("USDC", "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"),
        # A recent memecoin that should have GoPlus data
        ("Test Token", "Azhgdd4TNKZJc1umNKLnbBYRhD5ortL9wyoNnMvcqDan")  # Kamino Finance from logs
    ]
    
    for token_name, token_address in test_tokens:
        print(f"Testing {token_name}: {token_address[:8]}...")
        
        try:
            is_safe, security_details = await verify_token_security(token_address)
            
            print(f"  ✅ Result for {token_name}:")
            print(f"     Is Safe: {is_safe}")
            print(f"     Security Score: {security_details.get('security_score', 'N/A')}/10")
            print(f"     Risk Factors: {security_details.get('risk_factors', [])}")
            print(f"     GoPlus Response: {security_details.get('goplus_response_status', 'N/A')}")
            print()
            
        except Exception as e:
            print(f"  ❌ Error testing {token_name}: {e}")
            print()

if __name__ == "__main__":
    asyncio.run(test_live_security())
"""
Test Security Verification Module

This script is a standalone test for the security verification module.
It verifies a set of test tokens for security issues, with focus on the mint function.
"""

import asyncio
import logging
import os
import json
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("security_test")

# Import the security verification module
from security_verification import verify_token_security

# Test token addresses (Solana tokens)
TEST_TOKENS = [
    {
        "address": "So11111111111111111111111111111111111111112",  # Wrapped SOL
        "name": "Wrapped SOL",
        "symbol": "wSOL"
    },
    {
        "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
        "name": "USD Coin",
        "symbol": "USDC"
    },
    {
        "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # Bonk
        "name": "Bonk",
        "symbol": "BONK"
    },
    {
        "address": "TestBadToken123456789",  # Fake token for testing failure
        "name": "Test Bad Token",
        "symbol": "TBT"
    }
]

async def test_security_verification():
    """Test the security verification module with sample tokens"""
    print("\n====================================")
    print("SECURITY VERIFICATION TEST")
    print("====================================")
    print(f"Testing {len(TEST_TOKENS)} tokens...")
    print("Main check: Is mint function disabled?")
    print("====================================\n")
    
    # Create directories for results
    os.makedirs("data", exist_ok=True)
    os.makedirs("test_results", exist_ok=True)
    
    results = {}
    
    for token in TEST_TOKENS:
        address = token["address"]
        print(f"\nVerifying token: {token['name']} ({token['symbol']})")
        print(f"Address: {address}")
        
        try:
            # Run security verification
            result = await verify_token_security(address)
            
            # Store result
            results[address] = {
                "name": token["name"],
                "symbol": token["symbol"],
                "verification_result": result
            }
            
            # Print summary
            print(f"  Verification result: {'PASSED' if result['passed'] else 'FAILED'}")
            print(f"  Safety score: {result['safety_score']}")
            print(f"  Mint disabled: {'Yes' if result['mint_disabled'] else 'No'}")
            print(f"  Liquidity locked: {'Yes' if result['liquidity_locked'] else 'No'}")
            
            if result["issues"]:
                print("  Issues detected:")
                for issue in result["issues"]:
                    print(f"    - {issue}")
            
            print(f"  Verification time: {result['elapsed_seconds']:.2f}s")
            
        except Exception as e:
            logger.error(f"Error verifying token {address}: {str(e)}", exc_info=True)
            print(f"  Error: {str(e)}")
            results[address] = {
                "name": token["name"],
                "symbol": token["symbol"],
                "error": str(e)
            }
    
    # Save results to file
    try:
        with open("test_results/security_verification_test.json", "w") as f:
            json.dump(results, f, indent=2)
        print("\nResults saved to test_results/security_verification_test.json")
    except Exception as e:
        logger.error(f"Error saving results: {str(e)}")
        print(f"\nError saving results: {str(e)}")
    
    # Print summary
    print("\n====================================")
    print("TEST SUMMARY")
    print("====================================")
    
    passed = sum(1 for addr, res in results.items() 
                if "verification_result" in res and res["verification_result"]["passed"])
    failed = sum(1 for addr, res in results.items() 
                if "verification_result" in res and not res["verification_result"]["passed"])
    errors = sum(1 for addr, res in results.items() if "error" in res)
    
    print(f"Total tokens tested: {len(TEST_TOKENS)}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Errors: {errors}")
    print("====================================")
    
    # Check mint disabled status
    mint_disabled_count = sum(1 for addr, res in results.items() 
                     if "verification_result" in res and res["verification_result"]["mint_disabled"])
    
    print(f"\nMint function disabled in {mint_disabled_count}/{len(TEST_TOKENS)} tokens")
    
    if mint_disabled_count < len(TEST_TOKENS):
        print("\nTokens with mint function ENABLED (risk of supply manipulation):")
        for addr, res in results.items():
            if "verification_result" in res and not res["verification_result"]["mint_disabled"]:
                print(f"  - {res['name']} ({res['symbol']})")
    
    print("\nTest completed.")

if __name__ == "__main__":
    asyncio.run(test_security_verification())
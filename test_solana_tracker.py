#!/usr/bin/env python3
"""
Test script for Solana Tracker integration with FATGIRLS token verification
"""

import asyncio
import os
import json
from solana_tracker_client import SolanaTrackerClient

async def test_fatgirls_verification():
    """Test verification of FATGIRLS token using Solana Tracker"""
    # Set up client
    client = SolanaTrackerClient()
    
    try:
        # FATGIRLS token address from the logs
        fatgirls_address = "71QXMcNExFJMvGZ88dF5Q6v5f4c36BsdvTrun61mpump"
        
        # Test both direct security verification
        print(f"\n--- Testing security verification for FATGIRLS token ---")
        print(f"Token address: {fatgirls_address}")
        
        # Verify token security
        is_safe, details = await client.verify_token_safety(fatgirls_address)
        
        # Print results
        print(f"\nVerification Results:")
        print(f"Is token safe: {is_safe}")
        
        if details and "security_info" in details:
            security_info = details.get("security_info", {})
            risk_score = security_info.get("risk_score", "N/A")
            print(f"Risk score: {risk_score}")
            
            # Print detailed information
            print("\nDetailed Security Information:")
            for key, value in security_info.items():
                if isinstance(value, dict):
                    print(f"{key}:")
                    for sub_key, sub_value in value.items():
                        print(f"  {sub_key}: {sub_value}")
                else:
                    print(f"{key}: {value}")
        else:
            print("No detailed security information available")
            
        # Get additional token information if available
        print("\n--- Retrieving additional token information ---")
        token_data = await client.get_token_data(fatgirls_address)
        
        if token_data:
            print("\nToken Data:")
            print(json.dumps(token_data, indent=2))
        else:
            print("Failed to retrieve token data")
        
        # Get token holders
        print("\n--- Retrieving token holders ---")
        holders = await client.get_token_holders(fatgirls_address)
        
        if holders:
            print(f"\nTop 5 holders:")
            for i, holder in enumerate(holders[:5]):
                print(f"{i+1}. Address: {holder.get('address', 'N/A')}, Percentage: {holder.get('percentage', 'N/A')}%")
        else:
            print("Failed to retrieve token holders")
            
    finally:
        # Close session
        await client.close()
        print("\nClient session closed")

if __name__ == "__main__":
    asyncio.run(test_fatgirls_verification())
import os
import aiohttp
import asyncio
import json

"""
BirdEye API Endpoint Tester

This script tests multiple BirdEye API endpoints to find one that works consistently.
"""

async def test_birdeye_endpoints():
    BIRDEYE_API_KEY = os.environ.get('BIRDEYE_API_KEY')
    if not BIRDEYE_API_KEY:
        print("Error: BIRDEYE_API_KEY environment variable is not set")
        return
    
    # Test token address (Solana)
    test_token = "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU" # SAMO
    
    # List of endpoints to test - trying v3 API endpoints
    endpoints = [
        # V3 API endpoints - newest versions
        {
            "name": "V3 API - Token List",
            "url": "https://public-api.birdeye.so/v3/tokens?chain=solana",
        },
        {
            "name": "V3 API - Token Details",
            "url": f"https://public-api.birdeye.so/v3/token?chain=solana&address={test_token}",
        },
        {
            "name": "V3 API - Token Security",
            "url": f"https://public-api.birdeye.so/v3/token/security?chain=solana&address={test_token}",
        },
        {
            "name": "V3 API - Token Metadata",
            "url": f"https://public-api.birdeye.so/v3/token/metadata?chain=solana&address={test_token}",
        },
        {
            "name": "V3 API - New Tokens",
            "url": "https://public-api.birdeye.so/v3/tokens/newest?chain=solana",
        },
        {
            "name": "V3 API - Top Tokens",
            "url": "https://public-api.birdeye.so/v3/tokens/top?chain=solana",
        },
        {
            "name": "V3 API - Search",
            "url": "https://public-api.birdeye.so/v3/search?chain=solana&q=SAMO",
        },
        # Same V3 API but at the api.birdeye.so domain
        {
            "name": "V3 API (alt) - Token Details",
            "url": f"https://api.birdeye.so/v3/token?chain=solana&address={test_token}",
        },
        {
            "name": "V3 API (alt) - Token Security",
            "url": f"https://api.birdeye.so/v3/token/security?chain=solana&address={test_token}",
        },
        # Different URL formats
        {
            "name": "Direct URL format",
            "url": f"https://public-api.birdeye.so/token/{test_token}?chain=solana",
        },
        {
            "name": "CDN URL format",
            "url": f"https://cdn.birdeye.so/api/token?address={test_token}&chain=solana",
        },
        # One last attempt with completely different domain
        {
            "name": "App API - Token Details",
            "url": f"https://app.birdeye.so/api/v1/token?address={test_token}&chain=solana",
        }
    ]
    
    # Headers for API requests
    headers = {
        'X-API-KEY': BIRDEYE_API_KEY,
        'Accept': 'application/json'
    }
    
    # Test each endpoint
    async with aiohttp.ClientSession() as session:
        for endpoint in endpoints:
            try:
                print(f"\nTesting {endpoint['name']}...")
                print(f"URL: {endpoint['url']}")
                
                async with session.get(endpoint['url'], headers=headers, timeout=10) as response:
                    status = response.status
                    print(f"Status: {status}")
                    
                    if status == 200:
                        result = await response.json()
                        print("Response: SUCCESS")
                        print(f"Has data? {'Yes' if 'data' in result else 'No'}")
                        if 'data' in result:
                            sample_data = json.dumps(result['data'], indent=2)[:200] + "..."
                            print(f"Sample data: {sample_data}")
                    else:
                        text = await response.text()
                        print(f"Error response: {text[:100]}...")
            except Exception as e:
                print(f"Error testing endpoint: {str(e)}")

if __name__ == "__main__":
    asyncio.run(test_birdeye_endpoints())
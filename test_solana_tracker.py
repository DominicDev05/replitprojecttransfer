#!/usr/bin/env python3
"""
Test script for Solana Tracker API authentication
This script will help us determine the exact authentication method needed
"""

import os
import asyncio
import aiohttp
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("test_solana_tracker")

async def test_authentication_methods():
    """Test various authentication methods for Solana Tracker API"""
    api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    
    if not api_key:
        logger.error("SOLANA_TRACKER_API_KEY environment variable not set")
        return
    
    # Test URLs
    base_urls = [
        "https://data.solanatracker.io/api",
        "https://data.solanatracker.io",
        "https://api.solanatracker.io"
    ]
    
    # Test endpoints
    endpoints = [
        "v1/tokens/EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC token
    ]
    
    # Test authentication methods
    auth_methods = [
        # Headers
        {"method": "header", "name": "apiKey", "value": api_key},
        {"method": "header", "name": "x-api-key", "value": api_key},
        {"method": "header", "name": "X-API-KEY", "value": api_key},
        {"method": "header", "name": "Authorization", "value": f"Bearer {api_key}"},
        {"method": "header", "name": "Authorization", "value": api_key},
        # Query params
        {"method": "param", "name": "apiKey", "value": api_key},
        {"method": "param", "name": "api_key", "value": api_key},
        {"method": "param", "name": "key", "value": api_key},
    ]
    
    async with aiohttp.ClientSession() as session:
        for base_url in base_urls:
            logger.info(f"Testing base URL: {base_url}")
            
            for endpoint in endpoints:
                logger.info(f"Testing endpoint: {endpoint}")
                
                for auth in auth_methods:
                    auth_type = auth["method"]
                    auth_name = auth["name"]
                    auth_value = auth["value"]
                    
                    url = f"{base_url}/{endpoint}"
                    
                    try:
                        if auth_type == "header":
                            headers = {auth_name: auth_value}
                            logger.info(f"Trying with header: {auth_name}")
                            async with session.get(url, headers=headers, timeout=10) as response:
                                status = response.status
                                content = await response.text()
                                logger.info(f"Status: {status}, Response: {content[:100]}")
                                
                                if status == 200:
                                    logger.info("SUCCESS! Found working authentication method:")
                                    logger.info(f"Base URL: {base_url}")
                                    logger.info(f"Header: {auth_name}: {auth_value}")
                                    return
                        else:  # param
                            params = {auth_name: auth_value}
                            logger.info(f"Trying with query param: {auth_name}")
                            async with session.get(url, params=params, timeout=10) as response:
                                status = response.status
                                content = await response.text()
                                logger.info(f"Status: {status}, Response: {content[:100]}")
                                
                                if status == 200:
                                    logger.info("SUCCESS! Found working authentication method:")
                                    logger.info(f"Base URL: {base_url}")
                                    logger.info(f"Query param: {auth_name}={auth_value}")
                                    return
                    except Exception as e:
                        logger.error(f"Error testing {auth_type} {auth_name}: {e}")

async def main():
    """Run all tests"""
    logger.info("Starting Solana Tracker API authentication tests")
    await test_authentication_methods()
    logger.info("Tests completed")

if __name__ == "__main__":
    asyncio.run(main())
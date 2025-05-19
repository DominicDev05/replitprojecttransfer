"""
Update BirdEye API Configuration

This script updates the BirdEye API key and tests the connection.
"""

import os
import json
import asyncio
import logging
import time
import aiohttp
from typing import Dict, Any, Optional, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("birdeye_api_update")

# BirdEye API endpoints to test
BIRDEYE_ENDPOINTS = [
    "https://public-api.birdeye.so/v2/defi/trending?chain=solana",
    "https://api.birdeye.so/v1/trending",
    "https://api.birdeye.so/defi/marketplace?sort_by=v24hUSD&sort_type=desc&offset=0&limit=50"
]

# New API key
NEW_API_KEY = "45b3777320fe43f3b8def4c887d98efc"

async def test_birdeye_endpoint(session: aiohttp.ClientSession, endpoint: str) -> Dict[str, Any]:
    """
    Test a BirdEye API endpoint with the new API key.
    
    Args:
        session: Aiohttp session
        endpoint: API endpoint to test
        
    Returns:
        Test result
    """
    try:
        headers = {
            "X-API-KEY": NEW_API_KEY,
            "Accept": "application/json"
        }
        
        start_time = time.time()
        
        async with session.get(endpoint, headers=headers) as response:
            duration = time.time() - start_time
            
            if response.status == 200:
                content_type = response.headers.get('Content-Type', '')
                
                if 'application/json' in content_type:
                    data = await response.json()
                    return {
                        "endpoint": endpoint,
                        "status": "success",
                        "status_code": response.status,
                        "content_type": content_type,
                        "response_time": f"{duration:.2f}s",
                        "data_sample": str(data)[:200] + "..." if len(str(data)) > 200 else str(data)
                    }
                else:
                    return {
                        "endpoint": endpoint,
                        "status": "error",
                        "status_code": response.status,
                        "content_type": content_type,
                        "response_time": f"{duration:.2f}s",
                        "error": f"Unexpected content type: {content_type}"
                    }
            else:
                return {
                    "endpoint": endpoint,
                    "status": "error",
                    "status_code": response.status,
                    "response_time": f"{duration:.2f}s",
                    "error": f"Non-200 status code: {response.status}"
                }
                
    except Exception as e:
        return {
            "endpoint": endpoint,
            "status": "error",
            "error": f"Exception: {str(e)}"
        }

async def update_adaptive_birdeye_client():
    """Update the adaptive BirdEye client with the new API key."""
    try:
        # Check if adaptive_birdeye_client.py exists
        if not os.path.exists("adaptive_birdeye_client.py"):
            logger.error("adaptive_birdeye_client.py not found")
            return
        
        # Read the file
        with open("adaptive_birdeye_client.py", 'r') as f:
            content = f.read()
            
        # Update API key
        if "api_key=" in content or "api_key =" in content:
            # Find the line with the API key
            lines = content.split('\n')
            updated_lines = []
            
            for line in lines:
                if ('api_key=' in line or 'api_key =' in line) and not line.strip().startswith('#'):
                    # This is likely the API key line, update it
                    updated_line = line.split('=')[0] + f"= \"{NEW_API_KEY}\""
                    updated_lines.append(updated_line)
                else:
                    updated_lines.append(line)
                    
            # Update content
            updated_content = '\n'.join(updated_lines)
            
            # Write updated content
            with open("adaptive_birdeye_client.py", 'w') as f:
                f.write(updated_content)
                
            logger.info("Updated BirdEye API key in adaptive_birdeye_client.py")
            
        else:
            logger.warning("Could not find API key line in adaptive_birdeye_client.py")
            
    except Exception as e:
        logger.error(f"Error updating adaptive BirdEye client: {e}")

async def update_env_file():
    """Update the .env file with the new API key."""
    try:
        # Check if .env file exists
        if not os.path.exists(".env"):
            # Create .env file if it doesn't exist
            with open(".env", 'w') as f:
                f.write(f"BIRDEYE_API_KEY={NEW_API_KEY}\n")
                
            logger.info("Created .env file with BirdEye API key")
            return
            
        # Read .env file
        with open(".env", 'r') as f:
            lines = f.readlines()
            
        # Check if BIRDEYE_API_KEY exists in .env
        birdeye_key_exists = False
        updated_lines = []
        
        for line in lines:
            if line.startswith("BIRDEYE_API_KEY="):
                updated_lines.append(f"BIRDEYE_API_KEY={NEW_API_KEY}\n")
                birdeye_key_exists = True
            else:
                updated_lines.append(line)
                
        # If key doesn't exist, add it
        if not birdeye_key_exists:
            updated_lines.append(f"BIRDEYE_API_KEY={NEW_API_KEY}\n")
            
        # Write updated content
        with open(".env", 'w') as f:
            f.writelines(updated_lines)
            
        logger.info("Updated BirdEye API key in .env file")
        
    except Exception as e:
        logger.error(f"Error updating .env file: {e}")

async def main():
    """Main entry point."""
    try:
        logger.info("Testing BirdEye API with new key")
        
        # Test BirdEye API endpoints
        test_results = []
        
        async with aiohttp.ClientSession() as session:
            for endpoint in BIRDEYE_ENDPOINTS:
                result = await test_birdeye_endpoint(session, endpoint)
                test_results.append(result)
                
                if result["status"] == "success":
                    logger.info(f"Successfully tested endpoint: {endpoint}")
                else:
                    logger.warning(f"Failed to test endpoint: {endpoint}, error: {result.get('error', 'Unknown error')}")
                    
        # Update adaptive BirdEye client
        await update_adaptive_birdeye_client()
        
        # Update .env file
        await update_env_file()
        
        # Display test results
        success_count = sum(1 for result in test_results if result["status"] == "success")
        
        if success_count > 0:
            logger.info(f"Successfully tested {success_count}/{len(test_results)} endpoints")
            logger.info("BirdEye API key has been updated and tested successfully")
        else:
            logger.warning("Failed to test any endpoints with the new API key")
            
    except Exception as e:
        logger.error(f"Error in main: {e}")
        
if __name__ == "__main__":
    asyncio.run(main())
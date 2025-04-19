#!/usr/bin/env python3
"""
SolScan API Fix

This script aims to fix the SolScan API integration that's currently being blocked by Cloudflare.
"""

import os
import sys
import asyncio
import logging
import json
import time
import requests
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SolscanClient:
    """
    SolScan API client with enhanced anti-Cloudflare protection
    """
    
    def __init__(self):
        """Initialize the SolScan client"""
        # Get API key from environment
        self.api_key = os.environ.get("SOLSCAN_API_KEY")
        if not self.api_key:
            logger.warning("SOLSCAN_API_KEY not found in environment variables")
        
        # Base URLs
        self.base_url = "https://public-api.solscan.io/token/meta"
        
        # Default headers with custom User-Agent to mimic browser
        self.headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/100.0.4896.127 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9",
            "Origin": "https://solscan.io",
            "Referer": "https://solscan.io/",
            "Content-Type": "application/json"
        }
        
        # Add API key to headers if available
        if self.api_key:
            self.headers["token"] = self.api_key
            # V2 API authentication
            self.headers["Authorization"] = f"Bearer {self.api_key}"
    
    async def get_token_info(self, token_address: str) -> Optional[Dict]:
        """
        Get token information
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token info or None if not found
        """
        logger.info(f"Getting token info for {token_address} from SolScan...")
        
        # Try using Solscan V2 API format first
        v2_url = "https://api.solscan.io/v2/token/meta"
        v2_params = {"token": token_address}
        
        try:
            response = requests.get(
                v2_url,
                params=v2_params,
                headers=self.headers,
                timeout=10
            )
            
            logger.info(f"V2 API Response Status: {response.status_code}")
            if response.status_code == 200:
                result = response.json()
                logger.info(f"✅ Successfully got token info from Solscan V2 API: {token_address}")
                return result
            
            # If not 200, log the response for debugging
            try:
                error_data = response.json()
                logger.warning(f"Error response from V2 API: {error_data}")
            except:
                logger.warning(f"Non-JSON error response from V2 API: {response.text[:200]}")
        
        except Exception as e:
            logger.warning(f"Error with V2 API request: {e}")
        
        # Fall back to V1 API
        params = {"tokenAddress": token_address}
        
        try:
            response = requests.get(
                self.base_url,
                params=params,
                headers=self.headers,
                timeout=10
            )
            
            logger.info(f"V1 API Response Status: {response.status_code}")
            if response.status_code == 200:
                result = response.json()
                logger.info(f"✅ Successfully got token info from Solscan V1 API: {token_address}")
                return result
            
            # If not 200, log the response for debugging
            try:
                error_data = response.json()
                logger.warning(f"Error response from V1 API: {error_data}")
            except:
                logger.warning(f"Non-JSON error response from V1 API: {response.text[:200]}")
        
        except Exception as e:
            logger.warning(f"Error with V1 API request: {e}")
        
        logger.warning(f"❌ Failed to get token info from Solscan for: {token_address}")
        return None
    
    async def get_token_holders(self, token_address: str, limit: int = 10) -> Optional[List[Dict]]:
        """
        Get token holders
        
        Parameters:
        - token_address: Token address
        - limit: Maximum number of holders to return
        
        Returns:
        - List of token holders or None if not found
        """
        logger.info(f"Getting token holders for {token_address} from SolScan...")
        
        # Try V2 API format first
        v2_url = "https://api.solscan.io/v2/token/holders"
        v2_params = {"token": token_address, "limit": limit}
        
        try:
            response = requests.get(
                v2_url,
                params=v2_params,
                headers=self.headers,
                timeout=10
            )
            
            logger.info(f"V2 API Response Status: {response.status_code}")
            if response.status_code == 200:
                result = response.json()
                logger.info(f"✅ Successfully got token holders from Solscan V2 API: {token_address}")
                return result.get("data", [])
            
            # If not 200, log the response for debugging
            try:
                error_data = response.json()
                logger.warning(f"Error response from V2 API: {error_data}")
            except:
                logger.warning(f"Non-JSON error response from V2 API: {response.text[:200]}")
        
        except Exception as e:
            logger.warning(f"Error with V2 API request: {e}")
        
        # Fall back to V1 API
        v1_url = "https://public-api.solscan.io/token/holders"
        v1_params = {"tokenAddress": token_address, "limit": limit}
        
        try:
            response = requests.get(
                v1_url,
                params=v1_params,
                headers=self.headers,
                timeout=10
            )
            
            logger.info(f"V1 API Response Status: {response.status_code}")
            if response.status_code == 200:
                result = response.json()
                logger.info(f"✅ Successfully got token holders from Solscan V1 API: {token_address}")
                return result
            
            # If not 200, log the response for debugging
            try:
                error_data = response.json()
                logger.warning(f"Error response from V1 API: {error_data}")
            except:
                logger.warning(f"Non-JSON error response from V1 API: {response.text[:200]}")
        
        except Exception as e:
            logger.warning(f"Error with V1 API request: {e}")
        
        logger.warning(f"❌ Failed to get token holders from Solscan for: {token_address}")
        return None

async def test_solscan_api():
    """Test the improved SolScan API client"""
    client = SolscanClient()
    
    # Test with a well-known token
    token_address = "So11111111111111111111111111111111111111112"  # Wrapped SOL
    
    # Test token info
    logger.info("Testing token info...")
    info = await client.get_token_info(token_address)
    
    if info:
        logger.info("✅ Successfully got token info:")
        logger.info(f"  - Name: {info.get('name', info.get('symbol', 'Unknown'))}")
        logger.info(f"  - Symbol: {info.get('symbol', 'Unknown')}")
        logger.info(f"  - Decimals: {info.get('decimals', 'Unknown')}")
    else:
        logger.warning("❌ Failed to get token info")
    
    # Test token holders
    logger.info("\nTesting token holders...")
    holders = await client.get_token_holders(token_address, limit=3)
    
    if holders:
        logger.info(f"✅ Successfully got token holders ({len(holders)}):")
        for i, holder in enumerate(holders[:3]):
            address = holder.get('address', holder.get('owner', 'Unknown'))
            amount = holder.get('amount', holder.get('uiAmount', 'Unknown'))
            logger.info(f"  {i+1}. Address: {address[:10]}... Amount: {amount}")
    else:
        logger.warning("❌ Failed to get token holders")
    
    return info is not None or holders is not None

async def main():
    """Main function"""
    logger.info("Testing SolScan API with improved client...")
    success = await test_solscan_api()
    logger.info(f"SolScan API test {'succeeded' if success else 'failed'}")
    return success

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
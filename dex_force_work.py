#!/usr/bin/env python3
"""
DexScreener API Fixer

This module provides tools to fix and ensure DexScreener API is working
properly even when Cloudflare protection is active.
"""

import os
import sys
import json
import time
import asyncio
import random
import logging
import traceback
import aiohttp
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("dex_force.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("dex_force")

class DexScreenerFixer:
    """
    Utility to ensure DexScreener API works by rotating user agents,
    managing cookies, and simulating real browser behavior to bypass Cloudflare.
    """
    
    def __init__(self):
        """Initialize the DexScreener fixer"""
        self.session = None
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:123.0) Gecko/20100101 Firefox/123.0",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/120.0.0.0 Mobile/15E148 Safari/604.1",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
        ]
        self.api_base_url = "https://api.dexscreener.com/latest/dex"
        self.website_url = "https://dexscreener.com"
        self.cookies = {}
        self.failures = 0
        
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None:
            self.session = aiohttp.ClientSession()
            
    async def close(self) -> None:
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    def _get_random_user_agent(self) -> str:
        """Get a random user agent"""
        return random.choice(self.user_agents)
    
    async def _make_api_request(self, endpoint: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Make a request to the DexScreener API.
        
        Args:
            endpoint: API endpoint path
            
        Returns:
            Tuple of (success, data)
        """
        await self.ensure_session()
        
        url = f"{self.api_base_url}/{endpoint}"
        
        # Set browser-like headers
        headers = {
            "User-Agent": self._get_random_user_agent(),
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": self.website_url,
            "Origin": self.website_url,
            "Cache-Control": "no-cache",
            "Pragma": "no-cache"
        }
        
        try:
            async with self.session.get(url, headers=headers, cookies=self.cookies, timeout=10) as response:
                if response.status == 200:
                    # Update cookies
                    self.cookies.update(response.cookies)
                    
                    # Parse response
                    data = await response.json()
                    return True, data
                else:
                    logger.warning(f"API request failed with status {response.status}: {url}")
                    return False, None
        except Exception as e:
            logger.error(f"API request error: {e}")
            return False, None
    
    async def test_api(self) -> bool:
        """
        Test if the DexScreener API is working.
        
        Returns:
            True if working, False otherwise
        """
        success, data = await self._make_api_request("search?q=meme")
        
        if success and data and "pairs" in data:
            pairs = data.get("pairs", [])
            logger.info(f"API test successful, found {len(pairs)} pairs")
            return True
        else:
            logger.warning("API test failed")
            self.failures += 1
            return False
    
    async def _simulate_browser_visit(self) -> bool:
        """
        Simulate a real browser visit to possibly bypass Cloudflare.
        
        Returns:
            True if successful, False otherwise
        """
        await self.ensure_session()
        
        # Set browser-like headers
        headers = {
            "User-Agent": self._get_random_user_agent(),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
            "Cache-Control": "max-age=0"
        }
        
        try:
            async with self.session.get(self.website_url, headers=headers, timeout=15) as response:
                if response.status == 200:
                    # Store cookies for future requests
                    self.cookies.update(response.cookies)
                    
                    # Wait a moment to simulate reading the page
                    await asyncio.sleep(random.uniform(1.0, 3.0))
                    
                    logger.info("Successfully simulated browser visit")
                    return True
                else:
                    logger.warning(f"Browser simulation failed with status {response.status}")
                    return False
        except Exception as e:
            logger.error(f"Browser simulation error: {e}")
            return False
    
    async def _visit_popular_pair(self) -> bool:
        """
        Visit a popular token pair page to get cookies.
        
        Returns:
            True if successful, False otherwise
        """
        await self.ensure_session()
        
        # Popular token pairs that are likely to exist
        popular_pairs = [
            "solana/raydium/sol-usdc",
            "solana/orca/sol-usdc",
            "solana/raydium/wen-sol",
            "solana/raydium/bonk-sol"
        ]
        
        pair_url = f"{self.website_url}/{random.choice(popular_pairs)}"
        
        # Set browser-like headers
        headers = {
            "User-Agent": self._get_random_user_agent(),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": self.website_url,
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1"
        }
        
        try:
            async with self.session.get(pair_url, headers=headers, cookies=self.cookies, timeout=15) as response:
                if response.status == 200:
                    # Update cookies
                    self.cookies.update(response.cookies)
                    
                    # Wait a moment to simulate reading the page
                    await asyncio.sleep(random.uniform(2.0, 5.0))
                    
                    logger.info(f"Successfully visited popular pair: {pair_url}")
                    return True
                else:
                    logger.warning(f"Popular pair visit failed with status {response.status}: {pair_url}")
                    return False
        except Exception as e:
            logger.error(f"Popular pair visit error: {e}")
            return False
    
    async def _search_for_token(self) -> bool:
        """
        Search for a token to get search-specific cookies.
        
        Returns:
            True if successful, False otherwise
        """
        await self.ensure_session()
        
        # Popular search terms that are likely to return results
        search_terms = ["sol", "meme", "pepe", "bonk", "wen"]
        search_url = f"{self.website_url}/search?q={random.choice(search_terms)}"
        
        # Set browser-like headers
        headers = {
            "User-Agent": self._get_random_user_agent(),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": self.website_url,
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1"
        }
        
        try:
            async with self.session.get(search_url, headers=headers, cookies=self.cookies, timeout=15) as response:
                if response.status == 200:
                    # Update cookies
                    self.cookies.update(response.cookies)
                    
                    # Wait a moment to simulate reading the page
                    await asyncio.sleep(random.uniform(2.0, 4.0))
                    
                    logger.info(f"Successfully searched for token: {search_url}")
                    return True
                else:
                    logger.warning(f"Token search failed with status {response.status}: {search_url}")
                    return False
        except Exception as e:
            logger.error(f"Token search error: {e}")
            return False
    
    async def fix_dexscreener(self) -> bool:
        """
        Fix DexScreener API access by simulating real browser behavior.
        
        Returns:
            True if fixed, False otherwise
        """
        logger.info("Attempting to fix DexScreener API access...")
        
        # Close existing session
        await self.close()
        
        # Create a new session
        await self.ensure_session()
        
        # Clear cookies
        self.cookies = {}
        
        # Simulate browser visit
        browser_success = await self._simulate_browser_visit()
        
        # If failed, try again after a delay
        if not browser_success:
            await asyncio.sleep(random.uniform(2.0, 5.0))
            browser_success = await self._simulate_browser_visit()
        
        # Visit a popular pair
        pair_success = await self._visit_popular_pair()
        
        # Search for a token
        search_success = await self._search_for_token()
        
        # Test if API is working now
        working = await self.test_api()
        
        if working:
            logger.info("Successfully fixed DexScreener API access")
            self.failures = 0
            return True
        else:
            # If still not working, try fallback method using requests
            fallback = await self._fallback_fix()
            
            # Test one more time
            working = await self.test_api()
            
            if working:
                logger.info("Successfully fixed DexScreener API access using fallback method")
                self.failures = 0
                return True
            else:
                logger.warning("Failed to fix DexScreener API access")
                return False
    
    async def _fallback_fix(self) -> bool:
        """
        Fallback method to fix DexScreener API using the requests library.
        
        Returns:
            True if successful, False otherwise
        """
        logger.info("Trying fallback method with requests library...")
        
        try:
            # Set up a requests session
            session = requests.Session()
            
            # Set browser-like headers
            headers = {
                "User-Agent": self._get_random_user_agent(),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "Accept-Language": "en-US,en;q=0.9",
                "Accept-Encoding": "gzip, deflate, br",
                "Connection": "keep-alive",
                "Upgrade-Insecure-Requests": "1"
            }
            
            # Visit main site
            main_response = session.get(self.website_url, headers=headers, timeout=15)
            
            if main_response.status_code == 200:
                logger.info("Successfully visited main site with requests")
                
                # Update our aiohttp cookies from the requests session
                requests_cookies = session.cookies.get_dict()
                self.cookies.update(requests_cookies)
                
                # Wait a moment
                time.sleep(random.uniform(1.0, 3.0))
                
                # Visit a popular pair
                popular_pairs = [
                    "solana/raydium/sol-usdc",
                    "solana/orca/sol-usdc",
                    "solana/raydium/wen-sol"
                ]
                
                pair_url = f"{self.website_url}/{random.choice(popular_pairs)}"
                pair_response = session.get(pair_url, headers=headers, timeout=15)
                
                if pair_response.status_code == 200:
                    logger.info(f"Successfully visited popular pair with requests: {pair_url}")
                    
                    # Update our cookies again
                    requests_cookies = session.cookies.get_dict()
                    self.cookies.update(requests_cookies)
                    
                    # Wait a moment
                    time.sleep(random.uniform(2.0, 4.0))
                    
                    # Make an API request
                    api_url = f"{self.api_base_url}/search?q=meme"
                    api_headers = {
                        "User-Agent": self._get_random_user_agent(),
                        "Accept": "application/json",
                        "Accept-Language": "en-US,en;q=0.9",
                        "Referer": self.website_url,
                        "Origin": self.website_url
                    }
                    
                    api_response = session.get(api_url, headers=api_headers, timeout=10)
                    
                    if api_response.status_code == 200:
                        # Success! Let's update our cookies one more time
                        requests_cookies = session.cookies.get_dict()
                        self.cookies.update(requests_cookies)
                        
                        logger.info("Successfully made API request with requests library")
                        return True
            
            return False
                
        except Exception as e:
            logger.error(f"Fallback method error: {e}")
            return False

async def test_fixer():
    """Test the DexScreener fixer"""
    fixer = DexScreenerFixer()
    
    try:
        working = await fixer.test_api()
        
        if not working:
            logger.info("API not working, attempting to fix...")
            success = await fixer.fix_dexscreener()
            
            if success:
                logger.info("Successfully fixed DexScreener API")
            else:
                logger.error("Failed to fix DexScreener API")
        else:
            logger.info("DexScreener API is working properly")
            
    finally:
        await fixer.close()

if __name__ == "__main__":
    asyncio.run(test_fixer())
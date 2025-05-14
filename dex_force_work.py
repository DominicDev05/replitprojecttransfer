#!/usr/bin/env python3
"""
DexScreener Force Work Utility

This script ensures that DexScreener API is working properly by:
1. Implementing a more aggressive approach to bypass Cloudflare protection
2. Adding a retry mechanism with multiple fallback endpoints
3. Continuously testing and monitoring the DexScreener API
"""

import os
import time
import json
import asyncio
import logging
import aiohttp
import random
import sys
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("dex_force_work.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("dex_force_work")

# Constants
MAX_RETRIES = 10
SLEEP_BETWEEN_RETRIES = 5  # seconds
TEST_QUERIES = ["pepe", "solana", "meme", "doge", "cat", "ai"]

class DexScreenerFixer:
    """A utility to make sure DexScreener works"""
    
    def __init__(self):
        """Initialize the DexScreener fixer"""
        self.session = None
        self.last_success_time = 0
        self.is_running = False
        
        # List of possible base URLs to try
        self.base_urls = [
            "https://api.dexscreener.com/latest/dex",
            "https://api-eu.dexscreener.com/latest/dex",
            "https://api-us.dexscreener.com/latest/dex",
            "https://api-sg.dexscreener.com/latest/dex"
        ]
        
        # Current base URL index
        self.current_base_url_index = 0
        
        # List of test tokens to use (Solana tokens)
        self.test_tokens = [
            "So11111111111111111111111111111111111111112",  # SOL
            "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
            "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB"   # USDT
        ]
        
        # List of user agents to rotate
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
            "Mozilla/5.0 (iPad; CPU OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        ]
        
        # List of header combinations to try
        self.header_templates = [
            {
                "User-Agent": None,  # Will be filled with random user agent
                "Accept": "application/json",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://dexscreener.com/",
                "Origin": "https://dexscreener.com"
            },
            {
                "User-Agent": None,  # Will be filled with random user agent
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://dexscreener.com/solana",
                "Origin": "https://dexscreener.com",
                "sec-ch-ua": '"Not_A Brand";v="8", "Chromium";v="120"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"Windows"',
                "sec-fetch-dest": "empty",
                "sec-fetch-mode": "cors",
                "sec-fetch-site": "same-site"
            },
            {
                "User-Agent": None,  # Will be filled with random user agent
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "Accept-Language": "en-US,en;q=0.9",
                "Cache-Control": "max-age=0",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "none",
                "Sec-Fetch-User": "?1",
                "Upgrade-Insecure-Requests": "1"
            }
        ]
    
    def _get_current_base_url(self) -> str:
        """Get the current base URL"""
        return self.base_urls[self.current_base_url_index]
    
    def _rotate_base_url(self) -> None:
        """Rotate to the next base URL"""
        self.current_base_url_index = (self.current_base_url_index + 1) % len(self.base_urls)
        logger.info(f"Rotated to base URL: {self._get_current_base_url()}")
    
    def _get_random_user_agent(self) -> str:
        """Get a random user agent"""
        return random.choice(self.user_agents)
    
    def _get_random_headers(self) -> Dict[str, str]:
        """Get a random set of headers"""
        headers_template = random.choice(self.header_templates)
        headers = headers_template.copy()
        headers["User-Agent"] = self._get_random_user_agent()
        return headers
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            # Use a longer timeout to prevent quick failures
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30, connect=10)
            )
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def _test_search(self, query: str) -> bool:
        """Test the search endpoint"""
        base_url = self._get_current_base_url()
        search_url = f"{base_url}/search"
        params = {"q": query}
        
        try:
            # Ensure session
            await self.ensure_session()
            
            # Get random headers
            headers = self._get_random_headers()
            
            # Make request
            async with self.session.get(search_url, params=params, headers=headers) as response:
                if response.status == 200:
                    # Try to parse as JSON
                    data = await response.json()
                    
                    # Check if response has pairs
                    if "pairs" in data and isinstance(data["pairs"], list):
                        # Further check if there are any pairs
                        if len(data["pairs"]) > 0:
                            logger.info(f"Search test passed for query '{query}'")
                            return True
                        else:
                            logger.warning(f"Search test returned empty pairs list for query '{query}'")
                            return False
                    else:
                        logger.warning(f"Search test response missing 'pairs' field for query '{query}'")
                        return False
                else:
                    logger.warning(f"Search test failed with status {response.status} for query '{query}'")
                    return False
        except Exception as e:
            logger.error(f"Error in search test for query '{query}': {e}")
            return False
    
    async def _test_token(self, token_address: str) -> bool:
        """Test the token endpoint"""
        base_url = self._get_current_base_url()
        token_url = f"{base_url}/tokens/{token_address}"
        
        try:
            # Ensure session
            await self.ensure_session()
            
            # Get random headers
            headers = self._get_random_headers()
            
            # Make request
            async with self.session.get(token_url, headers=headers) as response:
                if response.status == 200:
                    # Try to parse as JSON
                    data = await response.json()
                    
                    # Check if response has pairs
                    if "pairs" in data and isinstance(data["pairs"], list):
                        # Further check if there are any pairs
                        if len(data["pairs"]) > 0:
                            logger.info(f"Token test passed for address '{token_address}'")
                            return True
                        else:
                            logger.warning(f"Token test returned empty pairs list for address '{token_address}'")
                            return False
                    else:
                        logger.warning(f"Token test response missing 'pairs' field for address '{token_address}'")
                        return False
                else:
                    logger.warning(f"Token test failed with status {response.status} for address '{token_address}'")
                    return False
        except Exception as e:
            logger.error(f"Error in token test for address '{token_address}': {e}")
            return False
    
    async def _test_recent_pairs(self) -> bool:
        """Test the recent pairs endpoint"""
        base_url = self._get_current_base_url()
        recent_url = f"{base_url}/pairs/solana"  # Restrict to Solana pairs
        
        try:
            # Ensure session
            await self.ensure_session()
            
            # Get random headers
            headers = self._get_random_headers()
            
            # Make request
            async with self.session.get(recent_url, headers=headers) as response:
                if response.status == 200:
                    # Try to parse as JSON
                    data = await response.json()
                    
                    # Check if response has pairs
                    if "pairs" in data and isinstance(data["pairs"], list):
                        # Further check if there are any pairs
                        if len(data["pairs"]) > 0:
                            logger.info(f"Recent pairs test passed")
                            return True
                        else:
                            logger.warning(f"Recent pairs test returned empty pairs list")
                            return False
                    else:
                        logger.warning(f"Recent pairs test response missing 'pairs' field")
                        return False
                else:
                    logger.warning(f"Recent pairs test failed with status {response.status}")
                    return False
        except Exception as e:
            logger.error(f"Error in recent pairs test: {e}")
            return False
    
    async def test_api(self) -> bool:
        """Run a comprehensive test of the DexScreener API"""
        logger.info(f"Testing DexScreener API using base URL: {self._get_current_base_url()}")
        
        # List to store test results
        results = []
        
        # Test search with random query
        query = random.choice(TEST_QUERIES)
        search_result = await self._test_search(query)
        results.append(search_result)
        
        # Test token with random token
        token_address = random.choice(self.test_tokens)
        token_result = await self._test_token(token_address)
        results.append(token_result)
        
        # Test recent pairs
        recent_result = await self._test_recent_pairs()
        results.append(recent_result)
        
        # Check overall result (at least one test must pass)
        overall_result = any(results)
        if overall_result:
            self.last_success_time = time.time()
            logger.info("API test passed at least one test")
        else:
            logger.warning("API test failed all tests")
        
        return overall_result
    
    async def _perform_fix_iteration(self) -> bool:
        """Perform a single fix iteration"""
        # Test the current configuration
        if await self.test_api():
            return True
        
        # If test failed, try a different base URL
        self._rotate_base_url()
        
        # Close and recreate session
        await self.close()
        await self.ensure_session()
        
        # Try again with the new URL
        return await self.test_api()
    
    async def fix_dexscreener(self) -> None:
        """Fix the DexScreener API"""
        self.is_running = True
        success = False
        
        # Ensure session
        await self.ensure_session()
        
        for attempt in range(MAX_RETRIES):
            logger.info(f"Fix attempt {attempt + 1}/{MAX_RETRIES}")
            
            try:
                # Try to fix
                success = await self._perform_fix_iteration()
                
                if success:
                    logger.info("Successfully fixed DexScreener API")
                    break
                
                # Wait before next attempt
                logger.info(f"Fix attempt failed, sleeping for {SLEEP_BETWEEN_RETRIES}s")
                await asyncio.sleep(SLEEP_BETWEEN_RETRIES)
                
            except Exception as e:
                logger.error(f"Error in fix attempt: {e}")
                await asyncio.sleep(SLEEP_BETWEEN_RETRIES)
        
        if not success:
            logger.error(f"Failed to fix DexScreener API after {MAX_RETRIES} attempts")
        
        self.is_running = False
    
    async def run_continuous_monitoring(self, check_interval: int = 300) -> None:
        """Run continuous monitoring of the DexScreener API"""
        logger.info(f"Starting continuous monitoring (interval: {check_interval}s)")
        self.is_running = True
        
        try:
            while self.is_running:
                # Get current time
                current_time = time.time()
                
                # Check if we need to test the API
                # Either first run or time since last success > check_interval
                if self.last_success_time == 0 or current_time - self.last_success_time > check_interval:
                    logger.info("Running API test")
                    
                    # Test the API
                    success = await self.test_api()
                    
                    # If test failed, try to fix
                    if not success:
                        logger.warning("API test failed, attempting to fix")
                        await self.fix_dexscreener()
                    else:
                        logger.info("API test passed")
                
                # Sleep until next check
                next_check_time = min(
                    current_time + check_interval,
                    self.last_success_time + check_interval
                )
                sleep_time = max(1, next_check_time - time.time())
                
                logger.info(f"Next check in {sleep_time:.1f}s")
                await asyncio.sleep(sleep_time)
                
        except asyncio.CancelledError:
            logger.info("Monitoring cancelled")
        except Exception as e:
            logger.error(f"Error in continuous monitoring: {e}")
        finally:
            self.is_running = False
            await self.close()

async def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Fix and monitor DexScreener API")
    parser.add_argument("--fix", action="store_true", help="Run a one-time fix attempt")
    parser.add_argument("--monitor", action="store_true", help="Run continuous monitoring")
    parser.add_argument("--interval", type=int, default=300, help="Monitoring interval in seconds")
    args = parser.parse_args()
    
    fixer = DexScreenerFixer()
    
    try:
        if args.fix:
            logger.info("Running one-time fix")
            await fixer.fix_dexscreener()
        elif args.monitor:
            logger.info(f"Starting continuous monitoring (interval: {args.interval}s)")
            await fixer.run_continuous_monitoring(check_interval=args.interval)
        else:
            logger.info("Running API test")
            await fixer.test_api()
    finally:
        await fixer.close()

if __name__ == "__main__":
    asyncio.run(main())
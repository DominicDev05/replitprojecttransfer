"""
Test BirdEye API Integration

This script tests BirdEye API with proper headers and endpoints to fix 404 and 429 errors.
"""
import os
import json
import time
import random
import asyncio
import logging
import aiohttp
from aiohttp import ClientTimeout
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger('test_birdeye_api')

# Get BirdEye API key
BIRDEYE_API_KEY = os.getenv("BIRDEYE_API_KEY")
if not BIRDEYE_API_KEY:
    logger.error("BIRDEYE_API_KEY environment variable not set")
    raise ValueError("BIRDEYE_API_KEY environment variable is required")

# BirdEye API endpoints from the working enhanced_birdeye_fixed.py implementation
BIRDEYE_BASE_URL = "https://public-api.birdeye.so"
TOKENLIST_ENDPOINT = f"{BIRDEYE_BASE_URL}/public/multi_chain/all_tokens"  # Most reliable endpoint
TRENDING_PAIRS_ENDPOINT = f"{BIRDEYE_BASE_URL}/v2/tokens/solana/new"  # Alternative endpoint for new tokens
TOKEN_INFO_ENDPOINT = f"{BIRDEYE_BASE_URL}/defi/price"  # Token price endpoint
FALLBACK_TOKEN_ENDPOINT = f"{BIRDEYE_BASE_URL}/public/price"  # Fallback token endpoint

class BackoffRetry:
    """Implements exponential backoff with jitter for API retries"""
    def __init__(self, initial_delay=1.0, max_delay=30.0, factor=2.0, jitter=0.1, max_retries=3):
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.factor = factor
        self.jitter = jitter
        self.max_retries = max_retries
        
    async def execute(self, func, *args, **kwargs):
        """Execute a function with retry logic"""
        retries = 0
        delay = self.initial_delay
        
        while retries <= self.max_retries:
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                retries += 1
                if retries > self.max_retries:
                    logger.error(f"Maximum retries ({self.max_retries}) exceeded")
                    raise e
                
                # Calculate delay with jitter
                jitter_amount = delay * self.jitter
                actual_delay = delay + random.uniform(-jitter_amount, jitter_amount)
                actual_delay = max(0.1, actual_delay)  # Ensure positive delay
                
                logger.warning(f"Retry {retries}/{self.max_retries} after error: {str(e)}. Waiting {actual_delay:.2f}s")
                await asyncio.sleep(actual_delay)
                
                # Increase delay for next retry
                delay = min(delay * self.factor, self.max_delay)

async def test_birdeye_tokenlist():
    """Test BirdEye token list endpoint"""
    session = None
    
    try:
        # Initialize session
        session = aiohttp.ClientSession()
        
        # BirdEye API headers with key
        headers = {
            "X-API-KEY": BIRDEYE_API_KEY,
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        }
        
        # Query parameters for token list
        params = {
            "chain_id": "solana",  # Specify Solana chain
            "sort_by": "v24hUSD",  # Updated volume parameter name
            "sort_type": "desc",  # Updated sorting parameter
            "limit": 20
        }
        
        logger.info(f"Testing BirdEye token list endpoint: {TOKENLIST_ENDPOINT}")
        logger.info(f"Parameters: {params}")
        
        # Add sleep to avoid rate limits
        sleep_time = random.uniform(1.5, 3.0)
        logger.info(f"Sleeping for {sleep_time:.2f}s before request")
        await asyncio.sleep(sleep_time)
        
        timeout = ClientTimeout(total=20)  # Longer timeout
        retrier = BackoffRetry()
        
        async def make_request():
            async with session.get(TOKENLIST_ENDPOINT, headers=headers, params=params, timeout=timeout) as response:
                status = response.status
                logger.info(f"BirdEye token list response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    logger.info(f"Response data type: {type(data)}")
                    
                    if isinstance(data, dict) and 'data' in data:
                        tokens = data['data']
                        if isinstance(tokens, list):
                            logger.info(f"Successfully retrieved {len(tokens)} tokens from BirdEye")
                            
                            # Display first few tokens
                            for i, token in enumerate(tokens[:5]):
                                logger.info(f"Token {i+1}: {token.get('symbol', 'Unknown')} ({token.get('address', 'No Address')})")
                                if 'price' in token:
                                    logger.info(f"  Price: ${token.get('price', 'Unknown')}")
                                if 'volume_24h' in token:
                                    logger.info(f"  Volume 24h: ${token.get('volume_24h', 'Unknown')}")
                            
                            return tokens
                        else:
                            logger.error(f"Unexpected tokens format in response: {type(tokens)}")
                    else:
                        logger.error(f"Unexpected response format: {data.keys() if isinstance(data, dict) else type(data)}")
                elif status == 429:
                    logger.warning("Rate limit exceeded (429). Implementing backoff.")
                    # Will be retried by the retry mechanism
                    raise Exception("Rate limit exceeded")
                else:
                    # Try to get error details
                    try:
                        error_text = await response.text()
                        logger.error(f"Error response: {error_text[:200]}")
                    except:
                        logger.error("Could not retrieve error response text")
                    
                    raise Exception(f"Request failed with status {status}")
        
        tokens = await retrier.execute(make_request)
        return tokens is not None
                
    except Exception as e:
        logger.error(f"Error testing BirdEye token list API: {str(e)}")
        return False
    finally:
        if session:
            await session.close()

async def test_birdeye_trending_pairs():
    """Test BirdEye trending pairs endpoint"""
    session = None
    
    try:
        # Initialize session
        session = aiohttp.ClientSession()
        
        # BirdEye API headers with key
        headers = {
            "X-API-KEY": BIRDEYE_API_KEY,
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        }
        
        # Query parameters for top tokens
        params = {
            "chain_id": "solana",  # Specify Solana chain
            "time_range": "1D",    # 1 day time range
            "type": "all"          # All token types
        }
        
        logger.info(f"Testing BirdEye trending tokens endpoint: {TRENDING_PAIRS_ENDPOINT}")
        logger.info(f"Parameters: {params}")
        
        # Add sleep to avoid rate limits
        sleep_time = random.uniform(1.5, 3.0)
        logger.info(f"Sleeping for {sleep_time:.2f}s before request")
        await asyncio.sleep(sleep_time)
        
        timeout = ClientTimeout(total=20)  # Longer timeout
        retrier = BackoffRetry()
        
        async def make_request():
            async with session.get(TRENDING_PAIRS_ENDPOINT, headers=headers, params=params, timeout=timeout) as response:
                status = response.status
                logger.info(f"BirdEye trending pairs response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    
                    if isinstance(data, dict) and 'data' in data:
                        pairs = data['data']
                        if isinstance(pairs, list):
                            logger.info(f"Successfully retrieved {len(pairs)} trending pairs from BirdEye")
                            
                            # Display first few trending pairs
                            for i, pair in enumerate(pairs[:5]):
                                logger.info(f"Trending Pair {i+1}: {pair.get('symbol', 'Unknown')}")
                                logger.info(f"  Address: {pair.get('pairAddress', 'Unknown')}")
                                if 'volume24h' in pair:
                                    logger.info(f"  Volume 24h: ${pair.get('volume24h', 'Unknown')}")
                            
                            return pairs
                        else:
                            logger.error(f"Unexpected pairs format in response: {type(pairs)}")
                    else:
                        logger.error(f"Unexpected response format: {data.keys() if isinstance(data, dict) else type(data)}")
                elif status == 429:
                    logger.warning("Rate limit exceeded (429). Implementing backoff.")
                    # Will be retried by the retry mechanism
                    raise Exception("Rate limit exceeded")
                else:
                    # Try to get error details
                    try:
                        error_text = await response.text()
                        logger.error(f"Error response: {error_text[:200]}")
                    except:
                        logger.error("Could not retrieve error response text")
                    
                    raise Exception(f"Request failed with status {status}")
        
        pairs = await retrier.execute(make_request)
        return pairs is not None
                
    except Exception as e:
        logger.error(f"Error testing BirdEye trending pairs API: {str(e)}")
        return False
    finally:
        if session:
            await session.close()

async def test_token_info(token_address="DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"):  # BONK token address
    """Test BirdEye token info endpoint for a specific token"""
    session = None
    
    try:
        # Initialize session
        session = aiohttp.ClientSession()
        
        # BirdEye API headers with key
        headers = {
            "X-API-KEY": BIRDEYE_API_KEY,
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        }
        
        # Parameters for token info
        params = {
            "address": token_address,
            "chain": "solana"
        }
        
        logger.info(f"Testing BirdEye token info endpoint: {url}")
        
        # Add sleep to avoid rate limits
        sleep_time = random.uniform(1.5, 3.0)
        logger.info(f"Sleeping for {sleep_time:.2f}s before request")
        await asyncio.sleep(sleep_time)
        
        timeout = ClientTimeout(total=20)  # Longer timeout
        retrier = BackoffRetry()
        
        async def make_request():
            async with session.get(url, headers=headers, timeout=timeout) as response:
                status = response.status
                logger.info(f"BirdEye token info response status: {status}")
                
                if status == 200:
                    data = await response.json()
                    
                    if isinstance(data, dict) and 'data' in data:
                        token_info = data['data']
                        if isinstance(token_info, dict):
                            logger.info(f"Successfully retrieved info for token: {token_info.get('symbol', 'Unknown')}")
                            logger.info(f"  Name: {token_info.get('name', 'Unknown')}")
                            logger.info(f"  Address: {token_info.get('address', 'Unknown')}")
                            logger.info(f"  Price: ${token_info.get('price', 'Unknown')}")
                            logger.info(f"  Market Cap: ${token_info.get('market_cap', 'Unknown')}")
                            
                            return token_info
                        else:
                            logger.error(f"Unexpected token info format in response: {type(token_info)}")
                    else:
                        logger.error(f"Unexpected response format: {data.keys() if isinstance(data, dict) else type(data)}")
                elif status == 429:
                    logger.warning("Rate limit exceeded (429). Implementing backoff.")
                    # Will be retried by the retry mechanism
                    raise Exception("Rate limit exceeded")
                else:
                    # Try to get error details
                    try:
                        error_text = await response.text()
                        logger.error(f"Error response: {error_text[:200]}")
                    except:
                        logger.error("Could not retrieve error response text")
                    
                    raise Exception(f"Request failed with status {status}")
        
        token_info = await retrier.execute(make_request)
        return token_info is not None
                
    except Exception as e:
        logger.error(f"Error testing BirdEye token info API: {str(e)}")
        return False
    finally:
        if session:
            await session.close()

async def main():
    """Main function to run tests"""
    logger.info("Starting BirdEye API tests")
    
    if not BIRDEYE_API_KEY:
        logger.error("BIRDEYE_API_KEY not set. Cannot run tests.")
        return
    
    # Test token list endpoint
    tokenlist_success = await test_birdeye_tokenlist()
    if tokenlist_success:
        logger.info("✅ BirdEye token list test succeeded!")
    else:
        logger.error("❌ BirdEye token list test failed")
    
    # Test trending pairs endpoint
    trending_success = await test_birdeye_trending_pairs()
    if trending_success:
        logger.info("✅ BirdEye trending pairs test succeeded!")
    else:
        logger.error("❌ BirdEye trending pairs test failed")
    
    # Test token info endpoint
    token_info_success = await test_token_info()
    if token_info_success:
        logger.info("✅ BirdEye token info test succeeded!")
    else:
        logger.error("❌ BirdEye token info test failed")
    
    # Overall results
    if tokenlist_success and trending_success and token_info_success:
        logger.info("🎉 All BirdEye API tests passed successfully!")
    else:
        logger.error("⚠️ Some BirdEye API tests failed")

if __name__ == "__main__":
    asyncio.run(main())
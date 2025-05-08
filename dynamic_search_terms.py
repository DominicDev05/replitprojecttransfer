"""
Dynamic Search Term Generator

This module generates dynamic search terms for token discovery based on current trending tokens.
It analyzes current trends on Solana DEXes and extracts keyword components from trending token names.

The system refreshes trending terms every 12 hours to capture shifting market narratives.
It includes multiple data sources with fallback mechanisms for reliability.
"""

import os
import re
import json
import time
import random
import aiohttp
from aiohttp import ClientTimeout
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Set, Any, Counter as CounterType, Optional
from collections import Counter

# Import alternative data sources
from alt_data_sources import AlternativeDataSources

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('search_terms.log')
    ]
)
logger = logging.getLogger('dynamic_search_terms')

# Constants
BIRDEYE_API_KEY = os.environ.get('BIRDEYE_API_KEY')
BIRDEYE_BASE_URL = 'https://public-api.birdeye.so'
DEXSCREENER_BASE_URL = 'https://api.dexscreener.com/latest/dex'
CACHE_FILE = 'data/trending_search_terms.json'
CACHE_EXPIRY_HOURS = 12  # Refresh terms every 12 hours

# Fallback static search terms (expanded from original list)
STATIC_SEARCH_TERMS = [
    # Original terms
    'meme', 'dog', 'cat', 'pepe', 'wojak', 'rare', 'elon', 'moon', 'degen',
    'inu', 'shib', 'doge', 'coin', 'chad', 'ai', 'pump', 'fun', 'based',
    
    # Expanded terms for better coverage
    'frog', 'tele', 'gm', 'gn', 'vibe', 'lol', 'kek', 'pamp', 'fomo', 'wgmi',
    'ngmi', 'hodl', 'dao', 'safu', 'wagmi', 'ponzi', 'gem', 'shill', 'ape',
    'punk', 'moon', 'btc', 'eth', 'sol', 'farm', 'yield', 'stake', 'token', 'lfg',
    'lambo', 'guru', 'whale', 'bear', 'bull', 'rekt', 'alpha', 'beta', 'delta',
    'sigma', 'bagholder', 'cope', 'hopium', 'wojak', 'wojack', 'nft', 'defi', 'web3',
    'mfer', 'fren', 'frens', 'crab', 'bart', 'wizard', 'fish', 'shark',
    
    # Solana specific terms
    'sol', 'solana', 'bonk', 'samo', 'step', 'poor', 'dapp', 'saga', 'jwt', 'valhalla',
    'core', 'surge', 'sunny', 'jito', 'helium', 'drift', 'sniper'
]

class DynamicSearchTermGenerator:
    """Generates dynamic search terms based on current market trends"""
    
    def __init__(self):
        """Initialize the search term generator"""
        self.session = None
        self.trending_terms = []
        self.last_update_time = None
        self.load_cached_terms()
    
    def load_cached_terms(self):
        """Load cached trending terms if available and not expired"""
        try:
            if os.path.exists(CACHE_FILE):
                with open(CACHE_FILE, 'r') as f:
                    cache_data = json.load(f)
                
                # Check if cache is still valid
                last_update = datetime.fromisoformat(cache_data.get('timestamp', '2000-01-01T00:00:00'))
                expiry_time = last_update + timedelta(hours=CACHE_EXPIRY_HOURS)
                
                if datetime.now() < expiry_time:
                    self.trending_terms = cache_data.get('terms', [])
                    self.last_update_time = last_update
                    logger.info(f"Loaded {len(self.trending_terms)} cached trending terms (updated {last_update})")
                    return True
        except Exception as e:
            logger.error(f"Error loading cached terms: {e}")
        
        logger.info("No valid cached terms found or cache expired")
        return False
    
    def save_cached_terms(self):
        """Save trending terms to cache file"""
        # Create data directory if it doesn't exist
        os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
        
        try:
            cache_data = {
                'timestamp': datetime.now().isoformat(),
                'terms': self.trending_terms
            }
            
            with open(CACHE_FILE, 'w') as f:
                json.dump(cache_data, f, indent=2)
            
            logger.info(f"Saved {len(self.trending_terms)} trending terms to cache")
            return True
        except Exception as e:
            logger.error(f"Error saving terms to cache: {e}")
            return False
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """
        Ensure we have an active session
        
        Returns:
            Active aiohttp ClientSession
        """
        if self.session is None:
            self.session = aiohttp.ClientSession(headers={
                'Accept': 'application/json'
            })
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def fetch_dexscreener_trending(self) -> List[Dict[str, Any]]:
        """Fetch trending tokens from DexScreener"""
        # Get a valid session
        session = await self.ensure_session()
        
        # Use the direct pairs endpoint (without 'api' prefix)
        endpoint = '/pairs/solana'
        url = f"{DEXSCREENER_BASE_URL}{endpoint}"
        
        logger.info(f"Fetching trending tokens from DexScreener: {url}")
        
        # Use more complete browser-like headers as recommended by expert
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://dexscreener.com",
            "Origin": "https://dexscreener.com",
            "sec-ch-ua": '"Chromium";v="122", "Google Chrome";v="122", "Not:A-Brand";v="99"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"'
        }
        
        try:
            # Add throttling delay before making request (1-3 seconds)
            await asyncio.sleep(random.uniform(1, 3))
            
            timeout = ClientTimeout(total=15)
            async with session.get(url, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    if data and 'pairs' in data:
                        logger.info(f"Found {len(data['pairs'])} trending pairs on DexScreener")
                        return data['pairs']
                    else:
                        logger.warning("DexScreener response missing 'pairs' data")
                        logger.debug(f"DexScreener response: {str(data)[:200]}")
                elif response.status == 403:
                    logger.error("DexScreener API blocked request (403 Forbidden)")
                    # Log details for debugging
                    try:
                        error_text = await response.text()
                        logger.debug(f"DexScreener 403 error: {error_text[:200]}")
                    except:
                        pass
                    
                    # Try alternative endpoint
                    logger.info("Trying alternative DexScreener endpoint...")
                    alt_url = f"{DEXSCREENER_BASE_URL}/search/pairs?q=solana"
                    
                    # Add delay before retry
                    await asyncio.sleep(random.uniform(2, 5))
                    
                    async with session.get(alt_url, headers=headers, timeout=timeout) as alt_response:
                        if alt_response.status == 200:
                            alt_data = await alt_response.json()
                            if alt_data and 'pairs' in alt_data:
                                logger.info(f"Found {len(alt_data['pairs'])} pairs from alternative DexScreener endpoint")
                                return alt_data['pairs']
                else:
                    logger.error(f"DexScreener API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.debug(f"Error response: {error_text[:200]}")
                    except:
                        pass
        except Exception as e:
            logger.error(f"Error fetching DexScreener trending tokens: {str(e)}")
        
        return []
    
    async def fetch_birdeye_trending(self) -> List[Dict[str, Any]]:
        """Fetch trending tokens from BirdEye"""
        if not BIRDEYE_API_KEY:
            logger.warning("BirdEye API key not configured")
            return []
        
        # Get a valid session
        session = await self.ensure_session()
        
        # Use recommended browser-like headers
        headers = {
            "X-API-KEY": BIRDEYE_API_KEY,
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept-Language": "en-US,en;q=0.9"
        }
        
        # Add rate limiting delay (1-2 seconds between requests)
        await asyncio.sleep(random.uniform(1, 2))
        
        # List of endpoints to try in order
        endpoints = [
            # Try the new tokenlist endpoint first (recommended by expert)
            {
                "url": f"{BIRDEYE_BASE_URL}/public/tokenlist",
                "params": {"chain_id": "solana", "type": "trending", "limit": 50},
                "description": "tokenlist trending"
            },
            # Try the trending pairs endpoint 
            {
                "url": f"{BIRDEYE_BASE_URL}/public/trending_pairs",
                "params": {"chain_id": "solana", "limit": 50},
                "description": "trending pairs"
            },
            # Try the meme tokens list endpoint
            {
                "url": f"{BIRDEYE_BASE_URL}/public/meme_tokens_list",
                "params": {"chain_id": "solana"},
                "description": "meme tokens list"
            },
            # Try the hot pairs endpoint
            {
                "url": f"{BIRDEYE_BASE_URL}/defi/hot_pairs",
                "params": {"chain": "solana"},
                "description": "hot pairs"
            }
        ]
        
        timeout = ClientTimeout(total=15)
        
        # Try each endpoint in sequence
        for endpoint in endpoints:
            url = endpoint["url"]
            params = endpoint["params"]
            description = endpoint["description"]
            
            logger.info(f"Fetching {description} from BirdEye: {url}")
            
            try:
                async with session.get(url, params=params, headers=headers, timeout=timeout) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data.get('success') and 'data' in data:
                            pairs = data['data']
                            logger.info(f"Found {len(pairs)} tokens from BirdEye {description}")
                            return pairs
                        else:
                            logger.warning(f"BirdEye {description} response invalid or missing data")
                            logger.debug(f"BirdEye response: {str(data)[:200]}")
                    elif response.status == 429:
                        # Rate limit hit - implement adaptive backoff
                        wait_time = random.randint(30, 90)
                        logger.warning(f"BirdEye rate limit hit, backing off for {wait_time} seconds")
                        await asyncio.sleep(wait_time)
                        
                        # Try again with longer delay
                        await asyncio.sleep(random.uniform(3, 5))
                        
                        async with session.get(url, params=params, headers=headers, timeout=timeout) as retry_response:
                            if retry_response.status == 200:
                                retry_data = await retry_response.json()
                                if retry_data.get('success') and 'data' in retry_data:
                                    pairs = retry_data['data']
                                    logger.info(f"Successfully retrieved {len(pairs)} tokens from BirdEye {description} after backoff")
                                    return pairs
                    else:
                        logger.error(f"BirdEye {description} API request failed with status {response.status}")
                        try:
                            error_text = await response.text()
                            logger.debug(f"Error response: {error_text[:200]}")
                        except:
                            pass
                
                # Add delay between endpoint attempts
                await asyncio.sleep(random.uniform(3, 5))
                
            except Exception as e:
                logger.error(f"Error fetching BirdEye {description}: {str(e)}")
                # Continue to next endpoint
        
        # If we've reached this point, all endpoints failed
        logger.error("All BirdEye endpoints failed")
        return []
    
    @staticmethod
    def extract_keywords_from_token(token_data: Dict[str, Any]) -> List[str]:
        """
        Extract keyword components from a token name and symbol
        
        Args:
            token_data: Token data from API
            
        Returns:
            List of extracted keywords
        """
        keywords = []
        
        # Extract from DexScreener format
        if 'baseToken' in token_data:
            name = token_data.get('baseToken', {}).get('name', '')
            symbol = token_data.get('baseToken', {}).get('symbol', '')
        # Extract from BirdEye format
        elif 'name' in token_data:
            name = token_data.get('name', '')
            symbol = token_data.get('symbol', '')
        # Unknown format
        else:
            return []
        
        # Process name
        if name:
            # Convert to lowercase
            name = name.lower()
            
            # Split by common separators
            for part in re.split(r'[ _\-.]', name):
                # Keep only alphanumeric parts with 2+ chars
                part = re.sub(r'[^a-z0-9]', '', part)
                if part and len(part) >= 2:
                    keywords.append(part)
        
        # Process symbol (if different from name parts)
        if symbol:
            symbol = symbol.lower()
            symbol = re.sub(r'[^a-z0-9]', '', symbol)
            if symbol and len(symbol) >= 2 and symbol not in keywords:
                keywords.append(symbol)
        
        return keywords
    
    async def generate_trending_terms(self) -> List[str]:
        """
        Generate trending search terms based on currently popular tokens
        Uses multiple data sources with fallback mechanisms for reliability.
        
        Returns:
            List of trending search terms
        """
        # Check if we need to refresh
        current_time = datetime.now()
        if self.last_update_time and self.trending_terms:
            hours_since_update = (current_time - self.last_update_time).total_seconds() / 3600
            if hours_since_update < CACHE_EXPIRY_HOURS:
                logger.info(f"Using cached trending terms (updated {hours_since_update:.1f} hours ago)")
                return self.trending_terms
        
        # Fetch trending tokens from different sources
        all_keywords: List[str] = []
        
        # PRIMARY SOURCES: Try DexScreener and BirdEye first
        
        # Get DexScreener trending tokens
        dexscreener_pairs = await self.fetch_dexscreener_trending()
        if dexscreener_pairs:
            for pair in dexscreener_pairs:
                keywords = self.extract_keywords_from_token(pair)
                all_keywords.extend(keywords)
            logger.info(f"Extracted {len(all_keywords)} keywords from DexScreener")
        
        # Get BirdEye hot pairs
        birdeye_pairs = await self.fetch_birdeye_trending()
        if birdeye_pairs:
            birdeye_keywords = []
            for pair in birdeye_pairs:
                keywords = self.extract_keywords_from_token(pair)
                birdeye_keywords.extend(keywords)
            all_keywords.extend(birdeye_keywords)
            logger.info(f"Extracted {len(birdeye_keywords)} keywords from BirdEye")
        
        # ALTERNATIVE SOURCES: If primary sources failed, try alternatives
        if not all_keywords:
            logger.info("Primary sources failed, trying alternative data sources")
            
            # Initialize alternative data sources
            alt_sources = AlternativeDataSources()
            try:
                # Get keywords from Jupiter and Helius
                alt_keywords = await alt_sources.get_alternative_keywords()
                if alt_keywords:
                    all_keywords.extend(alt_keywords)
                    logger.info(f"Found {len(alt_keywords)} keywords from alternative sources")
            finally:
                # Close the session
                await alt_sources.close()
        
        # FALLBACK: If all sources failed, use static terms
        if not all_keywords:
            logger.warning("All data sources failed, using static search terms")
            self.trending_terms = STATIC_SEARCH_TERMS
            return self.trending_terms
        
        # Process the combined keywords
        logger.info(f"Processing {len(all_keywords)} total keywords from all sources")
        
        # Count keyword frequencies
        keyword_counter: CounterType[str] = Counter(all_keywords)
        
        # Get the most common keywords (top 50)
        common_keywords = [kw for kw, _ in keyword_counter.most_common(50)]
        logger.info(f"Generated {len(common_keywords)} trending keywords")
        
        # Combine trending keywords with some static ones for diversification
        self.trending_terms = common_keywords + [t for t in STATIC_SEARCH_TERMS if t not in common_keywords][:20]
        self.last_update_time = current_time
        
        # Save to cache
        self.save_cached_terms()
        
        return self.trending_terms
    
    async def get_search_terms(self, limit: int = 50) -> List[str]:
        """
        Get prioritized search terms combining trending and static terms
        
        Args:
            limit: Maximum number of terms to return
            
        Returns:
            List of search terms
        """
        # Generate or get cached trending terms
        trending_terms = await self.generate_trending_terms()
        
        # Ensure we have terms
        if not trending_terms:
            logger.warning("No trending terms available, using static terms")
            return STATIC_SEARCH_TERMS[:limit]
        
        # Return limited number of terms
        return trending_terms[:limit]

async def main():
    """Main function to test the dynamic search term generator"""
    generator = DynamicSearchTermGenerator()
    
    try:
        # Get search terms
        search_terms = await generator.get_search_terms()
        
        print(f"Generated {len(search_terms)} search terms:")
        for i, term in enumerate(search_terms):
            print(f"{i+1}. {term}")
        
        # Save to separate file for review
        with open('generated_search_terms.json', 'w') as f:
            json.dump(search_terms, f, indent=2)
        
        print(f"Search terms also written to generated_search_terms.json")
    except Exception as e:
        logger.error(f"Error in main function: {e}")
    finally:
        await generator.close()

if __name__ == "__main__":
    asyncio.run(main())
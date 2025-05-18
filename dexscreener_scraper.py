import asyncio
import logging
from typing import List, Dict, Any, Optional
import time
from datetime import datetime, timedelta
import json
import aiohttp
import traceback
import trafilatura

logger = logging.getLogger("dexscreener_scraper")
logger.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    # Add file handler
    file_handler = logging.FileHandler("logs/dexscreener_scraper.log")
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

class DexScreenerScraper:
    """
    Scraper for DexScreener website to extract token data using the same filters
    that work on the UI but may not be available through the API.
    """
    
    def __init__(self):
        """Initialize the DexScreener scraper"""
        self.session = None
        self.cache = {}
        self.cache_last_updated = 0
        self.cache_ttl = 300  # 5 minutes
        self.last_request_time = 0
        self.rate_limit_delay = 2  # 2 seconds between requests
        
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            logger.info("Created new aiohttp session for DexScreener scraper")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed aiohttp session")
    
    async def _get_html_content(self, url: str) -> Optional[str]:
        """
        Get HTML content from a URL
        
        Args:
            url: URL to fetch
            
        Returns:
            HTML content or None on failure
        """
        # Rate limiting
        current_time = time.time()
        if current_time - self.last_request_time < self.rate_limit_delay:
            await asyncio.sleep(self.rate_limit_delay - (current_time - self.last_request_time))
        
        await self.ensure_session()
        
        try:
            # Use headers to mimic a browser
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://dexscreener.com/",
                "Origin": "https://dexscreener.com"
            }
            
            async with self.session.get(url, headers=headers) as response:
                self.last_request_time = time.time()
                
                if response.status != 200:
                    logger.error(f"Failed to fetch {url}, status: {response.status}")
                    return None
                
                html_content = await response.text()
                return html_content
                
        except Exception as e:
            logger.error(f"Error fetching {url}: {e}")
            logger.error(traceback.format_exc())
            return None
    
    async def extract_tokens_from_html(self, html_content: str) -> List[Dict[str, Any]]:
        """
        Extract token data from HTML content
        
        Args:
            html_content: HTML content from DexScreener
            
        Returns:
            List of token dictionaries
        """
        try:
            # Extract just the text content using trafilatura
            text_content = trafilatura.extract(html_content)
            
            if not text_content:
                logger.error("Failed to extract text content from HTML")
                return []
            
            # Parse the text content to extract token information
            # This is a simplified approach - in production you'd want to use proper HTML parsing
            tokens = []
            lines = text_content.split('\n')
            
            current_token = {}
            for line in lines:
                line = line.strip()
                
                # Look for token symbols - usually in all caps with some numbers
                if len(line) < 10 and line.isupper() and not current_token.get('symbol'):
                    current_token['symbol'] = line
                
                # Look for prices (starting with $)
                elif line.startswith('$') and '.' in line and not current_token.get('price'):
                    try:
                        price_str = line.replace('$', '').replace(',', '')
                        current_token['price'] = float(price_str)
                    except ValueError:
                        pass
                
                # Look for market cap
                elif 'M' in line and '$' in line and not current_token.get('market_cap'):
                    try:
                        mcap_str = line.replace('$', '').replace('M', '').replace(',', '')
                        current_token['market_cap'] = float(mcap_str) * 1000000  # Convert M to actual value
                    except ValueError:
                        pass
                
                # If we have basic token info, add it to our list and reset
                if current_token.get('symbol') and current_token.get('price') and current_token.get('market_cap'):
                    tokens.append(current_token)
                    current_token = {}
            
            logger.info(f"Extracted {len(tokens)} tokens from HTML content")
            return tokens
            
        except Exception as e:
            logger.error(f"Error extracting tokens from HTML: {e}")
            logger.error(traceback.format_exc())
            return []
    
    async def find_tokens_with_criteria(self, min_market_cap: float = 50000, max_market_cap: float = 10000000, 
                                        min_volume_5m: float = 10000, max_age_hours: int = 48) -> List[Dict[str, Any]]:
        """
        Find tokens on DexScreener matching specific criteria
        
        Args:
            min_market_cap: Minimum market cap (default: 40K)
            max_market_cap: Maximum market cap (default: 10M)
            min_volume_5m: Minimum 5-minute volume (default: 5K)
            max_age_hours: Maximum token age in hours (default: 72)
            
        Returns:
            List of tokens matching criteria
        """
        # Check cache
        cache_key = f"tokens_{min_market_cap}_{max_market_cap}_{min_volume_5m}_{max_age_hours}"
        current_time = time.time()
        
        if cache_key in self.cache and current_time - self.cache_last_updated < self.cache_ttl:
            logger.info(f"Returning {len(self.cache[cache_key])} cached tokens")
            return self.cache[cache_key]
        
        # Build URL with filters similar to what you'd set on the website
        # The "Last 24 hours" button and specific filters
        url = "https://dexscreener.com/solana?sort=newest"
        
        logger.info(f"Fetching tokens from {url} with criteria: market_cap={min_market_cap}-{max_market_cap}, volume_5m>={min_volume_5m}")
        
        # Get HTML content
        html_content = await self._get_html_content(url)
        if not html_content:
            logger.error("Failed to fetch HTML content")
            return []
        
        # Extract tokens
        all_tokens = await self.extract_tokens_from_html(html_content)
        
        # Filter by criteria
        filtered_tokens = []
        for token in all_tokens:
            market_cap = token.get('market_cap', 0)
            
            # Only add tokens that meet our market cap criteria
            if min_market_cap <= market_cap <= max_market_cap:
                filtered_tokens.append(token)
        
        # Update cache
        self.cache[cache_key] = filtered_tokens
        self.cache_last_updated = current_time
        
        logger.info(f"Found {len(filtered_tokens)} tokens matching criteria")
        return filtered_tokens

async def test_scraper():
    """Test the DexScreener scraper"""
    scraper = DexScreenerScraper()
    try:
        tokens = await scraper.find_tokens_with_criteria()
        print(f"Found {len(tokens)} tokens")
        for token in tokens:
            print(token)
    finally:
        await scraper.close()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(test_scraper())
"""
Enhanced Token Discovery

This module provides enhanced token discovery capabilities by integrating multiple data sources
and using trending keyword-based search to find quality tokens.
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Set, Optional, Tuple

# Import other modules
from dexscreener_discovery import DexScreenerDiscovery
from birdeye_api import BirdEyeAPI
from alt_data_sources import AlternativeDataSources
from dynamic_search_terms import DynamicSearchTerms
from api_cache import ApiCache, ApiHealthMonitor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("enhanced_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("enhanced_discovery")

# Constants
CACHE_DIR = "token_cache"
DISCOVERY_CACHE_FILE = os.path.join(CACHE_DIR, "discovered_tokens.json")
os.makedirs(CACHE_DIR, exist_ok=True)

class EnhancedTokenDiscovery:
    """
    Enhanced token discovery that combines multiple data sources and uses
    trending keyword-based search to find quality tokens.
    """
    def __init__(self):
        """Initialize the enhanced token discovery system"""
        logger.info("Initializing enhanced token discovery system")
        
        # Initialize data sources
        self.dexscreener = DexScreenerDiscovery()
        self.birdeye = BirdEyeAPI()
        self.alt_sources = AlternativeDataSources()
        self.dynamic_terms = DynamicSearchTerms()
        
        # Discovered token cache
        self.discovered_mints = self._load_discovered_mints()
        
        # API cache and health monitoring
        self.api_cache = ApiCache()
        self.health_monitor = ApiHealthMonitor()
        
    def _load_discovered_mints(self) -> Set[str]:
        """Load previously discovered token mints"""
        discovered = set()
        
        try:
            if os.path.exists(DISCOVERY_CACHE_FILE):
                with open(DISCOVERY_CACHE_FILE, 'r') as f:
                    tokens = json.load(f)
                    for token in tokens:
                        if "mint" in token:
                            discovered.add(token["mint"])
                    logger.info(f"Loaded {len(discovered)} previously discovered token mints")
        except Exception as e:
            logger.error(f"Error loading discovered tokens: {e}")
        
        return discovered
    
    def _save_discovered_tokens(self, tokens: List[Dict[str, Any]]):
        """Save newly discovered tokens"""
        try:
            # Load existing tokens
            existing_tokens = []
            if os.path.exists(DISCOVERY_CACHE_FILE):
                try:
                    with open(DISCOVERY_CACHE_FILE, 'r') as f:
                        existing_tokens = json.load(f)
                except:
                    existing_tokens = []
            
            # Add new tokens
            existing_tokens.extend(tokens)
            
            # Save to file
            with open(DISCOVERY_CACHE_FILE, 'w') as f:
                json.dump(existing_tokens, f, indent=2)
                
            # Update discovered mints
            for token in tokens:
                if "mint" in token:
                    self.discovered_mints.add(token["mint"])
                    
            logger.info(f"Saved {len(tokens)} newly discovered tokens")
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {e}")
    
    def _is_new_token(self, token: Dict[str, Any]) -> bool:
        """
        Check if a token is new (not previously discovered)
        
        Args:
            token: Token data
            
        Returns:
            True if token is new, False otherwise
        """
        if "mint" not in token:
            return False
            
        return token["mint"] not in self.discovered_mints
    
    def _is_valid_token(self, token: Dict[str, Any]) -> bool:
        """
        Check if a token has valid data
        
        Args:
            token: Token data
            
        Returns:
            True if token is valid, False otherwise
        """
        required_fields = ["mint", "symbol", "name"]
        for field in required_fields:
            if field not in token or not token[field]:
                return False
        
        return True
    
    def _format_date(self, date_str: Optional[str]) -> Optional[str]:
        """
        Format a date string into ISO format, handling various formats and edge cases
        
        Args:
            date_str: Date string
            
        Returns:
            Formatted date string or None if invalid
        """
        if not date_str:
            return None
            
        # Try to convert to proper ISO format
        try:
            # Try different formats
            formats = [
                "%Y-%m-%dT%H:%M:%S.%fZ",  # Standard ISO format with milliseconds
                "%Y-%m-%dT%H:%M:%SZ",     # Standard ISO format without milliseconds
                "%Y-%m-%d %H:%M:%S",      # Simpler format
                "%Y/%m/%d %H:%M:%S",      # Alternative format
                "%Y-%m-%d",               # Date only
                "%Y/%m/%d",               # Alternative date only
            ]
            
            parsed_date = None
            for fmt in formats:
                try:
                    parsed_date = datetime.strptime(date_str, fmt)
                    break
                except:
                    continue
            
            if parsed_date is None:
                # Try to parse Unix timestamp (in seconds)
                try:
                    timestamp = float(date_str)
                    if timestamp > 1000000000000:  # If in milliseconds
                        timestamp /= 1000
                    parsed_date = datetime.fromtimestamp(timestamp, tz=timezone.utc)
                except:
                    return None  # Unable to parse
            
            # Ensure the year is reasonable to avoid year 57321 error
            if parsed_date.year < 2000 or parsed_date.year > 2100:
                return datetime.now().isoformat()
                
            return parsed_date.isoformat()
        except Exception as e:
            logger.warning(f"Error formatting date '{date_str}': {e}")
            return datetime.now().isoformat()  # Default to current time
    
    def _normalize_token(self, token: Dict[str, Any], source: str) -> Dict[str, Any]:
        """
        Normalize token data to a consistent format
        
        Args:
            token: Token data
            source: Data source
            
        Returns:
            Normalized token data
        """
        normalized = {
            "mint": token.get("mint") or token.get("address") or token.get("token_address") or "",
            "symbol": token.get("symbol") or "",
            "name": token.get("name") or "",
            "price_usd": float(token.get("price_usd") or token.get("price") or 0),
            "volume_24h": float(token.get("volume_24h") or token.get("volume") or 0),
            "market_cap": float(token.get("market_cap") or token.get("fdv") or 0),
            "liquidity": float(token.get("liquidity") or token.get("liquidity_usd") or 0),
            "created_at": self._format_date(token.get("created_at") or token.get("timestamp")),
            "source": source,
            "discovery_time": datetime.now().isoformat()
        }
        
        return normalized
    
    def _average_price(self, token: Dict[str, Any], prices: List[float]) -> Dict[str, Any]:
        """
        Average price data from multiple sources
        
        Args:
            token: Token data
            prices: List of prices from different sources
            
        Returns:
            Token with updated price
        """
        if not prices:
            return token
            
        # Remove outliers
        valid_prices = sorted(prices)
        if len(valid_prices) >= 3:
            valid_prices = valid_prices[1:-1]  # Remove min and max
            
        # Calculate average
        avg_price = sum(valid_prices) / len(valid_prices)
        token["price_usd"] = avg_price
        
        return token
    
    async def _check_token_age(self, mint: str) -> Tuple[bool, Optional[str]]:
        """
        Check if a token is new enough (< 72 hours)
        
        Args:
            mint: Token mint address
            
        Returns:
            Tuple of (is_new_enough, creation_date)
        """
        try:
            # Try to get creation date from Helius
            created_at = await self.alt_sources.get_token_creation_date(mint)
            if created_at:
                # Parse the date
                creation_date = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                age = datetime.now(timezone.utc) - creation_date
                return age < timedelta(hours=72), created_at
        except Exception as e:
            logger.error(f"Error checking token age: {e}")
        
        # If we couldn't get the age, assume it's new enough
        return True, None
    
    async def _get_token_price(self, mint: str) -> float:
        """
        Get token price from the best available source
        
        Args:
            mint: Token mint address
            
        Returns:
            Token price in USD
        """
        try:
            # Try to get price from BirdEye (most accurate source)
            price = await self.birdeye.get_token_price(mint)
            if price and price > 0:
                return price
                
            # If BirdEye fails, try DexScreener
            price = await self.dexscreener.get_token_price(mint)
            if price and price > 0:
                return price
                
            # If all else fails, try Jupiter
            return await self.alt_sources.get_token_price(mint)
        except Exception as e:
            logger.error(f"Error getting token price: {e}")
            return 0
    
    async def discover_tokens(self, max_tokens: int = 30) -> List[Dict[str, Any]]:
        """
        Discover new tokens using enhanced methods
        
        Args:
            max_tokens: Maximum number of tokens to discover
            
        Returns:
            List of discovered tokens
        """
        logger.info("Starting enhanced token discovery process, max_tokens=%d", max_tokens)
        discovered_tokens = []
        
        try:
            # First try premium search for high-quality tokens
            logger.info("Starting premium search for high-quality tokens")
            
            try:
                # Update market trends data
                logger.info("Updating market trends data with quality-focused terms")
                await self.dynamic_terms.update_trending_terms()
                
                # Get tokens from DexScreener using trending terms with quality focus
                max_dexscreener = int(max_tokens * 1.5)  # Get more tokens than needed as we'll filter
                logger.info(f"Requesting {max_dexscreener} tokens from DexScreener")
                dexscreener_tokens = await self.dexscreener.get_tokens_with_trending_terms(max_terms=max_dexscreener)
                
                # Filter new tokens and normalize
                logger.info(f"Got {len(dexscreener_tokens)} tokens from DexScreener, checking for new and valid tokens")
                
                # Sort tokens by quality score if available
                if dexscreener_tokens and "quality_score" in dexscreener_tokens[0]:
                    dexscreener_tokens.sort(key=lambda x: x.get("quality_score", 0), reverse=True)
                    logger.info("Sorted DexScreener tokens by quality score")
                
                # Process the new tokens with additional pre-filter for passing criteria
                new_dexscreener_tokens = []
                for token in dexscreener_tokens:
                    # Check if likely to pass filter criteria
                    market_cap = token.get("market_cap", 0)
                    volume_24h = token.get("volume_24h", 0)
                    liquidity = token.get("liquidity", 0)
                    
                    # Prefilter for tokens that have higher chances of passing our filter
                    if (market_cap >= 50000 and market_cap <= 12000000 and
                        volume_24h >= 8000 and liquidity >= 15000):
                        
                        if self._is_new_token(token) and self._is_valid_token(token):
                            normalized = self._normalize_token(token, "dexscreener")
                            normalized["discovery_score"] = token.get("quality_score", 50)
                            new_dexscreener_tokens.append(normalized)
                
                logger.info(f"Found {len(new_dexscreener_tokens)} new valid tokens from DexScreener")
                        
                # Get tokens from Helius alternative source
                helius_tokens = await self.alt_sources.get_tokens_from_helius()
                
                # Filter new tokens and normalize
                logger.info(f"Checking {len(helius_tokens)} Helius tokens")
                
                # Process the new tokens with additional pre-filter for passing criteria
                new_helius_tokens = []
                for token in helius_tokens:
                    # Check if likely to pass filter criteria (with more relaxed criteria since Helius data is often incomplete)
                    market_cap = token.get("market_cap", 0)
                    volume_24h = token.get("volume_24h", 0)
                    
                    # Prefilter with more lenient criteria for Helius tokens
                    # as they often have incomplete data but are valuable on-chain signals
                    if market_cap >= 30000 or volume_24h >= 5000:
                        if self._is_new_token(token) and self._is_valid_token(token):
                            normalized = self._normalize_token(token, "helius")
                            # Assign discovery score based on recency (newer = higher score)
                            # since Helius often shows tokens earlier than other sources
                            if "created_at" in token and token["created_at"]:
                                try:
                                    created_timestamp = datetime.fromisoformat(token["created_at"].replace('Z', '+00:00'))
                                    age_hours = (datetime.now(timezone.utc) - created_timestamp).total_seconds() / 3600
                                    # Fresher tokens get higher scores
                                    normalized["discovery_score"] = max(10, 100 - min(90, age_hours))
                                except:
                                    normalized["discovery_score"] = 40
                            else:
                                normalized["discovery_score"] = 40
                            new_helius_tokens.append(normalized)
                
                logger.info(f"Found {len(new_helius_tokens)} new valid tokens from Helius")
                
                # Get tokens from BirdEye
                birdeye_tokens = []
                try:
                    birdeye_tokens = await self.birdeye.get_new_tokens(limit=100)
                    logger.info(f"Got {len(birdeye_tokens)} tokens from BirdEye")
                except Exception as e:
                    logger.error(f"Error getting BirdEye tokens: {e}")
                
                # Filter new tokens and normalize with quality focus
                logger.info(f"Checking {len(birdeye_tokens)} BirdEye tokens")
                
                # Process the new tokens with additional pre-filter for passing criteria
                new_birdeye_tokens = []
                for token in birdeye_tokens:
                    # Check if likely to pass filter criteria
                    market_cap = token.get("market_cap", 0)
                    volume_24h = token.get("volume_24h", 0)
                    liquidity = token.get("liquidity", 0)
                    
                    # Prefilter for tokens that have higher chances of passing our filter
                    if (market_cap >= 60000 and market_cap <= 11500000 and
                        (volume_24h >= 7000 or liquidity >= 20000)):
                        
                        if self._is_new_token(token) and self._is_valid_token(token):
                            normalized = self._normalize_token(token, "birdeye")
                            # BirdEye has good price data, prioritize higher market cap tokens
                            # in the target range as they tend to have better social metrics
                            if 100000 <= market_cap <= 5000000:
                                normalized["discovery_score"] = 65
                            else:
                                normalized["discovery_score"] = 45
                            new_birdeye_tokens.append(normalized)
                
                logger.info(f"Found {len(new_birdeye_tokens)} new valid tokens from BirdEye")
                        
                # Get tokens from Jupiter alternative source
                jupiter_tokens = await self.alt_sources.get_tokens_from_jupiter()
                
                # Filter new tokens and normalize
                logger.info(f"Checking {len(jupiter_tokens)} Jupiter tokens")
                
                # Process the new tokens with additional pre-filter for passing criteria
                new_jupiter_tokens = []
                for token in jupiter_tokens:
                    # Check if likely to pass filter criteria
                    market_cap = token.get("market_cap", 0)
                    volume_24h = token.get("volume_24h", 0)
                    liquidity = token.get("liquidity", 0)
                    
                    # Jupiter typically has detailed data, apply stricter prefiltering
                    if ((market_cap >= 65000 and market_cap <= 11000000) and
                        (volume_24h >= 9000 or liquidity >= 22000)):
                        
                        if self._is_new_token(token) and self._is_valid_token(token):
                            normalized = self._normalize_token(token, "jupiter")
                            normalized["discovery_score"] = 40  # Base score for Jupiter tokens
                            new_jupiter_tokens.append(normalized)
                
                logger.info(f"Found {len(new_jupiter_tokens)} new valid tokens from Jupiter")
                        
                # Combine all sources with enhanced prioritization using discovery scores
                logger.info("Combining tokens from all sources with quality prioritization")
                combined_tokens = []
                seen_mints = set()
                
                # Function to calculate a combined quality score for each token
                def calculate_token_priority_score(token):
                    score = token.get("discovery_score", 0)
                    
                    # Boost score based on key metrics
                    market_cap = token.get("market_cap", 0)
                    volume_24h = token.get("volume_24h", 0)
                    liquidity = token.get("liquidity", 0)
                    price = token.get("price_usd", 0)
                    
                    # Ideal market cap range (70k-11m)
                    if 70000 <= market_cap <= 11000000:
                        score += 20
                        # Extra boost for sweet spot range
                        if 100000 <= market_cap <= 5000000:
                            score += 10
                    
                    # Good volume (5-min volume proxy based on 24h)
                    if volume_24h >= 10000:
                        score += 15
                    
                    # Good liquidity (easier to trade)
                    if 25000 <= liquidity <= 300000:
                        score += 15
                    
                    # Lower price tokens (under 0.01) tend to be better performing memecoins
                    if 0.0000001 <= price <= 0.01:
                        score += 10
                    
                    # Add source-based priority
                    source = token.get("source", "")
                    if source == "dexscreener":
                        score += 10  # DexScreener gives best trending data
                    elif source == "helius":
                        score += 7   # Helius provides early on-chain activity
                    elif source == "birdeye":
                        score += 5   # BirdEye has good price data
                    
                    return score
                
                # Add all tokens to a single list for prioritization
                all_tokens = []
                all_tokens.extend([(token, "dexscreener") for token in new_dexscreener_tokens])
                all_tokens.extend([(token, "helius") for token in new_helius_tokens])
                all_tokens.extend([(token, "birdeye") for token in new_birdeye_tokens])
                all_tokens.extend([(token, "jupiter") for token in new_jupiter_tokens])
                
                # Enhance tokens with source info if not already present
                for token, source in all_tokens:
                    if "source" not in token:
                        token["source"] = source
                
                # Calculate priority score for each token
                for token, _ in all_tokens:
                    token["priority_score"] = calculate_token_priority_score(token)
                
                # Sort all tokens by priority score
                sorted_tokens = [token for token, _ in sorted(
                    all_tokens, 
                    key=lambda x: x[0].get("priority_score", 0), 
                    reverse=True
                )]
                
                # Add tokens to combined list, avoiding duplicates
                for token in sorted_tokens:
                    mint = token.get("mint")
                    if mint and mint not in seen_mints:
                        combined_tokens.append(token)
                        seen_mints.add(mint)
                
                # Take the top tokens up to max_tokens
                discovered_tokens = combined_tokens[:max_tokens]
                
                logger.info(f"Combined and prioritized {len(combined_tokens)} tokens")
                logger.info(f"Selected top {len(discovered_tokens)} tokens by quality score")
                
                logger.info(f"Premium search complete: found {len(discovered_tokens)} tokens")
            except Exception as e:
                logger.error(f"Error during premium search: {e}")
            
            # Save discovered tokens
            if discovered_tokens:
                self._save_discovered_tokens(discovered_tokens)
        except Exception as e:
            logger.error(f"Error in token discovery: {e}")
        
        logger.info(f"Enhanced discovery complete: returning {len(discovered_tokens)} tokens")
        return discovered_tokens
        
    async def close(self):
        """Clean up resources"""
        try:
            await self.alt_sources.close()
        except Exception as e:
            logger.error(f"Error closing resources: {e}")

async def main():
    """Test the enhanced token discovery"""
    discovery = EnhancedTokenDiscovery()
    
    try:
        tokens = await discovery.discover_tokens(max_tokens=10)
        print(f"Discovered {len(tokens)} tokens")
        for token in tokens:
            print(f"Token: {token['name']} ({token['symbol']}) at {token['mint']}")
            print(f"  Price: ${token['price_usd']}, 24h Volume: ${token['volume_24h']}")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())
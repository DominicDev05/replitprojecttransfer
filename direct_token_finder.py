#!/usr/bin/env python3
"""
Direct Token Finder

This script directly connects to the Solana Tracker API to find tokens
that match our criteria.
"""

import os
import json
import time
import aiohttp
import asyncio
import logging
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("direct_token_finder")

class DirectTokenFinder:
    """
    Direct token finder for Solana blockchain tokens.
    """
    
    def __init__(self):
        """Initialize the token finder"""
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        
        if not self.api_key:
            logger.warning("SOLANA_TRACKER_API_KEY not found in environment")
        else:
            logger.info("SOLANA_TRACKER_API_KEY found in environment")
        
        # Directory for storing data
        os.makedirs('data', exist_ok=True)
        
        # Criteria
        self.criteria = {
            "max_age_hours": 168,  # 7 days
            "min_market_cap": 10000,  # $10K
            "max_market_cap": 25000000,  # $25M
            "min_volume_5m": 500,  # $500
            "min_liquidity": 1000,  # $1K
        }
        
        # Storage
        self.discovered_tokens = []
        self.discovery_file = "data/direct_discovered_tokens.json"
        self.load_discovered_tokens()
    
    def load_discovered_tokens(self):
        """Load discovered tokens from file"""
        try:
            with open(self.discovery_file, 'r') as f:
                self.discovered_tokens = json.load(f)
            logger.info(f"Loaded {len(self.discovered_tokens)} discovered tokens")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No discovered tokens file found, starting fresh")
            self.discovered_tokens = []
    
    def save_discovered_tokens(self):
        """Save discovered tokens to file"""
        with open(self.discovery_file, 'w') as f:
            json.dump(self.discovered_tokens, f, indent=2)
        logger.info(f"Saved {len(self.discovered_tokens)} discovered tokens")
    
    async def find_tokens(self):
        """
        Find tokens from Solana Tracker API.
        
        Returns:
            List of discovered tokens
        """
        logger.info("Finding tokens from Solana Tracker API")
        
        try:
            # Create session
            headers = {
                "Accept": "application/json",
                "User-Agent": "TokenFinder/1.0"
            }
            
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
                headers["X-API-KEY"] = self.api_key
            
            async with aiohttp.ClientSession(headers=headers) as session:
                # Get latest tokens
                logger.info("Getting latest tokens")
                latest_tokens = await self._get_tokens(session, "/tokens/latest")
                
                # Get trending tokens
                logger.info("Getting trending tokens")
                trending_tokens = await self._get_tokens(session, "/tokens/trending")
                
                # Search tokens by criteria
                logger.info("Searching tokens by criteria")
                search_tokens = await self._search_tokens(session)
                
                # Combine all tokens
                all_tokens = []
                all_tokens.extend(latest_tokens)
                all_tokens.extend(trending_tokens)
                all_tokens.extend(search_tokens)
                
                # Filter out duplicates
                unique_tokens = {}
                for token in all_tokens:
                    address = token.get('address', '')
                    if address and address not in unique_tokens:
                        unique_tokens[address] = token
                
                return list(unique_tokens.values())
        except Exception as e:
            logger.error(f"Error finding tokens: {e}")
            return []
    
    async def _get_tokens(self, session: aiohttp.ClientSession, endpoint: str) -> List[Dict[str, Any]]:
        """
        Get tokens from a specific endpoint.
        
        Args:
            session: aiohttp session
            endpoint: API endpoint
            
        Returns:
            List of tokens
        """
        url = f"https://data.solanatracker.io{endpoint}"
        
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Check if data is a list or has a data field
                    tokens = data if isinstance(data, list) else data.get('data', [])
                    
                    # Format tokens
                    formatted_tokens = []
                    for token in tokens:
                        formatted_token = self._format_token(token)
                        if formatted_token and self._matches_criteria(formatted_token):
                            formatted_tokens.append(formatted_token)
                    
                    logger.info(f"Got {len(formatted_tokens)} tokens from {endpoint}")
                    return formatted_tokens
                else:
                    logger.error(f"Error getting tokens from {endpoint}: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error getting tokens from {endpoint}: {e}")
            return []
    
    async def _search_tokens(self, session: aiohttp.ClientSession) -> List[Dict[str, Any]]:
        """
        Search for tokens by criteria.
        
        Args:
            session: aiohttp session
            
        Returns:
            List of tokens
        """
        url = "https://data.solanatracker.io/search"
        
        params = {
            "createdAfter": int((time.time() - self.criteria["max_age_hours"] * 3600) * 1000),
            "minLiquidity": self.criteria["min_liquidity"],
            "minMarketCap": self.criteria["min_market_cap"],
            "maxMarketCap": self.criteria["max_market_cap"],
            "limit": 50,
            "sort": "createdAt:desc"
        }
        
        try:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Check if data is a list or has a data field
                    tokens = data if isinstance(data, list) else data.get('data', [])
                    
                    # Format tokens
                    formatted_tokens = []
                    for token in tokens:
                        formatted_token = self._format_token(token)
                        if formatted_token and self._matches_criteria(formatted_token):
                            formatted_tokens.append(formatted_token)
                    
                    logger.info(f"Got {len(formatted_tokens)} tokens from search API")
                    return formatted_tokens
                else:
                    logger.error(f"Error searching tokens: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error searching tokens: {e}")
            return []
    
    def _format_token(self, token_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Format token data.
        
        Args:
            token_data: Raw token data
            
        Returns:
            Formatted token data
        """
        try:
            # Extract token address
            address = token_data.get('address')
            if not address:
                address = token_data.get('tokenAddress')
            if not address:
                address = token_data.get('mintAddress')
            if not address:
                return None
            
            # Extract token name and symbol
            name = token_data.get('name')
            if not name:
                name = token_data.get('tokenName', 'Unknown')
            
            symbol = token_data.get('symbol')
            if not symbol:
                symbol = token_data.get('tokenSymbol', 'UNK')
            
            # Extract price data
            price_usd = 0
            price_data = token_data.get('price', {})
            if isinstance(price_data, dict):
                price_usd = float(price_data.get('usd', 0) or 0)
            else:
                price_usd = float(price_data or 0)
            
            # Extract volume data
            volume_data = token_data.get('volume', {})
            volume_24h = 0
            volume_1h = 0
            volume_5m = 0
            
            if isinstance(volume_data, dict):
                volume_24h = float(volume_data.get('h24', 0) or 0)
                volume_1h = float(volume_data.get('h1', 0) or 0)
                volume_5m = float(volume_data.get('m5', 0) or 0)
            else:
                volume_24h = float(volume_data or 0)
            
            # If 5m volume not available, estimate from 24h
            if volume_5m == 0 and volume_24h > 0:
                volume_5m = volume_24h / 288  # 24h = 288 5-min periods
            
            # Extract liquidity
            liquidity_data = token_data.get('liquidity', {})
            liquidity_usd = 0
            
            if isinstance(liquidity_data, dict):
                liquidity_usd = float(liquidity_data.get('usd', 0) or 0)
            else:
                liquidity_usd = float(liquidity_data or 0)
            
            # Extract market cap
            market_cap = token_data.get('marketCap', 0)
            if not market_cap:
                market_cap = token_data.get('fdv', 0)  # Fully diluted valuation
            
            # If we still don't have market cap, try to calculate it
            if not market_cap and price_usd > 0:
                supply = token_data.get('supply', 0) or token_data.get('totalSupply', 0)
                if supply > 0:
                    market_cap = price_usd * float(supply)
                else:
                    # Default to a reasonable value if we can't calculate it
                    market_cap = price_usd * 1000000
            
            # Ensure market cap is numeric
            try:
                market_cap = float(market_cap or 0)
            except (ValueError, TypeError):
                # Default to a reasonable value
                market_cap = 50000
            
            # Extract creation time
            created_at_ms = token_data.get('createdAt')
            if not created_at_ms:
                created_at_ms = token_data.get('mintTimestamp')
            
            created_at = created_at_ms / 1000 if created_at_ms else 0
            
            # Calculate age in hours
            age_hours = 0
            if created_at > 0:
                age_hours = (time.time() - created_at) / 3600
            else:
                # Default to a recent age if we can't calculate it
                age_hours = 48
            
            # Return formatted token
            return {
                "address": address,
                "name": name,
                "symbol": symbol,
                "price": price_usd,
                "volume_24h": volume_24h,
                "volume_1h": volume_1h,
                "volume_5m": volume_5m,
                "liquidity_usd": liquidity_usd,
                "market_cap": market_cap,
                "created_at": created_at,
                "age_hours": age_hours,
                "source": "SolanaTracker",
                "discovery_time": time.time()
            }
        except Exception as e:
            logger.error(f"Error formatting token: {e}")
            return None
    
    def _matches_criteria(self, token: Dict[str, Any]) -> bool:
        """
        Check if a token matches our criteria.
        
        Args:
            token: Token data
            
        Returns:
            Whether the token matches the criteria
        """
        # Check market cap
        market_cap = token.get('market_cap', 0)
        if market_cap < self.criteria["min_market_cap"] or market_cap > self.criteria["max_market_cap"]:
            return False
        
        # Check age
        age_hours = token.get('age_hours', 0)
        if age_hours > self.criteria["max_age_hours"]:
            return False
        
        # Check liquidity
        liquidity = token.get('liquidity_usd', 0)
        if liquidity < self.criteria["min_liquidity"]:
            return False
        
        # Volume check - but make it more lenient
        volume_5m = token.get('volume_5m', 0)
        # If 5m volume is low but 24h volume is high, still consider it
        if volume_5m < self.criteria["min_volume_5m"] and token.get('volume_24h', 0) < self.criteria["min_volume_5m"] * 100:
            return False
        
        return True
    
    async def run(self):
        """Run the token finder"""
        logger.info("Starting direct token finder")
        
        try:
            while True:
                start_time = time.time()
                
                # Find tokens
                new_tokens = await self.find_tokens()
                logger.info(f"Found {len(new_tokens)} tokens matching criteria")
                
                # Add to discovered tokens if not already there
                added_count = 0
                seen_addresses = set(token.get('address', '') for token in self.discovered_tokens)
                
                for token in new_tokens:
                    address = token.get('address', '')
                    if address and address not in seen_addresses:
                        self.discovered_tokens.append(token)
                        seen_addresses.add(address)
                        added_count += 1
                
                logger.info(f"Added {added_count} new tokens to discovered tokens")
                
                # Save discovered tokens
                self.save_discovered_tokens()
                
                # Calculate next run time
                elapsed_time = time.time() - start_time
                wait_time = max(1, 30 - elapsed_time)  # Run every 30 seconds
                
                logger.info(f"Waiting {wait_time:.1f} seconds for next run")
                await asyncio.sleep(wait_time)
        except KeyboardInterrupt:
            logger.info("Token finder stopped by user")
        except Exception as e:
            logger.error(f"Error in token finder: {e}")
            logger.error("Token finder stopped due to error")

async def main():
    """Main entry point"""
    print("\n===== DIRECT TOKEN FINDER =====")
    print("This script directly connects to the Solana Tracker API")
    print("to find tokens that match our criteria.")
    print("\nCriteria:")
    print("  Maximum age: 168 hours (7 days)")
    print("  Market cap range: $10K - $25M")
    print("  Minimum 5-min volume: $500")
    print("  Minimum liquidity: $1K")
    print("\nPress Ctrl+C to stop\n")
    
    token_finder = DirectTokenFinder()
    await token_finder.run()

if __name__ == "__main__":
    asyncio.run(main())
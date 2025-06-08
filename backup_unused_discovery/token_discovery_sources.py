#!/usr/bin/env python3
"""
Enhanced Token Discovery Sources

This module expands the sources used for token discovery to maximize
the number of tokens found while maintaining all existing filters.
"""

import os
import sys
import json
import time
import random
import logging
import asyncio
import aiohttp
from typing import Dict, List, Any, Optional, Union, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/discovery_sources.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# API keys from environment
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
HELIUS_API_KEY = os.environ.get("HELIUS_API_KEY", "")

# Import our cloud-resistant API
from cloudflare_resistant_api import BirdEyeResistantAPI, SolScanResistantAPI

class ExpansiveTokenDiscovery:
    """
    Enhanced token discovery that leverages multiple sources to maximize
    token coverage while maintaining all existing filters.
    """
    
    def __init__(self):
        """Initialize the token discovery"""
        self.session = None
        
        # Initialize API clients
        self.birdeye_api = BirdEyeResistantAPI()
        self.solscan_api = SolScanResistantAPI()
        
        # Track discovered token addresses to avoid duplicates
        self.discovered_tokens = set()
        
        # Keywords for discovery
        self.discovery_keywords = [
            'bonk', 'sol', 'wen', 'doge', 'pepe', 'neo', 'fra', 'buddy', 'solana', 
            'wojak', 'ultra', 'cyber', 'wif', 'shib', 'meme', 'chad', 'inu', 'ai', 
            'moon', 'defi', 'token', 'nft', 'coin', 'cat', 'dog', 'elon', 'alpha', 
            'beta', 'gem', 'gpt', 'based', 'pamp', 'rocket', 'tweet', 'labs', 
            'network', 'protocol', 'finance', 'money', 'yield', 'frog', 'punk', 
            'ape', 'meta', 'game', 'play', 'earn', 'crypto', 'club', 'community',
            'toshi', 'flip', 'jump', 'drop', 'fomo', 'pump', 'buy', 'sell', 'hold',
            'hodl', 'trade', 'swap', 'exchange', 'defi', 'dao', 'decentralized',
            'autonomous', 'organization', 'token', 'coin', 'currency', 'asset'
        ]
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            # Create a session with increased timeout and connection limit
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                connector=aiohttp.TCPConnector(limit=20, ssl=False)
            )
        return self.session
    
    async def close(self):
        """Close the session and any API clients"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
        
        await self.birdeye_api.close()
        await self.solscan_api.close()
    
    def get_browser_headers(self) -> Dict[str, str]:
        """Get headers that mimic a browser"""
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36 Edg/113.0.1774.50",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/113.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Safari/605.1.15"
        ]
        
        # Select a random user agent
        user_agent = random.choice(user_agents)
        
        return {
            "User-Agent": user_agent,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Dest": "empty",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com"
        }
    
    async def discover_dexscreener_tokens(self, keyword: str = None) -> List[Dict[str, Any]]:
        """
        Discover tokens using DexScreener
        
        Args:
            keyword: Optional keyword to search for
            
        Returns:
            List of discovered tokens
        """
        # Use existing session
        session = await self.ensure_session()
        
        # Construct URL
        if keyword:
            # Search by keyword
            url = f"https://api.dexscreener.com/latest/dex/search?q={keyword}"
        else:
            # Get recent tokens without keyword
            url = "https://api.dexscreener.com/latest/dex/tokens/solana"
        
        headers = self.get_browser_headers()
        
        try:
            async with session.get(url, headers=headers, timeout=20) as response:
                if response.status != 200:
                    logger.warning(f"DexScreener API error {response.status}: {await response.text()}")
                    return []
                
                data = await response.json()
                if not data or "pairs" not in data or not data["pairs"]:
                    logger.warning(f"No pairs found in DexScreener response for {keyword or 'recent tokens'}")
                    return []
                
                tokens = []
                unique_addresses = set()
                
                for pair in data["pairs"]:
                    # Skip non-Solana pairs
                    if pair.get("chainId") != "solana":
                        continue
                    
                    # Get token data
                    token_address = pair.get("baseToken", {}).get("address")
                    
                    # Skip if no address or already processed
                    if not token_address or token_address in unique_addresses or token_address in self.discovered_tokens:
                        continue
                    
                    # Add to unique addresses
                    unique_addresses.add(token_address)
                    
                    # Extract token data
                    token = {
                        "token_address": token_address,
                        "symbol": pair.get("baseToken", {}).get("symbol", "UNKNOWN"),
                        "name": pair.get("baseToken", {}).get("name", "Unknown"),
                        "price_usd": float(pair.get("priceUsd", 0)),
                        "volume_24h_usd": float(pair.get("volume", {}).get("h24", 0)),
                        "liquidity_usd": float(pair.get("liquidity", {}).get("usd", 0)),
                        "creation_time": pair.get("pairCreatedAt", time.time()),
                        "source": "dexscreener",
                        "timestamp": time.time()
                    }
                    
                    # Add to tokens
                    tokens.append(token)
                
                logger.info(f"Discovered {len(tokens)} tokens from DexScreener using {keyword or 'recent tokens'}")
                return tokens
        except Exception as e:
            logger.error(f"Error discovering tokens from DexScreener: {str(e)}")
            return []
    
    async def discover_birdeye_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using BirdEye API
        
        Returns:
            List of discovered tokens
        """
        try:
            # Use our cloud-resistant API
            trending_tokens = await self.birdeye_api.get_trending_tokens(limit=100)
            
            if not trending_tokens:
                logger.warning("No trending tokens found in BirdEye response")
                return []
            
            tokens = []
            unique_addresses = set()
            
            for token in trending_tokens:
                # Get token address
                token_address = token.get("address")
                
                # Skip if no address or already processed
                if not token_address or token_address in unique_addresses or token_address in self.discovered_tokens:
                    continue
                
                # Add to unique addresses
                unique_addresses.add(token_address)
                
                # Get price data
                price_data = await self.birdeye_api.get_token_price(token_address)
                
                # Extract token data
                token_data = {
                    "token_address": token_address,
                    "symbol": token.get("symbol", "UNKNOWN"),
                    "name": token.get("name", "Unknown"),
                    "price_usd": price_data.get("price", 0) if price_data else 0,
                    "volume_24h_usd": price_data.get("volume_24h", 0) if price_data else 0,
                    "liquidity_usd": token.get("liquidity", 0),
                    "source": "birdeye",
                    "timestamp": time.time()
                }
                
                # Add to tokens
                tokens.append(token_data)
            
            logger.info(f"Discovered {len(tokens)} tokens from BirdEye")
            return tokens
        except Exception as e:
            logger.error(f"Error discovering tokens from BirdEye: {str(e)}")
            return []
    
    async def discover_with_solscan(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using SolScan API
        
        Returns:
            List of discovered tokens
        """
        session = await self.ensure_session()
        
        # Base URL for the recent tokens endpoint
        url = "https://api.solscan.io/token/list"
        params = {
            "sortBy": "created",
            "direction": "desc",
            "limit": 50,
            "offset": 0
        }
        
        headers = self.get_browser_headers()
        if SOLSCAN_API_KEY:
            headers["Authorization"] = f"Bearer {SOLSCAN_API_KEY}"
        
        try:
            async with session.get(url, params=params, headers=headers, timeout=20) as response:
                if response.status != 200:
                    logger.warning(f"SolScan API error {response.status}: {await response.text()}")
                    return []
                
                data = await response.json()
                if not data or "data" not in data or not data["data"]:
                    logger.warning("No tokens found in SolScan response")
                    return []
                
                tokens = []
                unique_addresses = set()
                
                for token_data in data["data"]:
                    # Get token address
                    token_address = token_data.get("address")
                    
                    # Skip if no address or already processed
                    if not token_address or token_address in unique_addresses or token_address in self.discovered_tokens:
                        continue
                    
                    # Add to unique addresses
                    unique_addresses.add(token_address)
                    
                    # Extract basic token data
                    token = {
                        "token_address": token_address,
                        "symbol": token_data.get("symbol", "UNKNOWN"),
                        "name": token_data.get("name", "Unknown"),
                        "price_usd": 0,  # Will get from other source
                        "volume_24h_usd": 0,  # Will get from other source
                        "liquidity_usd": 0,  # Will get from other source
                        "source": "solscan",
                        "timestamp": time.time()
                    }
                    
                    # Add to tokens
                    tokens.append(token)
                
                # Get additional data for these tokens
                await self.enrich_tokens(tokens)
                
                logger.info(f"Discovered {len(tokens)} tokens from SolScan")
                return tokens
        except Exception as e:
            logger.error(f"Error discovering tokens from SolScan: {str(e)}")
            return []
    
    async def discover_solana_official_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from Solana official token list
        
        Returns:
            List of discovered tokens
        """
        session = await self.ensure_session()
        
        # URL for Solana token list
        url = "https://raw.githubusercontent.com/solana-labs/token-list/main/src/tokens/solana.tokenlist.json"
        
        try:
            async with session.get(url, timeout=20) as response:
                if response.status != 200:
                    logger.warning(f"Solana token list API error {response.status}: {await response.text()}")
                    return []
                
                data = await response.json()
                if not data or "tokens" not in data or not data["tokens"]:
                    logger.warning("No tokens found in Solana token list")
                    return []
                
                # Filter to get only most recent tokens (added in the last month)
                current_time = time.time()
                one_month_ago = current_time - (30 * 24 * 60 * 60)
                
                recent_tokens = []
                for token_data in data["tokens"]:
                    # Filter only recent tokens using tags
                    if "tags" in token_data and "recent" in token_data["tags"]:
                        recent_tokens.append(token_data)
                
                tokens = []
                unique_addresses = set()
                
                for token_data in recent_tokens:
                    # Get token address
                    token_address = token_data.get("address")
                    
                    # Skip if no address or already processed
                    if not token_address or token_address in unique_addresses or token_address in self.discovered_tokens:
                        continue
                    
                    # Add to unique addresses
                    unique_addresses.add(token_address)
                    
                    # Extract basic token data
                    token = {
                        "token_address": token_address,
                        "symbol": token_data.get("symbol", "UNKNOWN"),
                        "name": token_data.get("name", "Unknown"),
                        "price_usd": 0,  # Will get from other source
                        "volume_24h_usd": 0,  # Will get from other source
                        "liquidity_usd": 0,  # Will get from other source
                        "source": "solana_official",
                        "timestamp": time.time()
                    }
                    
                    # Add to tokens
                    tokens.append(token)
                
                # Get additional data for these tokens
                await self.enrich_tokens(tokens)
                
                logger.info(f"Discovered {len(tokens)} tokens from Solana official list")
                return tokens
        except Exception as e:
            logger.error(f"Error discovering tokens from Solana official list: {str(e)}")
            return []
    
    async def discover_with_helius(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using Helius API
        
        Returns:
            List of discovered tokens
        """
        if not HELIUS_API_KEY:
            logger.warning("Helius API key not set, skipping discovery")
            return []
        
        session = await self.ensure_session()
        
        # URL for Helius token activity API
        url = "https://api.helius.xyz/v0/token-activity"
        params = {
            "api-key": HELIUS_API_KEY,
            "limit": 50
        }
        
        try:
            async with session.get(url, params=params, timeout=20) as response:
                if response.status != 200:
                    logger.warning(f"Helius API error {response.status}: {await response.text()}")
                    return []
                
                activities = await response.json()
                if not activities or not isinstance(activities, list):
                    logger.warning("No activities found in Helius response")
                    return []
                
                tokens = []
                unique_addresses = set()
                
                for activity in activities:
                    # Get token data
                    token_info = activity.get("tokenInfo", {})
                    token_address = token_info.get("tokenAddress")
                    
                    # Skip if no address or already processed
                    if not token_address or token_address in unique_addresses or token_address in self.discovered_tokens:
                        continue
                    
                    # Add to unique addresses
                    unique_addresses.add(token_address)
                    
                    # Extract token data
                    token = {
                        "token_address": token_address,
                        "symbol": token_info.get("symbol", "UNKNOWN"),
                        "name": token_info.get("name", "Unknown"),
                        "price_usd": 0,  # Will get from other source
                        "volume_24h_usd": 0,  # Will get from other source
                        "liquidity_usd": 0,  # Will get from other source
                        "source": "helius",
                        "timestamp": time.time()
                    }
                    
                    # Add to tokens
                    tokens.append(token)
                
                # Get additional data for these tokens
                await self.enrich_tokens(tokens)
                
                logger.info(f"Discovered {len(tokens)} tokens from Helius")
                return tokens
        except Exception as e:
            logger.error(f"Error discovering tokens from Helius: {str(e)}")
            return []
    
    async def enrich_tokens(self, tokens: List[Dict[str, Any]]) -> None:
        """
        Enrich tokens with additional data from other sources
        
        Args:
            tokens: List of tokens to enrich
        """
        if not tokens:
            return
        
        # Group by 5 tokens for batch processing
        batch_size = 5
        for i in range(0, len(tokens), batch_size):
            batch = tokens[i:i+batch_size]
            
            # Process batch
            await asyncio.gather(*[self.enrich_token(token) for token in batch])
    
    async def enrich_token(self, token: Dict[str, Any]) -> None:
        """
        Enrich a token with additional data
        
        Args:
            token: Token to enrich
        """
        if not token or "token_address" not in token:
            return
        
        # Get token address
        token_address = token["token_address"]
        
        # Try to get price from BirdEye
        try:
            price_data = await self.birdeye_api.get_token_price(token_address)
            if price_data:
                token["price_usd"] = price_data.get("price", 0)
                token["volume_24h_usd"] = price_data.get("volume_24h", 0)
                token["market_cap"] = price_data.get("market_cap", 0)
                logger.debug(f"Enriched {token_address} with BirdEye price data")
        except Exception as e:
            logger.debug(f"Error getting price for {token_address} from BirdEye: {str(e)}")
        
        # If price is still 0, try to get from DexScreener
        if token["price_usd"] == 0:
            try:
                session = await self.ensure_session()
                url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
                headers = self.get_browser_headers()
                
                async with session.get(url, headers=headers, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        if "pairs" in data and data["pairs"]:
                            # Use the pair with highest liquidity
                            pair = sorted(data["pairs"], key=lambda x: float(x.get("liquidity", {}).get("usd", 0)), reverse=True)[0]
                            
                            token["price_usd"] = float(pair.get("priceUsd", 0))
                            token["volume_24h_usd"] = float(pair.get("volume", {}).get("h24", 0))
                            token["liquidity_usd"] = float(pair.get("liquidity", {}).get("usd", 0))
                            logger.debug(f"Enriched {token_address} with DexScreener price data")
            except Exception as e:
                logger.debug(f"Error getting price for {token_address} from DexScreener: {str(e)}")
    
    async def discover_all_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from all sources
        
        Returns:
            List of discovered tokens
        """
        # Reset discovered tokens
        self.discovered_tokens = set()
        
        # Collect all tokens from all sources
        all_tokens = []
        
        # 1. Get tokens from DexScreener with keywords
        logger.info("Discovering tokens from DexScreener with keywords")
        for keyword in self.discovery_keywords:
            # Throttle requests
            await asyncio.sleep(1)
            
            # Discover tokens with keyword
            tokens = await self.discover_dexscreener_tokens(keyword)
            
            # Add to all tokens
            if tokens:
                all_tokens.extend(tokens)
                
                # Add to discovered tokens
                for token in tokens:
                    if "token_address" in token:
                        self.discovered_tokens.add(token["token_address"])
        
        # 2. Get tokens from BirdEye
        logger.info("Discovering tokens from BirdEye")
        tokens = await self.discover_birdeye_tokens()
        
        # Add to all tokens
        if tokens:
            all_tokens.extend(tokens)
            
            # Add to discovered tokens
            for token in tokens:
                if "token_address" in token:
                    self.discovered_tokens.add(token["token_address"])
        
        # 3. Get tokens from SolScan
        logger.info("Discovering tokens from SolScan")
        tokens = await self.discover_with_solscan()
        
        # Add to all tokens
        if tokens:
            all_tokens.extend(tokens)
            
            # Add to discovered tokens
            for token in tokens:
                if "token_address" in token:
                    self.discovered_tokens.add(token["token_address"])
        
        # 4. Get tokens from Helius
        logger.info("Discovering tokens from Helius")
        tokens = await self.discover_with_helius()
        
        # Add to all tokens
        if tokens:
            all_tokens.extend(tokens)
            
            # Add to discovered tokens
            for token in tokens:
                if "token_address" in token:
                    self.discovered_tokens.add(token["token_address"])
        
        # 5. Get tokens from Solana official list
        logger.info("Discovering tokens from Solana official list")
        tokens = await self.discover_solana_official_tokens()
        
        # Add to all tokens
        if tokens:
            all_tokens.extend(tokens)
            
            # Add to discovered tokens
            for token in tokens:
                if "token_address" in token:
                    self.discovered_tokens.add(token["token_address"])
        
        logger.info(f"Discovered {len(all_tokens)} tokens from all sources")
        return all_tokens
    
    async def discover_and_save(self) -> int:
        """
        Discover tokens from all sources and save to file
        
        Returns:
            Number of discovered tokens
        """
        try:
            # Discover tokens
            tokens = await self.discover_all_tokens()
            
            if not tokens:
                logger.warning("No tokens discovered")
                return 0
            
            # Save to file
            os.makedirs("data", exist_ok=True)
            with open("data/expanded_discovered_tokens.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "count": len(tokens),
                    "tokens": tokens
                }, f, indent=2)
            
            logger.info(f"Saved {len(tokens)} discovered tokens to data/expanded_discovered_tokens.json")
            return len(tokens)
        except Exception as e:
            logger.error(f"Error discovering and saving tokens: {str(e)}")
            return 0
        finally:
            # Close session
            await self.close()

async def main():
    """Main function"""
    logger.info("Starting token discovery")
    
    discovery = ExpansiveTokenDiscovery()
    tokens_count = await discovery.discover_and_save()
    
    logger.info(f"Token discovery completed, found {tokens_count} tokens")

if __name__ == "__main__":
    asyncio.run(main())
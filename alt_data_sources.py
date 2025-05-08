"""
Alternative Data Sources for Token Discovery

This module provides access to alternative sources for trending token data
when primary sources like DexScreener and BirdEye are unavailable.

Current implementations:
- Helius API for on-chain Solana token activity
- Jupiter API for token metadata and liquidity
"""

import os
import json
import time
import random
import logging
import asyncio
from typing import Dict, List, Any, Optional
import aiohttp
from aiohttp import ClientTimeout

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('alt_sources.log')
    ]
)
logger = logging.getLogger('alt_data_sources')

# Constants and environment variables
HELIUS_API_KEY = os.environ.get('HELIUS_API_KEY')
HELIUS_API_URL = 'https://api.helius.xyz/v0'
JUPITER_API_URL = 'https://quote-api.jup.ag/v6'


class AlternativeDataSources:
    """
    Provides access to alternative data sources for token discovery
    when primary sources are unavailable.
    """
    
    def __init__(self):
        """Initialize the alternative data sources"""
        self.session = None
    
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
    
    async def fetch_from_helius(self, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Fetch recent token activity from Helius API
        
        Args:
            limit: Maximum number of results to return
            
        Returns:
            List of token data dictionaries
        """
        if not HELIUS_API_KEY:
            logger.warning("Helius API key not configured")
            return []
        
        session = await self.ensure_session()
        
        # We'll use the get tokens endpoint as described in Helius docs
        url = f"{HELIUS_API_URL}/token-metadata"
        
        # Use browser-like headers
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Content-Type": "application/json"
        }
        
        # List of popular memecoins on Solana to get their metadata
        popular_memecoins = [
            "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
            "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
            "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",  # SAMO
            "HCgybxq5Upy8Mccihrp7EsmwwFqYZtrHrsmsKwtGXLgW",  # CATO
            "kinXdEcpDQeHPEuQnqmUgtYykqKGVFq6CeVX5iAHJq6",   # KIN
            "EPeUFDgHRxs9xxEPVaL6kfGQvCon7jmAWKVUHuux1Tpz",  # BAT
            "EchesyfXePKdLtoiZSL8pBe8Myagyy8ZRqsACNCFGnvp",  # FIDA
        ]
        
        # Create request payload
        payload = {
            "mintAccounts": popular_memecoins,
            "includeOffChain": True,
            "disableCache": False
        }
        
        try:
            timeout = ClientTimeout(total=15)
            logger.info(f"Fetching token metadata from Helius: {url}")
            
            # Adding API key as a query parameter
            params = {
                "api-key": HELIUS_API_KEY
            }
            
            async with session.post(url, json=payload, params=params, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, dict) and len(data) > 0:
                        # Convert to list format for consistency
                        token_list = []
                        for mint, metadata in data.items():
                            if metadata:
                                # Add mint address to the metadata
                                metadata['mint'] = mint
                                token_list.append(metadata)
                        
                        logger.info(f"Found {len(token_list)} token metadata entries from Helius")
                        return token_list
                    else:
                        logger.warning("Helius token metadata response invalid or empty")
                else:
                    logger.error(f"Helius token metadata API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.debug(f"Helius error response: {error_text[:200]}")
                    except:
                        pass
        except Exception as e:
            logger.error(f"Error fetching token metadata from Helius: {str(e)}")
        
        # Try getting mint accounts if the first approach failed
        try:
            # Alternative endpoint for recent mints
            mint_url = f"{HELIUS_API_URL}/tokens/metadata"
            logger.info(f"Trying alternative Helius endpoint for mints: {mint_url}")
            
            # Different payload for this endpoint
            mint_payload = {"query": {"select": "mint,name,symbol"}}
            
            async with session.post(mint_url, json=mint_payload, params=params, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list) and len(data) > 0:
                        logger.info(f"Found {len(data)} tokens from Helius mint query")
                        return data
                    else:
                        logger.warning("Helius mint query response invalid or empty")
                else:
                    logger.error(f"Helius mint query API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.debug(f"Helius error response: {error_text[:200]}")
                    except:
                        pass
        except Exception as e:
            logger.error(f"Error fetching from Helius mint query: {str(e)}")
        
        return []
    
    async def fetch_token_activities(self) -> List[Dict[str, Any]]:
        """
        Alternative method to fetch token activities using a different Helius endpoint
        
        Returns:
            List of token activities
        """
        if not HELIUS_API_KEY:
            logger.warning("Helius API key not configured")
            return []
        
        session = await self.ensure_session()
        
        # Parse recent transactions with enhanced data - use the correct endpoint
        url = f"{HELIUS_API_URL}/token-events"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        # Parameters with API key
        params = {
            "api-key": HELIUS_API_KEY
        }
        
        # Request body for recent tokens
        payload = {
            "sources": ["RAYDIUM", "JUPITER"],
            "eventType": "trade",  # Focus on trade events to detect active tokens
            "limit": 50
        }
        
        try:
            timeout = ClientTimeout(total=15)
            logger.info(f"Fetching token events from Helius: {url}")
            
            async with session.post(url, json=payload, params=params, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list) and len(data) > 0:
                        logger.info(f"Found {len(data)} token events on Helius")
                        return data
                    else:
                        logger.warning("Helius token events response invalid or empty")
                else:
                    logger.error(f"Helius token events API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.debug(f"Helius error response: {error_text[:200]}")
                    except:
                        pass
        except Exception as e:
            logger.error(f"Error fetching token events from Helius: {str(e)}")
        
        # Try another endpoint if the first one fails
        try:
            # Try the enhanced transaction endpoint as a fallback
            transaction_url = f"{HELIUS_API_URL}/enhanced-transactions"
            logger.info(f"Trying enhanced transactions endpoint: {transaction_url}")
            
            transaction_payload = {"transactions": ["recent"], "commitment": "confirmed"}
            
            # Ensure we have timeout and params variables in this scope
            timeout = ClientTimeout(total=15)
            params = {"api-key": HELIUS_API_KEY}
            
            async with session.post(transaction_url, json=transaction_payload, params=params, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list) and len(data) > 0:
                        logger.info(f"Found {len(data)} enhanced transactions on Helius")
                        return data
                    else:
                        logger.warning("Helius enhanced transactions response invalid or empty")
                else:
                    logger.error(f"Helius enhanced transactions API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.debug(f"Helius error response: {error_text[:200]}")
                    except:
                        pass
        except Exception as e:
            logger.error(f"Error fetching enhanced transactions from Helius: {str(e)}")
        
        return []
    
    async def fetch_from_jupiter(self) -> List[Dict[str, Any]]:
        """
        Fetch token metadata from Jupiter API
        
        Returns:
            List of token data dictionaries
        """
        session = await self.ensure_session()
        
        # Jupiter token list endpoint
        url = f"{JUPITER_API_URL}/tokens"
        
        # Use browser-like headers
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json"
        }
        
        try:
            timeout = ClientTimeout(total=15)
            logger.info(f"Fetching token metadata from Jupiter: {url}")
            
            async with session.get(url, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list) and len(data) > 0:
                        logger.info(f"Found {len(data)} tokens on Jupiter")
                        
                        # Process tokens to ensure they're all properly formatted
                        processed_tokens = []
                        for token in data:
                            # Skip tokens that are strings instead of objects
                            if isinstance(token, str):
                                continue
                                
                            # Ensure token is a dictionary
                            if isinstance(token, dict):
                                # Check if it has required fields
                                if 'symbol' in token and 'name' in token:
                                    # Extract tags if they exist
                                    tags = token.get('tags', [])
                                    # Convert tags to list if it's a string
                                    if isinstance(tags, str):
                                        tags = [tags]
                                    
                                    # Add tag field if it doesn't exist
                                    if 'tags' not in token:
                                        token['tags'] = []
                                    elif not isinstance(token['tags'], list):
                                        token['tags'] = [token['tags']]
                                        
                                    processed_tokens.append(token)
                        
                        # Filter for potential meme tokens
                        meme_tokens = []
                        for token in processed_tokens:
                            # First check if token has 'meme' or 'memecoin' tags
                            tags = token.get('tags', [])
                            if isinstance(tags, list) and any(tag in ['meme', 'memecoin'] for tag in tags):
                                meme_tokens.append(token)
                                continue
                                
                            # Also include tokens with 'meme'-related names
                            name = token.get('name', '').lower()
                            symbol = token.get('symbol', '').lower()
                            for meme_term in ['meme', 'doge', 'shib', 'inu', 'pepe', 'cat', 'dog', 'frog', 'wojak']:
                                if meme_term in name or meme_term in symbol:
                                    meme_tokens.append(token)
                                    break
                        
                        logger.info(f"Filtered to {len(meme_tokens)} potential meme tokens on Jupiter")
                        return meme_tokens
                    else:
                        logger.warning("Jupiter response invalid or empty")
                else:
                    logger.error(f"Jupiter API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.debug(f"Jupiter error response: {error_text[:200]}")
                    except:
                        pass
        except Exception as e:
            logger.error(f"Error fetching from Jupiter: {str(e)}")
        
        return []
    
    @staticmethod
    def extract_token_keywords(data: List[Dict[str, Any]], source: str) -> List[str]:
        """
        Extract keywords from token data based on source
        
        Args:
            data: Token data from API
            source: Source of the data ('helius', 'jupiter')
            
        Returns:
            List of extracted keywords
        """
        keywords = []
        
        if source == 'helius':
            # Extract from Helius token activity data
            for item in data:
                try:
                    # Check for token transfers or mints
                    if 'tokenTransfers' in item:
                        for transfer in item['tokenTransfers']:
                            if 'symbol' in transfer:
                                symbol = transfer.get('symbol', '').lower()
                                if symbol and len(symbol) >= 2:
                                    keywords.append(symbol)
                            if 'tokenStandard' in transfer and transfer['tokenStandard'] == 'Fungible':
                                mint = transfer.get('mint', '')
                                if mint:
                                    keywords.append(f"token:{mint[:8]}")
                except Exception as e:
                    logger.error(f"Error extracting Helius keywords: {str(e)}")
        
        elif source == 'jupiter':
            # Extract from Jupiter token data
            for token in data:
                try:
                    # Extract name and symbol
                    name = token.get('name', '').lower()
                    symbol = token.get('symbol', '').lower()
                    
                    # Process name if available
                    if name:
                        parts = name.split()
                        for part in parts:
                            if len(part) >= 2:
                                keywords.append(part)
                    
                    # Add symbol if available and not already included
                    if symbol and symbol not in keywords:
                        keywords.append(symbol)
                        
                except Exception as e:
                    logger.error(f"Error extracting Jupiter keywords: {str(e)}")
        
        return keywords
    
    async def get_alternative_keywords(self) -> List[str]:
        """
        Get keywords from alternative sources
        
        Returns:
            List of keywords
        """
        all_keywords = []
        
        # Try Jupiter first (simpler, public API)
        jupiter_data = await self.fetch_from_jupiter()
        if jupiter_data:
            jupiter_keywords = self.extract_token_keywords(jupiter_data, 'jupiter')
            all_keywords.extend(jupiter_keywords)
            logger.info(f"Extracted {len(jupiter_keywords)} keywords from Jupiter")
        
        # Then try Helius if we have an API key
        if HELIUS_API_KEY:
            helius_data = await self.fetch_from_helius()
            if helius_data:
                helius_keywords = self.extract_token_keywords(helius_data, 'helius')
                all_keywords.extend(helius_keywords)
                logger.info(f"Extracted {len(helius_keywords)} keywords from Helius")
            
            # Try alternative Helius endpoint if first attempt yielded no results
            if not helius_data:
                helius_txns = await self.fetch_token_activities()
                if helius_txns:
                    helius_txn_keywords = self.extract_token_keywords(helius_txns, 'helius')
                    all_keywords.extend(helius_txn_keywords)
                    logger.info(f"Extracted {len(helius_txn_keywords)} keywords from Helius transactions")
        
        # Return unique keywords
        return list(set(all_keywords))


async def main():
    """Test the alternative data sources"""
    alt_sources = AlternativeDataSources()
    
    try:
        # Get keywords from alternative sources
        keywords = await alt_sources.get_alternative_keywords()
        
        print(f"Found {len(keywords)} keywords from alternative sources:")
        for i, keyword in enumerate(keywords[:30]):  # Show first 30 only
            print(f"{i+1}. {keyword}")
            
        # Save to file for review
        with open('alt_source_keywords.json', 'w') as f:
            json.dump(keywords, f, indent=2)
            
        print(f"Keywords saved to alt_source_keywords.json")
    finally:
        await alt_sources.close()


if __name__ == "__main__":
    asyncio.run(main())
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
HELIUS_API_URL = 'https://api.helius.xyz/v0'  # Using v0 API which is confirmed to work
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
        
        # Use token metadata endpoint from v0 API which is confirmed working
        url = f"{HELIUS_API_URL}/tokens/metadata"
        
        # Use browser-like headers
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json"
        }
        
        # Parameters and headers for v0 API
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        # The token metadata endpoint requires a POST with mint addresses
        params = {
            "api-key": HELIUS_API_KEY
        }
        
        # Example popular tokens to use for search terms and data analysis
        popular_mints = [
            "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
            "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",  # SAMO
            "HCgybxq5Upy8Mccihrp7EsmwwFqYZtrHrsmsKwtGXLgW",  # CATO
            "FghjuH6h7pQbK2TZ4VgPk41T5ws7HUn5zQpYJJJQHpzJ",  # POPCAT
            "MNDEFzGvMt87ueuHvVU9VcTqsAP5b3fTGPsHuuPA5ey",   # BONKZ
            "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
            "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",  # USDT
        ]
        
        # Payload for token metadata request
        payload = {
            "mintAccounts": popular_mints,
            "includeOffChain": True
        }
        
        try:
            timeout = ClientTimeout(total=15)
            logger.info(f"Fetching recent transactions from Helius: {url}")
            
            async with session.post(url, json=payload, params=params, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list) and len(data) > 0:
                        logger.info(f"Found {len(data)} tokens from Helius token metadata")
                        
                        # Process and extract token data from metadata response
                        token_data = []
                        for token_metadata in data:
                            # Try to extract token information
                            try:
                                # Extract data from metadata
                                mint = token_metadata.get('mint', '')
                                
                                # Try to get symbol and name from different structures in response
                                symbol = None
                                name = None
                                
                                # First check onChainData
                                on_chain_data = token_metadata.get('onChainData', {})
                                if on_chain_data:
                                    symbol = on_chain_data.get('symbol', '')
                                    # Clean symbol - sometimes it comes as bytes
                                    if isinstance(symbol, bytes):
                                        try:
                                            symbol = symbol.decode('utf-8').strip('\x00')
                                        except:
                                            symbol = ''
                                    # Clean symbol if it's a string
                                    elif isinstance(symbol, str):
                                        symbol = symbol.strip('\x00')
                                        
                                    name = on_chain_data.get('name', '')
                                    # Clean name - sometimes it comes as bytes
                                    if isinstance(name, bytes):
                                        try:
                                            name = name.decode('utf-8').strip('\x00')
                                        except:
                                            name = ''
                                    # Clean name if it's a string
                                    elif isinstance(name, str):
                                        name = name.strip('\x00')
                                
                                # If not in onChainData, check offChainData
                                if not symbol or not name:
                                    off_chain_data = token_metadata.get('offChainData', {})
                                    if off_chain_data:
                                        if not symbol:
                                            symbol = off_chain_data.get('symbol', '')
                                            if isinstance(symbol, str):
                                                symbol = symbol.strip()
                                        if not name:
                                            name = off_chain_data.get('name', '')
                                            if isinstance(name, str):
                                                name = name.strip()
                                                
                                # If still no data, check the top level metadata
                                if not symbol:
                                    symbol = token_metadata.get('symbol', '')
                                    if isinstance(symbol, str):
                                        symbol = symbol.strip()
                                        
                                if not name:
                                    name = token_metadata.get('name', '')
                                    if isinstance(name, str):
                                        name = name.strip()
                                
                                # Create token info object
                                token_info = {
                                    'mint': mint,
                                    'symbol': symbol or '',
                                    'name': name or '',
                                }
                                
                                if token_info['mint']:  # Only add if we have a mint address
                                    token_data.append(token_info)
                            except Exception as e:
                                logger.warning(f"Error extracting token data from metadata: {str(e)}")
                                continue
                        
                        logger.info(f"Extracted {len(token_data)} tokens from Helius metadata")
                        return token_data
                    else:
                        logger.warning("Helius transactions response invalid or empty")
                else:
                    logger.error(f"Helius transactions API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.debug(f"Helius error response: {error_text[:200]}")
                    except:
                        pass
        except Exception as e:
            logger.error(f"Error fetching from Helius: {str(e)}")
        
        # If the first method fails, try getting metadata for popular tokens
        try:
            # Use v0 API for token metadata endpoint - fallback to a different endpoint
            metadata_url = f"{HELIUS_API_URL}/addresses"
            logger.info(f"Trying Helius mints endpoint: {metadata_url}")
            
            # List of popular memecoins to use as reference
            popular_mints = [
                "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
                "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",  # SAMO
                "HCgybxq5Upy8Mccihrp7EsmwwFqYZtrHrsmsKwtGXLgW",  # CATO
            ]
            
            # Add API key as query parameter
            metadata_params = {
                "api-key": HELIUS_API_KEY,
                "limit": 50
            }
            
            timeout = ClientTimeout(total=15)
            
            async with session.get(metadata_url, params=metadata_params, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"Received response from Helius mints API: {str(data)[:200]}...")
                    
                    # Token response structure is different in v1 API
                    tokens = []
                    if isinstance(data, dict) and 'tokens' in data:
                        token_list = data.get('tokens', [])
                        logger.info(f"Found {len(token_list)} tokens in Helius mints response")
                        
                        for token_data in token_list:
                            try:
                                token_info = {
                                    'mint': token_data.get('mint', ''),
                                    'symbol': token_data.get('symbol', ''),
                                    'name': token_data.get('name', ''),
                                }
                                if token_info['mint']:  # Only add if we have a mint address
                                    tokens.append(token_info)
                            except Exception as e:
                                logger.warning(f"Error extracting token data: {str(e)}")
                        
                        if tokens:
                            logger.info(f"Extracted {len(tokens)} tokens from Helius mints")
                            return tokens
                        else:
                            logger.warning("No usable tokens found in Helius mints response")
                    else:
                        logger.warning("Helius mints response invalid or unexpected format")
                else:
                    logger.error(f"Helius mints API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.debug(f"Helius error response: {error_text[:200]}")
                    except:
                        pass
        except Exception as e:
            logger.error(f"Error fetching NFT events from Helius: {str(e)}")
        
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
        
        # Parse recent transactions with enhanced data - use the v0 API
        url = f"{HELIUS_API_URL}/transactions"
        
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
            # Try the enhanced transaction endpoint as a fallback with v0 API
            transaction_url = f"{HELIUS_API_URL}/transactions"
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
        
        # Jupiter token list endpoints
        # Primary endpoint with detailed token info
        detailed_url = "https://token.jup.ag/all"
        # Fallback endpoint if detailed fails
        basic_url = "https://quote-api.jup.ag/v6/tokens"
        
        # Use browser-like headers
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Accept": "application/json"
        }
        
        try:
            timeout = ClientTimeout(total=15)
            # First try the detailed API endpoint
            logger.info(f"Fetching token metadata from Jupiter detailed API: {detailed_url}")
            
            try:
                async with session.get(detailed_url, headers=headers, timeout=timeout) as response:
                    if response.status == 200:
                        data = await response.json()
                        # First check if we have a Jupiter token list
                        if isinstance(data, list) and len(data) > 0:
                            logger.info(f"Found {len(data)} tokens on Jupiter")
                            
                            # Process tokens to ensure they're all properly formatted
                            processed_tokens = []
                            tokens_processed = 0
                            
                            # Limit initial processing to avoid memory issues with large token lists
                            for token in data[:10000]:  # Process a subset for efficiency
                                tokens_processed += 1
                                try:
                                    # Skip tokens that are strings instead of objects
                                    if isinstance(token, str):
                                        continue
                                        
                                    # For some Jupiter API versions, the token info might be nested
                                    if isinstance(token, dict) and 'address' in token:
                                        # Create a standardized token object with required fields
                                        processed_token = {
                                            'mint': token.get('address', ''),
                                            'symbol': token.get('symbol', ''),
                                            'name': token.get('name', token.get('symbol', '')),
                                            'tags': token.get('tags', [])
                                        }
                                        
                                        # Clean symbol and name
                                        if isinstance(processed_token['symbol'], str):
                                            processed_token['symbol'] = processed_token['symbol'].strip()
                                        else:
                                            processed_token['symbol'] = ''
                                            
                                        if isinstance(processed_token['name'], str):
                                            processed_token['name'] = processed_token['name'].strip()
                                        else:
                                            processed_token['name'] = processed_token['symbol'] if processed_token['symbol'] else ''
                                        
                                        # Only add tokens with a valid mint address and symbol
                                        if processed_token['mint'] and processed_token['symbol']:
                                            processed_tokens.append(processed_token)
                                except Exception as e:
                                    logger.warning(f"Error processing Jupiter token: {str(e)}")
                                    continue
                            
                            # Log processing progress
                            logger.info(f"Processed {tokens_processed} out of {len(data)} tokens from Jupiter")
                            logger.info(f"Found {len(processed_tokens)} valid tokens with mint and symbol")
                        
                            # Important: Make sure processed_tokens is not empty
                            if processed_tokens:
                                # First try to get tokens with high potential
                                high_potential_tokens = []
                                for token in processed_tokens[:5000]:  # Limit the search to first 5000 tokens
                                    # Check for tokens that have the right fields
                                    if 'symbol' in token and 'name' in token:
                                        # Extract name and symbol
                                        name = str(token.get('name', '')).lower()
                                        symbol = str(token.get('symbol', '')).lower()
                                        
                                        # Include by name/symbol content
                                        for meme_term in ['meme', 'doge', 'shib', 'inu', 'pepe', 'cat', 'dog', 'frog', 'wojak',
                                                        'elon', 'moon', 'pump', 'chad', 'based', 'rare', 'ai', 'coin']:
                                            if meme_term in name or meme_term in symbol:
                                                high_potential_tokens.append(token)
                                                break
                                
                                # If we found high potential tokens, return them
                                if high_potential_tokens:
                                    logger.info(f"Filtered to {len(high_potential_tokens)} potential meme tokens on Jupiter")
                                    return high_potential_tokens
                                
                                # Otherwise return a sample of all tokens
                                # Since we have a huge list, just return the first 50 tokens that have a symbol
                                sample_tokens = []
                                for token in processed_tokens:
                                    if 'symbol' in token and token.get('symbol'):
                                        sample_tokens.append(token)
                                        if len(sample_tokens) >= 50:
                                            break
                                
                                if sample_tokens:
                                    logger.info(f"Selected {len(sample_tokens)} sample tokens from Jupiter")
                                    return sample_tokens
                                
                                # If we still couldn't get tokens with symbols, just take the first 50
                                sample_tokens = processed_tokens[:50]
                                logger.info(f"Using first {len(sample_tokens)} tokens from Jupiter")
                                return sample_tokens
                            else:
                                logger.warning("No tokens found to process from Jupiter")
                                return []
                        else:
                            logger.warning("Jupiter response invalid or empty")
                            return []
                    else:
                        logger.error(f"Jupiter detailed API request failed with status {response.status}")
                        # Will try fallback API below
            except Exception as e:
                logger.error(f"Error in Jupiter detailed API request: {str(e)}")
                # Will try fallback API below
            
            # If the detailed API failed, try the basic API
            logger.info(f"Trying fallback Jupiter basic API: {basic_url}")
            try:
                async with session.get(basic_url, headers=headers, timeout=timeout) as response:
                    if response.status == 200:
                        data = await response.json()
                        if isinstance(data, list) and data:
                            logger.info(f"Found {len(data)} token addresses in Jupiter basic API")
                            
                            # Extract addresses (tokens are strings in this response)
                            processed_addresses = []
                            for item in data[:5000]:  # Process up to 5000 addresses
                                if isinstance(item, str) and len(item) > 30:  # Basic validation for Solana address
                                    # Convert to a standardized token object with just the mint address
                                    processed_addresses.append({
                                        'mint': item,
                                        'symbol': '',
                                        'name': '',
                                        'tags': []
                                    })
                            
                            if processed_addresses:
                                logger.info(f"Processed {len(processed_addresses)} token addresses from basic Jupiter API")
                                # Just return a reasonable sample
                                return processed_addresses[:100]
                            else:
                                logger.warning("No valid addresses extracted from Jupiter basic API")
                        else:
                            logger.warning("Jupiter basic API response invalid or empty")
                    else:
                        logger.error(f"Jupiter basic API request failed with status {response.status}")
                        try:
                            error_text = await response.text()
                            logger.debug(f"Jupiter basic API error response: {error_text[:200]}")
                        except:
                            pass
            except Exception as e:
                logger.error(f"Error in Jupiter basic API request: {str(e)}")
            
            return []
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
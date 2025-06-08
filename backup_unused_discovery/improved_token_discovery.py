"""
Improved Token Discovery System

This module provides an enhanced token discovery system that properly tracks
previously discovered tokens and ensures new discovery runs find new tokens.
"""

import os
import asyncio
import json
import logging
import random
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Set, Optional

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("improved_discovery")

# Import the enhanced DexScreener client
try:
    # First try direct import
    from enhanced_dexscreener_api import EnhancedDexScreenerClient
    HAVE_DEXSCREENER = True
except ImportError:
    # Try with full path if direct import fails
    try:
        from .enhanced_dexscreener_api import EnhancedDexScreenerClient
        HAVE_DEXSCREENER = True
    except ImportError:
        # If both imports fail, define a simple mock class
        logger.warning("Enhanced DexScreener API client not available, creating placeholder")
        
        class EnhancedDexScreenerClient:
            """Placeholder DexScreener client"""
            
            async def get_trending_tokens(self, chain_id="solana"):
                """Return empty list for trending tokens"""
                logger.warning("Using placeholder DexScreener client, no real data available")
                return []
                
            async def search_tokens(self, search_term, chain_id="solana", force_refresh=False):
                """Return empty list for token search"""
                logger.warning("Using placeholder DexScreener client, no real data available")
                return []
        
        HAVE_DEXSCREENER = True

# Constants
HISTORY_FILE = 'data/discovery_history.json'
DISCOVERY_DIR = 'data'
MAX_TOKENS = 30  # Maximum number of tokens to discover in one run
os.makedirs(DISCOVERY_DIR, exist_ok=True)

class ImprovedTokenDiscovery:
    """
    Improved token discovery system that tracks previously discovered tokens
    and ensures each run finds new tokens.
    """
    
    def __init__(self):
        """Initialize the improved token discovery system"""
        self.dexscreener = EnhancedDexScreenerClient() if HAVE_DEXSCREENER else None
        self.known_token_addresses = self._load_known_tokens()
        
        logger.info(f"Initialized with {len(self.known_token_addresses)} known token addresses")
        
    def _load_known_tokens(self) -> Set[str]:
        """
        Load previously discovered token addresses from history
        
        Returns:
            Set of known token addresses
        """
        known_addresses = set()
        
        # Load addresses from history file
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, 'r') as f:
                    history = json.load(f)
                    known_addresses.update(history.get('addresses', []))
                    logger.info(f"Loaded {len(known_addresses)} addresses from history file")
            except Exception as e:
                logger.error(f"Error loading history file: {str(e)}")
        
        # Load addresses from previous discovery files
        # Load only a few discovery files to reduce history and find more new tokens
        try:
            discovery_files = [f for f in os.listdir(DISCOVERY_DIR) 
                            if f.startswith('discovered_tokens_') and f.endswith('.json')]
            
            # Only load the 5 most recent files to significantly reduce token history
            for file in discovery_files[-5:]:
                file_path = os.path.join(DISCOVERY_DIR, file)
                try:
                    with open(file_path, 'r') as f:
                        tokens = json.load(f)
                        for token in tokens:
                            if 'address' in token and token['address']:
                                known_addresses.add(token['address'])
                except Exception as e:
                    logger.warning(f"Error loading discovery file {file}: {str(e)}")
            
            logger.info(f"Updated known addresses from discovery files, now have {len(known_addresses)}")
        except Exception as e:
            logger.error(f"Error processing discovery files: {str(e)}")
        
        return known_addresses
    
    def _save_known_tokens(self):
        """Save the updated list of known token addresses"""
        try:
            with open(HISTORY_FILE, 'w') as f:
                json.dump({
                    'addresses': list(self.known_token_addresses),
                    'last_updated': datetime.now().isoformat()
                }, f, indent=2)
            logger.info(f"Saved {len(self.known_token_addresses)} known addresses to history file")
        except Exception as e:
            logger.error(f"Error saving history file: {str(e)}")
    
    async def discover_tokens(self, max_tokens: int = 100, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Discover new tokens, filtering out previously discovered ones
        
        Parameters:
            max_tokens: Maximum number of new tokens to discover
            force_refresh: Force refresh the token search cache to get newest tokens
            
        Returns:
            List of newly discovered token data
        """
        # Use trending and meme-specific search terms to find new, high-potential tokens
        # Prioritize trending terms first as they're more likely to find hot new tokens
        trending_terms = [
            "trending", "new", "launch", "presale", "hot", "100x", "moon", "gem",
            "viral", "solana", "memecoin", "airdrop"
        ]
        
        # Secondary meme-related terms to find specific meme tokens
        meme_terms = [
            "pepe", "doge", "shib", "cat", "elon", "inu", "chad", 
            "wojak", "giga", "frog", "meme", "sol", "tele", "froge"
        ]
        
        # Shuffle terms to get different results each time
        random.shuffle(trending_terms)
        random.shuffle(meme_terms)
        
        # Combine terms, prioritizing trending ones first
        search_terms = trending_terms[:5] + meme_terms[:5]
        
        # Always use force refresh to get latest data
        # This helps us find truly new tokens instead of cached results
        force_refresh = True
        logger.info("Using force refresh to get latest token data")
        
        # Keep track of new tokens discovered in this run
        newly_discovered_tokens = []
        newly_discovered_addresses = set()
        
        # Try DexScreener trending API first (most reliable for newest tokens)
        try:
            logger.info("Checking DexScreener trending tokens first")
            if self.dexscreener:
                trending_tokens = await self.dexscreener.get_trending_tokens("solana")
                if trending_tokens and len(trending_tokens) > 0:
                    logger.info(f"Found {len(trending_tokens)} trending tokens")
                    
                    # Process trending tokens, prioritizing newer tokens first
                    sorted_trending = sorted(
                        trending_tokens,
                        key=lambda t: t.get('created_at', 0) or t.get('pairCreatedAt', 0) or 0,
                        reverse=True  # Newest first
                    )
                    
                    # Process trending tokens
                    for token in sorted_trending:
                        # Skip if already discovered in current run
                        address = token.get('address')
                        if not address or address in newly_discovered_addresses:
                            continue
                        
                        # Skip if previously discovered in past runs
                        if address in self.known_token_addresses:
                            continue
                            
                        # Extract creation time to check age
                        created_at = token.get('created_at') or token.get('pairCreatedAt', 0)
                        age_hours = 999  # Default to old
                        if created_at:
                            try:
                                if isinstance(created_at, str):
                                    created_time = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                                else:
                                    created_time = datetime.fromtimestamp(created_at / 1000)
                                    
                                age_hours = (datetime.now() - created_time).total_seconds() / 3600
                            except:
                                pass
                                
                        # Skip tokens older than 72 hours
                        if age_hours > 72:
                            continue
                            
                        # Get market cap
                        market_cap = token.get('fdv') or token.get('marketCap', 0)
                        if isinstance(market_cap, str):
                            try:
                                market_cap = float(market_cap.replace('$', '').replace(',', ''))
                            except:
                                market_cap = 0
                                
                        # Filter for market cap between 70k and 11m
                        if not (70000 <= market_cap <= 11000000):
                            continue
                            
                        # We found a matching token
                        token_data = self._standardize_token_data(token)
                        
                        # Add to discovered tokens
                        newly_discovered_tokens.append(token_data)
                        newly_discovered_addresses.add(address)
                        
                        if len(newly_discovered_tokens) >= max_tokens:
                            break
        except Exception as e:
            logger.error(f"Error getting trending tokens: {e}")
        
        # For each search term, try to find new tokens if we still need more
        for term in search_terms:
            if not self.dexscreener:
                logger.error("DexScreener client not available")
                break
                
            if len(newly_discovered_tokens) >= max_tokens:
                logger.info(f"Reached max_tokens limit ({max_tokens}), stopping search")
                break
            
            logger.info(f"Searching for '{term}' tokens")
            
            try:
                # Use force_refresh to get most recent tokens from the API
                search_tokens = await self.dexscreener.search_tokens(term, chain_id="solana", force_refresh=True)
                if not search_tokens:
                    logger.warning(f"No tokens found for search term '{term}'")
                    continue
                
                logger.info(f"Found {len(search_tokens)} tokens for term '{term}'")
                
                # Process tokens, prioritizing newer tokens first 
                # Sort tokens by creation time (newest first)
                sorted_tokens = sorted(
                    search_tokens, 
                    key=lambda t: t.get('created_at', 0) or t.get('pairCreatedAt', 0) or 0,
                    reverse=True
                )
                
                # Process tokens, adding only new ones
                for token in sorted_tokens:
                    # Skip if already discovered in current run
                    address = token.get('address')
                    if not address or address in newly_discovered_addresses:
                        continue
                    
                    # Skip if previously discovered in past runs
                    if address in self.known_token_addresses:
                        continue
                        
                    # Extract creation time to check age
                    created_at = token.get('created_at') or token.get('pairCreatedAt', 0)
                    age_hours = 999  # Default to old
                    if created_at:
                        try:
                            if isinstance(created_at, str):
                                created_time = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                            else:
                                created_time = datetime.fromtimestamp(created_at / 1000)
                                
                            age_hours = (datetime.now() - created_time).total_seconds() / 3600
                        except:
                            pass
                            
                    # Skip tokens older than 72 hours
                    if age_hours > 72:
                        continue
                        
                    # Get market cap
                    market_cap = token.get('fdv') or token.get('marketCap', 0)
                    if isinstance(market_cap, str):
                        try:
                            market_cap = float(market_cap.replace('$', '').replace(',', ''))
                        except:
                            market_cap = 0
                            
                    # Filter for market cap between 70k and 11m
                    if not (70000 <= market_cap <= 11000000):
                        continue
                    
                    # We found a new matching token
                    # Standardize token format
                    token_data = self._standardize_token_data(token)
                    
                    # Add to discovered tokens
                    newly_discovered_tokens.append(token_data)
                    newly_discovered_addresses.add(address)
                    
                    if len(newly_discovered_tokens) >= max_tokens:
                        break
                
                # If we found enough tokens, stop searching
                if len(newly_discovered_tokens) >= max_tokens:
                    logger.info(f"Found enough tokens ({len(newly_discovered_tokens)}), stopping search")
                    break
                    
                # Add a shorter delay between search terms
                await asyncio.sleep(0.5)
                
            except Exception as e:
                logger.error(f"Error searching for '{term}' tokens: {e}")
                # Continue with next term on error
        
        logger.info(f"Discovered {len(newly_discovered_tokens)} new tokens")
        
        # Save the new discoveries to our known tokens list
        self.known_token_addresses.update(newly_discovered_addresses)
        self._save_known_tokens()
        
        # Save to timestamped file
        self._save_new_discoveries(newly_discovered_tokens)
        
        return newly_discovered_tokens
        
    async def discover_new_tokens(self, max_tokens: int = 30, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Alias for discover_tokens to maintain compatibility with continuous_pipeline.py
        
        Parameters:
            max_tokens: Maximum number of new tokens to discover
            force_refresh: Force refresh the token search cache to get newest tokens
            
        Returns:
            List of newly discovered token data
        """
        return await self.discover_tokens(max_tokens, force_refresh)
        
    async def get_birdeye_trending_tokens(self) -> List[Dict[str, Any]]:
        """
        Get trending tokens from BirdEye
        
        Returns:
            List of trending token data
        """
        logger.info("Getting trending tokens from BirdEye")
        
        try:
            from birdeye_api import BirdEyeClient
            client = BirdEyeClient(api_key=os.environ.get("BIRDEYE_API_KEY", ""))
            tokens = await client.get_trending_tokens(limit=30)
            logger.info(f"Got {len(tokens)} trending tokens from BirdEye")
            return tokens
        except Exception as e:
            logger.error(f"Failed to get BirdEye trending tokens: {e}")
            return []
    
    async def get_tokens_from_all_sources(self) -> List[Dict[str, Any]]:
        """
        Get tokens from all available sources
        
        Returns:
            List of token data from all sources
        """
        logger.info("Getting tokens from all sources")
        all_tokens = []
        
        # Try DexScreener first
        try:
            from dexscreener_discovery import get_dexscreener_tokens
            dexscreener_tokens = await get_dexscreener_tokens()
            if dexscreener_tokens:
                logger.info(f"Got {len(dexscreener_tokens)} tokens from DexScreener")
                for token in dexscreener_tokens:
                    token["source"] = "dexscreener"
                all_tokens.extend(dexscreener_tokens)
        except Exception as e:
            logger.error(f"Failed to get DexScreener tokens: {e}")
        
        # Try alternative sources if we don't have enough tokens
        if len(all_tokens) < MAX_TOKENS:
            try:
                from alt_data_sources import AlternativeDataSources
                alt_sources = AlternativeDataSources()
                alt_tokens = []
                
                # Try Helius
                try:
                    helius_tokens = await alt_sources.fetch_from_helius(limit=20)
                    if helius_tokens:
                        logger.info(f"Got {len(helius_tokens)} tokens from Helius")
                        for token in helius_tokens:
                            token["source"] = "helius"
                        alt_tokens.extend(helius_tokens)
                except Exception as e:
                    logger.error(f"Failed to get Helius tokens: {e}")
                
                # Try Jupiter
                try:
                    jupiter_tokens = await alt_sources.fetch_from_jupiter()
                    if jupiter_tokens:
                        logger.info(f"Got {len(jupiter_tokens)} tokens from Jupiter")
                        for token in jupiter_tokens:
                            token["source"] = "jupiter"
                        alt_tokens.extend(jupiter_tokens)
                except Exception as e:
                    logger.error(f"Failed to get Jupiter tokens: {e}")
                
                # Add unique alternative tokens
                existing_addresses = {t.get("address") for t in all_tokens if t.get("address")}
                for token in alt_tokens:
                    if token.get("address") and token.get("address") not in existing_addresses:
                        all_tokens.append(token)
                        existing_addresses.add(token.get("address"))
                
                await alt_sources.close()
            except Exception as e:
                logger.error(f"Failed to get tokens from alternative sources: {e}")
        
        logger.info(f"Got {len(all_tokens)} tokens from all sources")
        return all_tokens
        # Use trending and meme-specific search terms to find new, high-potential tokens
        # Prioritize trending terms first as they're more likely to find hot new tokens
        trending_terms = [
            "trending", "new", "launch", "presale", "hot", "100x", "moon", "gem",
            "viral", "solana", "memecoin", "airdrop"
        ]
        
        # Secondary meme-related terms to find specific meme tokens
        meme_terms = [
            "pepe", "doge", "shib", "cat", "elon", "inu", "chad", 
            "wojak", "giga", "frog", "meme", "sol", "tele", "froge"
        ]
        
        # Shuffle terms to get different results each time
        random.shuffle(trending_terms)
        random.shuffle(meme_terms)
        
        # Combine terms, prioritizing trending ones first
        search_terms = trending_terms[:5] + meme_terms[:5]
        
        # Always use force refresh to get latest data
        # This helps us find truly new tokens instead of cached results
        force_refresh = True
        logger.info("Using force refresh to get latest token data")
        
        # Keep track of new tokens discovered in this run
        newly_discovered_tokens = []
        newly_discovered_addresses = set()
        
        # Try DexScreener trending API first (most reliable for newest tokens)
        try:
            logger.info("Checking DexScreener trending tokens first")
            if self.dexscreener:
                trending_tokens = await self.dexscreener.get_trending_tokens("solana")
                if trending_tokens and len(trending_tokens) > 0:
                    logger.info(f"Found {len(trending_tokens)} trending tokens")
                    
                    # Process trending tokens, prioritizing newer tokens first
                    sorted_trending = sorted(
                        trending_tokens,
                        key=lambda t: t.get('created_at', 0) or t.get('pairCreatedAt', 0) or 0,
                        reverse=True  # Newest first
                    )
                    
                    # Process trending tokens
                    for token in sorted_trending:
                        # Skip if already discovered in current run
                        address = token.get('address')
                        if not address or address in newly_discovered_addresses:
                            continue
                        
                        # Skip if previously discovered in past runs
                        if address in self.known_token_addresses:
                            continue
                            
                        # Extract creation time to check age
                        created_at = token.get('created_at') or token.get('pairCreatedAt', 0)
                        age_hours = 999  # Default to old
                        if created_at:
                            try:
                                if isinstance(created_at, str):
                                    created_time = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                                else:
                                    created_time = datetime.fromtimestamp(created_at / 1000)
                                    
                                age_hours = (datetime.now() - created_time).total_seconds() / 3600
                            except:
                                pass
                                
                        # Skip tokens older than 72 hours
                        if age_hours > 72:
                            continue
                            
                        # Get market cap
                        market_cap = token.get('fdv') or token.get('marketCap', 0)
                        if isinstance(market_cap, str):
                            try:
                                market_cap = float(market_cap.replace('$', '').replace(',', ''))
                            except:
                                market_cap = 0
                                
                        # Filter for market cap between 70k and 11m
                        if not (70000 <= market_cap <= 11000000):
                            continue
                            
                        # We found a matching token
                        token_data = self._standardize_token_data(token)
                        
                        # Add to discovered tokens
                        newly_discovered_tokens.append(token_data)
                        newly_discovered_addresses.add(address)
                        
                        if len(newly_discovered_tokens) >= max_tokens:
                            break
        except Exception as e:
            logger.error(f"Error getting trending tokens: {e}")
        
        # For each search term, try to find new tokens if we still need more
        for term in search_terms:
            if not self.dexscreener:
                logger.error("DexScreener client not available")
                break
                
            if len(newly_discovered_tokens) >= max_tokens:
                logger.info(f"Reached max_tokens limit ({max_tokens}), stopping search")
                break
            
            logger.info(f"Searching for '{term}' tokens")
            
            try:
                # Use force_refresh to get most recent tokens from the API
                search_tokens = await self.dexscreener.search_tokens(term, chain_id="solana", force_refresh=True)
                if not search_tokens:
                    logger.warning(f"No tokens found for search term '{term}'")
                    continue
                
                logger.info(f"Found {len(search_tokens)} tokens for term '{term}'")
                
                # Process tokens, prioritizing newer tokens first 
                # Sort tokens by creation time (newest first)
                sorted_tokens = sorted(
                    search_tokens, 
                    key=lambda t: t.get('created_at', 0) or t.get('pairCreatedAt', 0) or 0,
                    reverse=True
                )
                
                # Process tokens, adding only new ones
                for token in sorted_tokens:
                    # Skip if already discovered in current run
                    address = token.get('address')
                    if not address or address in newly_discovered_addresses:
                        continue
                    
                    # Skip if previously discovered in past runs
                    if address in self.known_token_addresses:
                        continue
                        
                    # Extract creation time to check age
                    created_at = token.get('created_at') or token.get('pairCreatedAt', 0)
                    age_hours = 999  # Default to old
                    if created_at:
                        try:
                            if isinstance(created_at, str):
                                created_time = datetime.fromisoformat(created_at.replace('Z', '+00:00'))
                            else:
                                created_time = datetime.fromtimestamp(created_at / 1000)
                                
                            age_hours = (datetime.now() - created_time).total_seconds() / 3600
                        except:
                            pass
                            
                    # Skip tokens older than 72 hours
                    if age_hours > 72:
                        continue
                        
                    # Get market cap
                    market_cap = token.get('fdv') or token.get('marketCap', 0)
                    if isinstance(market_cap, str):
                        try:
                            market_cap = float(market_cap.replace('$', '').replace(',', ''))
                        except:
                            market_cap = 0
                            
                    # Filter for market cap between 70k and 11m
                    if not (70000 <= market_cap <= 11000000):
                        continue
                    
                    # We found a new matching token
                    # Standardize token format
                    token_data = self._standardize_token_data(token)
                    
                    # Add to discovered tokens
                    newly_discovered_tokens.append(token_data)
                    newly_discovered_addresses.add(address)
                    
                    if len(newly_discovered_tokens) >= max_tokens:
                        break
                
                # If we found enough tokens, stop searching
                if len(newly_discovered_tokens) >= max_tokens:
                    logger.info(f"Found enough tokens ({len(newly_discovered_tokens)}), stopping search")
                    break
                    
                # Add a shorter delay between search terms
                await asyncio.sleep(0.5)
                
            except Exception as e:
                logger.error(f"Error searching for '{term}' tokens: {e}")
                # Continue with next term on error
        
        logger.info(f"Discovered {len(newly_discovered_tokens)} new tokens")
        
        # Save the new discoveries to our known tokens list
        self.known_token_addresses.update(newly_discovered_addresses)
        self._save_known_tokens()
        
        # Save to timestamped file
        self._save_new_discoveries(newly_discovered_tokens)
        
        return newly_discovered_tokens
    
    def _standardize_token_data(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Standardize token data format
        
        Parameters:
            token: Raw token data
            
        Returns:
            Standardized token data
        """
        # Extract creation time
        created_at = token.get('created_at') or token.get('pairCreatedAt') or (datetime.now() - timedelta(hours=12)).timestamp() * 1000
        
        # Format token data consistently
        return {
            "address": token.get('address') or token.get('tokenAddress'),
            "name": token.get('name') or token.get('tokenName') or "Unknown Token",
            "symbol": token.get('symbol') or token.get('tokenSymbol') or "???",
            "price": token.get('price') or token.get('priceUsd') or "0.0000001",
            "price_change_24h": token.get('priceChange24h') or 0,
            "liquidity": token.get('liquidity') or token.get('liquidity', {}).get('usd', 1000),
            "volume_24h": token.get('volume_24h') or token.get('volume', {}).get('h24', 0),
            "fdv": token.get('fdv') or token.get('marketCap') or 0,
            "created_at": created_at,
            "dex_id": token.get('dex_id') or token.get('dexId') or "unknown",
            "pair_address": token.get('pair_address') or token.get('pairAddress'),
            "source": "dexscreener-search",
            "memecoin_score": self._calculate_memecoin_score(token)
        }
    
    def _calculate_memecoin_score(self, token: Dict[str, Any]) -> int:
        """
        Calculate a score for how likely this is to be a memecoin
        
        Parameters:
            token: Token data
            
        Returns:
            Memecoin score from 0-10
        """
        score = 0
        
        # Check name for meme-related terms
        name = token.get('name', '').lower()
        symbol = token.get('symbol', '').lower()
        
        meme_terms = ['meme', 'pepe', 'doge', 'shib', 'inu', 'cat', 'elon', 'moon', 
                      'chad', 'wojak', 'giga', 'beta', 'frog', 'tele', 'sol']
        
        for term in meme_terms:
            if term in name or term in symbol:
                score += 2
                break
        
        # Check creation time (newer = higher score)
        created_ts = token.get('created_at') or token.get('pairCreatedAt')
        if created_ts:
            try:
                if isinstance(created_ts, str):
                    created_time = datetime.fromisoformat(created_ts.replace('Z', '+00:00'))
                else:
                    created_time = datetime.fromtimestamp(created_ts / 1000)
                
                age_days = (datetime.now() - created_time).total_seconds() / (60 * 60 * 24)
                if age_days < 1:
                    score += 5
                elif age_days < 3:
                    score += 3
                elif age_days < 7:
                    score += 1
            except:
                pass
        
        # Adjust final score to 0-10 range
        return min(10, max(0, score))
    
    def _save_new_discoveries(self, tokens: List[Dict[str, Any]]):
        """
        Save newly discovered tokens to a file
        
        Parameters:
            tokens: List of token data
        """
        if not tokens:
            return
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"discovered_tokens_{timestamp}.json"
        file_path = os.path.join(DISCOVERY_DIR, filename)
        
        try:
            with open(file_path, 'w') as f:
                json.dump(tokens, f, indent=2)
            logger.info(f"Saved {len(tokens)} newly discovered tokens to {file_path}")
            
            # Update consolidated file
            consolidated_path = os.path.join(DISCOVERY_DIR, "discovered_tokens.json")
            with open(consolidated_path, 'w') as f:
                json.dump(tokens, f, indent=2)
            logger.info(f"Updated consolidated tokens file with {len(tokens)} tokens")
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {str(e)}")

async def test_discovery():
    """Test the improved token discovery system"""
    logger.info("Testing improved token discovery")
    
    discovery = ImprovedTokenDiscovery()
    
    # Run discovery
    new_tokens = await discovery.discover_tokens(max_tokens=30)
    
    logger.info(f"Discovery test results:")
    logger.info(f"- Found {len(new_tokens)} new tokens")
    
    # Show a few example tokens
    if new_tokens:
        logger.info("Example tokens:")
        for i, token in enumerate(new_tokens[:5]):
            logger.info(f"[{i+1}] {token.get('name')} ({token.get('symbol')}): {token.get('address')}")
            logger.info(f"    Price: {token.get('price')}, Market Cap: {token.get('fdv')}")
            logger.info(f"    Creation Time: {datetime.fromtimestamp(token.get('created_at', 0)/1000).strftime('%Y-%m-%d %H:%M:%S')}")
    
    return new_tokens

if __name__ == "__main__":
    asyncio.run(test_discovery())
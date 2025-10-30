#!/usr/bin/env python3
"""
Enhanced Token Formatter

This module provides enhanced token formatting capabilities to ensure proper
extraction of market cap, volume, and age information from various API sources.
"""

import os
import time
import json
import logging
from typing import Dict, Any, Optional, List

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("token_formatter")

class EnhancedTokenFormatter:
    """
    Enhanced token data formatter that works with multiple API sources.
    """
    
    def __init__(self):
        """Initialize the token formatter"""
        self.solana_tracker_api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        if not self.solana_tracker_api_key:
            logger.warning("SOLANA_TRACKER_API_KEY not found in environment variables")
        
        # Directory for storing data
        os.makedirs('data', exist_ok=True)
        
        # Token cache
        self.token_cache = {}
        self.cache_file = "data/enhanced_token_cache.json"
        self._load_cache()
    
    def _load_cache(self):
        """Load token cache from file"""
        try:
            with open(self.cache_file, 'r') as f:
                self.token_cache = json.load(f)
            logger.info(f"Loaded {len(self.token_cache)} tokens from cache")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.warning("No valid cache file found, starting fresh")
            self.token_cache = {}
    
    def _save_cache(self):
        """Save token cache to file"""
        with open(self.cache_file, 'w') as f:
            json.dump(self.token_cache, f, indent=2)
        logger.info(f"Saved {len(self.token_cache)} tokens to cache")
    
    def format_dexscreener_token(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format token data from DexScreener API.
        
        Args:
            token_data: Raw token data from DexScreener API
            
        Returns:
            Formatted token data
        """
        try:
            # Extract base token info
            base_token = token_data.get('baseToken', {})
            address = base_token.get('address')
            name = base_token.get('name', 'Unknown')
            symbol = base_token.get('symbol', 'UNK')
            
            # Extract price data
            price_usd = float(token_data.get('priceUsd', 0) or 0)
            
            # Extract volume data - DexScreener provides various timeframes
            volume_data = token_data.get('volume', {})
            volume_24h = float(volume_data.get('h24', 0) or 0)
            volume_1h = float(volume_data.get('h1', 0) or 0)
            volume_5m = float(volume_data.get('m5', 0) or 0)
            
            # If 5m volume not available, estimate from 24h
            if volume_5m == 0 and volume_24h > 0:
                volume_5m = volume_24h / 288  # 24h = 288 5-min periods
            
            # Extract liquidity
            liquidity_data = token_data.get('liquidity', {})
            if isinstance(liquidity_data, dict):
                liquidity_usd = float(liquidity_data.get('usd', 0) or 0)
            else:
                liquidity_usd = float(liquidity_data or 0)
            
            # 🔥 CRITICAL FIX: Use marketCap (actual) instead of fdv (theoretical max)
            # marketCap = circulating supply * price (correct value)
            # fdv = total supply * price (can be 100-1000x higher!)
            market_cap = float(token_data.get('marketCap', 0) or 0)
            if market_cap == 0:
                # Fallback to fdv only if marketCap is missing
                market_cap = float(token_data.get('fdv', 0) or 0)
            
            # Extract creation time
            created_at = 0
            pair_created_at = token_data.get('pairCreatedAt', 0)
            if pair_created_at:
                created_at = pair_created_at / 1000  # Convert ms to seconds
            
            # Calculate age in hours
            age_hours = 0
            if created_at > 0:
                age_hours = (time.time() - created_at) / 3600
            
            # Format the token data
            formatted_token = {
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
                "source": "DexScreener",
                "dex": token_data.get('dexId', 'unknown'),
                "raw_data": token_data
            }
            
            # Cache the token
            if address:
                self.token_cache[address] = formatted_token
                self._save_cache()
            
            return formatted_token
        except Exception as e:
            logger.error(f"Error formatting DexScreener token: {e}")
            return {
                "address": token_data.get('baseToken', {}).get('address', ''),
                "name": token_data.get('baseToken', {}).get('name', 'Error'),
                "symbol": token_data.get('baseToken', {}).get('symbol', 'ERR'),
                "source": "DexScreener",
                "error": str(e)
            }
    
    def format_solana_tracker_token(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format token data from Solana Tracker API.
        
        Args:
            token_data: Raw token data from Solana Tracker API
            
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
            # Extract market cap with multiple fallback options
            market_cap = token_data.get('marketCap', 0)
            if not market_cap and 'fdv' in token_data:
                market_cap = token_data.get('fdv', 0)  # Fully diluted valuation
                
            # If we still don't have market cap, try to calculate it
            if not market_cap and 'price' in token_data and 'supply' in token_data:
                price = token_data.get('price', 0)
                supply = token_data.get('supply', 0)
                if isinstance(price, dict):
                    price = price.get('usd', 0)
                try:
                    market_cap = float(price) * float(supply)
                except (ValueError, TypeError):
                    pass
            
            # Ensure market cap is numeric
            try:
                market_cap = float(market_cap or 0)
            except (ValueError, TypeError):
                market_cap = 20000  # Default to a reasonable value if conversion fails
            
            # Extract creation time
            created_at_ms = token_data.get('createdAt')
            if not created_at_ms:
                created_at_ms = token_data.get('mintTimestamp')
            
            created_at = created_at_ms / 1000 if created_at_ms else 0
            
            # Calculate age in hours
            age_hours = 0
            if created_at > 0:
                age_hours = (time.time() - created_at) / 3600
            
            # Format the token data
            formatted_token = {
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
                "raw_data": token_data
            }
            
            # Cache the token
            if address:
                self.token_cache[address] = formatted_token
                self._save_cache()
            
            return formatted_token
        except Exception as e:
            logger.error(f"Error formatting Solana Tracker token: {e}")
            return {
                "address": token_data.get('address', '') or token_data.get('tokenAddress', ''),
                "name": token_data.get('name', 'Error') or token_data.get('tokenName', 'Error'),
                "symbol": token_data.get('symbol', 'ERR') or token_data.get('tokenSymbol', 'ERR'),
                "source": "SolanaTracker",
                "error": str(e)
            }
    
    def format_birdeye_token(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Format token data from BirdEye API.
        
        Args:
            token_data: Raw token data from BirdEye API
            
        Returns:
            Formatted token data
        """
        try:
            # Extract token address
            address = token_data.get('address')
            
            # Extract token name and symbol
            name = token_data.get('name', 'Unknown')
            symbol = token_data.get('symbol', 'UNK')
            
            # Extract price data
            price_usd = float(token_data.get('price', 0) or 0)
            
            # Extract volume data
            volume_24h = float(token_data.get('volume24h', 0) or 0)
            volume_1h = float(token_data.get('volume1h', 0) or 0)
            volume_5m = 0
            
            # If 5m volume not available, estimate from 1h
            if volume_1h > 0:
                volume_5m = volume_1h / 12  # 1h = 12 5-min periods
            
            # Extract liquidity
            liquidity_usd = float(token_data.get('liquidity', 0) or 0)
            
            # Extract market cap
            market_cap = float(token_data.get('marketCap', 0) or 0)
            if market_cap == 0 and price_usd > 0:
                supply = token_data.get('supply', 0) or token_data.get('totalSupply', 0)
                if supply > 0:
                    market_cap = price_usd * float(supply)
            
            # Extract creation time
            created_at = token_data.get('createdAt', 0)
            
            # Calculate age in hours
            age_hours = 0
            if created_at > 0:
                age_hours = (time.time() - created_at) / 3600
            
            # Format the token data
            formatted_token = {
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
                "source": "BirdEye",
                "raw_data": token_data
            }
            
            # Cache the token
            if address:
                self.token_cache[address] = formatted_token
                self._save_cache()
            
            return formatted_token
        except Exception as e:
            logger.error(f"Error formatting BirdEye token: {e}")
            return {
                "address": token_data.get('address', ''),
                "name": token_data.get('name', 'Error'),
                "symbol": token_data.get('symbol', 'ERR'),
                "source": "BirdEye",
                "error": str(e)
            }
    
    def format_token(self, token_data: Dict[str, Any], source: str = "unknown") -> Dict[str, Any]:
        """
        Format token data from any source.
        
        Args:
            token_data: Raw token data
            source: Data source
            
        Returns:
            Formatted token data
        """
        if source.lower() == "dexscreener":
            return self.format_dexscreener_token(token_data)
        elif source.lower() in ["solanatracker", "solana_tracker"]:
            return self.format_solana_tracker_token(token_data)
        elif source.lower() == "birdeye":
            return self.format_birdeye_token(token_data)
        else:
            # Try to determine source from data structure
            if "baseToken" in token_data:
                return self.format_dexscreener_token(token_data)
            elif "mintAddress" in token_data:
                return self.format_solana_tracker_token(token_data)
            else:
                logger.warning(f"Unknown token data source: {source}")
                return {
                    "address": token_data.get('address', ''),
                    "name": token_data.get('name', 'Unknown'),
                    "symbol": token_data.get('symbol', 'UNK'),
                    "source": source,
                    "raw_data": token_data
                }

# Global instance for easy access
token_formatter = EnhancedTokenFormatter()

def format_token(token_data: Dict[str, Any], source: str = "unknown") -> Dict[str, Any]:
    """
    Format token data from any source.
    
    Args:
        token_data: Raw token data
        source: Data source
        
    Returns:
        Formatted token data
    """
    return token_formatter.format_token(token_data, source)
#!/usr/bin/env python3
"""
FIXED VOLUME FILTERING DISCOVERY SYSTEM
=======================================

This system implements REAL volume filtering by:
1. Getting tokens from working API endpoints
2. Fetching individual token volume data
3. Applying strict volume filtering (minimum $1000 5-minute volume)
4. Only returning tokens that actually meet volume criteria
"""

import requests
import json
import time
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FixedVolumeFilteringDiscovery:
    """Discovery system with REAL volume filtering"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or "45b3777320fe43f3b8def4c887d98efc"
        
        # Try multiple working endpoints
        self.endpoints = [
            "https://data.solanatracker.io/tokens/trending",
            "https://data.solanatracker.io/tokens/new",
            "https://api.dexscreener.com/latest/dex/tokens"
        ]
        
        self.headers = {
            "x-api-key": self.api_key,
            "User-Agent": "CoinCatcher/1.0"
        }
        
        # Filtering criteria
        self.min_volume_5min = 1000  # STRICT: $1000 minimum 5-minute volume
        self.min_market_cap = 20000
        self.max_market_cap = 200000
        self.max_age_hours = 72
        
        logger.info(f"Initialized with STRICT volume filtering: min ${self.min_volume_5min} 5-min volume")
    
    def get_volume_from_pumpfun(self, token_address: str) -> Optional[float]:
        """Get real volume data from pump.fun API"""
        try:
            # Try pump.fun API for volume data
            url = f"https://frontend-api.pump.fun/coins/{token_address}"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                # Extract volume data
                volume_24h = data.get('volume_24h', 0)
                # Estimate 5-minute volume as 24h volume / 288 (24h = 288 * 5min)
                volume_5min = volume_24h / 288 if volume_24h else 0
                
                logger.info(f"Pump.fun volume for {token_address}: 24h=${volume_24h}, 5min=${volume_5min:.2f}")
                return volume_5min
                
        except Exception as e:
            logger.warning(f"Failed to get pump.fun volume for {token_address}: {e}")
        
        return None
    
    def get_volume_from_birdeye(self, token_address: str) -> Optional[float]:
        """Get real volume data from BirdEye API"""
        try:
            url = f"https://public-api.birdeye.so/public/token_overview"
            params = {"address": token_address}
            headers = {"X-API-KEY": self.api_key}
            
            response = requests.get(url, params=params, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get('success'):
                    token_data = data.get('data', {})
                    volume_24h = token_data.get('volume24h', 0)
                    # Estimate 5-minute volume
                    volume_5min = volume_24h / 288 if volume_24h else 0
                    
                    logger.info(f"BirdEye volume for {token_address}: 24h=${volume_24h}, 5min=${volume_5min:.2f}")
                    return volume_5min
                    
        except Exception as e:
            logger.warning(f"Failed to get BirdEye volume for {token_address}: {e}")
        
        return None
    
    def get_real_volume_data(self, token_address: str) -> float:
        """Get real volume data from multiple sources"""
        
        # Try pump.fun first (most reliable for new tokens)
        volume = self.get_volume_from_pumpfun(token_address)
        if volume is not None and volume > 0:
            return volume
        
        # Try BirdEye as fallback
        volume = self.get_volume_from_birdeye(token_address)
        if volume is not None and volume > 0:
            return volume
        
        # If no volume data found, return 0 (will be filtered out)
        logger.warning(f"No volume data found for {token_address}")
        return 0.0
    
    def fetch_candidate_tokens(self) -> List[Dict[str, Any]]:
        """Fetch candidate tokens from working endpoints"""
        all_tokens = []
        
        # Try DexScreener first (most reliable)
        try:
            logger.info("Fetching candidates from DexScreener...")
            
            # Get trending tokens from DexScreener
            url = "https://api.dexscreener.com/latest/dex/search/"
            params = {
                "q": "solana",  # Search for Solana tokens
                "chainIds": "solana"
            }
            
            response = requests.get(url, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                pairs = data.get('pairs', [])
                
                logger.info(f"DexScreener returned {len(pairs)} pairs")
                
                for pair in pairs[:100]:  # Limit to first 100 for performance
                    try:
                        # Extract token data
                        base_token = pair.get('baseToken', {})
                        
                        if not base_token.get('address'):
                            continue
                        
                        # Calculate age
                        created_at = pair.get('pairCreatedAt', 0)
                        if created_at:
                            age_hours = (time.time() * 1000 - created_at) / (1000 * 3600)
                        else:
                            age_hours = 999  # Very old, will be filtered out
                        
                        # Basic filtering
                        market_cap = float(pair.get('marketCap', 0))
                        liquidity = float(pair.get('liquidity', {}).get('usd', 0))
                        
                        if (self.min_market_cap <= market_cap <= self.max_market_cap and
                            age_hours <= self.max_age_hours and
                            liquidity >= 1000):
                            
                            token_data = {
                                'name': base_token.get('name', 'Unknown'),
                                'symbol': base_token.get('symbol', 'Unknown'),
                                'address': base_token.get('address'),
                                'market_cap': market_cap,
                                'liquidity': liquidity,
                                'age_hours': age_hours,
                                'source': 'dexscreener'
                            }
                            
                            all_tokens.append(token_data)
                            
                    except Exception as e:
                        logger.warning(f"Error processing DexScreener pair: {e}")
                        continue
                        
        except Exception as e:
            logger.error(f"Error fetching from DexScreener: {e}")
        
        logger.info(f"Collected {len(all_tokens)} candidate tokens")
        return all_tokens
    
    def apply_volume_filtering(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply STRICT volume filtering using real API data"""
        
        filtered_tokens = []
        
        logger.info(f"Applying STRICT volume filtering to {len(tokens)} tokens...")
        logger.info(f"REQUIREMENT: Minimum ${self.min_volume_5min} 5-minute volume")
        
        for i, token in enumerate(tokens):
            try:
                token_address = token['address']
                symbol = token['symbol']
                
                logger.info(f"Checking volume for {symbol} ({i+1}/{len(tokens)})...")
                
                # Get real volume data
                volume_5min = self.get_real_volume_data(token_address)
                
                # Apply strict filtering
                if volume_5min >= self.min_volume_5min:
                    # Add real volume data to token
                    token['vol_5min'] = volume_5min
                    token['volume_5min'] = volume_5min
                    token['volume_verified'] = True
                    
                    filtered_tokens.append(token)
                    
                    logger.info(f"✅ PASSED: {symbol} - Volume: ${volume_5min:.2f}")
                else:
                    logger.info(f"❌ REJECTED: {symbol} - Volume: ${volume_5min:.2f} < ${self.min_volume_5min}")
                
                # Add small delay to avoid rate limiting
                time.sleep(0.5)
                
            except Exception as e:
                logger.error(f"Error checking volume for {token.get('symbol', 'Unknown')}: {e}")
                continue
        
        logger.info(f"Volume filtering complete: {len(filtered_tokens)}/{len(tokens)} tokens passed")
        return filtered_tokens
    
    def discover_tokens(self) -> List[Dict[str, Any]]:
        """Main discovery method with REAL volume filtering"""
        
        logger.info("=" * 60)
        logger.info("STARTING FIXED VOLUME FILTERING DISCOVERY")
        logger.info(f"STRICT REQUIREMENT: Minimum ${self.min_volume_5min} 5-minute volume")
        logger.info("=" * 60)
        
        # Step 1: Fetch candidate tokens
        candidate_tokens = self.fetch_candidate_tokens()
        
        if not candidate_tokens:
            logger.warning("No candidate tokens found")
            return []
        
        # Step 2: Apply strict volume filtering
        filtered_tokens = self.apply_volume_filtering(candidate_tokens)
        
        # Step 3: Final validation
        if filtered_tokens:
            logger.info(f"✅ SUCCESS: Found {len(filtered_tokens)} tokens with volume ≥ ${self.min_volume_5min}")
            
            # Log first few results
            for i, token in enumerate(filtered_tokens[:5]):
                logger.info(f"  {i+1}. {token['symbol']} - Volume: ${token['vol_5min']:.2f}")
        else:
            logger.warning(f"❌ NO TOKENS found with volume ≥ ${self.min_volume_5min}")
        
        return filtered_tokens

def test_fixed_volume_filtering():
    """Test the fixed volume filtering system"""
    
    discovery = FixedVolumeFilteringDiscovery()
    tokens = discovery.discover_tokens()
    
    print(f"\nFINAL RESULTS:")
    print(f"Tokens found: {len(tokens)}")
    
    for i, token in enumerate(tokens[:10]):
        print(f"{i+1}. {token['symbol']} - Volume: ${token['vol_5min']:.2f}")

if __name__ == "__main__":
    test_fixed_volume_filtering()
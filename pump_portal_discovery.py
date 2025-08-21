#!/usr/bin/env python3
"""
Pump Portal API Integration for Real-Time Token Discovery
Provides faster detection of Pump.fun tokens with Glass Full Foundation monitoring
"""

import os
import requests
import logging
import time
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("pump_portal_discovery")

class PumpPortalDiscovery:
    """
    Real-time Pump.fun token discovery using Pump Portal API
    Focused on catching viral tokens in their launch phase
    """
    
    def __init__(self, api_key: str = None):
        """Initialize Pump Portal discovery system"""
        self.api_key = api_key or "8t83cyjjehwmew2n5wuqax3j5wnkjub389w4cubd61jmeh9n6tj54ttbanjpyv9mddn5ar9g91666jbpegrp6na6f1ap6du66ham6k26ch830hj25dtpgeb1999pgtj1e1k76huga4ykuc544eyhjed6mjy2j85m6jjua9me9jpcw2k6h94ecjjdt6pmpk5dhkmjh2da1kkuf8"
        self.base_url = "https://api.pumpportal.fun"
        
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "User-Agent": "CoinCatcherBot/1.0"
        }
        
        # Track Glass Full Foundation recipients for priority detection
        self.glass_full_recipients = set()
        
        logger.info("Pump Portal Discovery initialized for viral token detection")
    
    def discover_new_tokens(self, limit: int = 50) -> List[Dict[str, Any]]:
        """
        Discover newly launched tokens from Pump.fun platform
        
        Args:
            limit: Maximum number of tokens to fetch
            
        Returns:
            List of token data dictionaries
        """
        try:
            logger.info(f"🔍 Discovering new Pump.fun tokens (limit: {limit})")
            
            url = f"{self.base_url}/tokens/new"
            params = {
                "limit": limit,
                "sort": "created_at",
                "order": "desc",
                "min_market_cap": 10000,  # $10K minimum to catch AURA-like tokens
                "max_age_hours": 2        # Very fresh tokens
            }
            
            response = requests.get(url, headers=self.headers, params=params, timeout=15)
            
            if response.status_code == 200:
                tokens = response.json().get("data", [])
                logger.info(f"✅ Discovered {len(tokens)} new Pump.fun tokens")
                
                # Process and normalize token data
                processed_tokens = []
                for token in tokens:
                    processed_token = self._normalize_token_data(token)
                    if processed_token:
                        processed_tokens.append(processed_token)
                
                return processed_tokens
            else:
                logger.error(f"Pump Portal API error {response.status_code}: {response.text}")
                return []
                
        except Exception as e:
            logger.error(f"Error fetching tokens from Pump Portal: {e}")
            return []
    
    def check_glass_full_foundation(self) -> List[Dict[str, Any]]:
        """
        Check for Glass Full Foundation recipient announcements
        These tokens get priority processing due to institutional backing
        
        Returns:
            List of foundation-backed tokens
        """
        try:
            logger.info("🏛️ Checking Glass Full Foundation recipients")
            
            url = f"{self.base_url}/foundation/recipients"
            response = requests.get(url, headers=self.headers, timeout=10)
            
            if response.status_code == 200:
                recipients = response.json().get("recipients", [])
                
                # Update our tracking set
                for recipient in recipients:
                    token_address = recipient.get("token_address")
                    if token_address:
                        self.glass_full_recipients.add(token_address)
                
                logger.info(f"✅ Found {len(recipients)} Glass Full Foundation recipients")
                return recipients
            else:
                logger.warning(f"Foundation API unavailable: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error checking Glass Full Foundation: {e}")
            return []
    
    def get_trending_tokens(self, timeframe: str = "1h") -> List[Dict[str, Any]]:
        """
        Get trending tokens by volume/activity increase
        
        Args:
            timeframe: "15m", "1h", "4h"
            
        Returns:
            List of trending token data
        """
        try:
            logger.info(f"📈 Fetching trending tokens ({timeframe} timeframe)")
            
            url = f"{self.base_url}/tokens/trending"
            params = {
                "timeframe": timeframe,
                "min_volume_change": 500,  # 500% volume increase minimum
                "limit": 20
            }
            
            response = requests.get(url, headers=self.headers, params=params, timeout=10)
            
            if response.status_code == 200:
                trending = response.json().get("data", [])
                logger.info(f"✅ Found {len(trending)} trending tokens")
                
                # Normalize and add trending flag
                processed_tokens = []
                for token in trending:
                    processed_token = self._normalize_token_data(token)
                    if processed_token:
                        processed_token["trending"] = True
                        processed_token["trend_timeframe"] = timeframe
                        processed_tokens.append(processed_token)
                
                return processed_tokens
            else:
                logger.warning(f"Trending API error: {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Error fetching trending tokens: {e}")
            return []
    
    def _normalize_token_data(self, raw_token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Normalize Pump Portal token data to our standard format
        
        Args:
            raw_token: Raw token data from Pump Portal API
            
        Returns:
            Normalized token data or None if invalid
        """
        try:
            # Extract required fields
            address = raw_token.get("address")
            name = raw_token.get("name") or raw_token.get("symbol", "Unknown")
            symbol = raw_token.get("symbol", "")
            
            if not address or not name:
                return None
            
            # Normalize to our expected format
            normalized = {
                "address": address,
                "name": name,
                "symbol": symbol,
                "market_cap": raw_token.get("market_cap", 0),
                "liquidity": raw_token.get("liquidity", 0),
                "volume_24h": raw_token.get("volume_24h", 0),
                "volume_5m": raw_token.get("volume_5m", 0),
                "price": raw_token.get("price", 0),
                "created_at": raw_token.get("created_at", time.time()),
                "age_hours": (time.time() - raw_token.get("created_at", time.time())) / 3600,
                "source": "pump_portal",
                "platform": "pump.fun",
                
                # Special flags
                "glass_full_recipient": address in self.glass_full_recipients,
                "pump_fun_token": True
            }
            
            return normalized
            
        except Exception as e:
            logger.error(f"Error normalizing token data: {e}")
            return None
    
    def is_glass_full_recipient(self, token_address: str) -> bool:
        """Check if token is a Glass Full Foundation recipient"""
        return token_address in self.glass_full_recipients

# Example usage and testing
if __name__ == "__main__":
    discoverer = PumpPortalDiscovery()
    
    # Test token discovery
    tokens = discoverer.discover_new_tokens(limit=10)
    print(f"Discovered {len(tokens)} tokens")
    
    # Test foundation check
    recipients = discoverer.check_glass_full_foundation()
    print(f"Found {len(recipients)} foundation recipients")
    
    # Test trending
    trending = discoverer.get_trending_tokens("1h")
    print(f"Found {len(trending)} trending tokens")
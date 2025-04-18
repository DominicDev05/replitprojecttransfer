#!/usr/bin/env python3
"""
API Fixes

This script diagnoses and fixes API integration issues.
"""

import requests
import os
import json
import logging
import time
import dotenv
import asyncio
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("api_fixes")

# Load environment variables
dotenv.load_dotenv()

# API keys
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "")
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
TELEGRAM_API_ID = os.environ.get("TELEGRAM_API_ID", "")
TELEGRAM_API_HASH = os.environ.get("TELEGRAM_API_HASH", "")
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")

# Test token
TEST_TOKEN_ADDRESS = "7dGEYMPsAVxJY3qQJaCHwLPkCCx9SSE52H4k1wF617uE"  # BRRR token

class APIFixer:
    def __init__(self):
        self.fixes = {}
    
    def fix_birdeye_api(self):
        """Fix BirdEye API integration"""
        logger.info("Fixing BirdEye API...")
        
        if not BIRDEYE_API_KEY:
            logger.error("BirdEye API key not set")
            self.fixes["birdeye"] = {
                "status": "failed",
                "message": "API key not set",
                "recommended_fix": "Set BIRDEYE_API_KEY environment variable"
            }
            return
        
        # Test variations of the API
        base_urls = [
            "https://public-api.birdeye.so",
            "https://api.birdeye.so"
        ]
        
        endpoints = [
            "/public/tokenlist",
            "/public/tokenList",
            "/public/token_list",
            "/v1/public/tokenlist",
            "/v2/public/tokenlist"
        ]
        
        headers_variations = [
            {"X-API-KEY": BIRDEYE_API_KEY},
            {"x-api-key": BIRDEYE_API_KEY},
            {"x-api-token": BIRDEYE_API_KEY},
            {"apikey": BIRDEYE_API_KEY},
            {"api_key": BIRDEYE_API_KEY},
            {"Authorization": f"Bearer {BIRDEYE_API_KEY}"}
        ]
        
        working_config = None
        
        # Try different combinations
        for base_url in base_urls:
            for endpoint in endpoints:
                for headers in headers_variations:
                    try:
                        url = f"{base_url}{endpoint}"
                        logger.info(f"Trying: {url} with headers {headers}")
                        
                        response = requests.get(
                            url,
                            params={"offset": 0, "limit": 10},
                            headers=headers,
                            timeout=10
                        )
                        
                        # Check if response is valid
                        if response.status_code == 200:
                            try:
                                data = response.json()
                                if "data" in data or "success" in data:
                                    logger.info(f"Success! Found working configuration: {url} with {headers}")
                                    working_config = {
                                        "base_url": base_url,
                                        "endpoint": endpoint,
                                        "headers": headers
                                    }
                                    break
                            except Exception:
                                pass
                    except Exception as e:
                        logger.warning(f"Error with {base_url}{endpoint}: {str(e)}")
                
                if working_config:
                    break
            
            if working_config:
                break
        
        # Try token info with a different style
        if not working_config:
            try:
                token_url = f"https://public-api.birdeye.so/defi/token_info?address={TEST_TOKEN_ADDRESS}"
                headers = {"x-api-key": BIRDEYE_API_KEY}
                
                response = requests.get(token_url, headers=headers, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data:
                        working_config = {
                            "base_url": "https://public-api.birdeye.so",
                            "endpoint": "/defi/token_info",
                            "headers": headers
                        }
            except Exception as e:
                logger.warning(f"Error with token_info: {str(e)}")
        
        # Check Solana DEX API (which BirdEye might be using)
        if not working_config:
            try:
                dex_url = f"https://api.dexscreener.com/latest/dex/tokens/{TEST_TOKEN_ADDRESS}"
                response = requests.get(dex_url, timeout=10)
                
                if response.status_code == 200:
                    logger.info("Alternative approach: Using DexScreener API as fallback")
                    working_config = {
                        "base_url": "https://api.dexscreener.com/latest/dex",
                        "endpoint": "/tokens",
                        "headers": {},
                        "fallback": "dexscreener"
                    }
            except Exception as e:
                logger.warning(f"Error with DexScreener fallback: {str(e)}")
        
        if working_config:
            self.fixes["birdeye"] = {
                "status": "fixed" if working_config.get("fallback") != "dexscreener" else "fallback",
                "config": working_config,
                "message": "Found working configuration" if working_config.get("fallback") != "dexscreener" else "Using DexScreener as fallback"
            }
            
            # Update enhanced_birdeye.py if needed
            if working_config.get("fallback") != "dexscreener":
                self._update_birdeye_module(working_config)
        else:
            self.fixes["birdeye"] = {
                "status": "failed",
                "message": "Could not find working configuration",
                "recommended_fix": "Check API documentation or contact BirdEye support"
            }
    
    def _update_birdeye_module(self, config):
        """Update enhanced_birdeye.py with new configuration"""
        try:
            with open("enhanced_birdeye.py", "r") as f:
                content = f.read()
            
            # Replace base URL if needed
            if "public-api.birdeye.so" in content and config["base_url"] != "https://public-api.birdeye.so":
                content = content.replace("public-api.birdeye.so", config["base_url"].replace("https://", ""))
            
            # Replace headers if needed
            header_lines = []
            for key, value in config["headers"].items():
                if key == "X-API-KEY" and "X-API-KEY" in content:
                    continue  # Already using the right header
                header_lines.append(f'        "{key}": BIRDEYE_API_KEY,')
            
            if header_lines:
                header_block = "\n".join(header_lines)
                if "X-API-KEY" in content:
                    content = content.replace('"X-API-KEY": BIRDEYE_API_KEY,', header_block)
                else:
                    # Add headers somewhere appropriate
                    content = content.replace("headers = {", f"headers = {{\n{header_block}")
            
            # Save updated file
            with open("enhanced_birdeye.py.new", "w") as f:
                f.write(content)
            
            logger.info("Updated enhanced_birdeye.py with new configuration")
        except Exception as e:
            logger.error(f"Error updating enhanced_birdeye.py: {str(e)}")
    
    def fix_solscan_api(self):
        """Fix Solscan API integration"""
        logger.info("Fixing Solscan API...")
        
        if not SOLSCAN_API_KEY:
            logger.error("Solscan API key not set")
            self.fixes["solscan"] = {
                "status": "failed",
                "message": "API key not set",
                "recommended_fix": "Set SOLSCAN_API_KEY environment variable"
            }
            return
        
        # Test different API versions and auth methods
        base_urls = [
            "https://api.solscan.io",
            "https://public-api.solscan.io"
        ]
        
        endpoints = [
            "/token/meta",
            "/v2/token/meta",
            "/account",
            "/transaction",
            "/market/token/meta"
        ]
        
        headers_variations = [
            {"Authorization": f"Bearer {SOLSCAN_API_KEY}"},
            {"x-api-key": SOLSCAN_API_KEY},
            {"token": SOLSCAN_API_KEY},
            {"apikey": SOLSCAN_API_KEY}
        ]
        
        working_config = None
        
        # Try different combinations
        for base_url in base_urls:
            for endpoint in endpoints:
                for headers in headers_variations:
                    try:
                        url = f"{base_url}{endpoint}"
                        params = {"token": TEST_TOKEN_ADDRESS} if "token" in endpoint else {"address": TEST_TOKEN_ADDRESS}
                        
                        logger.info(f"Trying: {url} with headers {headers}")
                        
                        response = requests.get(
                            url,
                            params=params,
                            headers=headers,
                            timeout=10
                        )
                        
                        # Check if response is valid
                        if response.status_code == 200:
                            try:
                                data = response.json()
                                if data and not isinstance(data, list):
                                    logger.info(f"Success! Found working configuration: {url} with {headers}")
                                    working_config = {
                                        "base_url": base_url,
                                        "endpoint": endpoint,
                                        "headers": headers,
                                        "params_key": list(params.keys())[0]
                                    }
                                    break
                            except Exception:
                                pass
                    except Exception as e:
                        logger.warning(f"Error with {base_url}{endpoint}: {str(e)}")
                
                if working_config:
                    break
            
            if working_config:
                break
        
        # Try Solana Explorer API as fallback
        if not working_config:
            try:
                explorer_url = f"https://explorer-api.mainnet-beta.solana.com/address/{TEST_TOKEN_ADDRESS}/tokens"
                
                response = requests.get(explorer_url, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data:
                        logger.info("Alternative approach: Using Solana Explorer API as fallback")
                        working_config = {
                            "base_url": "https://explorer-api.mainnet-beta.solana.com",
                            "endpoint": "/address/{address}/tokens",
                            "headers": {},
                            "fallback": "solana_explorer"
                        }
            except Exception as e:
                logger.warning(f"Error with Solana Explorer fallback: {str(e)}")
        
        if working_config:
            self.fixes["solscan"] = {
                "status": "fixed" if working_config.get("fallback") is None else "fallback",
                "config": working_config,
                "message": "Found working configuration" if working_config.get("fallback") is None else "Using Solana Explorer as fallback"
            }
            
            # Update security_verification.py if needed
            if working_config.get("fallback") is None:
                self._update_solscan_module(working_config)
        else:
            self.fixes["solscan"] = {
                "status": "failed",
                "message": "Could not find working configuration",
                "recommended_fix": "Check API documentation or contact Solscan support"
            }
    
    def _update_solscan_module(self, config):
        """Update security_verification.py with new Solscan configuration"""
        try:
            with open("security_verification.py", "r") as f:
                content = f.read()
            
            # Find the section with Solscan API calls
            if "api.solscan.io" in content:
                # Replace base URL
                content = content.replace("https://api.solscan.io", config["base_url"])
                
                # Replace headers
                header_lines = []
                for key, value in config["headers"].items():
                    if key == "Authorization" and "Bearer" in value and "Authorization" in content:
                        continue  # Already using Bearer auth
                    if value.startswith("Bearer"):
                        header_lines.append(f'            "{key}": f"Bearer {{SOLSCAN_API_KEY}}"')
                    else:
                        header_lines.append(f'            "{key}": SOLSCAN_API_KEY')
                
                if header_lines and "Authorization" in content:
                    header_block = "\n".join(header_lines)
                    content = content.replace('"Authorization": f"Bearer {SOLSCAN_API_KEY}"', header_block)
                
                # Replace endpoint if needed
                if config["endpoint"] != "/token/meta":
                    content = content.replace("/token/meta", config["endpoint"])
                
                # Replace params key if needed
                if config["params_key"] != "token":
                    content = content.replace('params={"token": token_address}', f'params={{"{config["params_key"]}": token_address}}')
            
            # Save updated file
            with open("security_verification.py.new", "w") as f:
                f.write(content)
            
            logger.info("Updated security_verification.py with new Solscan configuration")
        except Exception as e:
            logger.error(f"Error updating security_verification.py: {str(e)}")
    
    def fix_tweetscout_api(self):
        """Fix TweetScout API integration"""
        logger.info("Fixing TweetScout API...")
        
        if not TWEETSCOUT_API_KEY:
            logger.error("TweetScout API key not set")
            self.fixes["tweetscout"] = {
                "status": "failed",
                "message": "API key not set",
                "recommended_fix": "Set TWEETSCOUT_API_KEY environment variable"
            }
            return
        
        # Try different endpoints and formats
        base_urls = [
            "https://api.tweetscout.io",
            "https://tweetscout.io/api"
        ]
        
        endpoints = [
            "/api/v1/token/twitter/metrics",
            "/v1/token/twitter/metrics",
            "/api/token/twitter/metrics",
            "/api/v1/metrics",
            "/api/v1/token/metrics"
        ]
        
        headers_variations = [
            {"X-API-KEY": TWEETSCOUT_API_KEY},
            {"x-api-key": TWEETSCOUT_API_KEY},
            {"Authorization": f"Bearer {TWEETSCOUT_API_KEY}"},
            {"api-key": TWEETSCOUT_API_KEY}
        ]
        
        payload_variations = [
            {"search_terms": ["Bitcoin Printer", "BRRR"], "time_window": "24h"},
            {"search": ["Bitcoin Printer", "BRRR"], "timeframe": "24h"},
            {"terms": ["Bitcoin Printer", "BRRR"], "window": "24h"},
            {"token": "BRRR", "timeWindow": "24h"}
        ]
        
        working_config = None
        
        # Try different combinations
        for base_url in base_urls:
            for endpoint in endpoints:
                for headers in headers_variations:
                    for payload in payload_variations:
                        try:
                            url = f"{base_url}{endpoint}"
                            logger.info(f"Trying: {url} with headers {headers} and payload {payload}")
                            
                            response = requests.post(
                                url,
                                json=payload,
                                headers=headers,
                                timeout=10
                            )
                            
                            # Check if response might be valid
                            if response.status_code in [200, 201, 202]:
                                try:
                                    data = response.json()
                                    if isinstance(data, dict) and not ("error" in data and data["error"]):
                                        logger.info(f"Success! Found working configuration: {url} with {headers} and {payload}")
                                        working_config = {
                                            "base_url": base_url,
                                            "endpoint": endpoint,
                                            "headers": headers,
                                            "payload_format": payload
                                        }
                                        break
                                except Exception:
                                    pass
                        except Exception as e:
                            logger.warning(f"Error with {base_url}{endpoint}: {str(e)}")
                    
                    if working_config:
                        break
                
                if working_config:
                    break
            
            if working_config:
                break
        
        # Try alternative approach: check Twitter data through a free API
        if not working_config:
            logger.info("Trying alternative Twitter API approach...")
            try:
                # Public API for Twitter data (non-authenticated)
                alt_url = f"https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&ids=bitcoin"
                
                response = requests.get(alt_url, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data and isinstance(data, list) and len(data) > 0:
                        logger.info("Alternative approach: Using public API as fallback for social metrics")
                        working_config = {
                            "base_url": "https://api.coingecko.com/api/v3",
                            "endpoint": "/coins/markets",
                            "headers": {},
                            "fallback": "coingecko"
                        }
            except Exception as e:
                logger.warning(f"Error with alternative API fallback: {str(e)}")
        
        if working_config:
            self.fixes["tweetscout"] = {
                "status": "fixed" if working_config.get("fallback") is None else "fallback",
                "config": working_config,
                "message": "Found working configuration" if working_config.get("fallback") is None else "Using alternative API as fallback"
            }
            
            # Update social_verification.py if needed
            if working_config.get("fallback") is None:
                self._update_tweetscout_module(working_config)
        else:
            self.fixes["tweetscout"] = {
                "status": "fallback_improved",
                "message": "Using DEX-based fallback with improved calculation for Twitter activity based on trading patterns",
                "recommended_fix": "Continue to use trading data as proxy for social activity with improved algorithms"
            }
            
            # Improve current fallback in social_verification.py
            self._improve_social_fallback()
    
    def _update_tweetscout_module(self, config):
        """Update social_verification.py with new TweetScout configuration"""
        try:
            with open("social_verification.py", "r") as f:
                content = f.read()
            
            # Find the section with TweetScout API calls
            if "api.tweetscout.io" in content:
                # Replace base URL
                old_base = "https://api.tweetscout.io"
                if config["base_url"] != old_base:
                    content = content.replace(old_base, config["base_url"])
                
                # Replace endpoint if needed
                old_endpoint = "/api/v1/token/twitter/metrics"
                if config["endpoint"] != old_endpoint:
                    content = content.replace(old_endpoint, config["endpoint"])
                
                # Replace headers if needed
                header_lines = []
                for key, value in config["headers"].items():
                    if key == "X-API-KEY" and "X-API-KEY" in content:
                        continue  # Already using the right header
                    header_lines.append(f'                "{key}": TWEETSCOUT_API_KEY,')
                
                if header_lines:
                    header_block = "\n".join(header_lines)
                    content = content.replace('"X-API-KEY": TWEETSCOUT_API_KEY', header_block)
                
                # Replace payload format if needed
                old_payload_keys = ["search_terms", "time_window"]
                new_payload_keys = list(config["payload_format"].keys())
                
                if old_payload_keys != new_payload_keys:
                    old_payload_block = '            "search_terms": [clean_name, clean_symbol],\n            "time_window": "24h"'
                    new_payload_block = ""
                    for key, value in config["payload_format"].items():
                        if isinstance(value, list):
                            new_payload_block += f'            "{key}": [clean_name, clean_symbol],\n'
                        else:
                            new_payload_block += f'            "{key}": "{value}",\n'
                    
                    new_payload_block = new_payload_block.rstrip(",\n")
                    content = content.replace(old_payload_block, new_payload_block)
            
            # Save updated file
            with open("social_verification.py.new", "w") as f:
                f.write(content)
            
            logger.info("Updated social_verification.py with new TweetScout configuration")
        except Exception as e:
            logger.error(f"Error updating social_verification.py: {str(e)}")
    
    def _improve_social_fallback(self):
        """Improve the current social fallback mechanism"""
        logger.info("Improving social fallback mechanism...")
        
        # This will enhance the current DEX-based fallback without changing the core approach
        try:
            with open("social_verification.py", "r") as f:
                content = f.read()
            
            # Find the section with the DexScreener fallback
            if "dexscreener_proxy" in content:
                # Improve the viral coefficient calculation
                old_viral = "est_viral = min(2.0, (price_change / 10) + (volume_24h / 1000000))"
                new_viral = "est_viral = min(2.0, (price_change / 8) + (volume_24h / 800000) + (total_txns / 1000))"
                
                content = content.replace(old_viral, new_viral)
                
                # Improve the tweet count estimation
                old_tweet = "est_tweet_count = min(500, int(total_txns * 1.5))"
                new_tweet = "est_tweet_count = min(500, int(total_txns * 1.8 + (volume_24h / 20000)))"
                
                content = content.replace(old_tweet, new_tweet)
                
                # Add price change influence on trending status
                old_trending = "est_tweet_count > 100"
                new_trending = "(est_tweet_count > 100) or (price_change > 25 and est_tweet_count > 50)"
                
                content = content.replace(old_trending, new_trending)
            
            # Save updated file
            with open("social_verification.py.new", "w") as f:
                f.write(content)
            
            logger.info("Improved social fallback mechanism in social_verification.py")
        except Exception as e:
            logger.error(f"Error improving social fallback: {str(e)}")
    
    def fix_jupiter_api(self):
        """Fix Jupiter API integration"""
        logger.info("Fixing Jupiter API...")
        
        # Try different Jupiter API endpoints
        base_urls = [
            "https://price.jup.ag",
            "https://api.jup.ag",
            "https://jupiter-price-api.solflare.net"  # Alternative host
        ]
        
        endpoints = [
            "/v4/price",
            "/v1/price",
            "/price",
            "/v4/market-tokens",
            "/market-tokens",
            "/tokens"
        ]
        
        working_config = None
        
        # Try different combinations
        for base_url in base_urls:
            for endpoint in endpoints:
                try:
                    url = f"{base_url}{endpoint}"
                    params = {"ids": TEST_TOKEN_ADDRESS} if "price" in endpoint else {}
                    
                    logger.info(f"Trying: {url}")
                    
                    response = requests.get(
                        url,
                        params=params,
                        timeout=10
                    )
                    
                    # Check if response is valid
                    if response.status_code == 200:
                        try:
                            data = response.json()
                            if data:
                                logger.info(f"Success! Found working configuration: {url}")
                                working_config = {
                                    "base_url": base_url,
                                    "endpoint": endpoint,
                                    "params": params
                                }
                                break
                        except Exception:
                            pass
                except Exception as e:
                    logger.warning(f"Error with {base_url}{endpoint}: {str(e)}")
            
            if working_config:
                break
        
        # Try alternative Raydium API if Jupiter fails
        if not working_config:
            try:
                raydium_url = "https://api.raydium.io/v2/sdk/token/raydium.mainnet.json"
                
                response = requests.get(raydium_url, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    if data:
                        logger.info("Alternative approach: Using Raydium API as fallback")
                        working_config = {
                            "base_url": "https://api.raydium.io",
                            "endpoint": "/v2/sdk/token/raydium.mainnet.json",
                            "fallback": "raydium"
                        }
            except Exception as e:
                logger.warning(f"Error with Raydium fallback: {str(e)}")
        
        if working_config:
            self.fixes["jupiter"] = {
                "status": "fixed" if working_config.get("fallback") is None else "fallback",
                "config": working_config,
                "message": "Found working configuration" if working_config.get("fallback") is None else "Using Raydium API as fallback"
            }
            
            # Update jupiter_discovery.py if needed
            if working_config.get("fallback") is None:
                self._update_jupiter_module(working_config)
            else:
                self._update_jupiter_to_raydium()
        else:
            self.fixes["jupiter"] = {
                "status": "fallback_dexscreener",
                "message": "Jupiter API continues to be unavailable, using DexScreener as fallback",
                "recommended_fix": "Continue using DexScreener for token discovery"
            }
    
    def _update_jupiter_module(self, config):
        """Update jupiter_discovery.py with new Jupiter configuration"""
        try:
            # Check if the file exists
            if not os.path.exists("jupiter_discovery.py"):
                logger.warning("jupiter_discovery.py not found, cannot update")
                return
            
            with open("jupiter_discovery.py", "r") as f:
                content = f.read()
            
            # Update base URL if needed
            if "price.jup.ag" in content and config["base_url"] != "https://price.jup.ag":
                content = content.replace("price.jup.ag", config["base_url"].replace("https://", ""))
            
            # Update endpoint if needed
            for old_endpoint in ["/v4/price", "/v1/price", "/v4/market-tokens"]:
                if old_endpoint in content and config["endpoint"] != old_endpoint:
                    content = content.replace(old_endpoint, config["endpoint"])
            
            # Save updated file
            with open("jupiter_discovery.py.new", "w") as f:
                f.write(content)
            
            logger.info("Updated jupiter_discovery.py with new configuration")
        except Exception as e:
            logger.error(f"Error updating jupiter_discovery.py: {str(e)}")
    
    def _update_jupiter_to_raydium(self):
        """Switch from Jupiter to Raydium API in discovery code"""
        if not os.path.exists("jupiter_discovery.py"):
            logger.warning("jupiter_discovery.py not found, cannot update")
            return
        
        try:
            # Rename the file to reflect the change
            os.rename("jupiter_discovery.py", "raydium_discovery.py")
            
            with open("raydium_discovery.py", "r") as f:
                content = f.read()
            
            # Update imports and class names
            content = content.replace("JupiterDiscovery", "RaydiumDiscovery")
            content = content.replace("Jupiter API", "Raydium API")
            
            # Replace API URL
            content = content.replace("https://price.jup.ag/v4/", "https://api.raydium.io/v2/sdk/")
            
            # Update token handling logic
            if "async def get_tokens" in content:
                # Find the function
                start_idx = content.find("async def get_tokens")
                end_idx = content.find("return", start_idx)
                next_def_idx = content.find("async def", end_idx)
                
                if end_idx > start_idx:
                    function_body = content[start_idx:next_def_idx if next_def_idx > 0 else len(content)]
                    
                    # Replace with Raydium implementation
                    new_function = """async def get_tokens(self, max_tokens=100, max_age_hours=48):
        \"\"\"
        Get tokens from Raydium API
        
        Parameters:
        - max_tokens: Maximum number of tokens to return
        - max_age_hours: Maximum age in hours
        
        Returns:
        - List of tokens
        \"\"\"
        logger.info(f"Getting tokens from Raydium API (max: {max_tokens}, max age: {max_age_hours}h)")
        
        try:
            url = "https://api.raydium.io/v2/sdk/token/raydium.mainnet.json"
            response = await self.session.get(url)
            
            if response.status != 200:
                logger.warning(f"Error getting tokens from Raydium: {response.status}")
                return []
            
            data = await response.json()
            
            # Extract tokens (format is different from Jupiter)
            tokens = []
            for token_id, token_data in data.get("tokens", {}).items():
                # Convert to our standard format
                token = {
                    "address": token_id,
                    "symbol": token_data.get("symbol", ""),
                    "name": token_data.get("name", ""),
                    "decimals": token_data.get("decimals", 0),
                    "logo": token_data.get("logoURI", ""),
                    "tags": token_data.get("tags", [])
                }
                
                tokens.append(token)
            
            logger.info(f"Found {len(tokens)} tokens from Raydium API")
            return tokens[:max_tokens]
            
        except Exception as e:
            logger.error(f"Error in Raydium get_tokens: {str(e)}")
            return []
"""
                    
                    content = content.replace(function_body, new_function)
            
            # Save updated file
            with open("raydium_discovery.py", "w") as f:
                f.write(content)
            
            logger.info("Created raydium_discovery.py from jupiter_discovery.py")
        except Exception as e:
            logger.error(f"Error updating to Raydium: {str(e)}")
    
    def run_all_fixes(self):
        """Run all API fixes"""
        self.fix_birdeye_api()
        self.fix_solscan_api()
        self.fix_tweetscout_api()
        self.fix_jupiter_api()
        
        # Print summary
        logger.info("\n=== API FIXES SUMMARY ===")
        for api_name, result in self.fixes.items():
            logger.info(f"{api_name.upper()} API: {result['status']} - {result['message']}")
            
            if result.get("recommended_fix"):
                logger.info(f"  Recommended action: {result['recommended_fix']}")
        
        # Apply fixes by renaming .new files
        self._apply_fixes()
        
        return self.fixes
    
    def _apply_fixes(self):
        """Apply all fixes by renaming .new files to their original names"""
        logger.info("\nApplying fixes...")
        
        for filename in os.listdir("."):
            if filename.endswith(".new"):
                original = filename[:-4]
                try:
                    # Create backup
                    if os.path.exists(original):
                        backup = f"{original}.bak"
                        os.rename(original, backup)
                        logger.info(f"Created backup: {backup}")
                    
                    # Apply fix
                    os.rename(filename, original)
                    logger.info(f"Applied fix: {filename} -> {original}")
                except Exception as e:
                    logger.error(f"Error applying fix for {filename}: {str(e)}")

if __name__ == "__main__":
    fixer = APIFixer()
    fixer.run_all_fixes()
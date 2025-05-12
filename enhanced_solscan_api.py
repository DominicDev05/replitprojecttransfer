#!/usr/bin/env python3
"""
Enhanced Solscan API Integration

This module provides improved Solscan API access with browser-like headers
to bypass Cloudflare protection and handle rate limits gracefully.
"""

import os
import json
import time
import random
import logging
import asyncio
import aiohttp
from aiohttp import ClientTimeout, ClientSession
from typing import Dict, Any, Optional, List, Union

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Solscan API configuration
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
SOLSCAN_BASE_URL = "https://api.solscan.io"
SOLSCAN_PUBLIC_URL = "https://public-api.solscan.io"

# Endpoints
TOKEN_INFO_ENDPOINT = f"{SOLSCAN_BASE_URL}/token/meta"
TOKEN_HOLDERS_ENDPOINT = f"{SOLSCAN_BASE_URL}/token/holders"
TOKEN_MARKET_ENDPOINT = f"{SOLSCAN_BASE_URL}/market"
TOKEN_CREATION_ENDPOINT = f"{SOLSCAN_PUBLIC_URL}/token/created_date"


class SolscanAPI:
    """Enhanced Solscan API client with improved reliability"""
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize the Solscan API client"""
        self.api_key = api_key or SOLSCAN_API_KEY
        self.session = None
        self._last_request_time = 0
        self.min_request_interval = 0.5  # Minimum time between requests in seconds
        self.success_count = 0
        self.error_count = 0
        self.retry_count = 0
        
    async def ensure_session(self) -> ClientSession:
        """Ensure an active session exists"""
        if self.session is None or self.session.closed:
            self.session = ClientSession()
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    def get_browser_headers(self) -> Dict[str, str]:
        """
        Get browser-like headers to bypass Cloudflare protection
        """
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Referer": "https://solscan.io/",
            "Origin": "https://solscan.io",
            "DNT": "1",
            "Connection": "keep-alive",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-site",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache"
        }
        
        # Add API key if available
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
            
        return headers
    
    async def rate_limit_delay(self):
        """
        Implement rate limiting to avoid 429 errors
        """
        elapsed = time.time() - self._last_request_time
        if elapsed < self.min_request_interval:
            delay = self.min_request_interval - elapsed
            # Add jitter to avoid thundering herd problem
            delay += random.uniform(0, 0.5)
            logger.debug(f"Rate limit delay: {delay:.2f}s")
            await asyncio.sleep(delay)
        self._last_request_time = time.time()
    
    async def request(
        self, 
        url: str, 
        params: Optional[Dict[str, Any]] = None,
        max_retries: int = 3,
        retry_delay: float = 2.0,
        timeout: int = 30
    ) -> Optional[Dict[str, Any]]:
        """
        Make a request to the Solscan API with retry logic
        
        Args:
            url: API endpoint URL
            params: Query parameters
            max_retries: Maximum number of retries
            retry_delay: Delay between retries in seconds
            timeout: Request timeout in seconds
            
        Returns:
            Response data as dictionary or None if failed
        """
        session = await self.ensure_session()
        retries = 0
        
        while retries <= max_retries:
            try:
                # Apply rate limiting
                await self.rate_limit_delay()
                
                # Make the request with browser-like headers
                headers = self.get_browser_headers()
                
                # Use cookies to further mimic a browser
                cookies = {
                    "cf_clearance": "random_value",  # Placeholder, will likely not work
                }
                
                # Set timeout
                timeout_obj = ClientTimeout(total=timeout)
                
                async with session.get(
                    url, 
                    params=params, 
                    headers=headers, 
                    cookies=cookies,
                    timeout=timeout_obj
                ) as response:
                    status = response.status
                    
                    # Log the request details
                    logger.debug(f"Request URL: {url}")
                    logger.debug(f"Request params: {params}")
                    logger.debug(f"Response status: {status}")
                    
                    if status == 200:
                        # Successful response
                        data = await response.json()
                        self.success_count += 1
                        return data
                    elif status == 429:
                        # Rate limited - exponential backoff
                        logger.warning(f"Rate limited (429). Retrying after delay.")
                        retries += 1
                        if retries > max_retries:
                            logger.error(f"Max retries exceeded for {url}")
                            self.error_count += 1
                            return None
                        
                        # Exponential backoff with jitter
                        sleep_time = retry_delay * (2 ** retries) + random.uniform(0, 1)
                        logger.info(f"Retry {retries}/{max_retries} after {sleep_time:.2f}s")
                        await asyncio.sleep(sleep_time)
                    elif status == 403:
                        # Forbidden - could be Cloudflare protection
                        logger.warning(f"Access forbidden (403). Likely Cloudflare protection.")
                        error_text = await response.text()
                        logger.debug(f"Error response: {error_text[:200]}")
                        
                        # Try alternative approach or endpoint
                        retries += 1
                        if retries > max_retries:
                            logger.error(f"Max retries exceeded for {url}")
                            self.error_count += 1
                            return None
                        
                        # Longer delay for 403s
                        sleep_time = retry_delay * 2 + random.uniform(0, 1)
                        logger.info(f"Retry {retries}/{max_retries} after {sleep_time:.2f}s")
                        await asyncio.sleep(sleep_time)
                    else:
                        # Other errors
                        logger.warning(f"API error: {status}")
                        try:
                            error_text = await response.text()
                            logger.debug(f"Error response: {error_text[:200]}")
                        except:
                            logger.debug("Could not read error response")
                        
                        retries += 1
                        if retries > max_retries:
                            logger.error(f"Max retries exceeded for {url}")
                            self.error_count += 1
                            return None
                        
                        # Retry with backoff
                        sleep_time = retry_delay + random.uniform(0, 1)
                        logger.info(f"Retry {retries}/{max_retries} after {sleep_time:.2f}s")
                        await asyncio.sleep(sleep_time)
                
            except asyncio.TimeoutError:
                logger.warning(f"Request timeout for {url}")
                retries += 1
                if retries > max_retries:
                    logger.error(f"Max retries exceeded for {url}")
                    self.error_count += 1
                    return None
                
                # Retry with longer timeout
                timeout += 5
                sleep_time = retry_delay + random.uniform(0, 1)
                logger.info(f"Retry {retries}/{max_retries} with increased timeout {timeout}s after {sleep_time:.2f}s")
                await asyncio.sleep(sleep_time)
                
            except Exception as e:
                logger.error(f"Error making request to {url}: {str(e)}")
                retries += 1
                if retries > max_retries:
                    logger.error(f"Max retries exceeded for {url}")
                    self.error_count += 1
                    return None
                
                # Retry with backoff
                sleep_time = retry_delay + random.uniform(0, 1)
                logger.info(f"Retry {retries}/{max_retries} after {sleep_time:.2f}s")
                await asyncio.sleep(sleep_time)
        
        return None
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information from Solscan
        
        Args:
            token_address: Solana token mint address
            
        Returns:
            Token info as dictionary or None if failed
        """
        params = {"tokenAddress": token_address}
        result = await self.request(TOKEN_INFO_ENDPOINT, params)
        
        if result:
            logger.info(f"Successfully retrieved token info for {token_address}")
            return result
        else:
            logger.warning(f"Failed to get token info for {token_address}")
            return None
    
    async def get_token_holders(self, token_address: str, limit: int = 20, offset: int = 0) -> Optional[Dict[str, Any]]:
        """
        Get token holders from Solscan
        
        Args:
            token_address: Solana token mint address
            limit: Maximum number of holders to retrieve
            offset: Pagination offset
            
        Returns:
            Token holders as dictionary or None if failed
        """
        params = {
            "tokenAddress": token_address,
            "limit": limit,
            "offset": offset
        }
        result = await self.request(TOKEN_HOLDERS_ENDPOINT, params)
        
        if result:
            logger.info(f"Successfully retrieved {limit} token holders for {token_address}")
            return result
        else:
            logger.warning(f"Failed to get token holders for {token_address}")
            return None
    
    async def get_token_market(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token market information from Solscan
        
        Args:
            token_address: Solana token mint address
            
        Returns:
            Token market info as dictionary or None if failed
        """
        params = {"tokenAddress": token_address}
        result = await self.request(TOKEN_MARKET_ENDPOINT, params)
        
        if result:
            logger.info(f"Successfully retrieved token market info for {token_address}")
            return result
        else:
            logger.warning(f"Failed to get token market info for {token_address}")
            return None
    
    async def get_token_creation_date(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token creation date from Solscan public API
        
        Args:
            token_address: Solana token mint address
            
        Returns:
            Token creation date info as dictionary or None if failed
        """
        params = {"mint": token_address}
        result = await self.request(TOKEN_CREATION_ENDPOINT, params)
        
        if result:
            logger.info(f"Successfully retrieved token creation date for {token_address}")
            return result
        else:
            logger.warning(f"Failed to get token creation date for {token_address}")
            return None
    
    async def verify_token_security(self, token_address: str) -> Dict[str, Any]:
        """
        Verify token security by checking multiple factors
        
        Args:
            token_address: Solana token mint address
            
        Returns:
            Security verification results
        """
        result = {
            "address": token_address,
            "is_verified": False,
            "status": "pending",
            "risk_level": 5,  # Default to highest risk
            "risk_factors": [],
            "secure_factors": [],
            "metadata": {},
            "creation_date": None,
            "holders": {
                "count": 0,
                "top_holder_percentage": 0,
            },
            "market": {
                "price_usd": 0,
                "market_cap_usd": 0,
                "fully_diluted_value": 0,
                "liquidity_usd": 0,
            }
        }
        
        try:
            # Get token info
            token_info = await self.get_token_info(token_address)
            if token_info:
                # Extract and store metadata
                result["metadata"] = {
                    "name": token_info.get("name", "Unknown"),
                    "symbol": token_info.get("symbol", "Unknown"),
                    "decimals": token_info.get("decimals", 0),
                    "supply": token_info.get("supply", 0),
                }
                
                # Check if token is mintable
                is_mintable = token_info.get("mintable", False)
                if is_mintable:
                    result["risk_factors"].append("Token is mintable")
                else:
                    result["secure_factors"].append("Token supply is fixed (not mintable)")
                
            # Get token creation date
            creation_data = await self.get_token_creation_date(token_address)
            if creation_data:
                creation_date = creation_data.get("date")
                result["creation_date"] = creation_date
            
            # Get token holders
            holders_data = await self.get_token_holders(token_address)
            if holders_data:
                holders = holders_data.get("data", [])
                holder_count = holders_data.get("total", 0)
                result["holders"]["count"] = holder_count
                
                # Calculate top holder percentage
                if holders and len(holders) > 0:
                    top_holder = holders[0]
                    top_amount = float(top_holder.get("amount", 0))
                    # Use a default supply of 1 if token_info is None or supply is not present
                    total_supply = 1.0
                    if token_info is not None and "supply" in token_info:
                        try:
                            total_supply = float(token_info["supply"])
                        except (ValueError, TypeError):
                            logger.warning("Invalid supply value in token_info")
                    
                    if total_supply > 0:
                        top_holder_pct = (top_amount / total_supply) * 100
                        result["holders"]["top_holder_percentage"] = top_holder_pct
                        
                        # Check concentration risk
                        if top_holder_pct >= 35:
                            result["risk_factors"].append(f"High concentration: Top holder has {top_holder_pct:.2f}% of supply")
                        else:
                            result["secure_factors"].append(f"Good distribution: Top holder has {top_holder_pct:.2f}% of supply")
                
            # Get market data
            market_data = await self.get_token_market(token_address)
            if market_data:
                result["market"]["price_usd"] = market_data.get("priceUst", 0)
                result["market"]["market_cap_usd"] = market_data.get("marketCapUst", 0)
                result["market"]["fully_diluted_value"] = market_data.get("fullyDilutedValueUst", 0)
                result["market"]["liquidity_usd"] = market_data.get("liquidityUst", 0)
                
                # Check liquidity
                liquidity = float(market_data.get("liquidityUst", 0))
                if liquidity < 10000:
                    result["risk_factors"].append(f"Low liquidity: ${liquidity:.2f}")
                elif liquidity > 50000:
                    result["secure_factors"].append(f"Good liquidity: ${liquidity:.2f}")
            
            # Calculate overall risk level based on risk and secure factors
            risk_count = len(result["risk_factors"])
            secure_count = len(result["secure_factors"])
            
            if risk_count == 0 and secure_count > 0:
                result["risk_level"] = 1  # Lowest risk
            elif risk_count == 0 and secure_count == 0:
                result["risk_level"] = 3  # Neutral/unknown
            elif secure_count > risk_count:
                result["risk_level"] = 2  # Low risk
            elif secure_count == risk_count:
                result["risk_level"] = 3  # Moderate risk
            elif risk_count > 0 and "high concentration" in str(result["risk_factors"]).lower():
                result["risk_level"] = 4  # High risk due to concentration
            else:
                result["risk_level"] = 4  # High risk
            
            # Final verification result
            if result["risk_level"] <= 3:
                result["is_verified"] = True
                result["status"] = "verified"
            else:
                result["is_verified"] = False
                result["status"] = "rejected"
            
            return result
            
        except Exception as e:
            logger.error(f"Error verifying token security: {str(e)}")
            result["status"] = "error"
            result["risk_factors"].append(f"Verification error: {str(e)}")
            return result

async def test_solscan_api():
    """Test the enhanced Solscan API"""
    logger.info("Testing enhanced Solscan API...")
    
    # Test token: BONK
    token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    
    api = SolscanAPI()
    
    try:
        # Test token info
        logger.info(f"Getting token info for {token_address}...")
        token_info = await api.get_token_info(token_address)
        if token_info:
            logger.info(f"✓ Successfully got token info: {token_info.get('symbol')}")
        else:
            logger.error(f"✗ Failed to get token info")
        
        # Test token holders
        logger.info(f"Getting token holders for {token_address}...")
        token_holders = await api.get_token_holders(token_address, limit=5)
        if token_holders:
            holder_count = token_holders.get("total", 0)
            logger.info(f"✓ Successfully got token holders: {holder_count} total holders")
        else:
            logger.error(f"✗ Failed to get token holders")
        
        # Test token market
        logger.info(f"Getting token market info for {token_address}...")
        token_market = await api.get_token_market(token_address)
        if token_market:
            price = token_market.get("priceUst", 0)
            logger.info(f"✓ Successfully got token market info: Price ${price}")
        else:
            logger.error(f"✗ Failed to get token market info")
        
        # Test security verification
        logger.info(f"Verifying token security for {token_address}...")
        security_result = await api.verify_token_security(token_address)
        if security_result:
            risk_level = security_result.get("risk_level", 5)
            is_verified = security_result.get("is_verified", False)
            logger.info(f"✓ Successfully verified token security: Risk level {risk_level}, Verified: {is_verified}")
            
            # Show risk and secure factors
            risk_factors = security_result.get("risk_factors", [])
            secure_factors = security_result.get("secure_factors", [])
            
            if risk_factors:
                logger.info("Risk factors:")
                for factor in risk_factors:
                    logger.info(f"  - {factor}")
            
            if secure_factors:
                logger.info("Secure factors:")
                for factor in secure_factors:
                    logger.info(f"  - {factor}")
        else:
            logger.error(f"✗ Failed to verify token security")
        
        # Print stats
        logger.info(f"API Stats: {api.success_count} successes, {api.error_count} errors, {api.retry_count} retries")
        
        # Close session
        await api.close()
        
        return True
    except Exception as e:
        logger.error(f"Error testing Solscan API: {str(e)}")
        await api.close()
        return False

if __name__ == "__main__":
    asyncio.run(test_solscan_api())
"""
BirdEye API Client

Client for interacting with the BirdEye API to get token data on Solana.
https://docs.birdeye.so/reference/get_defi-pools-solana-v2-multi
"""

from typing import Dict, List, Optional, Any, Union
import time

from solana_token_discovery.api.base import BaseAPIClient, APIError
from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.utils.ratelimit import rate_limited

logger = Logger("api.birdeye")

class BirdEyeAPIClient(BaseAPIClient):
    """Client for the BirdEye API"""
    
    API_NAME = "birdeye"
    BASE_URL = "https://public-api.birdeye.so"
    
    def __init__(self, api_key: Optional[str] = None, pipeline: str = "discovery"):
        """
        Initialize the BirdEye API client.
        
        Args:
            api_key: BirdEye API key (defaults to settings)
            pipeline: Pipeline name for rate limiting (discovery or tracking)
        """
        # Use the API key from settings if not provided
        if api_key is None:
            api_key = settings.api.birdeye_key
        
        super().__init__(api_key=api_key, base_url=self.BASE_URL)
        self.pipeline = pipeline
        self.logger = Logger(f"api.birdeye.{pipeline}")
        
        self.logger.info(f"Initialized BirdEye API client for {pipeline} pipeline")
    
    def get_headers(self) -> Dict[str, str]:
        """Get headers for BirdEye API requests"""
        headers = super().get_headers()
        
        # BirdEye uses 'X-API-KEY' header for authentication
        if self.api_key:
            headers['X-API-KEY'] = self.api_key
            # Remove the default Bearer auth if added by the parent class
            headers.pop('Authorization', None)
        
        return headers
    
    @rate_limited("birdeye", "discovery")
    def get_token_info(self, token_address: str) -> Dict[str, Any]:
        """
        Get detailed token information.
        
        Args:
            token_address: Solana token address/mint
            
        Returns:
            Token information
        """
        path = f"/public/tokenlist/solana/v2/token/{token_address}"
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                pipeline=self.pipeline
            )
            
            # Check if the response contains token data
            if not response.get('data') or not response.get('success'):
                self.logger.warning(
                    f"Invalid token info response",
                    token_address=token_address,
                    response=response
                )
                raise APIError(f"Invalid BirdEye token info response", response=response)
            
            return response['data']
        except Exception as e:
            self.logger.error(
                f"Error getting token info",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("birdeye", "discovery")
    def get_token_metadata(self, token_address: str) -> Dict[str, Any]:
        """
        Get token metadata.
        
        Args:
            token_address: Solana token address/mint
            
        Returns:
            Token metadata
        """
        path = f"/public/tokenlist/solana/token_metadata/{token_address}"
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                pipeline=self.pipeline
            )
            
            # Check if the response contains token data
            if 'data' not in response or 'success' not in response:
                self.logger.warning(
                    f"Invalid token metadata response",
                    token_address=token_address,
                    response=response
                )
                raise APIError(f"Invalid BirdEye token metadata response", response=response)
            
            return response['data']
        except Exception as e:
            self.logger.error(
                f"Error getting token metadata",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("birdeye", "discovery")
    def get_token_holders(self, token_address: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get token holders.
        
        Args:
            token_address: Solana token address/mint
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders with balances
        """
        path = f"/public/tokenholders/solana/holders_v2/{token_address}"
        params = {
            "offset": 0,
            "limit": limit
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            # Check if the response contains token data
            if 'data' not in response or 'success' not in response:
                self.logger.warning(
                    f"Invalid token holders response",
                    token_address=token_address,
                    response=response
                )
                raise APIError(f"Invalid BirdEye token holders response", response=response)
            
            # Extract holders list
            holders = response['data'].get('data', [])
            
            return holders
        except Exception as e:
            self.logger.error(
                f"Error getting token holders",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("birdeye", "discovery")
    def get_token_price(self, token_address: str) -> Dict[str, Any]:
        """
        Get current token price.
        
        Args:
            token_address: Solana token address/mint
            
        Returns:
            Token price information
        """
        path = f"/public/price/solana/{token_address}"
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                pipeline=self.pipeline
            )
            
            # Check if the response contains token data
            if 'data' not in response or 'success' not in response:
                self.logger.warning(
                    f"Invalid token price response",
                    token_address=token_address,
                    response=response
                )
                raise APIError(f"Invalid BirdEye token price response", response=response)
            
            return response['data']
        except Exception as e:
            self.logger.error(
                f"Error getting token price",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("birdeye", "discovery")
    def get_token_price_history(self, token_address: str, 
                              interval: str = '1H', 
                              limit: int = 24) -> List[Dict[str, Any]]:
        """
        Get token price history.
        
        Args:
            token_address: Solana token address/mint
            interval: Time interval ('1m', '3m', '5m', '15m', '30m', '1H', '2H', '4H', '1D', '1W')
            limit: Maximum number of data points to return
            
        Returns:
            List of price data points
        """
        path = f"/public/sdk/solana/defi/price_v2/ohlcv/v2/{token_address}"
        params = {
            "interval": interval,
            "limit": limit
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            # Check if the response contains token data
            if 'data' not in response or 'success' not in response:
                self.logger.warning(
                    f"Invalid token price history response",
                    token_address=token_address,
                    response=response
                )
                raise APIError(f"Invalid BirdEye token price history response", response=response)
            
            return response['data'].get('items', [])
        except Exception as e:
            self.logger.error(
                f"Error getting token price history",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("birdeye", "discovery")
    def get_pool_info(self, pool_address: str) -> Dict[str, Any]:
        """
        Get pool information.
        
        Args:
            pool_address: Solana pool address
            
        Returns:
            Pool information
        """
        path = f"/public/defi/pools/solana/v2/{pool_address}"
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                pipeline=self.pipeline
            )
            
            # Check if the response contains pool data
            if 'data' not in response or 'success' not in response:
                self.logger.warning(
                    f"Invalid pool info response",
                    pool_address=pool_address,
                    response=response
                )
                raise APIError(f"Invalid BirdEye pool info response", response=response)
            
            return response['data']
        except Exception as e:
            self.logger.error(
                f"Error getting pool info",
                pool_address=pool_address,
                error=str(e)
            )
            raise
    
    @rate_limited("birdeye", "discovery")
    def get_pool_by_tokens(self, token0: str, token1: str) -> List[Dict[str, Any]]:
        """
        Get pools by token pair.
        
        Args:
            token0: First token address
            token1: Second token address
            
        Returns:
            List of pools for the token pair
        """
        path = "/public/defi/pools/solana/v2/multi"
        data = {
            "tokenA": token0,
            "tokenB": token1
        }
        
        try:
            response = self.request_with_retry(
                "POST", 
                path, 
                data=data,
                pipeline=self.pipeline
            )
            
            # Check if the response contains pool data
            if 'data' not in response or 'success' not in response:
                self.logger.warning(
                    f"Invalid pool by tokens response",
                    token0=token0,
                    token1=token1,
                    response=response
                )
                raise APIError(f"Invalid BirdEye pool by tokens response", response=response)
            
            return response['data'].get('items', [])
        except Exception as e:
            self.logger.error(
                f"Error getting pools by tokens",
                token0=token0,
                token1=token1,
                error=str(e)
            )
            raise
    
    @rate_limited("birdeye", "discovery")
    def get_new_tokens(self, offset: int = 0, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get newly listed tokens.
        
        Args:
            offset: Pagination offset
            limit: Maximum number of tokens to return
            
        Returns:
            List of new tokens
        """
        path = "/public/tokenlist/solana/new_token"
        params = {
            "offset": offset,
            "limit": limit
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            # Check if the response contains token data
            if 'data' not in response or 'success' not in response:
                self.logger.warning(
                    f"Invalid new tokens response",
                    response=response
                )
                raise APIError(f"Invalid BirdEye new tokens response", response=response)
            
            return response['data'].get('tokens', [])
        except Exception as e:
            self.logger.error(
                f"Error getting new tokens",
                error=str(e)
            )
            raise
    
    @rate_limited("birdeye", "discovery")
    def get_token_volume(self, token_address: str) -> Dict[str, Any]:
        """
        Get token trading volume.
        
        Args:
            token_address: Solana token address/mint
            
        Returns:
            Token volume information
        """
        path = f"/public/sdk/solana/defi/volume/{token_address}"
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                pipeline=self.pipeline
            )
            
            # Check if the response contains volume data
            if 'data' not in response or 'success' not in response:
                self.logger.warning(
                    f"Invalid token volume response",
                    token_address=token_address,
                    response=response
                )
                raise APIError(f"Invalid BirdEye token volume response", response=response)
            
            return response['data']
        except Exception as e:
            self.logger.error(
                f"Error getting token volume",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    def calculate_token_metrics(self, token_address: str) -> Dict[str, Any]:
        """
        Calculate comprehensive token metrics by combining data from multiple endpoints.
        
        Args:
            token_address: Solana token address/mint
            
        Returns:
            Comprehensive token metrics
        """
        try:
            # Get basic token info
            token_info = self.get_token_info(token_address)
            
            # Get token price and market cap
            price_data = self.get_token_price(token_address)
            
            # Get token metadata for additional information
            metadata = self.get_token_metadata(token_address)
            
            # Get top holders to calculate concentration
            holders = self.get_token_holders(token_address, limit=10)
            
            # Get trading volume
            volume = self.get_token_volume(token_address)
            
            # Calculate holder concentration
            top_holder_percentage = 0
            if holders and len(holders) > 0 and 'totalSupply' in token_info:
                try:
                    total_supply = float(token_info.get('totalSupply', 0))
                    if total_supply > 0:
                        top_holder = holders[0]
                        top_holder_balance = float(top_holder.get('balance', 0))
                        top_holder_percentage = (top_holder_balance / total_supply) * 100
                except (ValueError, TypeError) as e:
                    self.logger.warning(
                        f"Error calculating top holder percentage",
                        token_address=token_address,
                        error=str(e)
                    )
            
            # Compile comprehensive metrics
            metrics = {
                "token_address": token_address,
                "name": token_info.get('name', ''),
                "symbol": token_info.get('symbol', ''),
                "timestamp": int(time.time()),
                "price_usd": price_data.get('value', 0),
                "market_cap": price_data.get('marketCap', 0),
                "fully_diluted_value": price_data.get('fully_diluted_value', 0),
                "volume_24h": volume.get('volumeUSD24h', 0),
                "volume_7d": volume.get('volumeUSD7d', 0),
                "circulating_supply": token_info.get('circulatingSupply', 0),
                "total_supply": token_info.get('totalSupply', 0),
                "top_holder_percentage": top_holder_percentage,
                "top_10_holders_percentage": self._calculate_top_holders_percentage(holders, token_info),
                "holders_count": token_info.get('holdersCount', 0),
                "creation_time": metadata.get('createdAt', 0),
                "tags": metadata.get('tags', []),
                "socials": metadata.get('socials', {}),
                "liquidity": price_data.get('liquidity', 0)
            }
            
            return metrics
        except Exception as e:
            self.logger.error(
                f"Error calculating token metrics",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    def _calculate_top_holders_percentage(self, 
                                        holders: List[Dict[str, Any]], 
                                        token_info: Dict[str, Any]) -> float:
        """
        Calculate the percentage of tokens held by top holders.
        
        Args:
            holders: List of token holders
            token_info: Token information
            
        Returns:
            Percentage of tokens held by top holders
        """
        try:
            total_supply = float(token_info.get('totalSupply', 0))
            if total_supply <= 0 or not holders:
                return 0
            
            top_holders_balance = sum(float(holder.get('balance', 0)) for holder in holders)
            return (top_holders_balance / total_supply) * 100
        except (ValueError, TypeError) as e:
            self.logger.warning(
                f"Error calculating top holders percentage",
                error=str(e)
            )
            return 0
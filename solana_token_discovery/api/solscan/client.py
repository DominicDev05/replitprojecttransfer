"""
SolScan API Client

Client for interacting with the SolScan API to get token data on Solana.
https://docs.solscan.io/
"""

import time
from typing import Dict, List, Optional, Any, Union

from solana_token_discovery.api.base import BaseAPIClient, APIError
from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.utils.ratelimit import rate_limited

logger = Logger("api.solscan")

class SolScanAPIClient(BaseAPIClient):
    """Client for the SolScan API"""
    
    API_NAME = "solscan"
    BASE_URL = "https://public-api.solscan.io"
    
    def __init__(self, api_key: Optional[str] = None, pipeline: str = "discovery"):
        """
        Initialize the SolScan API client.
        
        Args:
            api_key: SolScan API key (defaults to settings)
            pipeline: Pipeline name for rate limiting (discovery or tracking)
        """
        # Use the API key from settings if not provided
        if api_key is None:
            api_key = settings.api.solscan_key
        
        super().__init__(api_key=api_key, base_url=self.BASE_URL)
        self.pipeline = pipeline
        self.logger = Logger(f"api.solscan.{pipeline}")
        
        self.logger.info(f"Initialized SolScan API client for {pipeline} pipeline")
    
    def get_headers(self) -> Dict[str, str]:
        """Get headers for SolScan API requests"""
        headers = super().get_headers()
        
        # SolScan uses 'token' header for authentication
        if self.api_key:
            headers['token'] = self.api_key
            # Remove the default Bearer auth if added by the parent class
            headers.pop('Authorization', None)
        
        return headers
    
    @rate_limited("solscan", "discovery")
    def get_token_info(self, token_address: str) -> Dict[str, Any]:
        """
        Get detailed token information.
        
        Args:
            token_address: Solana token address/mint
            
        Returns:
            Token information
        """
        path = f"/token/meta"
        params = {
            "tokenAddress": token_address
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            # SolScan doesn't wrap responses in a data field
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting token info",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("solscan", "discovery")
    def get_token_holders(self, token_address: str, limit: int = 10, offset: int = 0) -> Dict[str, Any]:
        """
        Get token holders information.
        
        Args:
            token_address: Solana token address/mint
            limit: Maximum number of holders to return
            offset: Pagination offset
            
        Returns:
            Token holders information
        """
        path = f"/token/holders"
        params = {
            "tokenAddress": token_address,
            "limit": limit,
            "offset": offset
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting token holders",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("solscan", "discovery")
    def get_token_metadata(self, token_address: str) -> Dict[str, Any]:
        """
        Get token metadata.
        
        Args:
            token_address: Solana token address/mint
            
        Returns:
            Token metadata
        """
        path = f"/token/meta"
        params = {
            "tokenAddress": token_address
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting token metadata",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("solscan", "discovery")
    def get_account_info(self, account_address: str) -> Dict[str, Any]:
        """
        Get account information.
        
        Args:
            account_address: Solana account address
            
        Returns:
            Account information
        """
        path = f"/account"
        params = {
            "address": account_address
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting account info",
                account_address=account_address,
                error=str(e)
            )
            raise
    
    @rate_limited("solscan", "discovery")
    def get_token_market_info(self, token_address: str) -> Dict[str, Any]:
        """
        Get token market information.
        
        Args:
            token_address: Solana token address/mint
            
        Returns:
            Token market information
        """
        path = f"/token/market"
        params = {
            "tokenAddress": token_address
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting token market info",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("solscan", "discovery")
    def get_transaction_info(self, signature: str) -> Dict[str, Any]:
        """
        Get transaction information.
        
        Args:
            signature: Solana transaction signature
            
        Returns:
            Transaction information
        """
        path = f"/transaction"
        params = {
            "tx": signature
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting transaction info",
                signature=signature,
                error=str(e)
            )
            raise
    
    @rate_limited("solscan", "discovery")
    def get_token_transactions(self, token_address: str, limit: int = 10, before: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get recent transactions for a token.
        
        Args:
            token_address: Solana token address/mint
            limit: Maximum number of transactions to return
            before: Transaction signature to start before (for pagination)
            
        Returns:
            List of token transactions
        """
        path = f"/token/txs"
        params = {
            "tokenAddress": token_address,
            "limit": limit
        }
        
        if before:
            params["before"] = before
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            return response.get('data', [])
        except Exception as e:
            self.logger.error(
                f"Error getting token transactions",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("solscan", "discovery")
    def get_token_transfers(self, token_address: str, limit: int = 10, offset: int = 0) -> Dict[str, Any]:
        """
        Get token transfers.
        
        Args:
            token_address: Solana token address/mint
            limit: Maximum number of transfers to return
            offset: Pagination offset
            
        Returns:
            Token transfers information
        """
        path = f"/token/transfers"
        params = {
            "tokenAddress": token_address,
            "limit": limit,
            "offset": offset
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            return response
        except Exception as e:
            self.logger.error(
                f"Error getting token transfers",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    @rate_limited("solscan", "discovery")
    def get_token_creator(self, token_address: str) -> Dict[str, Any]:
        """
        Get token creator information.
        
        Args:
            token_address: Solana token address/mint
            
        Returns:
            Token creator information
        """
        # First get the token metadata to find the update authority
        token_metadata = self.get_token_metadata(token_address)
        
        # The update authority is typically the creator
        update_authority = token_metadata.get('updateAuthority')
        if not update_authority:
            raise APIError(f"Could not find update authority for token: {token_address}")
        
        # Now get the account info for the update authority
        account_info = self.get_account_info(update_authority)
        
        return {
            "token_address": token_address,
            "creator_address": update_authority,
            "creator_info": account_info
        }
    
    @rate_limited("solscan", "discovery")
    def get_recent_tokens(self, limit: int = 20, offset: int = 0) -> List[Dict[str, Any]]:
        """
        Get recently created tokens.
        
        Args:
            limit: Maximum number of tokens to return
            offset: Pagination offset
            
        Returns:
            List of recently created tokens
        """
        path = f"/tokens"
        params = {
            "sortBy": "created",
            "direction": "desc",
            "limit": limit,
            "offset": offset
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            return response.get('data', [])
        except Exception as e:
            self.logger.error(
                f"Error getting recent tokens",
                error=str(e)
            )
            raise
    
    @rate_limited("solscan", "discovery")
    def get_token_mints(self, account_address: str, limit: int = 20, offset: int = 0) -> List[Dict[str, Any]]:
        """
        Get tokens minted by an account.
        
        Args:
            account_address: Account address
            limit: Maximum number of tokens to return
            offset: Pagination offset
            
        Returns:
            List of tokens minted by the account
        """
        path = f"/account/tokens/mints"
        params = {
            "account": account_address,
            "limit": limit,
            "offset": offset
        }
        
        try:
            response = self.request_with_retry(
                "GET", 
                path, 
                params=params,
                pipeline=self.pipeline
            )
            
            return response.get('data', [])
        except Exception as e:
            self.logger.error(
                f"Error getting token mints",
                account_address=account_address,
                error=str(e)
            )
            raise
    
    def calculate_token_security_metrics(self, token_address: str) -> Dict[str, Any]:
        """
        Calculate comprehensive token security metrics.
        
        Args:
            token_address: Solana token address/mint
            
        Returns:
            Comprehensive token security metrics
        """
        try:
            # Get basic token info
            token_info = self.get_token_info(token_address)
            
            # Get token holders
            holders_info = self.get_token_holders(token_address, limit=10)
            
            # Get token transactions
            transactions = self.get_token_transactions(token_address, limit=20)
            
            # Get token market info
            market_info = self.get_token_market_info(token_address)
            
            # Get token creator info
            creator_info = self.get_token_creator(token_address)
            
            # Check for mint authority
            mint_disabled = token_info.get('mintAuthority') is None
            
            # Calculate token age in seconds
            creation_time = token_info.get('extensions', {}).get('createdAt', 0)
            current_time = int(time.time())
            token_age_seconds = current_time - creation_time if creation_time else 0
            
            # Check for lock/burn status of mint authority
            mint_authority = token_info.get('mintAuthority')
            mint_authority_status = "disabled" if not mint_authority else "enabled"
            
            # Check for freeze authority
            freeze_authority = token_info.get('freezeAuthority')
            freeze_authority_status = "disabled" if not freeze_authority else "enabled"
            
            # Calculate holder concentration
            holders = holders_info.get('data', [])
            total_supply = float(token_info.get('supply', 0))
            top_holder_percentage = 0
            
            if holders and total_supply > 0:
                top_holder = holders[0]
                top_holder_amount = float(top_holder.get('amount', 0))
                top_holder_percentage = (top_holder_amount / total_supply) * 100
            
            # Compile security metrics
            metrics = {
                "token_address": token_address,
                "name": token_info.get('name', ''),
                "symbol": token_info.get('symbol', ''),
                "timestamp": current_time,
                "mint_disabled": mint_disabled,
                "mint_authority_status": mint_authority_status,
                "freeze_authority_status": freeze_authority_status,
                "token_age_seconds": token_age_seconds,
                "token_age_hours": token_age_seconds / 3600,
                "token_age_days": token_age_seconds / 86400,
                "total_supply": token_info.get('supply', 0),
                "decimals": token_info.get('decimals', 0),
                "top_holder_percentage": top_holder_percentage,
                "holders_count": holders_info.get('count', 0),
                "creator_address": creator_info.get('creator_address', ''),
                "has_market_listings": bool(market_info.get('data', [])),
                "transaction_count": len(transactions),
                "security_score": self._calculate_security_score(
                    mint_disabled,
                    freeze_authority_status,
                    token_age_seconds,
                    top_holder_percentage,
                    market_info.get('data', []),
                    len(transactions)
                ),
                "risk_level": 0  # Will be set by _calculate_security_score
            }
            
            return metrics
        except Exception as e:
            self.logger.error(
                f"Error calculating token security metrics",
                token_address=token_address,
                error=str(e)
            )
            raise
    
    def _calculate_security_score(self, 
                               mint_disabled: bool,
                               freeze_authority_status: str,
                               token_age_seconds: int,
                               top_holder_percentage: float,
                               market_listings: List[Dict[str, Any]],
                               transaction_count: int) -> Dict[str, Any]:
        """
        Calculate a security score for the token.
        
        Args:
            mint_disabled: Whether the mint authority is disabled
            freeze_authority_status: Status of the freeze authority
            token_age_seconds: Token age in seconds
            top_holder_percentage: Percentage of tokens held by top holder
            market_listings: List of market listings
            transaction_count: Number of transactions
            
        Returns:
            Security score information
        """
        # Initialize score components
        mint_score = 30 if mint_disabled else 0
        freeze_score = 10 if freeze_authority_status == "disabled" else 0
        
        # Age score - max 20 points
        # 0-6 hours: 0 points
        # 6-24 hours: 5 points
        # 24-72 hours: 10 points
        # 72+ hours: 20 points
        age_hours = token_age_seconds / 3600
        if age_hours < 6:
            age_score = 0
        elif age_hours < 24:
            age_score = 5
        elif age_hours < 72:
            age_score = 10
        else:
            age_score = 20
        
        # Holder concentration score - max 20 points
        # >50%: 0 points
        # 35-50%: 5 points
        # 25-35%: 10 points
        # <25%: 20 points
        if top_holder_percentage > 50:
            holder_score = 0
        elif top_holder_percentage > 35:
            holder_score = 5
        elif top_holder_percentage > 25:
            holder_score = 10
        else:
            holder_score = 20
        
        # Market listings score - max 10 points
        market_score = 10 if market_listings else 0
        
        # Transaction activity score - max 10 points
        # <5 transactions: 0 points
        # 5-20 transactions: 5 points
        # >20 transactions: 10 points
        if transaction_count < 5:
            transaction_score = 0
        elif transaction_count < 20:
            transaction_score = 5
        else:
            transaction_score = 10
        
        # Calculate total score (0-100)
        total_score = mint_score + freeze_score + age_score + holder_score + market_score + transaction_score
        
        # Calculate risk level (1-5, 1 = lowest risk)
        if total_score >= 80:
            risk_level = 1
        elif total_score >= 60:
            risk_level = 2
        elif total_score >= 40:
            risk_level = 3
        elif total_score >= 20:
            risk_level = 4
        else:
            risk_level = 5
        
        return {
            "total_score": total_score,
            "mint_score": mint_score,
            "freeze_score": freeze_score,
            "age_score": age_score,
            "holder_score": holder_score,
            "market_score": market_score,
            "transaction_score": transaction_score,
            "risk_level": risk_level
        }
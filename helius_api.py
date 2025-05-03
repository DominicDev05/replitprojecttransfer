"""
Helius API Integration Module

This module provides a reliable alternative to SolScan for token verification
by interacting with the Helius API for Solana.
"""

import os
import time
import logging
import asyncio
import aiohttp
import json
from typing import Dict, List, Optional, Tuple, Any
from tenacity import retry, stop_after_attempt, wait_exponential

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Constants
HELIUS_API_KEY = os.environ.get('HELIUS_API_KEY')
HELIUS_BASE_URL = 'https://api.helius.xyz/v0'

# Define the correct RPC URL
HELIUS_RPC_URL = f'https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}'
MAX_RETRIES = 5
REQUEST_TIMEOUT = 10  # seconds

class HeliusAPI:
    """
    Helius API client for reliable Solana token data retrieval
    """
    
    def __init__(self):
        """Initialize the Helius API client"""
        self.api_key = HELIUS_API_KEY
        if not self.api_key:
            logger.error("Helius API key not found in environment variables")
            raise ValueError("HELIUS_API_KEY environment variable is required")
        
        self.session = None
    
    async def _ensure_session(self):
        """Ensure that an aiohttp session exists"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
            )
    
    async def close(self):
        """Close the aiohttp session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    @retry(
        stop=stop_after_attempt(MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def _make_request(self, endpoint: str, params: Dict = None) -> Tuple[bool, Any]:
        """
        Make a request to the Helius API with retry logic
        
        Args:
            endpoint: API endpoint (without base URL)
            params: Query parameters
            
        Returns:
            Tuple of (success, response_data)
        """
        await self._ensure_session()
        
        url = f"{HELIUS_BASE_URL}{endpoint}"
        
        # Ensure API key is included
        if params is None:
            params = {}
        
        params['api-key'] = self.api_key
        
        try:
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    return True, data
                elif response.status == 429:
                    logger.warning(f"Rate limit exceeded, retrying in 2 seconds")
                    await asyncio.sleep(2)
                    raise Exception("Rate limit exceeded")
                else:
                    error_text = await response.text()
                    logger.error(f"Helius API error ({response.status}): {error_text}")
                    return False, None
        except asyncio.TimeoutError:
            logger.warning("Connection timeout from Helius API")
            raise Exception("Connection timeout")
        except Exception as e:
            logger.error(f"Error requesting Helius API: {str(e)}")
            raise
            
    @retry(
        stop=stop_after_attempt(MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def _make_rpc_request(self, method: str, params: List = None) -> Tuple[bool, Any]:
        """
        Make a JSON-RPC request to the Helius RPC endpoint
        
        Args:
            method: RPC method name
            params: RPC parameters
            
        Returns:
            Tuple of (success, response_data)
        """
        await self._ensure_session()
        
        if params is None:
            params = []
        
        payload = {
            "jsonrpc": "2.0",
            "id": str(int(time.time() * 1000)),
            "method": method,
            "params": params
        }
        
        # Make sure we're using the official Solana RPC URL with the Helius provider
        helius_url = f"https://mainnet.helius-rpc.com/?api-key={self.api_key}"
        
        try:
            async with self.session.post(helius_url, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    if "error" in data:
                        error_msg = data.get("error", {})
                        error_code = error_msg.get("code", 0) if isinstance(error_msg, dict) else 0
                        error_text = error_msg.get("message", str(error_msg)) if isinstance(error_msg, dict) else str(error_msg)
                        
                        # Log error details
                        logger.error(f"Helius RPC error (Code: {error_code}): {error_text}")
                        
                        # Check if method not found and suggest alternatives
                        if error_code == -32601 or "Method not found" in error_text:
                            logger.warning(f"Method '{method}' not supported. Try standard Solana RPC methods instead.")
                        
                        return False, None
                    return True, data.get("result")
                elif response.status == 429:
                    logger.warning(f"Rate limit exceeded, retrying in 2 seconds")
                    await asyncio.sleep(2)
                    raise Exception("Rate limit exceeded")
                else:
                    error_text = await response.text()
                    logger.error(f"Helius RPC error ({response.status}): {error_text}")
                    return False, None
        except asyncio.TimeoutError:
            logger.warning("Connection timeout from Helius RPC")
            raise Exception("Connection timeout")
        except Exception as e:
            logger.error(f"Error requesting Helius RPC: {str(e)}")
            raise
    
    async def get_token_info(self, token_address: str) -> Optional[Dict]:
        """
        Get detailed token information
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token information or None if not found
        """
        # First try using RPC getTokenSupply method (this is a standard Solana RPC method)
        success, data = await self._make_rpc_request("getTokenSupply", [token_address])
        
        if success and data:
            return data
        
        # Fallback to getTokenLargestAccounts which has basic information
        success, accounts_data = await self._make_rpc_request("getTokenLargestAccounts", [token_address])
        
        if success and accounts_data:
            # Construct minimal token info
            return {
                "address": token_address,
                "accounts": accounts_data,
                "supply": sum(account.get("amount", 0) for account in accounts_data)
            }
            
        # Last resort fallback to getAccountInfo
        success, account_info = await self._make_rpc_request("getAccountInfo", [token_address])
        
        if success and account_info:
            return {
                "address": token_address,
                "accountInfo": account_info
            }
            
        return None
    
    async def get_account_tokens(self, wallet_address: str) -> List[Dict]:
        """
        Get tokens owned by a specific address
        
        Args:
            wallet_address: Wallet address
            
        Returns:
            List of token information
        """
        # Use RPC getTokenAccountsByOwner
        success, data = await self._make_rpc_request("getTokenAccountsByOwner", [
            wallet_address,
            {"programId": "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"}, # Token program ID
            {"encoding": "jsonParsed"}
        ])
        
        # Check data structure - could be a dict with 'value' list or just a list
        if success and data:
            tokens = []
            
            # Handle dict response with 'value' field
            if isinstance(data, dict) and 'value' in data:
                value_data = data.get('value', [])
                if isinstance(value_data, list):
                    for account in value_data:
                        if 'account' in account and 'data' in account['account'] and 'parsed' in account['account']['data']:
                            token_data = account['account']['data']['parsed']
                            if 'info' in token_data:
                                token_info = token_data['info']
                                # Extract the important data
                                tokens.append({
                                    'mint': token_info.get('mint', ''),
                                    'amount': token_info.get('tokenAmount', {}).get('amount', 0),
                                    'decimals': token_info.get('tokenAmount', {}).get('decimals', 0),
                                    'uiAmount': token_info.get('tokenAmount', {}).get('uiAmount', 0),
                                    'owner': wallet_address
                                })
            
            # Handle direct list response
            elif isinstance(data, list):
                for account in data:
                    if isinstance(account, dict) and 'pubkey' in account and 'account' in account:
                        account_data = account.get('account', {})
                        if 'data' in account_data and 'parsed' in account_data['data']:
                            token_data = account_data['data']['parsed']
                            if 'info' in token_data:
                                token_info = token_data['info']
                                # Extract the important data
                                tokens.append({
                                    'mint': token_info.get('mint', ''),
                                    'amount': token_info.get('tokenAmount', {}).get('amount', 0),
                                    'decimals': token_info.get('tokenAmount', {}).get('decimals', 0),
                                    'uiAmount': token_info.get('tokenAmount', {}).get('uiAmount', 0),
                                    'owner': wallet_address
                                })
            
            # If we found tokens, return them
            if tokens:
                return tokens
            
        # Fallback to getBalances which returns all token balances
        success, data = await self._make_rpc_request("getBalances", [wallet_address])
        
        if success and data and isinstance(data, dict) and 'tokens' in data:
            tokens = []
            for token in data.get('tokens', []):
                tokens.append({
                    'mint': token.get('mint', ''),
                    'amount': token.get('amount', 0),
                    'decimals': token.get('decimals', 0),
                    'uiAmount': token.get('uiAmount', 0),
                    'owner': wallet_address
                })
            return tokens
            
        return []
    
    async def get_token_holders(self, token_address: str, limit: int = 100) -> List[Dict]:
        """
        Get token holders
        
        Args:
            token_address: Token mint address
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders
        """
        # Use getTokenLargestAccounts for holder information
        success, accounts = await self._make_rpc_request("getTokenLargestAccounts", [token_address])
        
        if success and accounts and isinstance(accounts, list):
            holders = []
            total_supply = 0
            
            # Calculate total supply from sum of all accounts
            for account in accounts:
                if 'uiAmount' in account:
                    total_supply += float(account.get('uiAmount', 0))
            
            # Create holder objects
            for idx, account in enumerate(accounts[:limit]):
                # Skip if we don't have owner info
                if 'address' not in account:
                    continue
                    
                amount = float(account.get('uiAmount', 0))
                percentage = (amount / total_supply * 100) if total_supply > 0 else 0
                
                holders.append({
                    'owner': account.get('address', ''),
                    'amount': amount,
                    'percentage': percentage
                })
            
            return holders
            
        # Fallback to parsing more account info using getAccountInfo
        try:
            success, account_data = await self._make_rpc_request("getAccountInfo", [token_address, {"encoding": "jsonParsed"}])
        except Exception as e:
            logger.warning(f"Error getting account info: {e}")
            success, account_data = False, None
        
        if success and account_data and isinstance(account_data, list):
            holders = []
            total_tokens = sum(account.get('amount', 0) for account in account_data)
            
            for account in account_data[:limit]:
                amount = account.get('amount', 0)
                percentage = (amount / total_tokens * 100) if total_tokens > 0 else 0
                
                holders.append({
                    'owner': account.get('pubkey', ''),
                    'amount': amount,
                    'percentage': percentage
                })
                
            return holders
            
        return []
    
    async def check_token_security(self, token_address: str) -> Dict:
        """
        Check token security metrics and holder distribution
        
        Args:
            token_address: Token mint address
            
        Returns:
            Security assessment results
        """
        security_result = {
            'is_verified': False,
            'top_holder_percentage': 0,
            'holder_count': 0,
            'top_holders': [],
            'security_score': 0,
            'token_data': None,
            'error': None
        }
        
        try:
            # Get token info using the RPC method
            token_info = await self.get_token_info(token_address)
            if not token_info:
                security_result['error'] = "Token not found"
                return security_result
            
            security_result['token_data'] = token_info
            
            # Check if symbol is available (indicating a verified token)
            if isinstance(token_info, dict) and token_info.get('symbol'):
                security_result['is_verified'] = token_info.get('symbol').lower() not in ('unknown', '')
            
            # Get token holders using the RPC method
            holders = await self.get_token_holders(token_address, limit=20)
            
            # Update holder information
            security_result['holder_count'] = len(holders)
            security_result['top_holders'] = holders[:5] if holders else []
            
            # Extract supply from token info
            supply = None
            if isinstance(token_info, dict):
                # Try different possible locations of supply in the response
                if 'supply' in token_info:
                    supply = token_info.get('supply')
                elif 'tokenInfo' in token_info and 'supply' in token_info.get('tokenInfo', {}):
                    supply = token_info.get('tokenInfo', {}).get('supply')
                elif 'tokenAmount' in token_info and 'amount' in token_info.get('tokenAmount', {}):
                    supply = token_info.get('tokenAmount', {}).get('amount')
            
            # Calculate top holder percentage
            if holders and len(holders) > 0 and supply and float(supply) > 0:
                top_holder_amount = float(holders[0].get('amount', 0))
                security_result['top_holder_percentage'] = (top_holder_amount / float(supply)) * 100
            elif holders and len(holders) > 0:
                # If we don't have supply info, use percentage directly from holder data
                security_result['top_holder_percentage'] = float(holders[0].get('percentage', 0))
            
            # Get token metadata for additional verification
            try:
                # Try getting additional metadata using getAccountInfo
                success, metadata = await self._make_rpc_request("getAccountInfo", 
                                                             [token_address, {"encoding": "jsonParsed"}])
                
                if success and metadata:
                    # Update token data with metadata
                    if not isinstance(token_info, dict):
                        token_info = {}
                    
                    if isinstance(metadata, dict):
                        # Add the metadata to token_info
                        token_info['accountInfo'] = metadata
                        security_result['token_data'] = token_info
                        
                        # Look for data.parsed.info values in the response
                        if ('data' in metadata and 
                            isinstance(metadata['data'], dict) and
                            'parsed' in metadata['data']):
                            
                            parsed_data = metadata['data']['parsed']
                            if isinstance(parsed_data, dict) and 'info' in parsed_data:
                                token_info['parsedInfo'] = parsed_data['info']
                                
                                # Check for verification indicators in parsed info
                                if parsed_data['info'].get('mint') and parsed_data['info'].get('tokenAmount'):
                                    security_result['is_verified'] = True
                
                # If we couldn't find metadata this way, try getting mint accounts
                if not security_result['is_verified']:
                    # Try using getProgramAccounts to get mint info
                    try:
                        success, mint_accounts = await self._make_rpc_request("getProgramAccounts", 
                                              ["TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                                                {"filters": [{"dataSize": 165}, 
                                                            {"memcmp": {"offset": 0, "bytes": token_address}}]}])
                        
                        if success and mint_accounts and isinstance(mint_accounts, list) and len(mint_accounts) > 0:
                            # The mere existence of mint accounts is a verification signal
                            security_result['is_verified'] = True
                            token_info['has_mint_accounts'] = True
                            security_result['token_data'] = token_info
                    except Exception as mint_error:
                        logger.warning(f"Error getting mint accounts: {str(mint_error)}")
            except Exception as metadata_error:
                logger.warning(f"Error getting token metadata: {str(metadata_error)}")
                # Continue without metadata
            
            # Calculate security score
            security_result['security_score'] = self._calculate_security_score(
                security_result['top_holder_percentage'],
                security_result['holder_count']
            )
            
            # Adjust verification status based on security score if not already verified
            if not security_result['is_verified']:
                security_result['is_verified'] = security_result['security_score'] >= 50
            
            return security_result
        except Exception as e:
            logger.error(f"Error checking token security: {str(e)}")
            security_result['error'] = str(e)
            return security_result
    
    def _calculate_security_score(self, top_holder_percentage: float, holder_count: int) -> int:
        """
        Calculate security score based on holder distribution
        
        Args:
            top_holder_percentage: Percentage of supply held by top holder
            holder_count: Number of token holders
            
        Returns:
            Security score (0-100)
        """
        # Lower top holder percentage is better
        holder_score = max(0, 100 - top_holder_percentage)
        
        # More holders is better (up to a point)
        count_score = min(100, holder_count / 5)
        
        # Weight the scores (holder distribution is more important)
        weighted_score = (holder_score * 0.7) + (count_score * 0.3)
        
        return int(weighted_score)

# Standalone testing
async def test_helius_api():
    """Test the Helius API client"""
    helius = HeliusAPI()
    
    try:
        # Test with a known token (Bonk)
        token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        
        # Get token info
        token_info = await helius.get_token_info(token_address)
        print(f"Token info: {token_info}")
        
        # Get security assessment
        security = await helius.check_token_security(token_address)
        print(f"Security assessment: {security}")
        
    finally:
        await helius.close()

if __name__ == "__main__":
    asyncio.run(test_helius_api())
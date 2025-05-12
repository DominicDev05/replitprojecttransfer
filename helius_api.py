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

# Import type-safe API data handler
from utils.api_data_handler import APIDataHandler
from utils.conversion import safe_int, safe_float, safe_str, safe_bool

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
        
    async def get_token_metadata(self, token_address: str) -> Dict[str, Any]:
        """
        Get token metadata using Helius API with improved type safety
        
        Args:
            token_address: Token address to check
            
        Returns:
            Token metadata information
        """
        try:
            # Use existing get_token_info method to fetch this information
            token_info = await self.get_token_info(token_address)
            
            # Add logging for debugging
            if token_info:
                field_count = len(token_info.keys()) if isinstance(token_info, dict) else 0
                logger.info(f"Token metadata for {token_address}: found, with {field_count} fields")
            else:
                logger.info(f"Token metadata for {token_address}: not found")
            
            # Add validation and field mapping with safe type conversion
            if token_info is None:
                # Return a minimal valid dict instead of None to prevent crashes
                return {
                    "address": token_address,
                    "found": False,
                    "verified": False,
                    "symbol": "UNKNOWN",
                    "name": "Unknown Token",
                    "decimals": 9  # Default for many SPL tokens
                }
            
            # Use the APIDataHandler to normalize the data with safe type conversions
            return {
                "address": token_address,
                "found": safe_bool(token_info.get("found", True)),
                "verified": safe_bool(token_info.get("symbol", False)),
                "symbol": safe_str(token_info.get("symbol", "UNKNOWN")),
                "name": safe_str(token_info.get("name", "Unknown Token")),
                "decimals": safe_int(token_info.get("decimals", 9)),
                "supply": safe_str(token_info.get("supply", "0")),
                "holder_count": safe_int(token_info.get("holderCount", 0)),
                "largest_accounts": token_info.get("largestAccounts", []) if isinstance(token_info.get("largestAccounts"), list) else [],
                # Include all original data for reference
                "raw_data": token_info
            }
        except Exception as e:
            logger.error(f"Error in get_token_metadata for {token_address}: {str(e)}")
            # Return a minimal valid response instead of letting the exception propagate
            return {
                "address": token_address,
                "found": False,
                "verified": False,
                "symbol": "UNKNOWN",
                "name": "Unknown Token",
                "decimals": 9,
                "error": str(e)
            }
        
    async def get_token_largest_holders(self, token_address: str, limit: int = 20) -> List[Dict[str, Any]]:
        """
        Get token largest holders using Helius API with improved type safety
        
        Args:
            token_address: Token address to check
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders with their details
        """
        try:
            # Use existing get_token_holders method to fetch this information
            holders_data = await self.get_token_holders(token_address, limit=limit)
            
            # Add logging for debugging with type safety
            if isinstance(holders_data, list):
                logger.info(f"Token holders for {token_address}: found {len(holders_data)} holders")
            else:
                logger.info(f"Token holders for {token_address}: not found")
            
            # Validate and normalize the response
            if not holders_data or not isinstance(holders_data, list):
                # Return empty list instead of None
                return []
                
            # Normalize each holder record with safe type conversion
            normalized_holders = []
            for holder in holders_data:
                if not isinstance(holder, dict):
                    continue
                    
                normalized_holder = {
                    "address": safe_str(holder.get("address", "")),
                    "amount": safe_str(holder.get("amount", "0")),
                    "percentage": safe_float(holder.get("percentage", 0.0)),
                    # Add debug logging
                    "amount_float": safe_float(holder.get("amount", 0.0)),
                    # Include raw data for debugging/reference
                    "raw_data": holder
                }
                
                # Debug logging of type conversion
                if logger.level <= logging.DEBUG:
                    logger.debug(f"Holder percentage raw: {holder.get('percentage')} (type: {type(holder.get('percentage')).__name__})")
                    logger.debug(f"Holder percentage converted: {normalized_holder['percentage']}")
                
                normalized_holders.append(normalized_holder)
                
            return normalized_holders
        except Exception as e:
            logger.error(f"Error in get_token_largest_holders for {token_address}: {str(e)}")
            # Return empty list instead of letting the exception propagate
            return []
    
    async def _ensure_session(self):
        """Ensure that an aiohttp session exists"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=REQUEST_TIMEOUT)
            )
    
    async def close(self):
        """Close the aiohttp session"""
        if self.session is not None and not self.session.closed:
            await self.session.close()
    
    @retry(
        stop=stop_after_attempt(MAX_RETRIES),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True
    )
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Tuple[bool, Any]:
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
        else:
            # Create a copy to avoid modifying the original
            params = dict(params)
        
        params['api-key'] = self.api_key
        
        try:
            # Ensure session exists
            await self._ensure_session()
            # Then make the request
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
    async def _make_rpc_request(self, method: str, params: Optional[List[Any]] = None) -> Tuple[bool, Any]:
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
        
        # Generate a unique request ID for better tracing
        request_id = str(int(time.time() * 1000))
        
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": params
        }
        
        # Make sure we're using the official Solana RPC URL with the Helius provider
        helius_url = f"https://mainnet.helius-rpc.com/?api-key={self.api_key}"
        
        # Adjust timeout based on the method - some methods like getTokenLargestAccounts
        # can take longer to process, especially for tokens with many holders
        method_timeout = 30 if method in ["getTokenLargestAccounts", "getProgramAccounts"] else 15
        
        try:
            # Use a timeout context manager to prevent hanging on slow operations
            timeout_ctx = aiohttp.ClientTimeout(total=method_timeout)
            
            # Create a session with the specific timeout just for this request
            async with aiohttp.ClientSession(timeout=timeout_ctx) as request_session:
                logger.debug(f"Making RPC request: {method} (timeout: {method_timeout}s)")
                async with request_session.post(helius_url, json=payload) as response:
                    if response.status == 200:
                        data = await response.json()
                        if "error" in data:
                            error_msg = data.get("error", {})
                            error_code = error_msg.get("code", 0) if isinstance(error_msg, dict) else 0
                            error_text = error_msg.get("message", str(error_msg)) if isinstance(error_msg, dict) else str(error_msg)
                            
                            # Log error details
                            logger.error(f"Helius RPC error (Method: {method}, Code: {error_code}): {error_text}")
                            
                            # Check if method not found and suggest alternatives
                            if error_code == -32601 or "Method not found" in error_text:
                                logger.warning(f"Method '{method}' not supported. Try standard Solana RPC methods instead.")
                            
                            # Return the error information for better diagnostics
                            return False, {"error": error_msg}
                            
                        # Success case
                        return True, data.get("result")
                    elif response.status == 429:
                        logger.warning(f"Rate limit exceeded for method {method}, retrying in 2 seconds")
                        await asyncio.sleep(2)
                        raise Exception(f"Rate limit exceeded for method {method}")
                    else:
                        error_text = await response.text()
                        logger.error(f"Helius RPC error for method {method} ({response.status}): {error_text}")
                        return False, {"error": f"HTTP {response.status}: {error_text}"}
        except asyncio.TimeoutError:
            logger.warning(f"Connection timeout from Helius RPC for method {method} (timeout: {method_timeout}s)")
            return False, {"error": f"Request timed out after {method_timeout}s"}
        except Exception as e:
            logger.error(f"Error requesting Helius RPC for method {method}: {str(e)}")
            return False, {"error": str(e)}
    
    async def get_token_info(self, token_address: str) -> Optional[Dict]:
        """
        Get detailed token information
        
        Args:
            token_address: Token mint address
            
        Returns:
            Token information or None if not found
        """
        # Start with a base info object
        token_info = {
            "address": token_address,
            "found": False
        }
        
        # Step 1: Get token supply (gives amount and decimals)
        supply_success, supply_data = await self._make_rpc_request("getTokenSupply", [token_address])
        
        if supply_success and supply_data:
            # Extract supply from the response value
            if "value" in supply_data and isinstance(supply_data["value"], dict):
                token_info.update({
                    "found": True,
                    "decimals": supply_data["value"].get("decimals", 0),
                    "supply": supply_data["value"].get("amount", "0"),
                    "uiSupply": supply_data["value"].get("uiAmount", 0),
                    "uiSupplyString": supply_data["value"].get("uiAmountString", "0")
                })
            else:
                # Direct response structure
                token_info.update({
                    "found": True,
                    "supply": supply_data.get("amount", "0"),
                    "decimals": supply_data.get("decimals", 0)
                })
        
        # Step 2: Get token largest accounts for holder info
        accounts_success, accounts_data = await self._make_rpc_request("getTokenLargestAccounts", [token_address])
        
        if accounts_success and accounts_data:
            # Extract accounts from the response value
            accounts_list = accounts_data.get("value", []) if isinstance(accounts_data, dict) else accounts_data
            
            if isinstance(accounts_list, list) and len(accounts_list) > 0:
                token_info["found"] = True
                token_info["largestAccounts"] = accounts_list
                token_info["holderCount"] = len(accounts_list)
        
        # Step 3: Get account info for additional metadata
        account_success, account_info = await self._make_rpc_request("getAccountInfo", [token_address, {"encoding": "jsonParsed"}])
        
        if account_success and account_info:
            token_info["found"] = True
            
            # Extract data from the response value if it exists
            account_data = account_info.get("value", {}) if isinstance(account_info, dict) else account_info
            
            if account_data:
                token_info["accountInfo"] = account_data
                
                # Try to extract token symbol and name if available
                if isinstance(account_data, dict) and "data" in account_data:
                    data = account_data["data"]
                    if isinstance(data, dict) and "parsed" in data:
                        parsed = data["parsed"]
                        if isinstance(parsed, dict):
                            if "info" in parsed:
                                info = parsed["info"]
                                if "symbol" in info:
                                    token_info["symbol"] = info["symbol"]
                                if "name" in info:
                                    token_info["name"] = info["name"]
        
        # Only return if we found at least some information
        if token_info["found"]:
            return token_info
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
        success, accounts_data = await self._make_rpc_request("getTokenLargestAccounts", [token_address])
        
        if success and accounts_data:
            # Extract accounts list from the response
            # Could be either directly a list, or nested in a "value" field
            accounts = []
            
            if isinstance(accounts_data, dict) and "value" in accounts_data:
                accounts = accounts_data.get("value", [])
            elif isinstance(accounts_data, list):
                accounts = accounts_data
            
            if len(accounts) > 0:
                holders = []
                total_supply = 0
                
                # Calculate total supply from sum of all accounts
                for account in accounts:
                    # Handle both uiAmount (formatted) and amount (raw) fields
                    if 'uiAmount' in account:
                        total_supply += float(account.get('uiAmount', 0))
                    elif 'amount' in account:
                        # If we have decimals, adjust the amount
                        decimals = account.get('decimals', 0)
                        amount = float(account.get('amount', 0))
                        if decimals > 0:
                            amount = amount / (10 ** decimals)
                        total_supply += amount
                
                # Create holder objects
                for idx, account in enumerate(accounts[:limit]):
                    # Skip if we don't have address info
                    if 'address' not in account and 'pubkey' not in account:
                        continue
                    
                    # Get holder address (could be in address or pubkey field)
                    holder_address = account.get('address', account.get('pubkey', ''))
                    
                    # Get amount (could be in uiAmount or amount field)
                    amount = 0
                    if 'uiAmount' in account:
                        amount = float(account.get('uiAmount', 0))
                    elif 'amount' in account:
                        # If we have decimals, adjust the amount
                        decimals = account.get('decimals', 0)
                        raw_amount = float(account.get('amount', 0))
                        if decimals > 0:
                            amount = raw_amount / (10 ** decimals)
                        else:
                            amount = raw_amount
                    
                    # Calculate percentage
                    percentage = (amount / total_supply * 100) if total_supply > 0 else 0
                    
                    holders.append({
                        'owner': holder_address,
                        'amount': amount,
                        'percentage': percentage
                    })
                
                return holders
        
        # Fallback: Try to get token accounts using getTokenAccountsByOwner
        # Note: This approach is less efficient but can work as fallback
        try:
            # Get token program accounts
            success, program_accounts = await self._make_rpc_request(
                "getProgramAccounts",
                ["TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                 {"filters": [{"dataSize": 165}], 
                  "encoding": "jsonParsed"}]
            )
            
            if success and program_accounts:
                # Extract accounts that reference our token
                token_accounts = []
                
                # Filter accounts that reference this token
                for account in program_accounts:
                    if not isinstance(account, dict):
                        continue
                        
                    account_data = account.get('account', {})
                    if not isinstance(account_data, dict):
                        continue
                        
                    data = account_data.get('data', {})
                    if not isinstance(data, dict):
                        continue
                        
                    parsed = data.get('parsed', {})
                    if not isinstance(parsed, dict):
                        continue
                        
                    info = parsed.get('info', {})
                    if not isinstance(info, dict):
                        continue
                        
                    # Check if this account references our token
                    if info.get('mint') == token_address:
                        token_accounts.append({
                            'owner': info.get('owner', ''),
                            'amount': float(info.get('tokenAmount', {}).get('amount', 0)),
                            'decimals': info.get('tokenAmount', {}).get('decimals', 0),
                            'uiAmount': float(info.get('tokenAmount', {}).get('uiAmount', 0))
                        })
                
                if token_accounts:
                    # Sort by amount
                    token_accounts.sort(key=lambda x: x.get('uiAmount', 0), reverse=True)
                    
                    # Calculate total supply
                    total_supply = sum(account.get('uiAmount', 0) for account in token_accounts)
                    
                    # Calculate percentages and build holders list
                    holders = []
                    for account in token_accounts[:limit]:
                        amount = account.get('uiAmount', 0)
                        percentage = (amount / total_supply * 100) if total_supply > 0 else 0
                        
                        holders.append({
                            'owner': account.get('owner', ''),
                            'amount': amount,
                            'percentage': percentage
                        })
                    
                    return holders
        except Exception as e:
            logger.warning(f"Error in token accounts fallback: {e}")
        
        # If we still don't have holders, return empty list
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
            symbol = token_info.get('symbol') if isinstance(token_info, dict) else None
            if symbol and isinstance(symbol, str):
                security_result['is_verified'] = symbol.lower() not in ('unknown', '')
            else:
                security_result['is_verified'] = False
            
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
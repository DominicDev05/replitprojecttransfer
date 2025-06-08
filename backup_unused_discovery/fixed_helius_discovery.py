"""
Helius API Token Discovery (Fixed Version)

This module uses the Helius API to discover new tokens by monitoring recent Solana blockchain activity.
It complements the DexScreener discovery by finding tokens that might not yet be listed on DEXes.
This version has been updated to use the more reliable RPC-based methods from the HeliusAPI class.
"""

import os
import json
import logging
import asyncio
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set

import aiohttp

from helius_api import HeliusAPI  # Import the optimized HeliusAPI class

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("helius_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("helius_discovery")

# Constants
CACHE_DIR = "data"
TOKENS_CACHE_FILE = os.path.join(CACHE_DIR, "helius_discovered_tokens.json")
MAX_AGE_HOURS = 48  # Only include tokens less than 48 hours old

# Ensure cache directory exists
os.makedirs(CACHE_DIR, exist_ok=True)

# List of known program IDs that interact with or deploy tokens
TOKEN_RELATED_PROGRAMS = [
    "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",  # Token Program
    "metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s",  # Metaplex Token Metadata Program
    "JUP4Fb2cqiRUcaTHdrPC8h2gNsA2ETXiPDD33WcGuJB",  # Jupiter V4 Program
    "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4",  # Jupiter Program
]

# Sample addresses to monitor for new token mints
ACTIVITY_ADDRESSES = [
    "JUP4Fb2cqiRUcaTHdrPC8h2gNsA2ETXiPDD33WcGuJB",   # Jupiter v4 Program
    "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK", # Raydium Concentrated AMM
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8", # Raydium Pool V4 (AMM)
]

class HeliusDiscovery:
    """
    Uses Helius API to discover new tokens on Solana
    """
    
    def __init__(self):
        """Initialize the Helius discovery module"""
        self.helius_client = HeliusAPI()  # Use the dedicated HeliusAPI client
        self.cached_tokens = self._load_cached_tokens()
        
    def _load_cached_tokens(self) -> Dict[str, Any]:
        """Load cached tokens from disk"""
        try:
            if os.path.exists(TOKENS_CACHE_FILE):
                with open(TOKENS_CACHE_FILE, 'r') as f:
                    data = json.load(f)
                    logger.info(f"Loaded {len(data)} cached tokens from {TOKENS_CACHE_FILE}")
                    return data
        except Exception as e:
            logger.error(f"Error loading cached tokens: {e}")
        
        return {}
    
    def _save_cached_tokens(self):
        """Save cached tokens to disk"""
        try:
            with open(TOKENS_CACHE_FILE, 'w') as f:
                json.dump(self.cached_tokens, f, indent=2)
            logger.info(f"Saved {len(self.cached_tokens)} tokens to cache")
        except Exception as e:
            logger.error(f"Error saving cached tokens: {e}")
    
    async def close(self):
        """Close the session"""
        if self.helius_client:
            await self.helius_client.close()
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new tokens using Helius API
        
        Returns:
            List of token data
        """
        all_tokens = []
        seen_addresses = set()
        
        # Use multiple RPC-based methods to find new tokens
        try:
            # Method 1: Discover tokens from recent Solana blocks
            recent_tokens = await self._discover_from_recent_blocks()
            for token in recent_tokens:
                address = token.get("address")
                if address and address not in seen_addresses:
                    all_tokens.append(token)
                    seen_addresses.add(address)
            
            logger.info(f"Found {len(recent_tokens)} tokens from recent blocks")
        except Exception as e:
            logger.error(f"Error in _discover_from_recent_blocks: {e}")
        
        try:
            # Method 2: Find tokens from program accounts
            program_tokens = await self._discover_from_program_accounts()
            for token in program_tokens:
                address = token.get("address")
                if address and address not in seen_addresses:
                    all_tokens.append(token)
                    seen_addresses.add(address)
            
            logger.info(f"Found {len(program_tokens)} tokens from program accounts")
        except Exception as e:
            logger.error(f"Error in _discover_from_program_accounts: {e}")
        
        try:
            # Method 3: Find tokens from monitoring key addresses
            activity_tokens = await self._discover_from_activity()
            for token in activity_tokens:
                address = token.get("address")
                if address and address not in seen_addresses:
                    all_tokens.append(token)
                    seen_addresses.add(address)
            
            logger.info(f"Found {len(activity_tokens)} tokens from address activity")
        except Exception as e:
            logger.error(f"Error in _discover_from_activity: {e}")
        
        # Normalize and filter tokens
        result = await self._normalize_tokens(all_tokens)
        
        # Update cache with new tokens
        for token in result:
            address = token.get("address")
            if address:
                self.cached_tokens[address] = token
        
        self._save_cached_tokens()
        
        logger.info(f"Discovered {len(result)} tokens via Helius API")
        return result
    
    async def _discover_from_recent_blocks(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from recent Solana blocks
        
        Returns:
            List of discovered token data
        """
        try:
            # Use getRecentBlockhash to find recent block
            success, block_data = await self.helius_client._make_rpc_request("getRecentBlockhash")
            
            if not success or not block_data:
                logger.warning("Failed to get recent block hash")
                return []
            
            # Get recent block slot numbers
            slot = block_data.get("lastValidBlockHeight", 0)
            if not slot:
                logger.warning("Could not determine recent block slot")
                return []
            
            # Get confirmed block using getBlock RPC method
            success, block = await self.helius_client._make_rpc_request(
                "getBlock", 
                [slot, {"encoding": "jsonParsed", "transactionDetails": "full", "maxSupportedTransactionVersion": 0}]
            )
            
            if not success or not block:
                logger.warning(f"Failed to get block data for slot {slot}")
                return []
            
            transactions = block.get("transactions", [])
            logger.info(f"Found {len(transactions)} transactions in block {slot}")
            
            # Extract token-related transactions
            discovered_tokens = []
            
            for tx in transactions:
                try:
                    # Skip failures and non-token transactions
                    if not tx or not isinstance(tx, dict) or tx.get("meta", {}).get("err") is not None:
                        continue
                    
                    # Look for CreateAccount, InitializeMint, and MintTo instructions
                    # that involve the Token Program
                    transaction = tx.get("transaction", {})
                    instructions = []
                    
                    # Get instructions from message
                    if "message" in transaction:
                        message = transaction["message"]
                        if "instructions" in message:
                            instructions = message["instructions"]
                    
                    for instruction in instructions:
                        # Skip if not a token program
                        program_id = instruction.get("programId", "")
                        if program_id not in TOKEN_RELATED_PROGRAMS:
                            continue
                        
                        # Extract data from instruction
                        if "parsed" in instruction and isinstance(instruction["parsed"], dict):
                            parsed = instruction["parsed"]
                            if "type" in parsed:
                                # Look for mint instructions
                                if parsed["type"] in ["initializeMint", "mintTo"]:
                                    info = parsed.get("info", {})
                                    mint = info.get("mint")
                                    
                                    if mint:
                                        # Found a new mint
                                        discovered_tokens.append({
                                            "address": mint,
                                            "created_at": int(time.time() * 1000)  # Current time as fallback
                                        })
                
                except Exception as e:
                    logger.error(f"Error processing transaction: {e}")
                    continue
            
            return discovered_tokens
        except Exception as e:
            logger.error(f"Error in _discover_from_recent_blocks: {str(e)}")
            return []
    
    async def _discover_from_program_accounts(self) -> List[Dict[str, Any]]:
        """
        Discover tokens by querying token program accounts
        
        Returns:
            List of discovered token data
        """
        try:
            # Use getProgramAccounts to find recently created tokens
            # This could be slow but gets newer tokens
            success, accounts = await self.helius_client._make_rpc_request(
                "getProgramAccounts",
                ["TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
                 {"filters": [
                     {"dataSize": 82}  # Size of a token mint account
                 ],
                  "limit": 100,
                  "encoding": "jsonParsed"}]
            )
            
            if not success or not accounts or not isinstance(accounts, list):
                logger.warning("Failed to get program accounts")
                return []
            
            logger.info(f"Found {len(accounts)} potential token accounts")
            
            # Extract mint addresses
            discovered_tokens = []
            current_time = int(time.time() * 1000)
            for account in accounts:
                try:
                    pubkey = account.get("pubkey")
                    if not pubkey:
                        continue
                    
                    # Check if this is a mint account
                    account_data = account.get("account", {}).get("data", {})
                    if isinstance(account_data, dict) and account_data.get("program") == "spl-token":
                        parsed = account_data.get("parsed", {})
                        if parsed.get("type") == "mint":
                            discovered_tokens.append({
                                "address": pubkey,
                                "created_at": current_time  # We don't know exact time, use current as approximation
                            })
                except Exception as e:
                    logger.error(f"Error processing account: {e}")
                    continue
            
            return discovered_tokens
        except Exception as e:
            logger.error(f"Error in _discover_from_program_accounts: {str(e)}")
            return []
    
    async def _discover_from_activity(self) -> List[Dict[str, Any]]:
        """
        Discover tokens by monitoring activity in key addresses
        
        Returns:
            List of discovered token data
        """
        discovered_tokens = []
        
        # For each address to monitor
        for address in ACTIVITY_ADDRESSES:
            try:
                # Get recent transactions for this address
                success, signatures = await self.helius_client._make_rpc_request(
                    "getSignaturesForAddress",
                    [address, {"limit": 10}]
                )
                
                if not success or not signatures or not isinstance(signatures, list):
                    logger.warning(f"Failed to get signatures for address {address}")
                    continue
                
                # For each transaction signature
                for sig_info in signatures:
                    sig = sig_info.get("signature")
                    if not sig:
                        continue
                    
                    # Get the transaction details
                    tx_success, tx = await self.helius_client._make_rpc_request(
                        "getTransaction",
                        [sig, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}]
                    )
                    
                    if not tx_success or not tx:
                        continue
                    
                    # Extract token transfers from the transaction
                    meta = tx.get("meta", {})
                    post_token_balances = meta.get("postTokenBalances", [])
                    pre_token_balances = meta.get("preTokenBalances", [])
                    
                    # Collect all mint addresses
                    mint_addresses = set()
                    for balance in post_token_balances + pre_token_balances:
                        mint = balance.get("mint")
                        if mint:
                            mint_addresses.add(mint)
                    
                    # Add to discovered tokens
                    created_at = tx.get("blockTime", int(time.time())) * 1000
                    for mint in mint_addresses:
                        discovered_tokens.append({
                            "address": mint,
                            "created_at": created_at
                        })
            except Exception as e:
                logger.error(f"Error processing address {address}: {e}")
                continue
        
        return discovered_tokens
    
    async def _get_token_metadata(self, address: str) -> Dict[str, Any]:
        """
        Get token metadata
        
        Args:
            address: Token mint address
            
        Returns:
            Token metadata
        """
        try:
            # Check if we have it in cache first
            if address in self.cached_tokens:
                if "metadata" in self.cached_tokens[address]:
                    return self.cached_tokens[address]["metadata"]
            
            # Use the HeliusAPI client to get metadata
            metadata = await self.helius_client.get_token_metadata(address)
            return metadata
        except Exception as e:
            logger.error(f"Error getting token metadata: {e}")
            return {}
    
    async def _get_creation_timestamp(self, address: str) -> Optional[int]:
        """
        Get creation timestamp for a token
        
        Args:
            address: Token mint address
            
        Returns:
            Unix timestamp in milliseconds or None
        """
        try:
            # Check if we have it in cache first
            if address in self.cached_tokens:
                if "created_at" in self.cached_tokens[address]:
                    return self.cached_tokens[address]["created_at"]
            
            # Get the first transaction for this token mint
            success, signatures = await self.helius_client._make_rpc_request(
                "getSignaturesForAddress",
                [address, {"limit": 1, "before": ""}]  # Empty "before" gets the oldest first
            )
            
            if success and signatures and isinstance(signatures, list) and len(signatures) > 0:
                oldest_sig = signatures[-1]  # Last one is the oldest
                slot_time = oldest_sig.get("blockTime")
                
                if slot_time:
                    # Convert to milliseconds
                    return slot_time * 1000
            
            # Fallback: Return current time
            return int(time.time() * 1000)
        except Exception as e:
            logger.error(f"Error getting creation timestamp: {e}")
            return None
    
    async def _normalize_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Normalize and filter token data
        
        Args:
            tokens: List of token data from various sources
            
        Returns:
            List of normalized token data
        """
        normalized = []
        seen_addresses = set()
        current_time = int(time.time() * 1000)  # Current time in ms
        
        for token in tokens:
            try:
                address = token.get("address")
                if not address or address in seen_addresses:
                    continue
                
                seen_addresses.add(address)
                
                # Get metadata and creation timestamp
                metadata = await self._get_token_metadata(address)
                created_at = token.get("created_at") or await self._get_creation_timestamp(address)
                
                if not created_at:
                    # Skip tokens with unknown creation time
                    continue
                
                # Calculate age in hours
                age_hours = (current_time - created_at) / (1000 * 60 * 60)
                
                # Only include tokens less than MAX_AGE_HOURS old
                if age_hours > MAX_AGE_HOURS:
                    continue
                
                # Normalize data
                normalized_token = {
                    "address": address,
                    "symbol": metadata.get("symbol") or token.get("symbol", ""),
                    "name": metadata.get("name") or token.get("name", ""),
                    "created_at": created_at,
                    "age_hours": age_hours,
                    "metadata": metadata,
                    "source": "helius"
                }
                
                normalized.append(normalized_token)
            except Exception as e:
                logger.error(f"Error normalizing token {token.get('address')}: {e}")
        
        return normalized

async def main():
    """Test the Helius discovery module"""
    discovery = HeliusDiscovery()
    try:
        tokens = await discovery.discover_tokens()
        logger.info(f"Discovered {len(tokens)} tokens")
        
        # Print newest tokens
        sorted_tokens = sorted(tokens, key=lambda x: x.get("age_hours", float('inf')))
        for i, token in enumerate(sorted_tokens[:5]):
            logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')} - Age: {token.get('age_hours', 'Unknown'):.1f}h")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())
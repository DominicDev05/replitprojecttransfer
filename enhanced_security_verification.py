"""
Enhanced Security Verification Module with GoPlus API Integration

This module provides improved security verification for Solana tokens by 
integrating with the GoPlus Security API, which specializes in memecoin security checks.
It falls back to our original verification methods if GoPlus is unavailable.

This module significantly improves token security analysis with:
1. Comprehensive contract risk analysis via GoPlus API
2. More accurate liquidity lock detection
3. Honeypot detection
4. Better top holder analysis
5. Proxy contract detection
"""

import os
import time
import asyncio
import logging
from typing import Dict, Any, List, Optional

# Import GoPlus API client
from goplus_security_api import GoPlusSecurityAPI

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("enhanced_security.log")
    ]
)
logger = logging.getLogger("enhanced_security")

# Import original security verification for fallback
from security_verification import SecurityVerifier as OriginalSecurityVerifier
HAVE_ORIGINAL_VERIFIER = True
logger.info("Loaded original security verifier for fallback")

# Import safe conversion utilities
try:
    from utils.conversion import safe_int, safe_float, convert_market_cap, get_safe_nested_value
except ImportError:
    logger.warning("utils.conversion module not found. Using inline fallback functions.")
    
    def safe_int(value, default=0):
        """Safely convert a value to int with fallback"""
        try:
            return int(value)
        except (TypeError, ValueError):
            return default
    
    def safe_float(value, default=0.0):
        """Safely convert a value to float with fallback"""
        try:
            return float(value)
        except (TypeError, ValueError):
            return default
    
    def convert_market_cap(market_cap, default=0):
        """Convert market cap with various formats to integer"""
        if isinstance(market_cap, (int, float)):
            return int(market_cap)
        elif isinstance(market_cap, str):
            market_cap = market_cap.strip()
            if market_cap.lower() == "n/a" or not market_cap:
                return default
            # Try to handle formats like "$123.4K" or "123.4M"
            try:
                if market_cap.startswith("$"):
                    market_cap = market_cap[1:]
                
                multiplier = 1
                if market_cap.endswith("K") or market_cap.endswith("k"):
                    multiplier = 1000
                    market_cap = market_cap[:-1]
                elif market_cap.endswith("M") or market_cap.endswith("m"):
                    multiplier = 1000000
                    market_cap = market_cap[:-1]
                elif market_cap.endswith("B") or market_cap.endswith("b"):
                    multiplier = 1000000000
                    market_cap = market_cap[:-1]
                
                return int(float(market_cap) * multiplier)
            except (ValueError, TypeError):
                return default
        return default
    
    def get_safe_nested_value(data, keys, default=None):
        """Safely retrieve nested value from dictionary"""
        if not isinstance(data, dict):
            return default
        
        if isinstance(keys, str):
            return data.get(keys, default)
        
        current = data
        for key in keys:
            if not isinstance(current, dict):
                return default
            current = current.get(key, {})
        
        return current if current != {} else default

class EnhancedSecurityVerifier:
    """
    Enhanced security verification for Solana tokens using GoPlus API
    as primary source with fallback to original security verification methods
    """
    
    def __init__(self):
        """Initialize the enhanced security verifier"""
        # Initialize GoPlus API client
        self.goplus_api = GoPlusSecurityAPI()
        
        # Initialize original security verifier for fallback
        self.original_verifier = None
        if HAVE_ORIGINAL_VERIFIER:
            self.original_verifier = OriginalSecurityVerifier()
        
        # Statistics
        self.reset_stats()
    
    def reset_stats(self):
        """Reset the security verification statistics"""
        self.stats = {
            "total_verified": 0,
            "passed": 0,
            "failed": 0,
            "errors": 0,
            "goplus_requests": 0,
            "goplus_errors": 0,
            "fallback_requests": 0,
            "rejection_reasons": {}
        }
    
    def get_stats(self):
        """Get the current security verification statistics"""
        return self.stats
        
    async def verify_security(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Alias for verify_tokens for compatibility with perfect pipeline"""
        return await self.verify_tokens(tokens)
        
    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Verify a list of tokens for security risks
        
        Parameters:
            tokens: List of token data dictionaries
            
        Returns:
            List of tokens that passed security verification
        """
        logger.info(f"Starting enhanced security verification for {len(tokens)} tokens")
        
        verified_tokens = []
        
        for token in tokens:
            try:
                token_address = token.get("address")
                if not token_address:
                    logger.warning(f"Token missing address, skipping: {token.get('name', 'unknown')}")
                    continue
                
                # Verify token
                security_result = await self.verify_token(token_address)
                
                if security_result.get("passed", False):
                    # Add security data to token
                    token["security_verified"] = True
                    token["security_score"] = security_result.get("security_score", 0)
                    token["risk_level"] = security_result.get("risk_level", 5)
                    token["top_holder_percentage"] = security_result.get("top_holder_percentage", 0)
                    token["holder_count"] = security_result.get("holder_count", 0)
                    token["has_liquidity_lock"] = security_result.get("has_liquidity_lock", False)
                    token["is_mintable"] = security_result.get("is_mintable", True)
                    token["security_source"] = security_result.get("source", "unknown")
                    
                    # Add to verified list
                    verified_tokens.append(token)
                    
                    logger.info(f"Token {token_address} passed security verification with score {token['security_score']}")
                else:
                    # Log rejection
                    issues = security_result.get("issues", ["Unknown issue"])
                    logger.info(f"Token {token_address} failed security verification: {', '.join(issues)}")
                    
                    # Update rejection statistics
                    for issue in issues:
                        self.stats["rejection_reasons"][issue] = self.stats["rejection_reasons"].get(issue, 0) + 1
            except Exception as e:
                logger.error(f"Error verifying token {token.get('address', 'unknown')}: {str(e)}")
                self.stats["errors"] += 1
        
        # Update statistics
        self.stats["total_verified"] += len(tokens)
        self.stats["passed"] += len(verified_tokens)
        self.stats["failed"] += len(tokens) - len(verified_tokens)
        
        logger.info(f"Enhanced security verification completed: {len(verified_tokens)}/{len(tokens)} passed")
        
        return verified_tokens
    
    async def verify_token(self, token_address: str) -> Dict[str, Any]:
        """
        Verify a token for security risks (single token method for compatibility)
        
        Parameters:
        - token_address: Solana token address
        
        Returns:
        - Verification results
        """
        # Try GoPlus API first
        try:
            self.stats["goplus_requests"] += 1
            security_data = await self.goplus_api.verify_token_security(token_address)
            
            if not security_data.get("error"):
                security_data["source"] = "goplus"
                return security_data
            else:
                self.stats["goplus_errors"] += 1
                logger.warning(f"GoPlus API error for {token_address}: {security_data.get('error')}")
        except Exception as e:
            self.stats["goplus_errors"] += 1
            logger.error(f"Error using GoPlus API for {token_address}: {str(e)}")
        
        # Fall back to original security verification if available
        if self.original_verifier:
            try:
                self.stats["fallback_requests"] += 1
                logger.info(f"Using fallback security verification for {token_address}")
                result = await self.original_verifier.verify_token(token_address)
                result["source"] = "fallback"
                return result
            except Exception as e:
                logger.error(f"Fallback security verification error for {token_address}: {str(e)}")
        
        # Return a minimal security data structure if all methods fail
        return {
            "token_address": token_address,
            "passed": False,
            "issues": ["Security verification unavailable"],
            "security_score": 0,
            "risk_level": 5,  # Highest risk
            "source": "error"
        }
        
    async def verify_batch_tokens(self, token_addresses: List[str]) -> Dict[str, Dict[str, Any]]:
        """
        Verify multiple tokens in batch
        
        Args:
            token_addresses: List of token addresses to verify
            
        Returns:
            Dictionary mapping token addresses to their security data
        """
        # Try GoPlus API batch verification first
        try:
            return await self.goplus_api.batch_verify_tokens(token_addresses)
        except Exception as e:
            logger.error(f"Error using GoPlus API batch verification: {str(e)}")
            
            # Fall back to individual verification using original verifier
            if self.original_verifier:
                try:
                    logger.info(f"Using fallback security verification for {len(token_addresses)} tokens")
                    # Process tokens one by one since original verifier might not have batch method
                    results = {}
                    for token_address in token_addresses:
                        results[token_address] = await self.original_verifier.verify_token(token_address)
                    return results
                except Exception as e:
                    logger.error(f"Fallback security verification error: {str(e)}")
            
            # If all batch methods fail, fall back to individual verification
            results = {}
            for token_address in token_addresses:
                results[token_address] = await self.verify_token(token_address)
            return results
            
    async def close(self):
        """Close all resources"""
        try:
            await self.goplus_api.close()
        except Exception as e:
            logger.error(f"Error closing GoPlus API client: {str(e)}")
        
        # Try to close the original verifier if it has resources to clean up
        if self.original_verifier:
            # Check if verifier has _session that needs closing (common pattern)
            if hasattr(self.original_verifier, "_session"):
                try:
                    session = getattr(self.original_verifier, "_session")
                    if session and hasattr(session, "close") and not session.closed:
                        await session.close()
                except Exception as e:
                    logger.error(f"Error closing original verifier session: {str(e)}")

async def test_enhanced_verification():
    """Test the enhanced security verification with a known token"""
    # Example Solana token address (BONK)
    token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
    
    verifier = EnhancedSecurityVerifier()
    try:
        print(f"Testing enhanced security verification with token: {token_address}")
        result = await verifier.verify_token(token_address)
        print(f"Security verification source: {result.get('source', 'unknown')}")
        print(f"Security score: {result.get('security_score', 0)}")
        print(f"Risk level: {result.get('risk_level', 5)}")
        print(f"Passed: {result.get('passed', False)}")
        if not result.get("passed", False):
            print(f"Issues: {', '.join(result.get('issues', ['Unknown']))}")
    finally:
        await verifier.close()

if __name__ == "__main__":
    asyncio.run(test_enhanced_verification())
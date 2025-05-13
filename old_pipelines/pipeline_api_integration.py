#!/usr/bin/env python3
"""
Pipeline API Integration

This module integrates the enhanced API clients into the token discovery pipeline.
It provides a standardized interface for the pipeline to access token data
with robust error handling and fallbacks.
"""

import os
import json
import time
import logging
import asyncio
from typing import Dict, Any, List, Optional, Union, Tuple

from integrated_token_api import IntegratedTokenAPI
from api_error_handling import APIErrorHandler
from api_reliability_monitor import ApiReliabilityMonitor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/pipeline_api.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

class PipelineAPIIntegration:
    """
    Integrates enhanced API clients into the token discovery pipeline
    """
    
    def __init__(self):
        """Initialize the pipeline API integration"""
        self.token_api = IntegratedTokenAPI()
        self.monitor = ApiReliabilityMonitor()
        
    async def close(self):
        """Close API clients"""
        await self.token_api.close()
    
    async def get_token_price(self, token_address: str) -> Dict[str, Any]:
        """
        Get token price with robust error handling
        
        Args:
            token_address: Token address
            
        Returns:
            Token price data in standardized format
        """
        try:
            # Use the IntegratedTokenAPI which already has fallbacks
            price_data = await self.token_api.get_token_price(token_address)
            
            if price_data:
                # Return in standardized format for pipeline
                return {
                    "success": True,
                    "token_address": token_address,
                    "price_usd": price_data.get("price", 0),
                    "market_cap_usd": price_data.get("market_cap", 0),
                    "volume_24h_usd": price_data.get("volume_24h", 0),
                    "liquidity_usd": price_data.get("liquidity", 0),
                    "source": price_data.get("source", "unknown"),
                    "timestamp": price_data.get("timestamp", time.time())
                }
        except Exception as e:
            logger.error(f"Error getting token price for {token_address}: {str(e)}")
        
        # Return standardized error result
        return {
            "success": False,
            "token_address": token_address,
            "price_usd": 0,
            "market_cap_usd": 0,
            "volume_24h_usd": 0,
            "liquidity_usd": 0,
            "source": "error",
            "timestamp": time.time(),
            "error": "Failed to get token price"
        }
    
    async def get_token_security(self, token_address: str) -> Dict[str, Any]:
        """
        Get token security data with robust error handling
        
        Args:
            token_address: Token address
            
        Returns:
            Token security data in standardized format
        """
        try:
            # Use the IntegratedTokenAPI which already has retries
            security_data = await self.token_api.get_token_security(token_address)
            
            if security_data:
                # Return in standardized format for pipeline
                return {
                    "success": True,
                    "token_address": token_address,
                    "is_verified": security_data.get("is_verified", False),
                    "risk_level": security_data.get("risk_level", 5),
                    "risk_factors": security_data.get("risk_factors", []),
                    "secure_factors": security_data.get("secure_factors", []),
                    "source": security_data.get("source", "unknown"),
                    "timestamp": time.time()
                }
        except Exception as e:
            logger.error(f"Error getting token security for {token_address}: {str(e)}")
        
        # Return standardized error result
        return {
            "success": False,
            "token_address": token_address,
            "is_verified": False,
            "risk_level": 5,  # Highest risk when verification fails
            "risk_factors": ["Verification error"],
            "secure_factors": [],
            "source": "error",
            "timestamp": time.time(),
            "error": "Failed to verify token security"
        }
    
    async def get_trending_tokens(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get trending tokens with robust error handling
        
        Args:
            limit: Maximum number of tokens to retrieve
            
        Returns:
            List of trending tokens in standardized format
        """
        try:
            # Use the IntegratedTokenAPI which already has fallbacks
            trending_tokens = await self.token_api.get_trending_tokens(limit)
            
            if trending_tokens:
                # Convert to standardized format for pipeline
                standardized_tokens = []
                for token in trending_tokens:
                    standardized_tokens.append({
                        "token_address": token.get("address", ""),
                        "name": token.get("name", "Unknown"),
                        "symbol": token.get("symbol", "Unknown"),
                        "price_usd": token.get("price", 0),
                        "volume_24h_usd": token.get("volume_24h", 0),
                        "liquidity_usd": token.get("liquidity", 0),
                        "source": token.get("source", "unknown"),
                        "timestamp": time.time()
                    })
                
                return standardized_tokens
        except Exception as e:
            logger.error(f"Error getting trending tokens: {str(e)}")
        
        # Return empty list on error
        return []
    
    async def get_api_health(self) -> Dict[str, Dict[str, Any]]:
        """
        Get health status of all APIs
        
        Returns:
            Dictionary of API health status
        """
        return self.monitor.get_all_api_status()
    
    async def verify_batch_tokens(self, token_addresses: List[str]) -> Dict[str, Dict[str, Any]]:
        """
        Verify a batch of tokens with parallel processing
        
        Args:
            token_addresses: List of token addresses
            
        Returns:
            Dictionary of verification results by token address
        """
        # Create tasks for parallel processing
        tasks = []
        for token_address in token_addresses:
            tasks.append(self.verify_token(token_address))
        
        # Run tasks in parallel
        results = await asyncio.gather(*tasks)
        
        # Convert to dictionary
        return {result["token_address"]: result for result in results}
    
    async def verify_token(self, token_address: str) -> Dict[str, Any]:
        """
        Verify a token by checking price and security
        
        Args:
            token_address: Token address
            
        Returns:
            Verification result
        """
        # Get price and security data in parallel
        price_task = asyncio.create_task(self.get_token_price(token_address))
        security_task = asyncio.create_task(self.get_token_security(token_address))
        
        # Wait for both tasks to complete
        price_data = await price_task
        security_data = await security_task
        
        # Combine results
        return {
            "token_address": token_address,
            "verified": price_data["success"] and security_data["success"] and security_data["is_verified"],
            "price_data": price_data,
            "security_data": security_data,
            "timestamp": time.time()
        }

async def test_pipeline_integration():
    """Test the pipeline API integration"""
    logger.info("Testing Pipeline API Integration")
    
    integration = PipelineAPIIntegration()
    
    try:
        # Test with BONK token
        token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        
        # Test token verification
        logger.info(f"Verifying token {token_address}...")
        verification = await integration.verify_token(token_address)
        
        logger.info(f"Verification result: {json.dumps(verification, indent=2)}")
        
        # Test trending tokens
        logger.info("Getting trending tokens...")
        trending_tokens = await integration.get_trending_tokens(limit=5)
        
        logger.info(f"Found {len(trending_tokens)} trending tokens")
        for i, token in enumerate(trending_tokens[:3]):
            logger.info(f"  Token {i+1}: {token['symbol']} - ${token['price_usd']}")
        
        # Test API health
        logger.info("Getting API health...")
        health = await integration.get_api_health()
        
        logger.info(f"API Health: {json.dumps(health, indent=2)}")
        
        # Close session
        await integration.close()
        
        return verification["verified"]
    except Exception as e:
        logger.error(f"Error testing Pipeline API Integration: {str(e)}")
        await integration.close()
        return False

if __name__ == "__main__":
    asyncio.run(test_pipeline_integration())
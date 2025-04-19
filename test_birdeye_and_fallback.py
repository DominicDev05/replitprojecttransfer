#!/usr/bin/env python3
"""
Test BirdEye API with Fallback Mechanisms

This script tests the BirdEye API along with our fallback mechanisms to ensure
the pipeline can continue to function even when certain APIs are unavailable.
"""

import os
import sys
import asyncio
import logging
import json
import time
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import our clients
from birdeye_api import EnhancedBirdEyeClient
from rate_limited_api import rate_limited_request

class SimplifiedPipeline:
    """
    Simplified Token Discovery and Verification Pipeline
    
    This pipeline only uses BirdEye API with fallback mechanisms
    """
    
    def __init__(self):
        """Initialize the pipeline"""
        # Initialize our BirdEye client
        self.birdeye = EnhancedBirdEyeClient()
            
    async def discover_tokens(self, limit=5):
        """
        Discover new tokens
        
        Parameters:
        - limit: Maximum number of tokens to discover
        
        Returns:
        - list: Discovered tokens
        """
        logger.info(f"Discovering up to {limit} tokens...")
        
        tokens = await self.birdeye.discover_tokens(limit=limit, max_age_hours=48)
        if tokens:
            logger.info(f"✅ Discovered {len(tokens)} tokens via BirdEye")
            return tokens
                
        # If the API fails, use fallback samples
        logger.warning("⚠️ BirdEye token discovery failed, using fallback samples")
        return [
            {"name": "Wrapped SOL", "symbol": "SOL", "address": "So11111111111111111111111111111111111111112", "price": 100.0},
            {"name": "USD Coin", "symbol": "USDC", "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "price": 1.0},
            {"name": "Bonk", "symbol": "BONK", "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", "price": 0.00001234}
        ]
        
    async def get_token_details(self, token_address):
        """
        Get token details
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - dict: Token details
        """
        logger.info(f"Getting details for token {token_address}...")
        
        details = await self.birdeye.get_token_details(token_address)
        if details:
            logger.info(f"✅ Got token details via BirdEye: {details.get('name', 'Unknown')}")
            return details
                
        # If the API fails, use fallback
        logger.warning("⚠️ BirdEye token details API failed, using fallback data")
        return {
            "name": "Unknown Token",
            "symbol": "TOKEN",
            "address": token_address,
            "price": 0.0
        }
        
    async def check_token_security(self, token_address):
        """
        Check token security
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - dict: Security check results
        """
        logger.info(f"Checking security for token {token_address}...")
        
        security = await self.birdeye.check_token_safety(token_address)
        if security:
            logger.info(f"✅ Checked token security via BirdEye: {security.get('risk_level', 'Unknown')}")
            return security
                
        # If the API fails, use fallback
        logger.warning("⚠️ BirdEye security check API failed, using fallback security")
        return {
            "is_safe": False,
            "risk_level": 3,
            "risk_factors": ["Failed to verify security with API"]
        }
        
    async def analyze_token(self, token):
        """
        Analyze a single token
        
        Parameters:
        - token: Token data
        
        Returns:
        - dict: Analysis results
        """
        token_address = token.get("address", "")
        token_name = token.get("name", "")
        token_symbol = token.get("symbol", "")
        
        logger.info(f"Analyzing token {token_name} ({token_symbol})...")
        
        # Get detailed info
        details = await self.get_token_details(token_address)
        
        # Check security
        security = await self.check_token_security(token_address)
        
        # Combine all data
        analysis = {
            "address": token_address,
            "name": details.get("name", token_name),
            "symbol": details.get("symbol", token_symbol),
            "price": details.get("price", token.get("price", 0)),
            "liquidity": details.get("liquidity", 0),
            "volume_24h": details.get("volume_24h", 0),
            "market_cap": details.get("market_cap", 0),
            "holders": details.get("holders", 0),
            "security": {
                "is_safe": security.get("is_safe", False),
                "risk_level": security.get("risk_level", 5),
                "risk_factors": security.get("risk_factors", [])
            },
            "timestamp": int(time.time())
        }
        
        return analysis
        
    async def calculate_buy_signal(self, analysis):
        """
        Calculate buy signal
        
        Parameters:
        - analysis: Token analysis data
        
        Returns:
        - dict: Buy signal results
        """
        # Extract key metrics
        price = analysis.get("price", 0)
        liquidity = analysis.get("liquidity", 0)
        volume_24h = analysis.get("volume_24h", 0)
        market_cap = analysis.get("market_cap", 0)
        risk_level = analysis.get("security", {}).get("risk_level", 5)
        
        # Calculate confidence score components
        price_score = min(100, max(0, 50 if price > 0 else 0))
        liquidity_score = min(100, max(0, int(liquidity / 10000)))
        volume_score = min(100, max(0, int(volume_24h / 10000)))
        risk_score = min(100, max(0, (5 - risk_level) * 20))
        
        # Calculate final confidence score (simplified for testing)
        confidence_score = (price_score + liquidity_score + volume_score + risk_score) / 4
        
        return {
            "token": analysis.get("name"),
            "symbol": analysis.get("symbol"),
            "address": analysis.get("address"),
            "price": price,
            "confidence_score": round(confidence_score),
            "should_buy": confidence_score >= 70 and risk_level <= 3,
            "reason": self._get_signal_reason(confidence_score, risk_level),
            "market_cap": market_cap,
            "volume_24h": volume_24h,
            "liquidity": liquidity
        }
        
    def _get_signal_reason(self, confidence_score, risk_level):
        """Get the reason for the signal decision"""
        if confidence_score < 70:
            return "Low confidence score"
        elif risk_level > 3:
            return "High risk level"
        else:
            return "Good potential memecoin"
        
    async def run_pipeline(self, token_limit=3):
        """
        Run the full pipeline
        
        Parameters:
        - token_limit: Maximum number of tokens to analyze
        
        Returns:
        - dict: Pipeline results
        """
        logger.info("Starting token discovery and verification pipeline...")
        
        # Step 1: Discover tokens
        tokens = await self.discover_tokens(limit=token_limit)
        logger.info(f"Discovered {len(tokens)} tokens")
        
        # Step 2: Analyze each token
        results = []
        for i, token in enumerate(tokens):
            logger.info(f"Analyzing token {i+1}/{len(tokens)}: {token.get('name', 'Unknown')}")
            analysis = await self.analyze_token(token)
            
            # Calculate buy signal
            signal = await self.calculate_buy_signal(analysis)
            
            # Add to results
            result = {
                "token": token,
                "analysis": analysis,
                "signal": signal
            }
            results.append(result)
            
            # Add delay to avoid rate limits
            if i < len(tokens) - 1:
                await asyncio.sleep(1)
        
        # Step 3: Filter viable tokens (ones with buy signals)
        viable_tokens = [r for r in results if r["signal"]["should_buy"]]
        
        logger.info(f"Found {len(viable_tokens)}/{len(results)} viable tokens")
        
        if len(viable_tokens) > 0:
            logger.info("Viable tokens:")
            for i, result in enumerate(viable_tokens):
                signal = result["signal"]
                logger.info(f"{i+1}. {signal['token']} ({signal['symbol']})")
                logger.info(f"   - Price: ${signal['price']}")
                logger.info(f"   - Confidence: {signal['confidence_score']}%")
                logger.info(f"   - Reason: {signal['reason']}")
                logger.info(f"   - Market Cap: ${signal['market_cap']}")
                logger.info("")
        
        return {
            "discovered": len(tokens),
            "analyzed": len(results),
            "viable": len(viable_tokens),
            "tokens": results,
            "viable_tokens": viable_tokens
        }

async def test_birdeye_price_lookup():
    """Test BirdEye price lookup with Wrapped SOL"""
    logger.info("Testing BirdEye price lookup...")
    
    client = EnhancedBirdEyeClient()
    
    # Test with Wrapped SOL
    token_address = "So11111111111111111111111111111111111111112"
    price = await client.get_token_price(token_address)
    
    if price is not None:
        logger.info(f"✅ Successfully got price for Wrapped SOL: ${price}")
        return True
    else:
        logger.error("❌ Failed to get price for Wrapped SOL")
        return False

async def test_birdeye_token_details():
    """Test BirdEye token details with Wrapped SOL"""
    logger.info("Testing BirdEye token details...")
    
    client = EnhancedBirdEyeClient()
    
    # Test with Wrapped SOL
    token_address = "So11111111111111111111111111111111111111112"
    details = await client.get_token_details(token_address)
    
    if details is not None:
        logger.info(f"✅ Successfully got details for Wrapped SOL:")
        logger.info(f"  - Name: {details.get('name', 'Unknown')}")
        logger.info(f"  - Symbol: {details.get('symbol', 'Unknown')}")
        logger.info(f"  - Price: ${details.get('price', 0)}")
        return True
    else:
        logger.error("❌ Failed to get details for Wrapped SOL")
        return False

async def test_birdeye_token_discovery():
    """Test BirdEye token discovery"""
    logger.info("Testing BirdEye token discovery...")
    
    client = EnhancedBirdEyeClient()
    
    # Test token discovery
    tokens = await client.discover_tokens(limit=5, max_age_hours=48)
    
    if tokens and len(tokens) > 0:
        logger.info(f"✅ Successfully discovered {len(tokens)} tokens:")
        for i, token in enumerate(tokens[:3]):  # Show first 3
            logger.info(f"  {i+1}. {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
        return True
    else:
        logger.error("❌ Failed to discover tokens")
        return False

async def test_full_pipeline():
    """Test the full pipeline with BirdEye fallback mechanisms"""
    logger.info("Testing the full pipeline with BirdEye fallback mechanisms...")
    
    pipeline = SimplifiedPipeline()
    
    # Run the pipeline
    results = await pipeline.run_pipeline(token_limit=3)
    
    # Print summary
    logger.info("\nPipeline Results Summary:")
    logger.info(f"Tokens Discovered: {results['discovered']}")
    logger.info(f"Tokens Analyzed: {results['analyzed']}")
    logger.info(f"Viable Tokens: {results['viable']}")
    
    # Save results to file
    with open("birdeye_test_results.json", "w") as f:
        json.dump(results, f, indent=2)
        
    logger.info("\nResults saved to birdeye_test_results.json")
    
    return True

async def main():
    """Main function"""
    logger.info("Testing BirdEye API with Fallback Mechanisms")
    
    try:
        # Test components individually
        logger.info("\n1. Testing BirdEye Price Lookup:")
        await test_birdeye_price_lookup()
        
        logger.info("\n2. Testing BirdEye Token Details:")
        await test_birdeye_token_details()
        
        logger.info("\n3. Testing BirdEye Token Discovery:")
        await test_birdeye_token_discovery()
        
        logger.info("\n4. Testing Full Pipeline:")
        await test_full_pipeline()
        
        logger.info("\n✅ All tests complete!")
        return True
    except Exception as e:
        logger.error(f"❌ Error in tests: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
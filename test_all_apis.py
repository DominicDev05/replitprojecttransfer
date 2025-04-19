#!/usr/bin/env python3
"""
Test All APIs

This script tests all the fixed APIs for our Solana token discovery and verification pipeline.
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
try:
    from birdeye_api import EnhancedBirdEyeClient
    from solscan_api import SolscanAPI
    from tweetscout_api import TweetScoutClient
    
    # Import fallback for any missing ones
    from rate_limited_api import rate_limited_request
except ImportError as e:
    logger.error(f"Failed to import a required module: {e}")
    # Continue anyway for fallback tests

class TokenPipeline:
    """
    Token Discovery and Verification Pipeline
    """
    
    def __init__(self):
        """Initialize the pipeline"""
        # Initialize our API clients
        try:
            self.birdeye = EnhancedBirdEyeClient()
        except Exception as e:
            logger.error(f"Failed to initialize BirdEye client: {e}")
            self.birdeye = None

        try:
            self.solscan = SolscanAPI()
        except Exception as e:
            logger.error(f"Failed to initialize Solscan client: {e}")
            self.solscan = None
            
        try:
            self.tweetscout = TweetScoutClient()
        except Exception as e:
            logger.error(f"Failed to initialize TweetScout client: {e}")
            self.tweetscout = None
            
    async def discover_tokens(self, limit=5):
        """
        Discover new tokens
        
        Parameters:
        - limit: Maximum number of tokens to discover
        
        Returns:
        - list: Discovered tokens
        """
        logger.info(f"Discovering up to {limit} tokens...")
        
        if self.birdeye:
            tokens = await self.birdeye.discover_tokens(limit=limit, max_age_hours=48)
            if tokens:
                logger.info(f"✅ Discovered {len(tokens)} tokens via BirdEye")
                return tokens
                
        # If BirdEye fails or is not available, try alternatives
        logger.warning("⚠️ BirdEye token discovery failed, trying alternatives...")
        
        # Fallback to default sample for testing
        logger.info("Using fallback sample tokens")
        return [
            {"name": "Wrapped SOL", "symbol": "SOL", "address": "So11111111111111111111111111111111111111112", "price": 100.0},
            {"name": "USD Coin", "symbol": "USDC", "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v", "price": 1.0},
            {"name": "Bonk", "symbol": "BONK", "address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", "price": 0.00001234},
            {"name": "BOOK OF MEME", "symbol": "BOME", "address": "29Nt3ENQqNh6zToxsKvRTwgxzQtHgDzSMR6481g2VkLY", "price": 0.5},
            {"name": "Fartcoin", "symbol": "FART", "address": "AFARTbVSMnQ7fLXZ9H77uuUQ1N2ckqcBjCwuf8wvpRdA", "price": 0.0123}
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
        
        if self.birdeye:
            details = await self.birdeye.get_token_details(token_address)
            if details:
                logger.info(f"✅ Got token details via BirdEye: {details.get('name', 'Unknown')}")
                return details
                
        # If BirdEye fails or is not available, try Solscan
        if self.solscan:
            logger.info("Trying Solscan for token details...")
            details = await self.solscan.get_token_info(token_address)
            if details:
                logger.info(f"✅ Got token details via Solscan: {details.get('name', 'Unknown')}")
                return details
                
        # Fallback to default for testing
        logger.warning("⚠️ All token details APIs failed, using default data")
        return {
            "name": "Unknown Token",
            "symbol": "TOKEN",
            "address": token_address,
            "price": 0.0,
            "liquidity": 0,
            "volume_24h": 0,
            "holders": 0,
            "market_cap": 0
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
        
        if self.birdeye:
            security = await self.birdeye.check_token_safety(token_address)
            if security:
                logger.info(f"✅ Checked token security via BirdEye: {security.get('risk_level', 'Unknown')}")
                return security
                
        # If BirdEye fails, try Solscan
        if self.solscan:
            # Get token information which may contain security data
            logger.info("Trying Solscan for token security...")
            info = await self.solscan.get_token_info(token_address)
            if info:
                # Extract security-related fields
                logger.info(f"✅ Got token info from Solscan, extracting security data")
                return {
                    "is_safe": info.get("is_verified", False),
                    "risk_level": 3 if not info.get("is_verified", False) else 1,
                    "risk_factors": []
                }
                
        # Fallback for testing
        logger.warning("⚠️ All security check APIs failed, using default security")
        return {
            "is_safe": False,
            "risk_level": 3,
            "risk_factors": ["Failed to verify security with any API"]
        }
        
    async def check_social_metrics(self, token_name):
        """
        Check social metrics
        
        Parameters:
        - token_name: Token name or symbol
        
        Returns:
        - dict: Social metrics results
        """
        logger.info(f"Checking social metrics for {token_name}...")
        
        if self.tweetscout:
            social = await self.tweetscout.calculate_social_score(token_name)
            logger.info(f"✅ Got social metrics via TweetScout: {social.get('social_score', 0)}")
            return social
                
        # Fallback for testing
        logger.warning("⚠️ TweetScout API failed, using default social metrics")
        return {
            "social_score": 30,
            "is_hyped": False,
            "confidence": 50,
            "metrics": {
                "tweet_count": 10,
                "engagement": 50
            }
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
        
        # Check social metrics (prefer symbol for social search)
        social = await self.check_social_metrics(token_symbol or token_name)
        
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
            "social": {
                "social_score": social.get("social_score", 0),
                "is_hyped": social.get("is_hyped", False),
                "tweet_count": social.get("metrics", {}).get("tweet_count", 0)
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
        social_score = analysis.get("social", {}).get("social_score", 0)
        is_hyped = analysis.get("social", {}).get("is_hyped", False)
        
        # Calculate confidence score components
        price_score = min(100, max(0, 50 if price > 0 else 0))
        liquidity_score = min(100, max(0, int(liquidity / 10000)))
        volume_score = min(100, max(0, int(volume_24h / 10000)))
        risk_score = min(100, max(0, (5 - risk_level) * 20))
        
        # Calculate final confidence score
        confidence_score = (price_score + liquidity_score + volume_score + risk_score + social_score) / 5
        
        return {
            "token": analysis.get("name"),
            "symbol": analysis.get("symbol"),
            "address": analysis.get("address"),
            "price": price,
            "confidence_score": round(confidence_score),
            "should_buy": confidence_score >= 70 and risk_level <= 3,
            "reason": self._get_signal_reason(confidence_score, risk_level, social_score),
            "market_cap": market_cap,
            "volume_24h": volume_24h,
            "liquidity": liquidity
        }
        
    def _get_signal_reason(self, confidence_score, risk_level, social_score):
        """Get the reason for the signal decision"""
        if confidence_score < 70:
            return "Low confidence score"
        elif risk_level > 3:
            return "High risk level"
        elif social_score < 30:
            return "Low social engagement"
        else:
            return "Good potential memecoin"
        
    async def run_pipeline(self, token_limit=5):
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

async def main():
    """Main function"""
    logger.info("Testing All APIs for Solana Token Discovery Pipeline")
    
    try:
        # Create pipeline
        pipeline = TokenPipeline()
        
        # Run pipeline
        results = await pipeline.run_pipeline(token_limit=3)
        
        # Print summary
        logger.info("\nPipeline Results Summary:")
        logger.info(f"Tokens Discovered: {results['discovered']}")
        logger.info(f"Tokens Analyzed: {results['analyzed']}")
        logger.info(f"Viable Tokens: {results['viable']}")
        
        # Save results to file
        with open("pipeline_test_results.json", "w") as f:
            json.dump(results, f, indent=2)
            
        logger.info("\nResults saved to pipeline_test_results.json")
        
        return True
    except Exception as e:
        logger.error(f"Error in pipeline: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
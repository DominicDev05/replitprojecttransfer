#!/usr/bin/env python3
"""
Unified Token Client

This module provides a unified client for token data that automatically
selects the best available API source and includes comprehensive fallbacks.
"""

import os
import sys
import asyncio
import logging
import json
import time
import requests
import re
from typing import Dict, List, Optional, Any, Tuple
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import our API modules
try:
    from birdeye_api import EnhancedBirdEyeClient
except ImportError:
    logger.warning("Could not import EnhancedBirdEyeClient, will use fallback")
    EnhancedBirdEyeClient = None

try:
    from jupiter_api import JupiterClient
except ImportError:
    logger.warning("Could not import JupiterClient, will use fallback")
    JupiterClient = None

try:
    from social_intelligence import SocialIntelligence
except ImportError:
    logger.warning("Could not import SocialIntelligence, will use fallback")
    SocialIntelligence = None

class UnifiedTokenClient:
    """
    Unified client for token data with automatic source selection and fallbacks
    """
    
    def __init__(self):
        """Initialize the unified token client"""
        # Initialize API clients
        self.birdeye = EnhancedBirdEyeClient() if EnhancedBirdEyeClient else None
        self.jupiter = JupiterClient() if JupiterClient else None
        self.social = SocialIntelligence() if SocialIntelligence else None
        
        # API health status
        self.api_health = {
            "birdeye": True,  # Assume healthy initially
            "jupiter": True,
            "solscan": False,  # Known to be blocked
            "tweetscout": False  # Known to be unavailable
        }
        
        # Token metadata cache
        self.token_cache = {}
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price from the best available source
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token price or None if not available
        """
        logger.info(f"Getting price for token {token_address}...")
        
        # Try BirdEye first (most reliable)
        if self.birdeye and self.api_health["birdeye"]:
            try:
                price = await self.birdeye.get_token_price(token_address)
                if price:
                    logger.info(f"✅ Got price from BirdEye: ${price}")
                    return price
            except Exception as e:
                logger.warning(f"Error getting price from BirdEye: {e}")
                self.api_health["birdeye"] = False
        
        # Fall back to Jupiter
        if self.jupiter and self.api_health["jupiter"]:
            try:
                price = await self.jupiter.get_token_price(token_address)
                if price:
                    logger.info(f"✅ Got price from Jupiter: ${price}")
                    return price
            except Exception as e:
                logger.warning(f"Error getting price from Jupiter: {e}")
                self.api_health["jupiter"] = False
        
        # Try one more time with BirdEye (in case it was temporarily down)
        if self.birdeye and not self.api_health["birdeye"]:
            try:
                price = await self.birdeye.get_token_price(token_address)
                if price:
                    logger.info(f"✅ Got price from BirdEye (retry): ${price}")
                    self.api_health["birdeye"] = True
                    return price
            except Exception as e:
                logger.warning(f"Error getting price from BirdEye (retry): {e}")
        
        logger.warning(f"❌ Failed to get price for {token_address} from any source")
        return None
    
    async def get_token_details(self, token_address: str) -> Dict:
        """
        Get token details from the best available source
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token details (always returns at least basic details derived from address)
        """
        logger.info(f"Getting details for token {token_address}...")
        
        # Check cache
        if token_address in self.token_cache:
            logger.info(f"✅ Found token {token_address} in cache")
            return self.token_cache[token_address]
        
        details = {}
        
        # Try BirdEye first
        if self.birdeye and self.api_health["birdeye"]:
            try:
                birdeye_details = await self.birdeye.get_token_details(token_address)
                if birdeye_details:
                    logger.info(f"✅ Got token details from BirdEye")
                    details.update(birdeye_details)
            except Exception as e:
                logger.warning(f"Error getting details from BirdEye: {e}")
                self.api_health["birdeye"] = False
        
        # Try Jupiter for additional details
        if self.jupiter and self.api_health["jupiter"]:
            try:
                jupiter_details = await self.jupiter.get_token_info(token_address)
                if jupiter_details:
                    logger.info(f"✅ Got token details from Jupiter")
                    # Extract relevant fields from Jupiter response
                    for field in ["name", "symbol", "decimals", "logoURI", "tags"]:
                        if field in jupiter_details and field not in details:
                            details[field] = jupiter_details[field]
            except Exception as e:
                logger.warning(f"Error getting details from Jupiter: {e}")
                self.api_health["jupiter"] = False
        
        # If we couldn't get any details, derive basic info from address
        if not details:
            logger.warning(f"⚠️ No token details available, using minimal derived info")
            details = {
                "address": token_address,
                "name": f"Token {token_address[:8]}",
                "symbol": token_address[:4].upper(),
                "decimals": 9  # Default for most Solana tokens
            }
        
        # Add price to details
        if "price" not in details:
            price = await self.get_token_price(token_address)
            if price:
                details["price"] = price
        
        # Ensure address is in the details
        details["address"] = token_address
        
        # Cache the details
        self.token_cache[token_address] = details
        
        return details
    
    async def check_token_safety(self, token_address: str) -> Dict:
        """
        Check token safety/security
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Security check results
        """
        logger.info(f"Checking token safety for {token_address}...")
        
        # Security check results template
        security = {
            "is_safe": False,
            "risk_level": 5,  # 1-5, 5 being highest risk
            "warnings": [],
            "confidence": 0
        }
        
        # Try BirdEye security check
        if self.birdeye and self.api_health["birdeye"]:
            try:
                birdeye_security = await self.birdeye.check_token_safety(token_address)
                if birdeye_security:
                    logger.info(f"✅ Got security check from BirdEye")
                    security.update(birdeye_security)
                    security["confidence"] = 90
                    return security
            except Exception as e:
                logger.warning(f"Error getting security check from BirdEye: {e}")
        
        # If BirdEye check failed, use our simplified checks
        logger.info(f"Performing simplified security checks...")
        
        # Get token details
        details = await self.get_token_details(token_address)
        
        # Check for verified tags from Jupiter
        if details.get("tags") and "verified" in details.get("tags", []):
            security["is_safe"] = True
            security["risk_level"] = 1
            security["confidence"] = 80
            return security
        
        # Get token age (if available)
        token_age_hours = None
        if self.birdeye and "created_at" in details:
            token_age_hours = (time.time() - details["created_at"]) / 3600
        
        # Perform basic checks
        if token_age_hours is not None:
            if token_age_hours < 1:
                security["warnings"].append("Token is very new (less than 1 hour old)")
                security["risk_level"] = 5
            elif token_age_hours < 24:
                security["warnings"].append("Token is less than 24 hours old")
                security["risk_level"] = 4
            elif token_age_hours < 72:
                security["warnings"].append("Token is less than 3 days old")
                security["risk_level"] = 3
            else:
                security["risk_level"] = 2
        
        # Add more checks based on token details
        if "liquidity" in details and details["liquidity"] < 10000:
            security["warnings"].append("Low liquidity")
            security["risk_level"] = max(security["risk_level"], 4)
        
        if "name" in details and "scam" in details["name"].lower():
            security["warnings"].append("Token name contains suspicious words")
            security["risk_level"] = 5
        
        # Set safety flag based on risk level
        security["is_safe"] = security["risk_level"] <= 3
        security["confidence"] = 50  # Medium confidence for our simplified checks
        
        return security
    
    async def get_social_metrics(self, token_symbol: str) -> Dict:
        """
        Get social metrics for a token
        
        Parameters:
        - token_symbol: Token symbol (e.g., "SOL")
        
        Returns:
        - Social metrics data
        """
        logger.info(f"Getting social metrics for {token_symbol}...")
        
        # If we have the social intelligence module
        if self.social:
            try:
                metrics = await self.social.get_twitter_metrics(token_symbol)
                if metrics:
                    logger.info(f"✅ Got social metrics from SocialIntelligence")
                    return metrics
            except Exception as e:
                logger.warning(f"Error getting social metrics from SocialIntelligence: {e}")
        
        # Fallback to simple estimation
        logger.warning(f"⚠️ Using fallback social metrics for {token_symbol}")
        
        # Default metrics for unknown tokens
        return {
            "source": "fallback",
            "metrics": {
                "tweet_count": 1000,
                "engagement": 0.5,
                "sentiment": 0.5
            },
            "confidence": 20  # Low confidence
        }
    
    async def calculate_social_score(self, token_symbol: str) -> Dict:
        """
        Calculate social score for a token
        
        Parameters:
        - token_symbol: Token symbol (e.g., "SOL")
        
        Returns:
        - Social score data
        """
        logger.info(f"Calculating social score for {token_symbol}...")
        
        # If we have the social intelligence module
        if self.social:
            try:
                score = await self.social.calculate_social_score(token_symbol)
                if score:
                    logger.info(f"✅ Got social score from SocialIntelligence")
                    return score
            except Exception as e:
                logger.warning(f"Error calculating social score from SocialIntelligence: {e}")
        
        # Fallback to simple calculation
        logger.warning(f"⚠️ Using fallback social score calculation for {token_symbol}")
        
        # Get metrics
        metrics = await self.get_social_metrics(token_symbol)
        tweet_count = metrics["metrics"].get("tweet_count", 0)
        engagement = metrics["metrics"].get("engagement", 0)
        sentiment = metrics["metrics"].get("sentiment", 0.5)
        
        # Calculate base score (0-100)
        tweet_score = min(100, tweet_count / 200)  # 20,000 tweets = max score
        engagement_score = engagement * 100
        sentiment_score = sentiment * 100
        
        # Weighted average
        social_score = (tweet_score * 0.5) + (engagement_score * 0.3) + (sentiment_score * 0.2)
        
        return {
            "token_symbol": token_symbol,
            "social_score": round(social_score, 2),
            "is_hyped": social_score > 60,
            "confidence": metrics["confidence"],
            "data_source": metrics["source"]
        }
    
    async def discover_tokens(self, limit: int = 10, max_age_hours: Optional[int] = None) -> List[Dict]:
        """
        Discover new tokens
        
        Parameters:
        - limit: Maximum number of tokens to return
        - max_age_hours: Maximum age of tokens in hours (None for no limit)
        
        Returns:
        - List of discovered tokens
        """
        logger.info(f"Discovering tokens (limit: {limit}, max_age: {max_age_hours} hours)...")
        
        # Try BirdEye first
        if self.birdeye and self.api_health["birdeye"]:
            try:
                tokens = await self.birdeye.discover_tokens(limit=limit, max_age_hours=max_age_hours)
                if tokens and len(tokens) > 0:
                    logger.info(f"✅ Discovered {len(tokens)} tokens from BirdEye")
                    return tokens
            except Exception as e:
                logger.warning(f"Error discovering tokens from BirdEye: {e}")
                self.api_health["birdeye"] = False
        
        # Fall back to Jupiter
        if self.jupiter and self.api_health["jupiter"]:
            try:
                tokens = await self.jupiter.get_popular_tokens(limit=limit)
                if tokens and len(tokens) > 0:
                    logger.info(f"✅ Discovered {len(tokens)} tokens from Jupiter")
                    return tokens
            except Exception as e:
                logger.warning(f"Error discovering tokens from Jupiter: {e}")
                self.api_health["jupiter"] = False
        
        # Try one more time with BirdEye
        if self.birdeye and not self.api_health["birdeye"]:
            try:
                tokens = await self.birdeye.discover_tokens(limit=limit, max_age_hours=max_age_hours)
                if tokens and len(tokens) > 0:
                    logger.info(f"✅ Discovered {len(tokens)} tokens from BirdEye (retry)")
                    self.api_health["birdeye"] = True
                    return tokens
            except Exception as e:
                logger.warning(f"Error discovering tokens from BirdEye (retry): {e}")
        
        # If all sources fail, return empty list
        logger.warning(f"❌ Failed to discover tokens from any source")
        return []
    
    async def analyze_token(self, token_address: str, token_symbol: Optional[str] = None) -> Dict:
        """
        Perform comprehensive token analysis
        
        Parameters:
        - token_address: Token address
        - token_symbol: Token symbol (optional, will be extracted from details if not provided)
        
        Returns:
        - Complete token analysis
        """
        logger.info(f"Analyzing token {token_address}...")
        
        # Get token details
        details = await self.get_token_details(token_address)
        
        # Get token symbol from details if not provided
        if not token_symbol and "symbol" in details:
            token_symbol = details["symbol"]
        elif not token_symbol:
            token_symbol = token_address[:4].upper()
        
        # Get token price
        price = details.get("price")
        if not price:
            price = await self.get_token_price(token_address)
            if price:
                details["price"] = price
        
        # Check token safety
        security = await self.check_token_safety(token_address)
        
        # Get social metrics
        social_score = await self.calculate_social_score(token_symbol)
        
        # Combine all data
        analysis = {
            "token_address": token_address,
            "token_symbol": token_symbol,
            "token_name": details.get("name", f"Token {token_address[:8]}"),
            "price": price,
            "details": details,
            "security": security,
            "social": social_score,
            "analysis_time": int(time.time())
        }
        
        # Calculate confidence score (0-100)
        confidence_score = 0
        confidence_factors = []
        
        # Price factor
        if price:
            confidence_factors.append(90)  # Price is critical
        
        # Security factor
        if security["confidence"] > 0:
            confidence_factors.append(security["confidence"])
        
        # Social factor
        if social_score["confidence"] > 0:
            confidence_factors.append(social_score["confidence"] * 0.7)  # Social is less critical
        
        # Calculate weighted average
        if confidence_factors:
            confidence_score = sum(confidence_factors) / len(confidence_factors)
        
        analysis["confidence_score"] = round(confidence_score, 2)
        
        # Generate buy signal if confidence is high and token appears safe and hyped
        should_buy = (
            confidence_score >= 60 and
            security["is_safe"] and
            social_score["is_hyped"] and
            security["risk_level"] <= 3
        )
        
        analysis["should_buy"] = should_buy
        
        logger.info(f"✅ Completed analysis for {token_symbol}")
        logger.info(f"  - Confidence: {confidence_score}%")
        logger.info(f"  - Should Buy: {should_buy}")
        
        return analysis

async def test_unified_client():
    """Test the unified token client"""
    client = UnifiedTokenClient()
    
    logger.info("Testing unified token client...")
    
    # Discover tokens
    logger.info("\nTesting token discovery...")
    tokens = await client.discover_tokens(limit=2)
    
    if tokens and len(tokens) > 0:
        logger.info(f"✅ Successfully discovered {len(tokens)} tokens")
        for i, token in enumerate(tokens):
            logger.info(f"  {i+1}. {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
        
        # Analyze first token
        first_token = tokens[0]
        token_address = first_token.get("address", "")
        token_symbol = first_token.get("symbol", "")
        
        logger.info(f"\nTesting token analysis for {token_symbol}...")
        analysis = await client.analyze_token(token_address, token_symbol)
        
        if analysis:
            logger.info(f"✅ Successfully analyzed {token_symbol}")
            logger.info(f"  - Name: {analysis['token_name']}")
            logger.info(f"  - Price: ${analysis.get('price', 'Unknown')}")
            logger.info(f"  - Security: Risk Level {analysis['security']['risk_level']}/5")
            logger.info(f"  - Social Score: {analysis['social']['social_score']}")
            logger.info(f"  - Confidence: {analysis['confidence_score']}%")
            logger.info(f"  - Recommendation: {'BUY' if analysis['should_buy'] else 'WAIT'}")
    else:
        logger.warning("❌ Failed to discover tokens")
    
    # Test with a known token
    logger.info("\nTesting with a known token (SOL)...")
    sol_address = "So11111111111111111111111111111111111111112"  # Wrapped SOL
    
    analysis = await client.analyze_token(sol_address, "SOL")
    
    if analysis:
        logger.info(f"✅ Successfully analyzed SOL")
        logger.info(f"  - Price: ${analysis.get('price', 'Unknown')}")
        logger.info(f"  - Security: Risk Level {analysis['security']['risk_level']}/5")
        logger.info(f"  - Social Score: {analysis['social']['social_score']}")
        logger.info(f"  - Confidence: {analysis['confidence_score']}%")
    else:
        logger.warning("❌ Failed to analyze SOL")

async def main():
    """Main function"""
    logger.info("Testing unified token client...")
    await test_unified_client()
    logger.info("Unified token client test completed")

if __name__ == "__main__":
    asyncio.run(main())
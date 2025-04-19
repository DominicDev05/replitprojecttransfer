#!/usr/bin/env python3
"""
Integrated API Test

This script tests all of our improved APIs working together in an integrated manner.
"""

import os
import sys
import asyncio
import logging
import json
import time
from typing import Dict, List, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import our API modules
from solana_token_client import SolanaTokenClient
from social_intelligence import SocialIntelligence

class IntegratedTest:
    """
    Integrated test for all API services
    """
    
    def __init__(self):
        """Initialize the test"""
        self.token_client = SolanaTokenClient()
        self.social_client = SocialIntelligence()
    
    async def test_price_lookup(self):
        """Test token price lookup"""
        logger.info("Testing token price lookup...")
        
        # Test with Wrapped SOL
        token_address = "So11111111111111111111111111111111111111112"
        price = await self.token_client.get_token_price(token_address)
        
        if price is not None:
            logger.info(f"✅ Successfully got price for Wrapped SOL: ${price}")
            return True
        else:
            logger.error("❌ Failed to get price for Wrapped SOL")
            return False
    
    async def test_token_details(self):
        """Test token details lookup"""
        logger.info("Testing token details lookup...")
        
        # Test with Wrapped SOL
        token_address = "So11111111111111111111111111111111111111112"
        details = await self.token_client.get_token_details(token_address)
        
        if details:
            logger.info(f"✅ Successfully got details for Wrapped SOL:")
            logger.info(f"  - Name: {details.get('name', 'Unknown')}")
            logger.info(f"  - Symbol: {details.get('symbol', 'Unknown')}")
            logger.info(f"  - Price: ${details.get('price', 0)}")
            logger.info(f"  - Security Risk Level: {details.get('security', {}).get('risk_level', 'Unknown')}")
            return True
        else:
            logger.error("❌ Failed to get details for Wrapped SOL")
            return False
    
    async def test_token_discovery(self):
        """Test token discovery"""
        logger.info("Testing token discovery...")
        
        tokens = await self.token_client.discover_tokens(limit=3)
        
        if tokens and len(tokens) > 0:
            logger.info(f"✅ Successfully discovered {len(tokens)} tokens:")
            for i, token in enumerate(tokens):
                logger.info(f"  {i+1}. {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
            return True
        else:
            logger.error("❌ Failed to discover tokens")
            return False
    
    async def test_social_metrics(self):
        """Test social metrics"""
        logger.info("Testing social metrics...")
        
        query = "SOL"  # Solana
        metrics = await self.social_client.get_twitter_metrics(query)
        
        if metrics:
            logger.info(f"✅ Successfully got Twitter metrics for {query}:")
            logger.info(f"  - Source: {metrics.get('source', 'Unknown')}")
            logger.info(f"  - Tweet Count: {metrics.get('metrics', {}).get('tweet_count', 0)}")
            logger.info(f"  - Like Count: {metrics.get('metrics', {}).get('like_count', 0)}")
            return True
        else:
            logger.error(f"❌ Failed to get Twitter metrics for {query}")
            return False
    
    async def test_social_score(self):
        """Test social score calculation"""
        logger.info("Testing social score calculation...")
        
        query = "SOL"  # Solana
        score = await self.social_client.calculate_social_score(query)
        
        if score:
            logger.info(f"✅ Successfully calculated social score for {query}:")
            logger.info(f"  - Score: {score.get('social_score', 0)}")
            logger.info(f"  - Hyped: {score.get('is_hyped', False)}")
            logger.info(f"  - Confidence: {score.get('confidence', 0)}%")
            return True
        else:
            logger.error(f"❌ Failed to calculate social score for {query}")
            return False
    
    async def test_end_to_end(self):
        """Test end-to-end token analysis"""
        logger.info("Testing end-to-end token analysis...")
        
        # Discover a token
        tokens = await self.token_client.discover_tokens(limit=1)
        
        if not tokens or len(tokens) == 0:
            logger.error("❌ Failed to discover any tokens for end-to-end test")
            return False
        
        token = tokens[0]
        token_address = token.get("address", "")
        token_name = token.get("name", "")
        token_symbol = token.get("symbol", "")
        
        logger.info(f"Analyzing token: {token_name} ({token_symbol})")
        
        # Get detailed token info
        details = await self.token_client.get_token_details(token_address)
        
        if not details:
            logger.error("❌ Failed to get token details")
            return False
            
        logger.info(f"✅ Got token details: ${details.get('price', 0)}")
        
        # Get social score
        score = await self.social_client.calculate_social_score(token_symbol or token_name, details)
        
        if not score:
            logger.error("❌ Failed to calculate social score")
            return False
            
        logger.info(f"✅ Calculated social score: {score.get('social_score', 0)}")
        
        # Calculate buy signal
        signal_result = self._calculate_buy_signal(details, score)
        
        logger.info(f"✅ Generated signal: {'BUY' if signal_result.get('should_buy', False) else 'PASS'}")
        logger.info(f"  - Confidence: {signal_result.get('confidence_score', 0)}%")
        logger.info(f"  - Reason: {signal_result.get('reason', 'Unknown')}")
        
        return True
    
    def _calculate_buy_signal(self, token_details, social_score):
        """Calculate buy signal"""
        # Extract key metrics
        price = token_details.get("price", 0)
        liquidity = token_details.get("liquidity", 0)
        volume_24h = token_details.get("volume_24h", 0)
        risk_level = token_details.get("security", {}).get("risk_level", 5)
        social_score_value = social_score.get("social_score", 0)
        
        # Calculate score components
        price_score = min(100, max(0, 50 if price > 0 else 0))
        liquidity_score = min(100, max(0, int(liquidity / 10000)))
        volume_score = min(100, max(0, int(volume_24h / 10000)))
        risk_score = min(100, max(0, (5 - risk_level) * 20))
        
        # Calculate final confidence score
        confidence_score = (price_score + liquidity_score + volume_score + risk_score + social_score_value) / 5
        
        # Signal decision
        should_buy = confidence_score >= 70 and risk_level <= 3
        
        # Signal reason
        if confidence_score < 70:
            reason = f"Low confidence score ({round(confidence_score)}%)"
        elif risk_level > 3:
            reason = f"High risk level ({risk_level}/5)"
        elif social_score_value < 30:
            reason = "Low social engagement"
        else:
            reason = "Good potential memecoin"
        
        return {
            "token": token_details.get("name"),
            "symbol": token_details.get("symbol"),
            "price": price,
            "confidence_score": round(confidence_score),
            "should_buy": should_buy,
            "reason": reason
        }
    
    async def run_all_tests(self):
        """Run all tests"""
        logger.info("Running integrated API tests...")
        
        tests = [
            ("Price Lookup", self.test_price_lookup),
            ("Token Details", self.test_token_details),
            ("Token Discovery", self.test_token_discovery),
            ("Social Metrics", self.test_social_metrics),
            ("Social Score", self.test_social_score),
            ("End-to-End Analysis", self.test_end_to_end)
        ]
        
        results = []
        
        for test_name, test_func in tests:
            logger.info(f"\n=== Testing: {test_name} ===")
            try:
                result = await test_func()
                status = "PASSED" if result else "FAILED"
                logger.info(f"=== {test_name}: {status} ===")
                results.append((test_name, status))
            except Exception as e:
                logger.error(f"❌ Error in {test_name}: {e}")
                results.append((test_name, "ERROR"))
        
        # Print summary
        logger.info("\n=== Test Summary ===")
        for test_name, status in results:
            logger.info(f"{test_name}: {status}")
        
        # Calculate success rate
        success_count = sum(1 for _, status in results if status == "PASSED")
        total_count = len(results)
        success_rate = success_count / total_count * 100 if total_count > 0 else 0
        
        logger.info(f"Success Rate: {success_rate:.1f}% ({success_count}/{total_count})")
        
        return success_count == total_count

async def main():
    """Main function"""
    try:
        test = IntegratedTest()
        success = await test.run_all_tests()
        
        logger.info(f"\nIntegrated tests {'succeeded' if success else 'failed'}")
        return success
    except Exception as e:
        logger.error(f"❌ Error in integrated tests: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
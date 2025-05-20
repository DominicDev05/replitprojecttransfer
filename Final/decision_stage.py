"""
Decision Stage Module

This module makes the final determination on whether a token should proceed
to signal generation, integrating data from all previous verification stages.

Key features:
1. Intelligent decision algorithm
2. Comprehensive token evaluation
3. Security and social data integration
4. Decision score calculation
5. Detailed rejection reasoning
"""

import os
import time
import json
import logging
import asyncio
from typing import List, Dict, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/decision_stage.log", mode="a"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("decision_stage")

class DecisionStage:
    """
    Decision stage that determines if a token should generate a signal.
    """
    
    def __init__(self):
        """Initialize the decision stage"""
        # Decision thresholds
        self.min_decision_score = 65  # Minimum score to generate a signal (0-100)
        
        # Decision weights
        self.weights = {
            "security": 0.5,  # 50% weight for security factors
            "social": 0.3,    # 30% weight for social factors
            "market": 0.2     # 20% weight for market factors
        }
        
        logger.info(f"Initialized DecisionStage with min score: {self.min_decision_score}")
    
    def _calculate_market_score(self, token: Dict[str, Any]) -> float:
        """
        Calculate market factors score.
        
        Args:
            token: Token dictionary
            
        Returns:
            Market score (0-100)
        """
        # Extract market data
        market_cap = token.get("market_cap", 0)
        volume_5m = token.get("volume_5m", 0)
        liquidity_usd = token.get("liquidity_usd", 0)
        price = token.get("price", 0)
        created_at = token.get("created_at", 0)
        age_hours = (time.time() - created_at) / 3600 if created_at else 0
        
        # Calculate individual factors (0-100 scale)
        # Market cap: Prefer tokens between $100K and $5M
        market_cap_score = 0
        if 100000 <= market_cap <= 5000000:
            market_cap_score = 100
        elif 50000 <= market_cap < 100000 or 5000000 < market_cap <= 10000000:
            market_cap_score = 80
        elif market_cap > 10000000:
            market_cap_score = 50
        
        # Volume: Higher is better, but with diminishing returns
        volume_score = min(100, volume_5m / 100)
        
        # Liquidity: Higher is better, but with diminishing returns
        liquidity_score = min(100, liquidity_usd / 5000)
        
        # Age: Prefer newer tokens, but not too new
        age_score = 0
        if 6 <= age_hours <= 48:
            age_score = 100
        elif 2 <= age_hours < 6 or 48 < age_hours <= 72:
            age_score = 80
        elif age_hours < 2:
            age_score = 40  # Too new might be risky
        
        # Combined market score
        market_score = (
            market_cap_score * 0.3 +
            volume_score * 0.3 +
            liquidity_score * 0.2 +
            age_score * 0.2
        )
        
        return market_score
    
    async def process_tokens(self, tokens: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Process tokens that have passed security and social verification.
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            Dictionary with 'passed' and 'rejected' token lists
        """
        result = {
            "passed": [],
            "rejected": []
        }
        
        if not tokens:
            logger.info("No tokens to process in decision stage")
            return result
        
        logger.info(f"Processing {len(tokens)} tokens in decision stage")
        
        for token in tokens:
            try:
                # Extract security and social verification results
                security_data = token.get("security", {})
                social_data = token.get("social", {})
                
                security_verified = security_data.get("passes_security", False)
                social_verified = social_data.get("passes_social", False)
                
                # Skip tokens that failed previous stages
                if not security_verified or not social_verified:
                    logger.warning(f"Token {token.get('symbol', '')} skipped: security={security_verified}, social={social_verified}")
                    token["decision"] = {
                        "should_signal": False,
                        "decision_score": 0,
                        "reason": "Failed previous verification stages"
                    }
                    result["rejected"].append(token)
                    continue
                
                # Calculate decision score components
                security_score = security_data.get("security_score", 0)
                social_score = social_data.get("social_score", 0)
                market_score = self._calculate_market_score(token)
                
                # Calculate weighted decision score
                decision_score = (
                    security_score * self.weights["security"] +
                    social_score * self.weights["social"] +
                    market_score * self.weights["market"]
                )
                
                # Determine if token should generate signal
                should_signal = decision_score >= self.min_decision_score
                
                # Create decision result
                decision_result = {
                    "should_signal": should_signal,
                    "decision_score": decision_score,
                    "security_score": security_score,
                    "social_score": social_score,
                    "market_score": market_score,
                    "decision_time": time.time()
                }
                
                # Add rejection reason if applicable
                if not should_signal:
                    if decision_score < self.min_decision_score:
                        decision_result["reason"] = f"Decision score too low: {decision_score:.2f} < {self.min_decision_score}"
                    else:
                        decision_result["reason"] = "Unknown reason"
                
                # Add decision data to token
                token_with_decision = {**token, "decision": decision_result}
                
                # Add to appropriate result list
                if should_signal:
                    logger.info(f"Token {token.get('symbol', '')} PASSED decision stage with score {decision_score:.2f}")
                    result["passed"].append(token_with_decision)
                else:
                    logger.info(f"Token {token.get('symbol', '')} REJECTED in decision stage: {decision_result.get('reason', 'No reason provided')}")
                    result["rejected"].append(token_with_decision)
            
            except Exception as e:
                logger.error(f"Error processing token {token.get('symbol', '')} in decision stage: {str(e)}")
                # Add to rejected list on error
                token["decision_error"] = str(e)
                result["rejected"].append(token)
        
        logger.info(f"Decision stage complete: {len(result['passed'])} passed, {len(result['rejected'])} rejected")
        return result

async def test_decision_stage():
    """Test the decision stage system"""
    decision_stage = DecisionStage()
    
    # Sample token that passed both security and social verification
    sample_tokens = [
        {
            "address": "4AJ2XcJft9zqAuoGtvPkH9hzhz4NSKEjZ2EKH7XBj6PC",  # NO token
            "name": "Nocturne",
            "symbol": "NO",
            "market_cap": 5000000,
            "price": 0.12,
            "volume_5m": 5000,
            "created_at": time.time() - 3600 * 24,  # 1 day old
            "discovered_at": time.time(),
            "liquidity_usd": 200000,
            "dex": "raydium",
            "discovery_keyword": "NO",
            "security": {
                "passes_security": True,
                "security_score": 80
            },
            "social": {
                "passes_social": True,
                "social_score": 70
            }
        }
    ]
    
    result = await decision_stage.process_tokens(sample_tokens)
    
    logger.info("Decision stage test results:")
    logger.info(f"Passed: {len(result['passed'])}")
    for token in result["passed"]:
        logger.info(f"  {token.get('symbol')} - Score: {token.get('decision', {}).get('decision_score')}")
        
    logger.info(f"Rejected: {len(result['rejected'])}")
    for token in result["rejected"]:
        logger.info(f"  {token.get('symbol')} - Score: {token.get('decision', {}).get('decision_score')}")

if __name__ == "__main__":
    asyncio.run(test_decision_stage())
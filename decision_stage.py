"""
Decision Stage

This module provides integration between the Intelligent Decision Engine and the
token pipeline, determining whether a token should proceed to signal generation.

Key features:
1. Integrates with the Ultimate Pipeline
2. Processes tokens that have passed security and social verification
3. Makes intelligent decisions on whether to generate buy signals
4. Provides detailed reasoning and analytics for decisions
"""

import os
import time
import logging
import asyncio
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime

from intelligent_decision_engine import IntelligentDecisionEngine

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("decision_stage")

class DecisionStage:
    """
    Decision stage for the token pipeline that determines if a token should
    proceed to signal generation. Integrates with the Intelligent Decision Engine.
    """
    
    def __init__(self, min_decision_score: int = 65):
        """
        Initialize the decision stage.
        
        Args:
            min_decision_score: Minimum decision score (0-100) required to generate a buy signal
        """
        self.engine = IntelligentDecisionEngine(min_decision_score=min_decision_score)
        logger.info(f"Decision Stage initialized with min score: {min_decision_score}")
    
    async def process_tokens(self, tokens: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Process tokens that have passed security and social verification.
        
        Args:
            tokens: List of token dictionaries to process
            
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
                security_verified = token.get("security", {}).get("passed", False)
                social_data = token.get("social", {})
                
                # Only process tokens that passed security verification
                if not security_verified:
                    logger.warning(f"Token {token.get('symbol', '')} skipped: failed security verification")
                    result["rejected"].append(token)
                    continue
                
                # Make decision using intelligent engine
                decision_result = await self.engine.make_decision(
                    token=token,
                    security_verified=security_verified,
                    social_data=social_data
                )
                
                # Add decision data to token
                token_with_decision = {**token, "decision": decision_result}
                
                if decision_result.get("should_signal", False):
                    logger.info(f"Token {token.get('symbol', '')} PASSED decision stage with score {decision_result.get('decision_score', 0):.2f}")
                    result["passed"].append(token_with_decision)
                else:
                    logger.info(f"Token {token.get('symbol', '')} REJECTED in decision stage: {decision_result.get('reason', 'No reason provided')}")
                    result["rejected"].append(token_with_decision)
                    
            except Exception as e:
                logger.error(f"Error processing token {token.get('symbol', '')} in decision stage: {str(e)}")
                token["decision_error"] = str(e)
                result["rejected"].append(token)
        
        logger.info(f"Decision stage completed: {len(result['passed'])} passed, {len(result['rejected'])} rejected")
        return result
    
    async def update_decision_outcomes(self, tokens: List[Dict[str, Any]], successful_tokens: List[str]) -> None:
        """
        Update the outcomes of previous decisions to help the engine learn.
        
        Args:
            tokens: List of tokens with price data
            successful_tokens: List of token addresses that turned out to be successful
        """
        for token in tokens:
            address = token.get("address", "")
            if not address:
                continue
                
            # Check if this token has price history to determine performance
            price_history = token.get("price_history", [])
            if len(price_history) >= 2:
                # Calculate actual price movement
                try:
                    initial_price = price_history[0].get("price", 0)
                    current_price = price_history[-1].get("price", 0)
                    
                    if initial_price > 0:
                        price_movement = ((current_price - initial_price) / initial_price) * 100
                        
                        # Determine if the decision was successful
                        success = address in successful_tokens or price_movement > 15  # 15% movement is a success
                        
                        # Update the decision outcome
                        self.engine.update_decision_outcome(
                            token_address=address,
                            success=success,
                            actual_price_movement=price_movement
                        )
                        
                        logger.info(f"Updated decision outcome for {token.get('symbol', '')}: success={success}, price_movement={price_movement:.2f}%")
                except Exception as e:
                    logger.error(f"Error updating decision outcome for {token.get('symbol', '')}: {str(e)}")
                    
    async def close(self):
        """Close any resources used by the decision stage"""
        # Nothing to close currently
        pass

# Test function
async def test_decision_stage():
    """Test the decision stage with sample data"""
    # Create sample token data
    sample_tokens = [
        {
            "symbol": "TEST",
            "name": "Test Token",
            "address": "test123address",
            "price": 0.00001234,
            "market_cap": 500000,
            "volume_5m": 5000,
            "volume_24h": 50000,
            "age": 24.5,  # hours
            "security": {"passed": True},
            "social": {
                "passed": True,
                "score": 75,
                "twitter": {
                    "total_mentions": 25,
                    "unique_accounts": 12,
                    "engagement_rate": 8.5,
                    "is_trending": True,
                    "trend_score": 80,
                    "mentions_growth": 150,
                    "engagement_growth": 120
                }
            }
        },
        {
            "symbol": "WEAK",
            "name": "Weak Token",
            "address": "weak456address", 
            "price": 0.00000789,
            "market_cap": 200000,
            "volume_5m": 1000,
            "volume_24h": 10000,
            "age": 48.2,  # hours
            "security": {"passed": True},
            "social": {
                "passed": True,
                "score": 45,
                "twitter": {
                    "total_mentions": 10,
                    "unique_accounts": 5,
                    "engagement_rate": 3.2,
                    "is_trending": False,
                    "trend_score": 20,
                    "mentions_growth": 30,
                    "engagement_growth": 15
                }
            }
        }
    ]
    
    # Create decision stage
    decision_stage = DecisionStage()
    
    # Process tokens
    result = await decision_stage.process_tokens(sample_tokens)
    
    # Print results
    print(f"\nDecision Stage Results:")
    print(f"Passed: {len(result['passed'])} tokens")
    print(f"Rejected: {len(result['rejected'])} tokens")
    
    # Show detailed results for passed tokens
    if result['passed']:
        print("\nPassed Tokens:")
        for token in result['passed']:
            decision = token.get('decision', {})
            print(f"  {token['symbol']}: Score {decision.get('decision_score', 0):.2f}, Probability {decision.get('success_probability', 0):.2f}")
            print(f"  Reason: {decision.get('reason', 'No reason')}")
            print(f"  Price Targets: {decision.get('price_targets', {})}")
            print("")
    
    # Show why tokens were rejected
    if result['rejected']:
        print("\nRejected Tokens:")
        for token in result['rejected']:
            decision = token.get('decision', {})
            print(f"  {token['symbol']}: Score {decision.get('decision_score', 0):.2f}")
            print(f"  Reason: {decision.get('reason', 'No reason')}")
            print("")

if __name__ == "__main__":
    asyncio.run(test_decision_stage())
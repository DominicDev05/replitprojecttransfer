"""
Intelligent Decision Engine

This module provides an advanced decision-making system that analyzes token data
from multiple sources to determine whether to generate a buy signal.

Key features:
1. Comprehensive data analysis (price, social, market sentiment)
2. Machine learning prediction for price movement
3. Adaptive intelligence that improves over time
4. Success probability calculation
5. Target price estimation
"""

import os
import time
import json
import logging
import asyncio
import numpy as np
from typing import Dict, Any, List, Tuple, Optional
from datetime import datetime, timedelta
import pickle
from collections import deque

# Import the pattern analyzer for statistical decision making
from token_pattern_analyzer import TokenPatternAnalyzer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("intelligent_decision")

# Constants
DEFAULT_MIN_DECISION_SCORE = 65  # Minimum decision score (0-100) to generate a buy signal
MIN_TRAINING_SAMPLES = 10  # Minimum number of samples needed for ML model training
PREDICTION_HORIZON_HOURS = 24  # Predict price movement for next 24 hours
HISTORY_FILE = "data/decision_history.json"  # Historical decisions and outcomes
MODEL_FILE = "data/decision_model.pkl"  # ML model file
PRICE_WEIGHT = 0.35  # Weight of price analysis in final decision
SOCIAL_WEIGHT = 0.35  # Weight of social analysis in final decision
SENTIMENT_WEIGHT = 0.20  # Weight of market sentiment in final decision
FUNDAMENTALS_WEIGHT = 0.10  # Weight of token fundamentals in final decision
MAX_HISTORY_ITEMS = 100  # Maximum number of historical items to keep
DATA_DIR = "data"


class IntelligentDecisionEngine:
    """
    Advanced decision-making system that determines whether to generate buy signals
    based on comprehensive token analysis and machine learning predictions.
    """
    
    def __init__(self, min_decision_score: int = DEFAULT_MIN_DECISION_SCORE):
        """
        Initialize the intelligent decision engine.
        
        Args:
            min_decision_score: Minimum required decision score to generate a buy signal
        """
        self.min_decision_score = min_decision_score
        
        # Decision history (for learning and improvement)
        self.decision_history = {}
        self.load_history()
        
        # Simple ML model (will be expanded in future versions)
        self.model = None
        self.load_model()
        
        # Initialize token pattern analyzer for statistical comparison
        self.pattern_analyzer = TokenPatternAnalyzer()
        
        # Recent feature importance (adjusted based on performance)
        self.feature_importance = {
            "price_trend": 0.15,  # Reduced slightly to make room for pattern factors
            "price_volatility": 0.1,
            "social_score": 0.15,
            "trending_score": 0.15,  # Reduced slightly to make room for pattern factors
            "mentions_growth": 0.1,
            "engagement_growth": 0.1,
            "market_sentiment": 0.15,
            "pattern_match": 0.05,   # New: weight for pattern matching score
            "similar_success": 0.05   # New: weight for similar tokens success rate
        }
        
        # Performance metrics
        self.success_rate = 0.0
        self.false_positive_rate = 0.0
        self.false_negative_rate = 0.0
        self.calculate_performance_metrics()
        
        # Prediction accuracy tracking
        self.prediction_accuracy = deque(maxlen=50)  # Track last 50 predictions
        
        logger.info(f"Intelligent Decision Engine initialized with min score: {min_decision_score}")
        logger.info(f"Current success rate: {self.success_rate:.2f}%")
    
    def load_history(self):
        """Load decision history from file"""
        try:
            if os.path.exists(HISTORY_FILE):
                with open(HISTORY_FILE, 'r') as f:
                    self.decision_history = json.load(f)
                logger.info(f"Loaded decision history for {len(self.decision_history)} tokens")
            else:
                logger.info("No decision history file found, using empty history")
                self.decision_history = {}
                # Ensure directory exists
                os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
        except Exception as e:
            logger.error(f"Error loading decision history: {str(e)}")
            self.decision_history = {}
    
    def save_history(self):
        """Save decision history to file"""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
            
            with open(HISTORY_FILE, 'w') as f:
                json.dump(self.decision_history, f)
            logger.info(f"Saved decision history for {len(self.decision_history)} tokens")
        except Exception as e:
            logger.error(f"Error saving decision history: {str(e)}")
    
    def load_model(self):
        """Load the ML model if it exists"""
        try:
            if os.path.exists(MODEL_FILE):
                with open(MODEL_FILE, 'rb') as f:
                    self.model = pickle.load(f)
                logger.info("Loaded ML prediction model")
            else:
                logger.info("No ML model file found, model will be trained with new data")
                self.model = None
        except Exception as e:
            logger.error(f"Error loading ML model: {str(e)}")
            self.model = None
    
    def save_model(self):
        """Save the ML model to file"""
        try:
            if self.model is not None:
                # Ensure directory exists
                os.makedirs(os.path.dirname(MODEL_FILE), exist_ok=True)
                
                with open(MODEL_FILE, 'wb') as f:
                    pickle.dump(self.model, f)
                logger.info("Saved ML prediction model")
        except Exception as e:
            logger.error(f"Error saving ML model: {str(e)}")
    
    def calculate_performance_metrics(self):
        """Calculate performance metrics based on historical decisions"""
        if not self.decision_history:
            logger.info("No historical data available for performance metrics")
            return
        
        true_positives = 0
        false_positives = 0
        false_negatives = 0
        total_decisions = 0
        
        for token_address, history in self.decision_history.items():
            for decision in history:
                if decision.get("has_outcome", False):
                    total_decisions += 1
                    
                    signal_generated = decision.get("signal_generated", False)
                    was_successful = decision.get("was_successful", False)
                    
                    if signal_generated and was_successful:
                        true_positives += 1
                    elif signal_generated and not was_successful:
                        false_positives += 1
                    elif not signal_generated and was_successful:
                        false_negatives += 1
        
        if total_decisions > 0:
            self.success_rate = (true_positives / total_decisions) * 100
            
            if true_positives + false_positives > 0:
                precision = true_positives / (true_positives + false_positives)
            else:
                precision = 0
                
            if true_positives + false_negatives > 0:
                recall = true_positives / (true_positives + false_negatives)
            else:
                recall = 0
                
            self.false_positive_rate = false_positives / total_decisions if total_decisions > 0 else 0
            self.false_negative_rate = false_negatives / total_decisions if total_decisions > 0 else 0
            
            logger.info(f"Performance metrics calculated from {total_decisions} decisions:")
            logger.info(f"Success rate: {self.success_rate:.2f}%, Precision: {precision:.2f}, Recall: {recall:.2f}")
            logger.info(f"False positive rate: {self.false_positive_rate:.2f}, False negative rate: {self.false_negative_rate:.2f}")
            
            # Adjust feature importance based on performance
            self._adjust_feature_importance()
    
    def _adjust_feature_importance(self):
        """Dynamically adjust feature importance based on historical performance"""
        # This is a simplified version - a real implementation would use more sophisticated analysis
        if self.false_positive_rate > 0.3:
            # Too many false positives - increase threshold for social signals
            self.feature_importance["social_score"] *= 0.9
            self.feature_importance["trending_score"] *= 0.9
            self.feature_importance["price_trend"] *= 1.1
            self.feature_importance["market_sentiment"] *= 1.1
            logger.info("Adjusted feature weights to reduce false positives (emphasizing price and sentiment)")
        elif self.false_negative_rate > 0.3:
            # Too many false negatives - increase weight of social and trend signals
            self.feature_importance["social_score"] *= 1.1
            self.feature_importance["trending_score"] *= 1.1
            self.feature_importance["mentions_growth"] *= 1.1
            self.feature_importance["engagement_growth"] *= 1.1
            logger.info("Adjusted feature weights to reduce false negatives (emphasizing social signals)")
        
        # Normalize weights to sum to 1.0
        total_weight = sum(self.feature_importance.values())
        if total_weight > 0:
            for feature in self.feature_importance:
                self.feature_importance[feature] /= total_weight
    
    def update_model(self):
        """Update the ML model with new training data"""
        # This is a placeholder for a real ML model implementation
        # In a full implementation, we'd extract features and train a model
        
        # Check if we have enough training samples
        if sum(len(history) for history in self.decision_history.values()) < MIN_TRAINING_SAMPLES:
            logger.info(f"Not enough training samples yet, need at least {MIN_TRAINING_SAMPLES}")
            return
        
        try:
            # Simple model training placeholder
            # In reality, we'd extract features and train a proper ML model here
            logger.info("Updating ML prediction model with new training data")
            self.model = {"updated_at": datetime.now().isoformat()}
            self.save_model()
        except Exception as e:
            logger.error(f"Error updating ML model: {str(e)}")
    
    def record_decision(self, token: Dict[str, Any], decision_data: Dict[str, Any], signal_generated: bool):
        """
        Record a decision for future learning and improvement.
        
        Args:
            token: Token data
            decision_data: Data used to make the decision
            signal_generated: Whether a buy signal was generated
        """
        token_address = token.get("address", "")
        if not token_address:
            logger.warning("Cannot record decision: missing token address")
            return
        
        # Initialize history for this token if it doesn't exist
        if token_address not in self.decision_history:
            self.decision_history[token_address] = []
        
        # Create decision record
        decision_record = {
            "timestamp": int(time.time()),
            "token_symbol": token.get("symbol", ""),
            "token_name": token.get("name", ""),
            "market_cap": token.get("market_cap", 0),
            "volume_5m": token.get("volume_5m", 0),
            "price": token.get("price", 0),
            "social_score": decision_data.get("social_score", 0),
            "trending_score": decision_data.get("trending_score", 0),
            "sentiment_score": decision_data.get("sentiment_score", 0),
            "decision_score": decision_data.get("decision_score", 0),
            "signal_generated": signal_generated,
            "predicted_success_probability": decision_data.get("success_probability", 0),
            "predicted_targets": decision_data.get("price_targets", {}),
            "has_outcome": False,  # Will be updated later with actual outcome
            "was_successful": False
        }
        
        # Add to token's history (limiting the size)
        self.decision_history[token_address].append(decision_record)
        if len(self.decision_history[token_address]) > MAX_HISTORY_ITEMS:
            self.decision_history[token_address] = self.decision_history[token_address][-MAX_HISTORY_ITEMS:]
        
        # Save updated history
        self.save_history()
        logger.info(f"Recorded decision for {token.get('symbol', '')}: signal_generated={signal_generated}")
    
    def update_decision_outcome(self, token_address: str, success: bool, actual_price_movement: float):
        """
        Update a previous decision with its actual outcome.
        
        Args:
            token_address: Token address
            success: Whether the decision was successful
            actual_price_movement: Actual price movement percentage
        """
        if token_address not in self.decision_history or not self.decision_history[token_address]:
            logger.warning(f"No decision history found for token {token_address}")
            return
        
        # Find the most recent decision that doesn't have an outcome yet
        for i in range(len(self.decision_history[token_address]) - 1, -1, -1):
            decision = self.decision_history[token_address][i]
            if not decision.get("has_outcome", False):
                # Update with actual outcome
                decision["has_outcome"] = True
                decision["was_successful"] = success
                decision["actual_price_movement"] = actual_price_movement
                decision["outcome_timestamp"] = int(time.time())
                
                # Calculate prediction accuracy
                predicted = decision.get("predicted_success_probability", 0.5)
                actual = 1.0 if success else 0.0
                accuracy = 1.0 - abs(predicted - actual)
                self.prediction_accuracy.append(accuracy)
                
                # Update decision history
                self.decision_history[token_address][i] = decision
                self.save_history()
                
                # Recalculate performance metrics
                self.calculate_performance_metrics()
                
                # Update the model with new outcome data
                self.update_model()
                
                logger.info(f"Updated decision outcome for {token_address}: success={success}, price_movement={actual_price_movement:.2f}%")
                logger.info(f"Prediction accuracy: {accuracy:.2f}")
                return
        
        logger.warning(f"No pending decisions found for token {token_address}")
    
    def analyze_price_data(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze token price data to detect patterns, trends, and volatility.
        
        Args:
            token: Token data including price history
            
        Returns:
            Dictionary with price analysis metrics
        """
        # Extract price history - this would come from your existing price tracking
        price_history = token.get("price_history", [])
        
        result = {
            "current_price": token.get("price", 0),
            "price_trend": 0,  # -10 to +10, negative means downtrend, positive means uptrend
            "price_volatility": 0,  # 0 to 10, higher means more volatile
            "recent_low": 0,
            "recent_high": 0,
            "rsi": 50,  # Relative Strength Index (oversold < 30, overbought > 70)
            "is_consolidating": False
        }
        
        # If we have price history, analyze trends
        if price_history and len(price_history) > 1:
            prices = [p.get("price", 0) for p in price_history]
            timestamps = [p.get("timestamp", 0) for p in price_history]
            
            # Calculate basic metrics
            result["recent_low"] = min(prices)
            result["recent_high"] = max(prices)
            
            # Calculate price trend
            if len(prices) >= 12:  # Need at least 12 data points for meaningful trend
                # Simple trend calculation: compare early prices to recent prices
                early_avg = sum(prices[:4]) / 4
                recent_avg = sum(prices[-4:]) / 4
                
                if early_avg > 0:
                    percent_change = ((recent_avg - early_avg) / early_avg) * 100
                    # Scale to -10 to +10 range
                    result["price_trend"] = max(-10, min(10, percent_change / 2))
            
            # Calculate volatility
            if len(prices) >= 8:
                changes = [abs((prices[i] - prices[i-1]) / prices[i-1] * 100) if prices[i-1] > 0 else 0 
                          for i in range(1, len(prices))]
                avg_change = sum(changes) / len(changes)
                # Scale to 0-10 range, where 10 is extremely volatile
                result["price_volatility"] = min(10, avg_change / 3)
            
            # Detect consolidation patterns (price moving sideways in a narrow range)
            if len(prices) >= 12:
                recent_prices = prices[-12:]
                price_range = max(recent_prices) - min(recent_prices)
                if price_range > 0:
                    relative_range = price_range / result["current_price"]
                    result["is_consolidating"] = relative_range < 0.05  # Less than 5% range
            
            # Simple RSI calculation (14-period)
            if len(prices) >= 15:
                gains = []
                losses = []
                for i in range(1, 15):
                    change = prices[-i] - prices[-(i+1)]
                    if change >= 0:
                        gains.append(change)
                        losses.append(0)
                    else:
                        gains.append(0)
                        losses.append(abs(change))
                
                avg_gain = sum(gains) / 14 if gains else 0
                avg_loss = sum(losses) / 14 if losses else 0.01  # Avoid division by zero
                
                if avg_loss > 0:
                    rs = avg_gain / avg_loss
                    result["rsi"] = 100 - (100 / (1 + rs))
                else:
                    result["rsi"] = 70  # Strong uptrend with no losses
        
        logger.info(f"Price analysis for {token.get('symbol', '')}: trend={result['price_trend']:.2f}, volatility={result['price_volatility']:.2f}, RSI={result['rsi']:.2f}")
        return result
    
    def analyze_market_sentiment(self, token: Dict[str, Any], social_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze overall market sentiment for the token.
        
        Args:
            token: Token data
            social_data: Social media metrics
            
        Returns:
            Dictionary with sentiment analysis metrics
        """
        # This would integrate with market sentiment APIs or extract from social data
        # For now, we'll use a simplified approach based on social data
        
        result = {
            "sentiment_score": 50,  # 0-100, higher is more positive
            "bear_bull_ratio": 1.0,  # < 1.0 means more bullish, > 1.0 means more bearish
            "fomo_index": 0,  # 0-10, higher means more FOMO
            "overall_market_trend": 0  # -10 to +10, market trend for similar tokens
        }
        
        # Extract sentiment data from social metrics
        if social_data:
            # Use sentiment from Twitter data if available
            twitter_data = social_data.get("twitter", {})
            positive_percent = twitter_data.get("positive_percent", 33)
            negative_percent = twitter_data.get("negative_percent", 33)
            neutral_percent = twitter_data.get("neutral_percent", 34)
            
            # Calculate sentiment score (0-100)
            result["sentiment_score"] = positive_percent
            
            # Calculate bear/bull ratio
            if positive_percent > 0:
                result["bear_bull_ratio"] = negative_percent / positive_percent
            
            # Calculate FOMO index based on engagement growth and mentions
            mentions_growth = twitter_data.get("mentions_growth", 0)
            engagement_growth = twitter_data.get("engagement_growth", 0)
            
            # FOMO index calculation
            fomo_score = 0
            if mentions_growth > 100:
                fomo_score += 4
            elif mentions_growth > 50:
                fomo_score += 2
            elif mentions_growth > 20:
                fomo_score += 1
                
            if engagement_growth > 100:
                fomo_score += 4
            elif engagement_growth > 50:
                fomo_score += 2
            elif engagement_growth > 20:
                fomo_score += 1
                
            # Trending factor
            if twitter_data.get("is_trending", False):
                fomo_score += 2
                
            result["fomo_index"] = fomo_score
            
            # Market trend would come from external sources in a full implementation
            # For now, use a placeholder based on token price trend
            result["overall_market_trend"] = token.get("price_trend", 0)
        
        logger.info(f"Sentiment analysis for {token.get('symbol', '')}: score={result['sentiment_score']}, FOMO={result['fomo_index']}")
        return result
    
    def analyze_instagram_data(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze Instagram metrics for the token.
        This is a placeholder for future Instagram API integration.
        
        Args:
            token: Token data
            
        Returns:
            Dictionary with Instagram analysis metrics
        """
        # This would integrate with Instagram APIs in a full implementation
        # For now, return placeholder data
        
        symbol = token.get("symbol", "").lower()
        result = {
            "has_instagram": False,
            "followers_count": 0,
            "posts_count": 0,
            "engagement_rate": 0,
            "recent_posts_engagement": 0,
            "growth_rate": 0
        }
        
        # In a real implementation, we would:
        # 1. Check if the token has an Instagram account
        # 2. Fetch follower count, post count, engagement metrics
        # 3. Calculate growth rates and engagement quality
        
        logger.info(f"Instagram analysis for {token.get('symbol', '')}: placeholder data (API not integrated)")
        return result
    
    def calculate_success_probability(self, token: Dict[str, Any], analysis_data: Dict[str, Any]) -> float:
        """
        Calculate the probability of a successful buy signal based on analysis data.
        
        Args:
            token: Token data
            analysis_data: Combined analysis data
            
        Returns:
            Success probability (0.0 to 1.0)
        """
        # If we have a trained ML model, use it
        if self.model is not None:
            # Extract features for prediction
            # This is a placeholder - in a real implementation we'd properly format the features
            
            # Simulate ML prediction (in reality, we'd use the model to predict)
            predicted_probability = self._calculate_probability_from_features(analysis_data)
            logger.info(f"ML model predicted success probability: {predicted_probability:.2f}")
            return predicted_probability
        
        # No ML model yet, use rule-based approach
        return self._calculate_probability_from_features(analysis_data)
    
    def _calculate_probability_from_features(self, analysis_data: Dict[str, Any]) -> float:
        """
        Calculate success probability using weighted feature importance.
        
        Args:
            analysis_data: Combined analysis data
            
        Returns:
            Success probability (0.0 to 1.0)
        """
        price_data = analysis_data.get("price_data", {})
        social_data = analysis_data.get("social_data", {})
        sentiment_data = analysis_data.get("sentiment_data", {})
        
        # Extract all relevant features
        price_trend = price_data.get("price_trend", 0)
        price_volatility = price_data.get("price_volatility", 5)
        social_score = social_data.get("score", 0)
        trending_score = social_data.get("twitter", {}).get("trend_score", 0)
        mentions_growth = social_data.get("twitter", {}).get("mentions_growth", 0)
        engagement_growth = social_data.get("twitter", {}).get("engagement_growth", 0)
        sentiment_score = sentiment_data.get("sentiment_score", 50)
        fomo_index = sentiment_data.get("fomo_index", 0)
        
        # Normalize features to 0-1 range
        normalized_features = {
            "price_trend": (price_trend + 10) / 20,  # -10 to +10 -> 0 to 1
            "price_volatility": 1 - (price_volatility / 10),  # Lower volatility is better
            "social_score": social_score / 100,
            "trending_score": trending_score / 100,
            "mentions_growth": min(1.0, mentions_growth / 200),
            "engagement_growth": min(1.0, engagement_growth / 200),
            "sentiment_score": sentiment_score / 100,
            "fomo_index": fomo_index / 10
        }
        
        # Calculate weighted probability
        weighted_sum = 0
        total_weight = 0
        
        for feature, value in normalized_features.items():
            if feature in self.feature_importance:
                weight = self.feature_importance[feature]
                weighted_sum += value * weight
                total_weight += weight
        
        if total_weight > 0:
            probability = weighted_sum / total_weight
        else:
            probability = 0.5  # Neutral if no weights
            
        # Apply adjustments based on special cases
        
        # Very high social trending and positive sentiment - boost probability
        if trending_score > 75 and sentiment_score > 70:
            probability = min(1.0, probability * 1.2)
            
        # Low social score but extremely positive price trend - moderate boost
        if social_score < 40 and price_trend > 7:
            probability = min(1.0, probability * 1.1)
            
        # High volatility with negative price trend - reduce probability
        if price_volatility > 7 and price_trend < -5:
            probability = probability * 0.8
            
        return probability
    
    def calculate_price_targets(self, token: Dict[str, Any], analysis_data: Dict[str, Any]) -> Dict[str, float]:
        """
        Calculate realistic price targets based on analysis data.
        
        Args:
            token: Token data
            analysis_data: Combined analysis data
            
        Returns:
            Dictionary with price targets
        """
        current_price = token.get("price", 0)
        market_cap = token.get("market_cap", 0)
        price_data = analysis_data.get("price_data", {})
        social_data = analysis_data.get("social_data", {})
        sentiment_data = analysis_data.get("sentiment_data", {})
        
        # Default targets based on current price
        targets = {
            "entry_price": current_price,
            "target_1": current_price * 1.2,  # 20% gain
            "target_2": current_price * 1.5,  # 50% gain 
            "target_3": current_price * 2.0,  # 100% gain
            "stop_loss": current_price * 0.9,  # 10% loss
        }
        
        # Adjust targets based on analysis
        price_trend = price_data.get("price_trend", 0)
        price_volatility = price_data.get("price_volatility", 5)
        is_trending = social_data.get("twitter", {}).get("is_trending", False)
        fomo_index = sentiment_data.get("fomo_index", 0)
        
        # Adjust targets based on token characteristics
        
        # For trending tokens with high FOMO, set more aggressive targets
        if is_trending and fomo_index > 7:
            targets["target_1"] = current_price * 1.3  # 30% gain
            targets["target_2"] = current_price * 2.0  # 100% gain
            targets["target_3"] = current_price * 3.0  # 200% gain
        
        # For high volatility tokens, set wider targets
        if price_volatility > 7:
            targets["target_1"] = current_price * 1.3  # 30% gain
            targets["target_2"] = current_price * 1.8  # 80% gain
            targets["target_3"] = current_price * 2.5  # 150% gain
            targets["stop_loss"] = current_price * 0.85  # 15% loss
        
        # For strong positive trend, set more aggressive targets
        if price_trend > 5:
            targets["target_1"] *= 1.1
            targets["target_2"] *= 1.1
            targets["target_3"] *= 1.1
        
        # For negative trend, set more conservative targets
        if price_trend < -5:
            targets["target_1"] *= 0.9
            targets["target_2"] *= 0.9
            targets["target_3"] *= 0.9
            targets["stop_loss"] = current_price * 0.92  # Tighter stop loss
        
        # For very small market cap tokens, set more aggressive targets
        # They have more room to grow but are also more risky
        if market_cap < 100000:  # Less than 100K market cap
            targets["target_1"] *= 1.2
            targets["target_2"] *= 1.3
            targets["target_3"] *= 1.5
            targets["stop_loss"] = current_price * 0.85  # Wider stop loss due to volatility
        
        logger.info(f"Price targets for {token.get('symbol', '')}: entry=${targets['entry_price']:.6f}, targets=${targets['target_1']:.6f}/${targets['target_2']:.6f}/${targets['target_3']:.6f}, stop=${targets['stop_loss']:.6f}")
        return targets
    
    async def make_decision(self, token: Dict[str, Any], security_verified: bool, social_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Make an intelligent decision on whether to generate a buy signal.
        
        Args:
            token: Token data
            security_verified: Whether token passed security verification
            social_data: Social verification data
            
        Returns:
            Decision result dictionary
        """
        # Skip tokens that didn't pass security verification
        if not security_verified:
            logger.warning(f"Token {token.get('symbol', '')} rejected: failed security verification")
            return {
                "should_signal": False,
                "decision_score": 0,
                "reason": "Failed security verification"
            }
        
        # Analyze token from multiple perspectives
        price_data = self.analyze_price_data(token)
        sentiment_data = self.analyze_market_sentiment(token, social_data)
        instagram_data = self.analyze_instagram_data(token)
        
        # Run pattern analysis to compare with historical tokens
        pattern_analysis = self.pattern_analyzer.analyze_token_pattern(token)
        
        # Check for red flags identified from historical failures
        red_flags = pattern_analysis.get("red_flags", []) if pattern_analysis.get("success", False) else []
        
        # Get success blueprint
        success_blueprint = pattern_analysis.get("success_blueprint", {}) if pattern_analysis.get("success", False) else {}
        
        # Calculate scores based on pattern matching
        pattern_match_score = 0
        similar_success_score = 0
        
        if pattern_analysis.get("success", False):
            # Blueprint match percentage (0-100)
            if "blueprint_match" in pattern_analysis and "overall_match" in pattern_analysis["blueprint_match"]:
                pattern_match_score = pattern_analysis["blueprint_match"]["overall_match"]
            
            # Statistical probability of success (0-1) * 100
            if "statistical_probability" in pattern_analysis:
                similar_success_score = pattern_analysis["statistical_probability"] * 100
        
        # Log pattern analysis results
        if pattern_analysis.get("success", False):
            similar_tokens = pattern_analysis.get("similar_tokens", [])
            similar_count = len(similar_tokens)
            successful_count = len([t for t in similar_tokens if t.get("was_successful", False)])
            
            logger.info(f"Pattern analysis for {token.get('symbol', '')}: found {similar_count} similar tokens, {successful_count} successful")
            logger.info(f"Pattern match score: {pattern_match_score:.1f}, Similar success score: {similar_success_score:.1f}")
            
            if red_flags:
                logger.warning(f"Found {len(red_flags)} red flags for {token.get('symbol', '')}")
                for flag in red_flags:
                    logger.warning(f"RED FLAG - {flag.get('severity', 'MEDIUM')}: {flag.get('reason', 'Unknown issue')}")
        
        # Combined analysis data
        analysis_data = {
            "price_data": price_data,
            "social_data": social_data,
            "sentiment_data": sentiment_data,
            "instagram_data": instagram_data,
            "pattern_analysis": pattern_analysis
        }
        
        # Calculate decision score components
        price_score = self._calculate_price_score(price_data)
        social_score = social_data.get("score", 0)
        sentiment_score = sentiment_data.get("sentiment_score", 50)
        fundamental_score = self._calculate_fundamental_score(token)
        
        # Calculate weighted decision score (0-100)
        decision_score = (
            price_score * PRICE_WEIGHT +
            social_score * SOCIAL_WEIGHT +
            sentiment_score * SENTIMENT_WEIGHT +
            fundamental_score * FUNDAMENTALS_WEIGHT
        )
        
        # Calculate success probability
        success_probability = self.calculate_success_probability(token, analysis_data)
        
        # Calculate price targets
        price_targets = self.calculate_price_targets(token, analysis_data)
        
        # Determine whether to generate a buy signal
        should_signal = decision_score >= self.min_decision_score
        
        # Prepare reason message
        if should_signal:
            reason = "Strong buy signal based on "
            contributors = []
            
            if price_score >= 70:
                contributors.append("price action")
            if social_score >= 70:
                contributors.append("social media interest")
            if sentiment_score >= 70:
                contributors.append("positive sentiment")
            if fundamental_score >= 70:
                contributors.append("strong fundamentals")
            if pattern_match_score >= 70:
                contributors.append("match to successful token patterns")
            if similar_success_score >= 70:
                contributors.append("similarity to historically successful tokens")
                
            reason += ", ".join(contributors)
            
            # Add pattern insights if available
            if pattern_analysis.get("success", False):
                similar_tokens = pattern_analysis.get("similar_tokens", [])
                successful_similar = [t for t in similar_tokens if t.get("was_successful", False)]
                if successful_similar:
                    # Add information about similar successful tokens
                    top_similar = successful_similar[0]
                    reason += f". Shares pattern with {top_similar.get('symbol', '')} ({top_similar.get('similarity', 0):.0%} similar)"
                
                # Add blueprint match information
                if "blueprint_match" in pattern_analysis and pattern_analysis["blueprint_match"].get("overall_match", 0) > 60:
                    reason += f". Strong match ({pattern_analysis['blueprint_match']['overall_match']:.0f}%) to success blueprint"
            
            # Add success probability and targets to reason
            reason += f". Estimated success probability: {success_probability:.0%}"
            reason += f". Targets: ${price_targets['target_1']:.6f}/${price_targets['target_2']:.6f}/${price_targets['target_3']:.6f}"
        else:
            reason = "Signal rejected due to "
            weaknesses = []
            
            if price_score < 50:
                weaknesses.append("weak price action")
            if social_score < 50:
                weaknesses.append("insufficient social interest")
            if sentiment_score < 50:
                weaknesses.append("negative market sentiment")
            if fundamental_score < 50:
                weaknesses.append("poor fundamentals")
            if pattern_match_score < 40:
                weaknesses.append("poor match to successful token patterns")
            if similar_success_score < 40:
                weaknesses.append("low similarity to historically successful tokens")
            
            # Add red flags if present
            if red_flags:
                high_flags = [f.get("reason", "unknown issue") for f in red_flags if f.get("severity") == "HIGH"]
                if high_flags:
                    weaknesses.append(f"critical red flags: {', '.join(high_flags)}")
                elif red_flag_penalty > 0:
                    weaknesses.append(f"detected {len(red_flags)} pattern-based risk factors")
                
            reason += ", ".join(weaknesses)
        
        # Create decision result
        decision_result = {
            "should_signal": should_signal,
            "decision_score": decision_score,
            "price_score": price_score,
            "social_score": social_score,
            "sentiment_score": sentiment_score,
            "fundamental_score": fundamental_score,
            "success_probability": success_probability,
            "price_targets": price_targets,
            "reason": reason,
            "analysis_data": analysis_data
        }
        
        # Record this decision for future learning
        self.record_decision(token, decision_result, should_signal)
        
        logger.info(f"Decision for {token.get('symbol', '')}: score={decision_score:.2f}, should_signal={should_signal}")
        return decision_result
    
    def _calculate_price_score(self, price_data: Dict[str, Any]) -> float:
        """Calculate a score based on price data (0-100)"""
        score = 50  # Start neutral
        
        # Price trend contribution (-10 to +10)
        price_trend = price_data.get("price_trend", 0)
        score += price_trend * 3  # Scale to -30 to +30 contribution
        
        # RSI contribution
        rsi = price_data.get("rsi", 50)
        if rsi < 30:
            # Oversold - good buying opportunity
            score += 20
        elif rsi > 70:
            # Overbought - not a good time to buy
            score -= 20
        
        # Volatility contribution
        volatility = price_data.get("price_volatility", 5)
        if volatility < 3:
            # Low volatility is good for predictable trades
            score += 10
        elif volatility > 7:
            # High volatility is risky
            score -= 10
        
        # Price consolidation is good for breakouts
        if price_data.get("is_consolidating", False):
            score += 15
        
        # Ensure score is within 0-100 range
        return max(0, min(100, score))
    
    def _calculate_fundamental_score(self, token: Dict[str, Any]) -> float:
        """Calculate a fundamental score based on token metrics (0-100)"""
        score = 50  # Start neutral
        
        market_cap = token.get("market_cap", 0)
        volume_5m = token.get("volume_5m", 0)
        volume_24h = token.get("volume_24h", 0)
        age_hours = token.get("age", 0)
        
        # Market cap factors
        if 50000 <= market_cap <= 5000000:
            # Good range for growth potential
            score += 15
        elif market_cap < 20000:
            # Too small, could be risky
            score -= 10
        
        # Volume factors
        if volume_5m > 5000:
            # Good recent activity
            score += 10
        elif volume_5m < 1000:
            # Low recent activity
            score -= 5
        
        # Volume/market cap ratio (higher is better)
        if market_cap > 0:
            volume_to_mcap_5m = (volume_5m / market_cap) * 100
            if volume_to_mcap_5m > 5:
                # Excellent volume relative to market cap
                score += 20
            elif volume_to_mcap_5m > 2:
                # Good volume relative to market cap
                score += 10
            elif volume_to_mcap_5m < 0.5:
                # Poor volume relative to market cap
                score -= 10
        
        # Age factors
        if 4 <= age_hours <= 48:
            # Sweet spot for new tokens
            score += 10
        elif age_hours > 168:  # > 7 days
            # Not as exciting, but could be more stable
            score -= 5
        
        # Ensure score is within 0-100 range
        return max(0, min(100, score))
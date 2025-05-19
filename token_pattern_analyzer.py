"""
Token Pattern Analyzer

This module analyzes tokens by comparing them to historical patterns
of successful and unsuccessful tokens to identify similarities, trends,
and potential red flags.

Key features:
1. Historical pattern matching
2. Success blueprint generation
3. Red flag detection 
4. Statistical comparison with past tokens
5. Risk assessment based on similar tokens
"""

import os
import json
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple, Optional
import numpy as np
from collections import defaultdict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("token_pattern_analyzer")

# Constants
SUCCESS_PATTERN_FILE = "data/success_patterns.json"
FAILURE_PATTERN_FILE = "data/failure_patterns.json"
TOKEN_HISTORY_FILE = "data/token_history.json"
RED_FLAGS_FILE = "data/red_flags.json"
DEFAULT_MIN_SIMILARITY = 0.70  # Minimum similarity score (0-1) to consider patterns similar
TOKEN_REGISTRY_FILE = "data/token_registry.json"
MIN_LOOKBACK_DAYS = 90  # How far back to look for patterns
MAX_TOKENS_TO_COMPARE = 50  # Limit comparison to most recent 50 tokens
DATA_DIR = "data"


class TokenPatternAnalyzer:
    """
    Analyzes tokens by comparing them to historical patterns of
    successful and unsuccessful tokens to provide pattern-based insights.
    """
    
    def __init__(self, min_similarity: float = DEFAULT_MIN_SIMILARITY):
        """
        Initialize the token pattern analyzer.
        
        Args:
            min_similarity: Minimum similarity score (0-1) to consider patterns similar
        """
        self.min_similarity = min_similarity
        
        # Load historical data
        self.success_patterns = self._load_json(SUCCESS_PATTERN_FILE, default={})
        self.failure_patterns = self._load_json(FAILURE_PATTERN_FILE, default={})
        self.token_history = self._load_json(TOKEN_HISTORY_FILE, default={})
        self.red_flags = self._load_json(RED_FLAGS_FILE, default={})
        
        # Initialize directory if needed
        os.makedirs(DATA_DIR, exist_ok=True)
        
        logger.info(f"Token Pattern Analyzer initialized with {len(self.success_patterns)} success patterns and {len(self.failure_patterns)} failure patterns")
    
    def _load_json(self, file_path: str, default: Any = None) -> Any:
        """Load data from a JSON file with error handling"""
        try:
            if os.path.exists(file_path):
                with open(file_path, 'r') as f:
                    return json.load(f)
            return default if default is not None else {}
        except Exception as e:
            logger.error(f"Error loading file {file_path}: {str(e)}")
            return default if default is not None else {}
    
    def _save_json(self, data: Any, file_path: str) -> bool:
        """Save data to a JSON file with error handling"""
        try:
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, 'w') as f:
                json.dump(data, f, indent=2)
            return True
        except Exception as e:
            logger.error(f"Error saving to {file_path}: {str(e)}")
            return False
    
    def _compute_similarity(self, token1: Dict[str, Any], token2: Dict[str, Any]) -> float:
        """
        Compute similarity score between two tokens based on their attributes.
        
        Args:
            token1: First token data dictionary
            token2: Second token data dictionary
            
        Returns:
            Similarity score between 0 (no similarity) and 1 (perfect match)
        """
        # Define key metrics for comparison
        metrics = [
            # Financial metrics
            ('market_cap', 0.15),
            ('volume_5m', 0.10),
            ('volume_24h', 0.10),
            ('liquidity', 0.10),
            
            # Social metrics
            ('twitter_mentions', 0.10),
            ('twitter_accounts', 0.05),
            ('engagement_rate', 0.15),
            ('sentiment_score', 0.10),
            
            # Token characteristics
            ('price_change_24h', 0.10),
            ('price_volatility', 0.05)
        ]
        
        total_score = 0.0
        total_weight = 0.0
        
        for metric, weight in metrics:
            # Skip metrics that aren't available in both tokens
            if metric not in token1 or metric not in token2:
                continue
            
            # Get values, with safeguards for missing or zero values
            val1 = token1.get(metric, 0)
            val2 = token2.get(metric, 0)
            
            # Skip if both values are zero (no meaningful comparison)
            if val1 == 0 and val2 == 0:
                continue
            
            # Calculate similarity for this metric
            if metric in ['market_cap', 'volume_5m', 'volume_24h', 'liquidity']:
                # For financial metrics, we use logarithmic comparison to handle
                # different scales better (e.g., $1M vs $2M is similar, $10K vs $9M is not)
                if val1 > 0 and val2 > 0:
                    ratio = min(val1, val2) / max(val1, val2)
                    # Apply logarithmic scaling to ratio
                    similarity = max(0, 1 + (np.log10(ratio) / 2))
                else:
                    similarity = 0
            elif metric in ['twitter_mentions', 'twitter_accounts']:
                # For count-based metrics
                if val1 > 0 and val2 > 0:
                    ratio = min(val1, val2) / max(val1, val2)
                    similarity = max(0, ratio)
                else:
                    similarity = 0
            elif metric in ['engagement_rate', 'sentiment_score']:
                # For percentage/score metrics
                similarity = 1 - min(1, abs(val1 - val2) / 50)
            elif metric in ['price_change_24h']:
                # For price change, we care about the direction and magnitude
                # Both positive or both negative is good
                if (val1 > 0 and val2 > 0) or (val1 < 0 and val2 < 0):
                    ratio = min(abs(val1), abs(val2)) / max(abs(val1), abs(val2))
                    similarity = ratio
                else:
                    # Opposite directions
                    similarity = 0
            else:
                # Default similarity calculation
                similarity = 1 - min(1, abs(val1 - val2) / max(1, max(abs(val1), abs(val2))))
            
            # Add weighted similarity to total
            total_score += similarity * weight
            total_weight += weight
        
        # If we couldn't compare any metrics, return 0
        if total_weight == 0:
            return 0
        
        # Normalize by total weight of metrics we were able to compare
        return total_score / total_weight
    
    def find_similar_tokens(self, token: Dict[str, Any], max_results: int = 5) -> List[Dict[str, Any]]:
        """
        Find historically similar tokens to the input token.
        
        Args:
            token: Target token data
            max_results: Maximum number of similar tokens to return
            
        Returns:
            List of similar token data dictionaries with similarity scores
        """
        similarities = []
        
        # Get token address
        token_address = token.get('address', '')
        if not token_address:
            logger.warning("Cannot find similar tokens: missing token address")
            return []
        
        # Compare with historical tokens
        for address, historical_token in self.token_history.items():
            # Skip comparing to self
            if address == token_address:
                continue
            
            # Calculate similarity
            similarity = self._compute_similarity(token, historical_token)
            
            if similarity >= self.min_similarity:
                similarities.append({
                    "address": address,
                    "symbol": historical_token.get('symbol', ''),
                    "name": historical_token.get('name', ''),
                    "similarity": similarity,
                    "was_successful": historical_token.get('was_successful', False),
                    "peak_price": historical_token.get('peak_price', 0),
                    "token_data": historical_token
                })
        
        # Sort by similarity (descending)
        similarities.sort(key=lambda x: x['similarity'], reverse=True)
        
        # Return top matches
        return similarities[:max_results]
    
    def generate_success_blueprint(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate a success blueprint for the token by finding similar tokens that were successful.
        
        Args:
            token: Token data
            
        Returns:
            Blueprint dictionary with patterns and recommendations
        """
        similar_tokens = self.find_similar_tokens(token, max_results=10)
        
        # Filter for successful tokens only
        successful_tokens = [t for t in similar_tokens if t.get('was_successful', False)]
        
        if not successful_tokens:
            logger.info(f"No similar successful tokens found for {token.get('symbol', '')}")
            return {
                "has_blueprint": False,
                "reason": "No similar successful tokens found in history",
                "similarity_score": 0,
                "similar_tokens": []
            }
        
        # Calculate average metrics across successful similar tokens
        avg_metrics = self._calculate_average_metrics(successful_tokens)
        
        # Calculate overall similarity to successful pattern
        pattern_similarity = sum(t['similarity'] for t in successful_tokens) / len(successful_tokens)
        
        return {
            "has_blueprint": True,
            "successful_count": len(successful_tokens),
            "similarity_score": pattern_similarity,
            "similar_tokens": successful_tokens,
            "avg_metrics": avg_metrics,
            "ideal_trajectory": self._calculate_ideal_trajectory(successful_tokens)
        }
    
    def _calculate_average_metrics(self, tokens: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate average metrics across similar tokens"""
        if not tokens:
            return {}
        
        # Define metrics we want to average
        metrics = [
            'market_cap', 'volume_5m', 'volume_24h', 'liquidity',
            'twitter_mentions', 'twitter_accounts', 'engagement_rate',
            'sentiment_score', 'price_change_24h', 'price_volatility'
        ]
        
        avg_metrics = {}
        
        for metric in metrics:
            values = [t['token_data'].get(metric, 0) for t in tokens if metric in t['token_data']]
            if values:
                avg_metrics[metric] = sum(values) / len(values)
            else:
                avg_metrics[metric] = 0
        
        return avg_metrics
    
    def _calculate_ideal_trajectory(self, similar_tokens: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculate ideal price trajectory based on similar successful tokens.
        
        Args:
            similar_tokens: List of similar successful tokens
            
        Returns:
            Dictionary with ideal trajectory data
        """
        # Extract price histories from similar tokens
        price_histories = []
        for token in similar_tokens:
            if 'price_history' in token['token_data']:
                price_histories.append(token['token_data']['price_history'])
        
        if not price_histories:
            return {
                "has_trajectory": False,
                "reason": "No price history available for similar tokens"
            }
        
        # Calculate normalized average trajectory
        # (This is a simplified implementation - a real one would align timelines and normalize prices)
        return {
            "has_trajectory": True,
            "timeframes": {
                "1h": {"avg_change": self._avg_change_at_timeframe(price_histories, hours=1)},
                "4h": {"avg_change": self._avg_change_at_timeframe(price_histories, hours=4)},
                "24h": {"avg_change": self._avg_change_at_timeframe(price_histories, hours=24)},
                "3d": {"avg_change": self._avg_change_at_timeframe(price_histories, hours=72)},
                "7d": {"avg_change": self._avg_change_at_timeframe(price_histories, hours=168)}
            }
        }
    
    def _avg_change_at_timeframe(self, price_histories: List[List[Dict[str, Any]]], hours: int) -> float:
        """Calculate average price change at a specific timeframe"""
        changes = []
        
        for history in price_histories:
            if len(history) < 2:
                continue
                
            # Find prices at launch and at the specified timeframe
            launch_price = history[0].get('price', 0)
            if launch_price == 0:
                continue
                
            # Find price at the specified timeframe
            target_time = history[0].get('timestamp', 0) + (hours * 3600)
            closest_idx = 0
            closest_diff = float('inf')
            
            for i, point in enumerate(history):
                time_diff = abs(point.get('timestamp', 0) - target_time)
                if time_diff < closest_diff:
                    closest_diff = time_diff
                    closest_idx = i
            
            timeframe_price = history[closest_idx].get('price', 0)
            if timeframe_price > 0:
                pct_change = ((timeframe_price - launch_price) / launch_price) * 100
                changes.append(pct_change)
        
        if not changes:
            return 0
            
        return sum(changes) / len(changes)
    
    def detect_red_flags(self, token: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Detect potential red flags by comparing with tokens that failed.
        
        Args:
            token: Token data
            
        Returns:
            List of red flags with severity scores and reasons
        """
        red_flags = []
        
        # Find similar tokens that failed
        similar_tokens = self.find_similar_tokens(token, max_results=10)
        failed_tokens = [t for t in similar_tokens if not t.get('was_successful', True)]
        
        if failed_tokens:
            # Calculate similarity to failed tokens
            avg_similarity = sum(t['similarity'] for t in failed_tokens) / len(failed_tokens)
            
            if avg_similarity > 0.8:
                red_flags.append({
                    "severity": "HIGH",
                    "type": "pattern_similarity",
                    "reason": f"Very similar to {len(failed_tokens)} previously failed tokens",
                    "similarity_score": avg_similarity,
                    "similar_failed_tokens": [t['symbol'] for t in failed_tokens]
                })
            elif avg_similarity > 0.7:
                red_flags.append({
                    "severity": "MEDIUM",
                    "type": "pattern_similarity",
                    "reason": f"Similar to {len(failed_tokens)} previously failed tokens",
                    "similarity_score": avg_similarity,
                    "similar_failed_tokens": [t['symbol'] for t in failed_tokens]
                })
        
        # Check known red flags from our database
        for flag_type, flag_data in self.red_flags.items():
            threshold = flag_data.get('threshold', 0)
            metric = flag_data.get('metric', '')
            comparison = flag_data.get('comparison', 'less_than')
            
            if metric in token:
                value = token[metric]
                
                if (comparison == 'less_than' and value < threshold) or \
                   (comparison == 'greater_than' and value > threshold) or \
                   (comparison == 'equal' and value == threshold):
                    red_flags.append({
                        "severity": flag_data.get('severity', 'MEDIUM'),
                        "type": flag_type,
                        "reason": flag_data.get('reason', f"Unusual {metric} value"),
                        "metric": metric,
                        "value": value,
                        "threshold": threshold
                    })
        
        # Check for specific suspicious metrics
        # Example: Abnormal ratio between market cap and volume
        if token.get('market_cap', 0) > 0 and token.get('volume_24h', 0) > 0:
            mc_volume_ratio = token['market_cap'] / token['volume_24h']
            
            if mc_volume_ratio > 100:
                red_flags.append({
                    "severity": "MEDIUM",
                    "type": "low_volume_high_mcap",
                    "reason": "Unusually high market cap relative to trading volume",
                    "ratio": mc_volume_ratio,
                    "threshold": 100
                })
        
        # Check for unusual social metrics
        if token.get('twitter_mentions', 0) > 0 and token.get('engagement_rate', 0) < 0.001:
            red_flags.append({
                "severity": "MEDIUM",
                "type": "low_engagement",
                "reason": "High mentions with very low engagement suggests potential bot activity",
                "engagement_rate": token.get('engagement_rate', 0),
                "threshold": 0.001
            })
        
        return red_flags
    
    def analyze_token_pattern(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform comprehensive pattern analysis on a token, comparing to historical data.
        
        Args:
            token: Token data
            
        Returns:
            Analysis results dictionary
        """
        token_address = token.get('address', '')
        if not token_address:
            logger.warning("Cannot analyze token pattern: missing token address")
            return {
                "success": False,
                "reason": "Missing token address"
            }
        
        # Find similar tokens (both successful and failed)
        similar_tokens = self.find_similar_tokens(token, max_results=10)
        
        # Generate success blueprint
        blueprint = self.generate_success_blueprint(token)
        
        # Detect red flags
        red_flags = self.detect_red_flags(token)
        
        # Calculate blueprint match percentages
        if blueprint.get('has_blueprint', False) and 'avg_metrics' in blueprint:
            blueprint_match = self._calculate_blueprint_match(token, blueprint['avg_metrics'])
        else:
            blueprint_match = {
                "overall_match": 0,
                "metrics_match": {}
            }
        
        # Determine pattern prediction
        success_pattern = None
        if similar_tokens:
            # Count successful and failed tokens
            successful = [t for t in similar_tokens if t.get('was_successful', False)]
            failed = [t for t in similar_tokens if not t.get('was_successful', False)]
            
            success_ratio = len(successful) / len(similar_tokens) if similar_tokens else 0
            
            if success_ratio >= 0.7:
                success_pattern = "POSITIVE"
                confidence = success_ratio
            elif success_ratio <= 0.3:
                success_pattern = "NEGATIVE"
                confidence = 1 - success_ratio
            else:
                success_pattern = "NEUTRAL"
                confidence = 0.5
        else:
            success_pattern = "UNKNOWN"
            confidence = 0
        
        # Calculate statistical success probability
        if similar_tokens:
            weighted_sum = sum(t['similarity'] * (1 if t.get('was_successful', False) else 0) for t in similar_tokens)
            weighted_probability = weighted_sum / sum(t['similarity'] for t in similar_tokens)
        else:
            weighted_probability = 0.5  # Default to 50% if no similar tokens
        
        # Adjust probability based on red flags
        num_high_severity = len([f for f in red_flags if f.get('severity') == 'HIGH'])
        num_medium_severity = len([f for f in red_flags if f.get('severity') == 'MEDIUM'])
        
        red_flag_penalty = (num_high_severity * 0.15) + (num_medium_severity * 0.05)
        adjusted_probability = max(0, weighted_probability - red_flag_penalty)
        
        # Build comprehensive analysis result
        result = {
            "success": True,
            "token_address": token_address,
            "token_symbol": token.get('symbol', ''),
            "similar_tokens": similar_tokens,
            "success_blueprint": blueprint,
            "red_flags": red_flags,
            "blueprint_match": blueprint_match,
            "pattern_prediction": {
                "pattern": success_pattern,
                "confidence": confidence
            },
            "statistical_probability": adjusted_probability,
            "timestamp": int(time.time())
        }
        
        return result
    
    def _calculate_blueprint_match(self, token: Dict[str, Any], avg_metrics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate how well the token matches the success blueprint.
        
        Args:
            token: Token data
            avg_metrics: Average metrics of successful similar tokens
            
        Returns:
            Match percentage dictionary
        """
        metrics_match = {}
        total_match = 0.0
        total_weight = 0.0
        
        # Define metrics with their weights for blueprint matching
        metrics_weights = {
            'market_cap': 0.15,
            'volume_5m': 0.10,
            'volume_24h': 0.10,
            'liquidity': 0.10,
            'twitter_mentions': 0.10,
            'twitter_accounts': 0.05,
            'engagement_rate': 0.15,
            'sentiment_score': 0.10,
            'price_change_24h': 0.10,
            'price_volatility': 0.05
        }
        
        for metric, weight in metrics_weights.items():
            if metric in token and metric in avg_metrics and avg_metrics[metric] > 0:
                # Different comparison logic for different types of metrics
                if metric in ['market_cap', 'volume_5m', 'volume_24h', 'liquidity']:
                    # For financial metrics, use logarithmic comparison
                    ratio = min(token[metric], avg_metrics[metric]) / max(token[metric], avg_metrics[metric])
                    match_pct = max(0, 1 + (np.log10(ratio) / 2)) * 100
                elif metric in ['twitter_mentions', 'twitter_accounts']:
                    # For count metrics, use percentage of blueprint value
                    match_pct = min(100, (token[metric] / avg_metrics[metric]) * 100)
                else:
                    # For other metrics, use direct percentage difference
                    diff_pct = abs(token[metric] - avg_metrics[metric]) / avg_metrics[metric]
                    match_pct = max(0, 100 - (diff_pct * 100))
                
                metrics_match[metric] = match_pct
                total_match += match_pct * weight
                total_weight += weight
        
        overall_match = total_match / total_weight if total_weight > 0 else 0
        
        return {
            "overall_match": overall_match,
            "metrics_match": metrics_match
        }
    
    def record_token_outcome(self, token_address: str, was_successful: bool, peak_price: float = 0, 
                            peak_market_cap: float = 0, financial_data: Dict[str, Any] = None) -> bool:
        """
        Record the outcome of a token for future pattern analysis.
        
        Args:
            token_address: Token address
            was_successful: Whether the token was successful
            peak_price: Peak price reached
            peak_market_cap: Peak market cap reached
            financial_data: Additional financial data dictionary
            
        Returns:
            True if successfully recorded, False otherwise
        """
        if not token_address:
            logger.warning("Cannot record token outcome: missing token address")
            return False
        
        # Check if we have this token in our history
        if token_address not in self.token_history:
            logger.warning(f"Token {token_address} not found in history, cannot record outcome")
            return False
        
        # Update the token's outcome
        self.token_history[token_address].update({
            "was_successful": was_successful,
            "peak_price": peak_price,
            "peak_market_cap": peak_market_cap,
            "outcome_recorded_at": int(time.time())
        })
        
        if financial_data:
            self.token_history[token_address].update(financial_data)
        
        # Save updated history
        self._save_json(self.token_history, TOKEN_HISTORY_FILE)
        
        # Update success/failure patterns
        if was_successful:
            pattern_type = SUCCESS_PATTERN_FILE
            pattern_data = self.success_patterns
        else:
            pattern_type = FAILURE_PATTERN_FILE
            pattern_data = self.failure_patterns
        
        # Extract key metrics for pattern
        token_data = self.token_history[token_address]
        pattern = {
            "market_cap": token_data.get('market_cap', 0),
            "volume_24h": token_data.get('volume_24h', 0),
            "volume_5m": token_data.get('volume_5m', 0),
            "liquidity": token_data.get('liquidity', 0),
            "twitter_mentions": token_data.get('twitter_mentions', 0),
            "twitter_accounts": token_data.get('twitter_accounts', 0),
            "engagement_rate": token_data.get('engagement_rate', 0),
            "sentiment_score": token_data.get('sentiment_score', 0),
            "token_count": pattern_data.get('token_count', 0) + 1,
            "updated_at": int(time.time())
        }
        
        # Update pattern data
        pattern_data[token_address] = pattern
        self._save_json(pattern_data, pattern_type)
        
        logger.info(f"Recorded outcome for token {token_address}: successful={was_successful}")
        return True
    
    def load_token_registry(self):
        """Load the token registry to analyze tokens with outcomes"""
        try:
            if not os.path.exists(TOKEN_REGISTRY_FILE):
                logger.warning(f"Token registry file {TOKEN_REGISTRY_FILE} not found")
                return
                
            with open(TOKEN_REGISTRY_FILE, 'r') as f:
                registry = json.load(f)
                
            # Process tokens with outcomes
            tokens_added = 0
            for address, token_data in registry.items():
                if "outcome" in token_data and address not in self.token_history:
                    # Add to token history
                    self.token_history[address] = {
                        "address": address,
                        "symbol": token_data.get("symbol", ""),
                        "name": token_data.get("name", ""),
                        "market_cap": token_data.get("market_cap", 0),
                        "volume_24h": token_data.get("volume_24h", 0),
                        "volume_5m": token_data.get("volume_5m", 0),
                        "liquidity": token_data.get("liquidity", 0),
                        "twitter_mentions": token_data.get("twitter_mentions", 0),
                        "twitter_accounts": token_data.get("twitter_accounts", 0),
                        "engagement_rate": token_data.get("engagement_rate", 0),
                        "sentiment_score": token_data.get("sentiment_score", 0),
                        "was_successful": token_data["outcome"].get("was_successful", False),
                        "peak_price": token_data["outcome"].get("peak_price", 0),
                        "peak_market_cap": token_data["outcome"].get("peak_market_cap", 0),
                        "outcome_recorded_at": int(time.time())
                    }
                    tokens_added += 1
            
            if tokens_added > 0:
                self._save_json(self.token_history, TOKEN_HISTORY_FILE)
                logger.info(f"Added {tokens_added} tokens from registry to history")
        except Exception as e:
            logger.error(f"Error loading token registry: {str(e)}")
    
    def add_new_token(self, token: Dict[str, Any]) -> bool:
        """
        Add a new token to the history for future pattern analysis.
        
        Args:
            token: Token data dictionary
            
        Returns:
            True if successfully added, False otherwise
        """
        token_address = token.get('address', '')
        if not token_address:
            logger.warning("Cannot add token: missing token address")
            return False
        
        # Skip if we already have this token
        if token_address in self.token_history:
            return False
        
        # Add to token history
        self.token_history[token_address] = {
            "address": token_address,
            "symbol": token.get("symbol", ""),
            "name": token.get("name", ""),
            "market_cap": token.get("market_cap", 0),
            "volume_24h": token.get("volume_24h", 0),
            "volume_5m": token.get("volume_5m", 0),
            "liquidity": token.get("liquidity", 0),
            "twitter_mentions": token.get("twitter_mentions", 0),
            "twitter_accounts": token.get("twitter_accounts", 0),
            "engagement_rate": token.get("engagement_rate", 0),
            "sentiment_score": token.get("sentiment_score", 0),
            "added_at": int(time.time())
        }
        
        # Save updated history
        self._save_json(self.token_history, TOKEN_HISTORY_FILE)
        logger.info(f"Added new token {token.get('symbol', '')} ({token_address}) to history")
        return True
    
    def add_red_flag(self, flag_type: str, threshold: float, metric: str, 
                    comparison: str = 'less_than', severity: str = 'MEDIUM', 
                    reason: str = None) -> bool:
        """
        Add a new red flag type for future detection.
        
        Args:
            flag_type: Unique identifier for this flag type
            threshold: Threshold value for triggering the flag
            metric: Which token metric to check
            comparison: Comparison operator ('less_than', 'greater_than', 'equal')
            severity: Flag severity ('LOW', 'MEDIUM', 'HIGH')
            reason: Human-readable reason for this flag
            
        Returns:
            True if successfully added, False otherwise
        """
        if not flag_type or not metric:
            logger.warning("Cannot add red flag: missing flag type or metric")
            return False
        
        if comparison not in ['less_than', 'greater_than', 'equal']:
            logger.warning(f"Invalid comparison operator: {comparison}")
            return False
        
        if severity not in ['LOW', 'MEDIUM', 'HIGH']:
            logger.warning(f"Invalid severity level: {severity}")
            return False
        
        if reason is None:
            if comparison == 'less_than':
                reason = f"{metric} below {threshold} threshold"
            elif comparison == 'greater_than':
                reason = f"{metric} above {threshold} threshold"
            else:
                reason = f"{metric} equals {threshold} (suspicious)"
        
        # Add to red flags
        self.red_flags[flag_type] = {
            "threshold": threshold,
            "metric": metric,
            "comparison": comparison,
            "severity": severity,
            "reason": reason,
            "added_at": int(time.time())
        }
        
        # Save updated red flags
        self._save_json(self.red_flags, RED_FLAGS_FILE)
        logger.info(f"Added new red flag type: {flag_type} ({severity})")
        return True


# Initialize default red flags
def initialize_red_flags(analyzer: TokenPatternAnalyzer):
    """Initialize default red flags if none exist"""
    if not analyzer.red_flags:
        # Add default red flags for common issues
        analyzer.add_red_flag(
            flag_type="low_liquidity",
            threshold=5000,
            metric="liquidity",
            comparison="less_than",
            severity="MEDIUM",
            reason="Very low liquidity increases manipulation risk"
        )
        
        analyzer.add_red_flag(
            flag_type="excessive_volatility",
            threshold=50,
            metric="price_volatility",
            comparison="greater_than",
            severity="MEDIUM",
            reason="Extremely high price volatility indicates potential manipulation"
        )
        
        analyzer.add_red_flag(
            flag_type="low_social_engagement",
            threshold=0.05,
            metric="engagement_rate",
            comparison="less_than",
            severity="MEDIUM",
            reason="Very low engagement despite marketing suggests bot activity"
        )
        
        analyzer.add_red_flag(
            flag_type="negative_sentiment",
            threshold=30,
            metric="sentiment_score",
            comparison="less_than",
            severity="HIGH",
            reason="Strongly negative market sentiment"
        )
        
        logger.info("Initialized default red flags")


# Usage example
if __name__ == "__main__":
    # Initialize analyzer
    analyzer = TokenPatternAnalyzer()
    
    # Load token registry
    analyzer.load_token_registry()
    
    # Initialize default red flags
    initialize_red_flags(analyzer)
    
    # Example token data
    example_token = {
        "address": "exampleAddress123",
        "symbol": "TEST",
        "name": "Test Token",
        "market_cap": 500000,
        "volume_24h": 50000,
        "volume_5m": 1000,
        "liquidity": 25000,
        "twitter_mentions": 120,
        "twitter_accounts": 45,
        "engagement_rate": 0.12,
        "sentiment_score": 65
    }
    
    # Analyze token pattern
    result = analyzer.analyze_token_pattern(example_token)
    
    print(f"Pattern Prediction: {result['pattern_prediction']['pattern']} (confidence: {result['pattern_prediction']['confidence']:.2f})")
    print(f"Statistical Success Probability: {result['statistical_probability']:.2%}")
    
    if result['red_flags']:
        print(f"\nRed Flags ({len(result['red_flags'])}):")
        for flag in result['red_flags']:
            print(f"- {flag['severity']}: {flag['reason']}")
    
    if result['success_blueprint']['has_blueprint']:
        print(f"\nSuccess Blueprint Match: {result['blueprint_match']['overall_match']:.2f}%")
        similar = result['similar_tokens']
        successful = [t for t in similar if t.get('was_successful', False)]
        print(f"Similar tokens: {len(similar)} total, {len(successful)} successful")
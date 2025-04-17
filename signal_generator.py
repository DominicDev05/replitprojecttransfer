"""
Trading Signal Generator

This module generates trading signals (buy/sell/take profit) based on verified tokens.
It uses a combination of token metrics and machine learning to make trading decisions.
"""

import os
import json
import logging
import asyncio
import pickle
import numpy as np
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("signals.log")
    ]
)
logger = logging.getLogger(__name__)

# Load configuration
from config import (
    MODEL_CONFIDENCE_THRESHOLD, 
    TAKE_PROFIT_THRESHOLD,
    TAKE_PROFIT_PERCENT_DEFAULT,
    PRICE_DROP_THRESHOLD,
    VOLUME_DROP_THRESHOLD,
    CATASTROPHIC_DROP_THRESHOLD
)

# Path to ML model file
ML_MODEL_PATH = os.environ.get("ML_MODEL_PATH", "ml_model.pkl")

# Signal statistics
signal_stats = {
    "buy_signals": 0,
    "sell_signals": 0,
    "take_profit_signals": 0,
    "rejected_tokens": 0,
    "total_processed": 0,
    "last_run": None
}

class SignalGenerator:
    """
    Generates trading signals based on token metrics and ML predictions
    """
    
    def __init__(self, ml_model_path: str = ML_MODEL_PATH):
        """
        Initialize the signal generator
        
        Parameters:
        - ml_model_path: Path to saved ML model
        """
        self.ml_model_path = ml_model_path
        self.ml_model = self._load_model()
        self.reset_stats()
    
    def reset_stats(self):
        """Reset signal statistics for a new run"""
        global signal_stats
        signal_stats = {
            "buy_signals": 0,
            "sell_signals": 0,
            "take_profit_signals": 0,
            "rejected_tokens": 0,
            "total_processed": 0,
            "last_run": datetime.utcnow().isoformat()
        }
    
    def _load_model(self):
        """
        Load the machine learning model
        
        Returns:
        - Loaded ML model or None if not available
        """
        try:
            if os.path.exists(self.ml_model_path):
                with open(self.ml_model_path, "rb") as f:
                    model = pickle.load(f)
                logger.info(f"Loaded ML model from {self.ml_model_path}")
                return model
            else:
                logger.warning(f"ML model file not found at {self.ml_model_path}, using rule-based signals only")
                return None
        except Exception as e:
            logger.error(f"Error loading ML model: {e}")
            return None
    
    async def generate_signals(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate trading signals for verified tokens
        
        Parameters:
        - tokens: List of verified tokens
        
        Returns:
        - List of tokens with signals
        """
        if not tokens:
            logger.warning("No tokens provided for signal generation")
            return []
        
        self.reset_stats()
        signals = []
        
        logger.info(f"Generating signals for {len(tokens)} tokens")
        signal_stats["total_processed"] = len(tokens)
        
        for token in tokens:
            # Generate signal for this token
            signal = await self._generate_signal_for_token(token)
            
            if signal:
                signals.append(signal)
                
                # Update stats based on signal type
                if signal.get("signal_type") == "buy":
                    signal_stats["buy_signals"] += 1
                elif signal.get("signal_type") == "sell":
                    signal_stats["sell_signals"] += 1
                elif signal.get("signal_type") == "take_profit":
                    signal_stats["take_profit_signals"] += 1
            else:
                signal_stats["rejected_tokens"] += 1
        
        # Log signal results
        logger.info(f"Signal generation results: "
                   f"{signal_stats['buy_signals']} buy, "
                   f"{signal_stats['sell_signals']} sell, "
                   f"{signal_stats['take_profit_signals']} take profit")
        
        return signals
    
    async def _generate_signal_for_token(self, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Generate a trading signal for a single token
        
        Parameters:
        - token: Token data
        
        Returns:
        - Signal data or None if no signal
        """
        # Check if token has all required data
        required_fields = ['address', 'name', 'symbol', 'security_score', 'social_score', 
                          'risk_level', 'market_cap', 'price_usd', 'liquidity_usd']
        
        for field in required_fields:
            if field not in token or token[field] is None:
                logger.warning(f"Token {token.get('symbol', 'Unknown')} missing required field: {field}")
                return None
        
        # Get token metrics
        security_score = token.get('security_score', 0)
        social_score = token.get('social_score', 0)
        risk_level = token.get('risk_level', 5)  # Default to highest risk
        market_cap = token.get('market_cap', 0)
        volume_24h = token.get('volume_24h', 0)
        liquidity_usd = token.get('liquidity_usd', 0)
        
        # Calculate trading metrics
        volume_to_mcap_ratio = volume_24h / market_cap if market_cap else 0
        liquidity_to_mcap_ratio = liquidity_usd / market_cap if market_cap else 0
        
        # Calculate confidence score using ML model (if available)
        if self.ml_model:
            # Prepare features for model
            features = self._prepare_features(token)
            
            # Get prediction confidence
            confidence = self._predict_confidence(features)
            
            # Store confidence in token data
            token['ml_confidence'] = confidence
        else:
            # Rule-based confidence calculation
            confidence = self._calculate_rule_based_confidence(
                security_score=security_score,
                social_score=social_score,
                risk_level=risk_level,
                volume_to_mcap_ratio=volume_to_mcap_ratio,
                liquidity_to_mcap_ratio=liquidity_to_mcap_ratio
            )
            token['rule_based_confidence'] = confidence
        
        # Generate signal based on confidence
        if confidence >= MODEL_CONFIDENCE_THRESHOLD:
            # Generate buy signal
            signal_data = self._create_buy_signal(token, confidence)
            logger.info(f"Generated BUY signal for {token['symbol']} with {confidence:.1f}% confidence")
            return signal_data
        else:
            logger.info(f"No signal generated for {token['symbol']} due to low confidence: {confidence:.1f}%")
            return None
    
    def _prepare_features(self, token: Dict[str, Any]) -> np.ndarray:
        """
        Prepare features for ML model
        
        Parameters:
        - token: Token data
        
        Returns:
        - Feature array for model
        """
        # Extract relevant features (ensure same order as during training)
        features = [
            token.get('security_score', 0),
            token.get('social_score', 0),
            token.get('risk_level', 5),
            token.get('market_cap', 0),
            token.get('volume_24h', 0),
            token.get('liquidity_usd', 0),
            token.get('volume_24h', 0) / token.get('market_cap', 1),  # Volume to market cap ratio
            token.get('liquidity_usd', 0) / token.get('market_cap', 1),  # Liquidity to market cap ratio
            token.get('top_holder_percentage', 0),
            token.get('top_10_holders_percentage', 0),
            token.get('volume_change_24h', 0)
        ]
        
        return np.array(features).reshape(1, -1)
    
    def _predict_confidence(self, features: np.ndarray) -> float:
        """
        Predict confidence score using ML model
        
        Parameters:
        - features: Feature array
        
        Returns:
        - Confidence score (0-100)
        """
        try:
            if hasattr(self.ml_model, 'predict_proba'):
                # Use probability for positive class (likely to be a profitable trade)
                probabilities = self.ml_model.predict_proba(features)
                confidence = probabilities[0][1] * 100  # Convert to percentage
            else:
                # If model doesn't support probabilities, use decision function
                decision_scores = self.ml_model.decision_function(features)
                # Convert decision score to a confidence value between 0-100
                confidence = min(100, max(0, (decision_scores[0] + 2) * 25))  # Scale from [-2, 2] to [0, 100]
                
            return round(confidence, 2)
        except Exception as e:
            logger.error(f"Error predicting confidence: {e}")
            return 0.0
    
    def _calculate_rule_based_confidence(self, security_score: float, social_score: float,
                                        risk_level: int, volume_to_mcap_ratio: float,
                                        liquidity_to_mcap_ratio: float) -> float:
        """
        Calculate confidence score using rule-based approach
        
        Parameters:
        - security_score: Security score (0-100)
        - social_score: Social score (0-100)
        - risk_level: Risk level (1-5)
        - volume_to_mcap_ratio: 24h volume to market cap ratio
        - liquidity_to_mcap_ratio: Liquidity to market cap ratio
        
        Returns:
        - Confidence score (0-100)
        """
        # Convert risk level to a score (1=highest risk, 5=lowest risk)
        risk_score = (6 - risk_level) * 20  # Convert to 0-100 scale
        
        # Calculate volume/market cap score (higher is better)
        volume_score = min(100, volume_to_mcap_ratio * 100)
        
        # Calculate liquidity/market cap score (higher is better up to a point)
        liquidity_score = min(100, liquidity_to_mcap_ratio * 200)
        
        # Calculate weighted confidence score
        confidence = (
            security_score * 0.25 +
            social_score * 0.25 +
            risk_score * 0.20 +
            volume_score * 0.20 +
            liquidity_score * 0.10
        )
        
        return round(confidence, 2)
    
    def _create_buy_signal(self, token: Dict[str, Any], confidence: float) -> Dict[str, Any]:
        """
        Create a buy signal
        
        Parameters:
        - token: Token data
        - confidence: Confidence score
        
        Returns:
        - Buy signal data
        """
        # Copy token data
        signal = token.copy()
        
        # Add signal data
        signal["signal_type"] = "buy"
        signal["confidence"] = confidence
        signal["signal_time"] = datetime.utcnow().isoformat()
        signal["reasoning"] = self._generate_signal_reasoning(token, confidence)
        
        # Add take profit targets (base + variable based on confidence)
        base_target = 50  # Base 50% profit target
        confidence_boost = (confidence - MODEL_CONFIDENCE_THRESHOLD) / (100 - MODEL_CONFIDENCE_THRESHOLD) * 100
        profit_target = base_target + confidence_boost
        
        signal["profit_targets"] = [
            {
                "percent": profit_target / 2,
                "price": token["price_usd"] * (1 + profit_target / 200),
                "action": "partial_take_profit"
            },
            {
                "percent": profit_target,
                "price": token["price_usd"] * (1 + profit_target / 100),
                "action": "full_take_profit"
            }
        ]
        
        # Add stop loss
        max_loss = 20 if confidence >= 90 else 15 if confidence >= 80 else 10
        signal["stop_loss"] = {
            "percent": -max_loss,
            "price": token["price_usd"] * (1 - max_loss / 100),
            "action": "sell"
        }
        
        return signal
    
    def _generate_signal_reasoning(self, token: Dict[str, Any], confidence: float) -> str:
        """
        Generate reasoning for a signal
        
        Parameters:
        - token: Token data
        - confidence: Confidence score
        
        Returns:
        - Signal reasoning
        """
        reasons = []
        
        # Security score reasoning
        security_score = token.get('security_score', 0)
        if security_score >= 90:
            reasons.append(f"Excellent security profile ({security_score:.1f}/100)")
        elif security_score >= 75:
            reasons.append(f"Good security profile ({security_score:.1f}/100)")
        elif security_score >= 60:
            reasons.append(f"Acceptable security profile ({security_score:.1f}/100)")
        
        # Social score reasoning
        social_score = token.get('social_score', 0)
        if social_score >= 90:
            reasons.append(f"Exceptional social activity ({social_score:.1f}/100)")
        elif social_score >= 75:
            reasons.append(f"Strong social momentum ({social_score:.1f}/100)")
        elif social_score >= 60:
            reasons.append(f"Positive social indicators ({social_score:.1f}/100)")
        
        # Risk level reasoning
        risk_level = token.get('risk_level', 5)
        risk_terms = {1: "Very Low", 2: "Low", 3: "Medium", 4: "High", 5: "Very High"}
        reasons.append(f"{risk_terms.get(risk_level, 'Unknown')} risk level")
        
        # Volume reasoning
        volume_24h = token.get('volume_24h', 0)
        market_cap = token.get('market_cap', 0)
        volume_mcap_ratio = volume_24h / market_cap if market_cap else 0
        
        if volume_mcap_ratio >= 1.0:
            reasons.append(f"Exceptional 24h volume: ${volume_24h:,.0f} ({volume_mcap_ratio:.2f}x market cap)")
        elif volume_mcap_ratio >= 0.5:
            reasons.append(f"High 24h volume: ${volume_24h:,.0f} ({volume_mcap_ratio:.2f}x market cap)")
        else:
            reasons.append(f"24h volume: ${volume_24h:,.0f} ({volume_mcap_ratio:.2f}x market cap)")
        
        # Liquidity reasoning
        liquidity = token.get('liquidity_usd', 0)
        
        if liquidity >= 200000:
            reasons.append(f"Excellent liquidity: ${liquidity:,.0f}")
        elif liquidity >= 100000:
            reasons.append(f"Good liquidity: ${liquidity:,.0f}")
        else:
            reasons.append(f"Liquidity: ${liquidity:,.0f}")
        
        # Market cap reasoning
        if market_cap:
            reasons.append(f"Market cap: ${market_cap:,.0f}")
        
        # Combine reasons
        reasoning = f"Buy signal triggered with {confidence:.1f}% confidence. " + " | ".join(reasons)
        
        return reasoning

def get_signal_stats() -> Dict[str, Any]:
    """Get the latest signal statistics"""
    return signal_stats

async def generate_signals(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Generate signals using default generator
    
    Parameters:
    - tokens: List of token data
    
    Returns:
    - List of signals
    """
    generator = SignalGenerator()
    return await generator.generate_signals(tokens)

def save_signals(signals: List[Dict[str, Any]], directory: str = "data") -> str:
    """
    Save signals to a file
    
    Parameters:
    - signals: List of signals
    - directory: Directory to save file in
    
    Returns:
    - Filename where signals were saved
    """
    # Create directory if it doesn't exist
    os.makedirs(directory, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"{directory}/signals_{timestamp}.json"
    
    # Save to file
    with open(filename, "w") as f:
        json.dump({
            "timestamp": datetime.utcnow().isoformat(),
            "count": len(signals),
            "signals": signals,
            "stats": signal_stats
        }, f, indent=2)
    
    logger.info(f"Saved {len(signals)} signals to {filename}")
    return filename

if __name__ == "__main__":
    # Test signal generator with verified tokens
    import argparse
    
    parser = argparse.ArgumentParser(description="Generate trading signals for verified tokens")
    parser.add_argument("input_file", help="JSON file with verified tokens")
    
    args = parser.parse_args()
    
    # Load tokens from file
    with open(args.input_file, "r") as f:
        data = json.load(f)
        
    # Get tokens list
    if isinstance(data, dict) and "tokens" in data:
        tokens = data["tokens"]
    elif isinstance(data, list):
        tokens = data
    else:
        logger.error(f"Invalid input file format: {args.input_file}")
        exit(1)
    
    # Run signal generation
    async def run_signal_generation():
        signals = await generate_signals(tokens)
        output_file = save_signals(signals)
        
        # Print summary
        print(f"\nSignal Generation Summary:")
        print(f"Processed: {signal_stats['total_processed']} tokens")
        print(f"Generated {signal_stats['buy_signals']} buy signals")
        print(f"Generated {signal_stats['sell_signals']} sell signals")
        print(f"Generated {signal_stats['take_profit_signals']} take profit signals")
        print(f"Rejected: {signal_stats['rejected_tokens']} tokens")
        
        print(f"\nSignals saved to: {output_file}")
        
        return signals
    
    # Run signal generation
    loop = asyncio.get_event_loop()
    signals = loop.run_until_complete(run_signal_generation())
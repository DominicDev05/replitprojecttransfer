"""
Trading Signal Generator

This module generates trading signals (buy/sell/take profit) based on verified tokens.
It uses a combination of token metrics and machine learning to make trading decisions.
"""

import os
import json
import logging
import math
import random
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

# Third-party imports that would be needed in a full implementation
# import numpy as np
# from sklearn.ensemble import RandomForestClassifier

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Path to the ML model (if available)
ML_MODEL_PATH = "models/signal_classifier.pkl"

# Signal thresholds
SIGNAL_THRESHOLDS = {
    "buy": {
        "min_confidence": 70.0,  # Minimum confidence for buy signal (%)
        "min_security_score": 60.0,  # Minimum security score
        "min_social_score": 50.0,  # Minimum social score
        "max_risk_level": 3  # Maximum risk level (1-5)
    },
    "sell": {
        "price_decline_rate": -0.5,  # %/minute 
        "volume_change_threshold": -10.0,  # % 
        "consecutive_drops": 3  # Number of consecutive price drops
    },
    "take_profit": {
        "profit_targets": [50.0, 100.0, 200.0]  # Profit targets (%)
    }
}

# Signal statistics
signal_stats = {
    "processed_tokens": 0,
    "buy_signals": 0,
    "sell_signals": 0,
    "take_profit_signals": 0,
    "no_signal": 0,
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
        self.feature_names = [
            "security_score", "social_score", "risk_level",
            "volume_to_mcap_ratio", "liquidity_to_mcap_ratio",
            "price_change_24h", "age_hours"
        ]
        self.reset_stats()
        
    def reset_stats(self):
        """Reset signal statistics for a new run"""
        global signal_stats
        signal_stats = {
            "processed_tokens": 0,
            "buy_signals": 0,
            "sell_signals": 0,
            "take_profit_signals": 0,
            "no_signal": 0,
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
                # In a real implementation, this would load the model:
                # import pickle
                # with open(self.ml_model_path, 'rb') as f:
                #    model = pickle.load(f)
                # return model
                logger.info(f"ML model would be loaded from {self.ml_model_path}")
                # Return a placeholder for now
                return None
            else:
                logger.warning(f"ML model not found at {self.ml_model_path}, using rule-based approach")
                return None
        except Exception as e:
            logger.error(f"Error loading ML model: {str(e)}")
            return None
    
    async def generate_signals(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate trading signals for verified tokens
        
        Parameters:
        - tokens: List of verified tokens
        
        Returns:
        - List of tokens with signals
        """
        self.reset_stats()
        
        if not tokens:
            logger.warning("No tokens to generate signals for")
            return []
        
        logger.info(f"Generating signals for {len(tokens)} tokens")
        signal_stats["processed_tokens"] = len(tokens)
        
        signals = []
        for token in tokens:
            signal = await self._generate_signal_for_token(token)
            if signal:
                signals.append(signal)
        
        # Log statistics
        logger.info(f"Signal generation completed: {len(signals)} signals generated")
        logger.info(f"Buy: {signal_stats['buy_signals']}, Sell: {signal_stats['sell_signals']}, "
                   f"Take Profit: {signal_stats['take_profit_signals']}, No Signal: {signal_stats['no_signal']}")
        
        return signals
    
    async def _generate_signal_for_token(self, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Generate a trading signal for a single token
        
        Parameters:
        - token: Token data
        
        Returns:
        - Signal data or None if no signal
        """
        try:
            # Extract required features
            security_score = token.get('security_score', 0)
            social_score = token.get('social_score', 0)
            risk_level = token.get('risk_level', 5)  # Default to highest risk
            
            # Calculate volume to market cap ratio if not already present
            volume_to_mcap_ratio = token.get('volume_to_mcap_ratio', 0.0)
            if volume_to_mcap_ratio == 0.0 and token.get('market_cap', 0) > 0:
                volume_to_mcap_ratio = token.get('volume_24h', 0) / token.get('market_cap', 1)
            
            # Calculate liquidity to market cap ratio if not already present
            liquidity_to_mcap_ratio = token.get('liquidity_to_mcap_ratio', 0.0)
            if liquidity_to_mcap_ratio == 0.0 and token.get('market_cap', 0) > 0:
                liquidity_to_mcap_ratio = token.get('liquidity_usd', 0) / token.get('market_cap', 1)
            
            # Prepare features for prediction
            features = self._prepare_features(token)
            
            # Predict confidence score
            confidence = self._predict_confidence(features)
            
            # Apply buy signal thresholds
            if (confidence >= SIGNAL_THRESHOLDS["buy"]["min_confidence"] and
                security_score >= SIGNAL_THRESHOLDS["buy"]["min_security_score"] and
                social_score >= SIGNAL_THRESHOLDS["buy"]["min_social_score"] and
                risk_level <= SIGNAL_THRESHOLDS["buy"]["max_risk_level"]):
                
                # Generate buy signal
                buy_signal = self._create_buy_signal(token, confidence)
                signal_stats["buy_signals"] += 1
                logger.info(f"Generated BUY signal for {token.get('symbol', 'Unknown')} with {confidence:.1f}% confidence")
                return buy_signal
            else:
                signal_stats["no_signal"] += 1
                logger.info(f"No signal for {token.get('symbol', 'Unknown')}: "
                           f"confidence={confidence:.1f}%, security={security_score}, "
                           f"social={social_score}, risk={risk_level}")
                return None
        
        except Exception as e:
            logger.error(f"Error generating signal for {token.get('symbol', 'Unknown')}: {str(e)}")
            signal_stats["no_signal"] += 1
            return None
    
    def _prepare_features(self, token: Dict[str, Any]) -> List[float]:
        """
        Prepare features for ML model
        
        Parameters:
        - token: Token data
        
        Returns:
        - Feature array for model
        """
        # Extract feature values
        security_score = float(token.get('security_score', 0))
        social_score = float(token.get('social_score', 0))
        risk_level = float(token.get('risk_level', 5))
        volume_to_mcap_ratio = float(token.get('volume_to_mcap_ratio', 0))
        liquidity_to_mcap_ratio = float(token.get('liquidity_to_mcap_ratio', 0))
        price_change_24h = float(token.get('price_change_24h', 0))
        
        # Calculate age in hours if possible
        age_hours = 0.0
        if 'creation_time_formatted' in token:
            try:
                creation_time = datetime.fromisoformat(token['creation_time_formatted'])
                age_hours = (datetime.utcnow() - creation_time).total_seconds() / 3600
            except:
                pass
        
        # Create feature array
        features = [
            security_score,
            social_score,
            risk_level,
            volume_to_mcap_ratio,
            liquidity_to_mcap_ratio,
            price_change_24h,
            age_hours
        ]
        
        return features
    
    def _predict_confidence(self, features: List[float]) -> float:
        """
        Predict confidence score using ML model
        
        Parameters:
        - features: Feature array
        
        Returns:
        - Confidence score (0-100)
        """
        # If we have a trained model, use it
        if self.ml_model is not None:
            try:
                # Convert features to numpy array
                # feature_array = np.array([features])
                
                # Get prediction probabilities
                # if hasattr(self.ml_model, 'predict_proba'):
                #     probs = self.ml_model.predict_proba(feature_array)[0]
                #     confidence = probs[1] * 100.0  # Probability of positive class
                # elif hasattr(self.ml_model, 'decision_function'):
                #     # For models without predict_proba
                #     decision = self.ml_model.decision_function(feature_array)[0]
                #     confidence = (1.0 / (1.0 + math.exp(-decision))) * 100.0
                # else:
                #     # Fallback to rule-based
                #     confidence = self._calculate_rule_based_confidence(features[0], features[1], int(features[2]), features[3], features[4])
                
                # Since we don't have an actual model, use rule-based
                return self._calculate_rule_based_confidence(features[0], features[1], int(features[2]), features[3], features[4])
                
            except Exception as e:
                logger.error(f"Error using ML model: {str(e)}")
                return self._calculate_rule_based_confidence(features[0], features[1], int(features[2]), features[3], features[4])
        else:
            # Use rule-based approach
            return self._calculate_rule_based_confidence(features[0], features[1], int(features[2]), features[3], features[4])
    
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
        # Base confidence from security and social scores
        base_confidence = (security_score * 0.6 + social_score * 0.4)
        
        # Risk modifier (lower is better)
        risk_modifier = (6 - risk_level) / 5.0
        
        # Volume and liquidity modifiers
        volume_modifier = min(1.5, math.log(1 + volume_to_mcap_ratio * 10) / math.log(10))
        liquidity_modifier = min(1.3, math.log(1 + liquidity_to_mcap_ratio * 20) / math.log(10))
        
        # Calculate final confidence
        confidence = base_confidence * risk_modifier * volume_modifier * liquidity_modifier
        
        # Add some random noise to simulate other factors
        confidence = min(100.0, max(0.0, confidence + random.uniform(-5.0, 5.0)))
        
        return confidence
    
    def _create_buy_signal(self, token: Dict[str, Any], confidence: float) -> Dict[str, Any]:
        """
        Create a buy signal
        
        Parameters:
        - token: Token data
        - confidence: Confidence score
        
        Returns:
        - Buy signal data
        """
        # Calculate price targets
        current_price = token.get('price_usd', 0)
        profit_targets = []
        
        for percentage in SIGNAL_THRESHOLDS["take_profit"]["profit_targets"]:
            target_price = current_price * (1 + percentage / 100.0)
            profit_targets.append({
                "percent": percentage,
                "price": target_price
            })
        
        # Calculate stop loss
        stop_loss_percentage = -15.0  # 15% loss
        stop_loss_price = current_price * (1 + stop_loss_percentage / 100.0)
        stop_loss = {
            "percent": stop_loss_percentage,
            "price": stop_loss_price
        }
        
        # Generate reasoning
        reasoning = self._generate_signal_reasoning(token, confidence)
        
        # Create signal data
        signal = {
            **token,
            "signal_type": "buy",
            "confidence": confidence,
            "reasoning": reasoning,
            "profit_targets": profit_targets,
            "stop_loss": stop_loss,
            "signal_time": datetime.utcnow().isoformat(),
            "expiration_time": None  # Null indicates no expiration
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
        # Get key metrics
        security_score = token.get('security_score', 0)
        social_score = token.get('social_score', 0)
        risk_level = token.get('risk_level', 5)
        volume_24h = token.get('volume_24h', 0)
        liquidity = token.get('liquidity_usd', 0)
        market_cap = token.get('market_cap', 0)
        volume_to_mcap = token.get('volume_to_mcap_ratio', 0)
        
        # Build reasoning
        reasons = []
        
        # Security assessment
        if security_score >= 80:
            reasons.append(f"High security score ({security_score:.0f}/100)")
        elif security_score >= 60:
            reasons.append(f"Good security score ({security_score:.0f}/100)")
        else:
            reasons.append(f"Moderate security score ({security_score:.0f}/100)")
        
        # Social assessment
        if social_score >= 70:
            reasons.append(f"Strong social metrics ({social_score:.0f}/100)")
        elif social_score >= 50:
            reasons.append(f"Decent social presence ({social_score:.0f}/100)")
        else:
            reasons.append(f"Limited social activity ({social_score:.0f}/100)")
        
        # Risk assessment
        risk_levels = ["Very Low", "Low", "Moderate", "High", "Very High"]
        reasons.append(f"{risk_levels[risk_level-1]} risk level")
        
        # Volume assessment
        if volume_to_mcap > 1.0:
            reasons.append(f"Exceptional volume (${volume_24h:,.0f}, {volume_to_mcap:.1f}x market cap)")
        elif volume_to_mcap > 0.5:
            reasons.append(f"Strong volume (${volume_24h:,.0f}, {volume_to_mcap:.1f}x market cap)")
        elif volume_to_mcap > 0.2:
            reasons.append(f"Good volume (${volume_24h:,.0f}, {volume_to_mcap:.1f}x market cap)")
        else:
            reasons.append(f"Moderate volume (${volume_24h:,.0f})")
        
        # Liquidity assessment
        if liquidity > 50000:
            reasons.append(f"Strong liquidity (${liquidity:,.0f})")
        elif liquidity > 25000:
            reasons.append(f"Decent liquidity (${liquidity:,.0f})")
        else:
            reasons.append(f"Adequate liquidity (${liquidity:,.0f})")
        
        # Market cap assessment
        if market_cap > 0:
            reasons.append(f"Market cap ${market_cap:,.0f}")
        
        # Return formatted reasoning
        return f"BUY signal with {confidence:.1f}% confidence. Reasoning: {', '.join(reasons)}."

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
    # Test signal generation with sample data
    import argparse
    import asyncio
    
    async def run_signal_generation():
        parser = argparse.ArgumentParser(description="Generate trading signals")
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
        
        # Generate signals
        signals = await generate_signals(tokens)
        output_file = save_signals(signals)
        
        # Print summary
        print(f"\nSignal Generation Summary:")
        print(f"Processed: {signal_stats['processed_tokens']} tokens")
        print(f"Buy signals: {signal_stats['buy_signals']}")
        print(f"Sell signals: {signal_stats['sell_signals']}")
        print(f"Take profit signals: {signal_stats['take_profit_signals']}")
        print(f"No signal: {signal_stats['no_signal']}")
        
        # Print top signals details
        if signals:
            print("\nTop Signals:")
            sorted_signals = sorted(signals, key=lambda s: s.get('confidence', 0), reverse=True)
            for i, signal in enumerate(sorted_signals[:3]):  # Show top 3 signals
                symbol = signal.get('symbol', 'Unknown')
                confidence = signal.get('confidence', 0)
                signal_type = signal.get('signal_type', 'Unknown')
                
                print(f"\n{i+1}. {symbol} - {signal_type.upper()} with {confidence:.1f}% confidence")
                print(f"   {signal.get('reasoning', '')}")
                
        print(f"\nSignals saved to: {output_file}")
    
    asyncio.run(run_signal_generation())
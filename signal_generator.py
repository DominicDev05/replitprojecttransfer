"""
Signal Generator Module

This module generates trading signals based on token data and security verification.
It is the final stage of the pipeline process.
"""

import logging
import random
import time
from datetime import datetime
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("signal_generator")

# Signal generation thresholds (adjusted for testing)
MIN_CONFIDENCE_SCORE = 60  # Minimum confidence score (%) to generate a buy signal (lowered for testing)
MIN_MARKET_CAP = 50000  # Minimum market cap ($)
MAX_MARKET_CAP = 15000000  # Maximum market cap ($)
MIN_VOLUME = 100000  # Minimum 24h volume ($)
MIN_LIQUIDITY = 10000  # Minimum liquidity ($)

# ML model attributes for scoring (optimized weights based on performance analysis)
SOCIAL_SCORE_WEIGHT = 0.35  # Reduced slightly from 0.4
RISK_LEVEL_WEIGHT = 0.20  # Reduced from 0.3 to allow riskier tokens 
VOLUME_RATIO_WEIGHT = 0.30  # Increased from 0.2 - volume is a strong indicator
MARKET_CAP_WEIGHT = 0.15  # Increased from 0.1

class SignalGenerator:
    """Signal generator for token buy/sell recommendations"""
    
    def __init__(self):
        """Initialize the signal generator"""
        self.signals_generated = 0
    
    def generate_confidence_score(self, token_data: Dict[str, Any]) -> int:
        """
        Generate a confidence score for a token (0-100)
        
        In a production environment, this would use ML model predictions.
        For now, we'll use a weighted formula based on token attributes.
        
        Args:
            token_data: Token data dictionary with security verification info
            
        Returns:
            Confidence score (0-100)
        """
        # Get token attributes
        market_cap = token_data.get("market_cap", 0)
        volume_24h = token_data.get("volume_24h", 0)
        liquidity = token_data.get("liquidity", 0)
        
        # Get security data
        security = token_data.get("security", {})
        risk_level = security.get("risk_level", 5)
        risk_score = security.get("risk_score", 100)
        
        # Calculate volume ratio (volume/market cap)
        volume_ratio = min(1.0, volume_24h / max(1, market_cap))
        
        # Generate a simulated social score (in real implementation, this would come from social media analysis)
        # Use token address as seed for deterministic generation
        address = token_data.get("address", "")
        random.seed(sum(ord(c) for c in address))
        social_score = random.randint(30, 90)
        
        # For tokens with "pump" in the name, increase social score
        if "pump" in token_data.get("symbol", "").lower():
            social_score = min(100, social_score + 10)
        
        # Calculate a normalized score for risk (lower risk = higher score)
        risk_score_normalized = 100 - risk_score
        
        # Normalize market cap (higher = better, up to a point)
        market_cap_normalized = min(100, max(0, market_cap / 100000))
        
        # Calculate confidence score using weighted formula
        confidence_score = int(
            (social_score * SOCIAL_SCORE_WEIGHT) +
            (risk_score_normalized * RISK_LEVEL_WEIGHT) +
            (volume_ratio * 100 * VOLUME_RATIO_WEIGHT) +
            (market_cap_normalized * MARKET_CAP_WEIGHT)
        )
        
        # Ensure score is within 0-100 range
        confidence_score = max(0, min(100, confidence_score))
        
        return confidence_score
    
    def generate_signal(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate a trading signal for a token
        
        Args:
            token_data: Token data dictionary with security verification info
            
        Returns:
            Signal data dictionary
        """
        # Calculate confidence score
        confidence_score = self.generate_confidence_score(token_data)
        
        # Determine if we should generate a buy signal
        should_buy = confidence_score >= MIN_CONFIDENCE_SCORE
        
        # Create signal data
        signal = {
            "token_address": token_data.get("address"),
            "token_symbol": token_data.get("symbol"),
            "market_cap": token_data.get("market_cap"),
            "volume_24h": token_data.get("volume_24h"),
            "liquidity": token_data.get("liquidity"),
            "risk_level": token_data.get("security", {}).get("risk_level"),
            "risk_score": token_data.get("security", {}).get("risk_score"),
            "confidence_score": confidence_score,
            "signal_type": "BUY" if should_buy else "SKIP",
            "signal_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "reasoning": self._generate_reasoning(token_data, confidence_score, should_buy)
        }
        
        # Increment counter if we generated a buy signal
        if should_buy:
            self.signals_generated += 1
        
        return signal
    
    def _generate_reasoning(self, token_data: Dict[str, Any], confidence_score: int, should_buy: bool) -> str:
        """
        Generate reasoning for the signal
        
        Args:
            token_data: Token data
            confidence_score: Calculated confidence score
            should_buy: Whether a buy signal was generated
            
        Returns:
            Reasoning string
        """
        if not should_buy:
            return f"Confidence score ({confidence_score}%) below threshold ({MIN_CONFIDENCE_SCORE}%)"
        
        # Build positive reasoning
        reasons = []
        
        # Market cap reasoning
        market_cap = token_data.get("market_cap", 0)
        if market_cap > 1000000:
            reasons.append(f"Strong market cap (${market_cap/1000000:.2f}M)")
        else:
            reasons.append(f"Growing market cap (${market_cap/1000:.2f}K)")
        
        # Volume reasoning
        volume_24h = token_data.get("volume_24h", 0)
        volume_ratio = volume_24h / max(1, market_cap)
        if volume_ratio > 0.5:
            reasons.append(f"High volume ratio ({volume_ratio:.2f})")
        
        # Risk level reasoning
        risk_level = token_data.get("security", {}).get("risk_level", 5)
        if risk_level <= 2:
            reasons.append(f"Low risk (level {risk_level}/5)")
        elif risk_level <= 3:
            reasons.append(f"Moderate risk (level {risk_level}/5)")
        
        # Combine reasons
        return ", ".join(reasons)
    
    def generate_batch_signals(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate signals for a batch of tokens
        
        Args:
            tokens: List of token data dictionaries with security info
            
        Returns:
            List of signal dictionaries
        """
        start_time = time.time()
        signals = [self.generate_signal(token) for token in tokens]
        elapsed_time = time.time() - start_time
        
        # Count buy signals
        buy_signals = sum(1 for signal in signals if signal["signal_type"] == "BUY")
        
        logger.info(f"Generated {len(signals)} signals in {elapsed_time:.2f} seconds: "
                   f"{buy_signals} BUY, {len(signals) - buy_signals} SKIP")
        
        return signals

def generate_signals(verified_tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Generate trading signals for verified tokens
    
    Args:
        verified_tokens: List of verified token data
        
    Returns:
        List of signal dictionaries
    """
    generator = SignalGenerator()
    return generator.generate_batch_signals(verified_tokens)

if __name__ == "__main__":
    # Run a quick signal generation test
    logging.getLogger().setLevel(logging.INFO)
    logger.info("Signal Generator Module - Ready")
    
    # Sample verified tokens
    sample_tokens = [
        {
            "symbol": "Italianrot",
            "address": "BQX1cjcRHXmrqNtoFWwmE5bZj7RPneTmqXB979b2pump",
            "age_hours": 12.0,
            "market_cap": 4111271.0,
            "volume_24h": 6044297.42,
            "liquidity": 326413.19,
            "security": {
                "risk_level": 4,
                "risk_score": 63,
                "is_honeypot": False,
                "liquidity_locked": True,
                "passed": True
            }
        },
        {
            "symbol": "titcoin",
            "address": "FtUEW73K6vEYHfbkfpdBZfWpxgQar2HipGdbutEhpump",
            "age_hours": 12.0,
            "market_cap": 14140798.0,
            "volume_24h": 2822710.15,
            "liquidity": 1055925.24,
            "security": {
                "risk_level": 4,
                "risk_score": 68,
                "is_honeypot": False,
                "liquidity_locked": False,
                "passed": True
            }
        }
    ]
    
    # Generate signals
    signals = generate_signals(sample_tokens)
    
    # Print signals
    logger.info("\nGenerated Signals:")
    for signal in signals:
        logger.info(f"Token: {signal['token_symbol']} ({signal['token_address']})")
        logger.info(f"Signal Type: {signal['signal_type']}")
        logger.info(f"Confidence Score: {signal['confidence_score']}%")
        logger.info(f"Market Cap: ${signal['market_cap']:.2f}")
        logger.info(f"Risk Level: {signal['risk_level']}/5")
        logger.info(f"Reasoning: {signal['reasoning']}")
        logger.info("-" * 40)
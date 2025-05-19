"""
Early Token Signal Generator

This module provides a specialized signal path for early-stage tokens
that would otherwise be filtered out in the main pipeline.
"""

import os
import json
import time
import logging
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("early_signals")

# Directory paths
SIGNALS_DIR = "signals/early_stage"
os.makedirs(SIGNALS_DIR, exist_ok=True)

# Signal thresholds specifically for early-stage tokens
EARLY_SIGNAL_THRESHOLDS = {
    "market_cap": {
        "min": 40000,     # $40K minimum
        "max": 1000000    # $1M maximum (focuses on truly early tokens)
    },
    "volume": {
        "min_5min": 300,  # $300 minimum 5-minute volume
    },
    "age": {
        "max_hours": 48   # 48 hours (2 days) maximum age
    },
    "social": {
        "min_mentions": 1,  # Relaxed social requirement
        "min_unique_accounts": 1,
    }
}

class EarlyTokenSignalGenerator:
    """
    Specialized generator for producing signals for early-stage tokens.
    """
    
    def __init__(self):
        """Initialize the early token signal generator."""
        self.signal_count = 0
        
    def _get_signal_filename(self) -> str:
        """
        Get a unique filename for a new signal.
        
        Returns:
            Signal filename
        """
        timestamp = int(time.time())
        return os.path.join(SIGNALS_DIR, f"early_signal_{timestamp}.json")
        
    async def qualify_early_token(self, token: Dict) -> bool:
        """
        Check if token qualifies as an "early-stage" opportunity.
        
        Args:
            token: Token data
            
        Returns:
            True if token qualifies, False otherwise
        """
        try:
            # Get token details
            market_cap = float(token.get("market_cap", 0))
            volume_5m = float(token.get("_parsed_volume_5m", 0))
            age_hours = float(token.get("age_hours", 0))
            
            # Apply early-stage filters
            if market_cap < EARLY_SIGNAL_THRESHOLDS["market_cap"]["min"]:
                return False
                
            if market_cap > EARLY_SIGNAL_THRESHOLDS["market_cap"]["max"]:
                return False
                
            if volume_5m < EARLY_SIGNAL_THRESHOLDS["volume"]["min_5min"]:
                return False
                
            if age_hours > EARLY_SIGNAL_THRESHOLDS["age"]["max_hours"]:
                return False
                
            # This is a qualifying early-stage token
            return True
            
        except Exception as e:
            logger.error(f"Error qualifying token: {e}")
            return False
            
    async def generate_signal(self, token: Dict, social_data: Optional[Dict] = None) -> Optional[Dict]:
        """
        Generate a signal for an early-stage token.
        
        Args:
            token: Token data
            social_data: Optional social verification data
            
        Returns:
            Signal data or None if error
        """
        try:
            # Check if token qualifies
            if not await self.qualify_early_token(token):
                logger.info(f"Token {token.get('symbol')} does not qualify as early-stage opportunity")
                return None
                
            # Create signal
            signal = {
                "token_address": token.get("address"),
                "symbol": token.get("symbol"),
                "name": token.get("name"),
                "market_cap": token.get("market_cap"),
                "volume_5m": token.get("_parsed_volume_5m"),
                "age_hours": token.get("age_hours"),
                "social_data": social_data,
                "signal_type": "early_stage_opportunity",
                "confidence": self._calculate_confidence(token, social_data),
                "timestamp": time.time(),
                "formatted_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            
            # Save signal
            filename = self._get_signal_filename()
            with open(filename, 'w') as f:
                json.dump(signal, f, indent=2)
                
            self.signal_count += 1
            logger.info(f"Generated early-stage signal for {token.get('symbol')} ({token.get('name')})")
            logger.info(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
            logger.info(f"  Volume 5m: ${token.get('_parsed_volume_5m', 0):,.2f}")
            logger.info(f"  Age: {token.get('age_hours', 0):,.1f} hours")
            logger.info(f"  Confidence: {signal['confidence']:.1f}%")
            
            return signal
            
        except Exception as e:
            logger.error(f"Error generating signal: {e}")
            return None
            
    def _calculate_confidence(self, token: Dict, social_data: Optional[Dict] = None) -> float:
        """
        Calculate confidence score for an early-stage token.
        
        Args:
            token: Token data
            social_data: Optional social verification data
            
        Returns:
            Confidence score (0-100)
        """
        # Base confidence for qualifying token
        confidence = 50.0
        
        try:
            # Adjust based on market cap (0-15 points)
            market_cap = float(token.get("market_cap", 0))
            if market_cap > 500000:
                confidence += 15
            elif market_cap > 250000:
                confidence += 10
            elif market_cap > 100000:
                confidence += 5
                
            # Adjust based on volume (0-20 points)
            volume_5m = float(token.get("_parsed_volume_5m", 0))
            if volume_5m > 5000:
                confidence += 20
            elif volume_5m > 2000:
                confidence += 15
            elif volume_5m > 1000:
                confidence += 10
            elif volume_5m > 500:
                confidence += 5
                
            # Adjust based on age (0-15 points)
            age_hours = float(token.get("age_hours", 0))
            if age_hours < 12:
                confidence += 15
            elif age_hours < 24:
                confidence += 10
            elif age_hours < 36:
                confidence += 5
                
            # Social verification bonus (0-10 points)
            if social_data:
                mentions = social_data.get("mention_count", 0)
                if mentions > 10:
                    confidence += 10
                elif mentions > 5:
                    confidence += 7
                elif mentions > 2:
                    confidence += 5
                elif mentions > 0:
                    confidence += 3
                    
            # Ensure confidence is between 0-100
            confidence = max(0, min(100, confidence))
            
            return confidence
            
        except Exception as e:
            logger.error(f"Error calculating confidence: {e}")
            return 50.0  # Default confidence
    
    async def process_token_batch(self, tokens: List[Dict], social_data: Optional[Dict] = None) -> List[Dict]:
        """
        Process a batch of tokens and generate signals for qualifying ones.
        
        Args:
            tokens: List of tokens to process
            social_data: Optional dictionary of social data keyed by token address
            
        Returns:
            List of generated signals
        """
        logger.info(f"Processing {len(tokens)} tokens for early-stage signals")
        
        # Import here to avoid circular imports
        import token_tracking
        
        # Filter out already processed tokens
        new_tokens = token_tracking.filter_new_tokens(tokens)
        
        if len(new_tokens) < len(tokens):
            logger.info(f"Filtered out {len(tokens) - len(new_tokens)} already processed tokens")
        
        signals = []
        
        for token in new_tokens:
            # Get social data for this token if available
            token_social = None
            if social_data and token.get("address") in social_data:
                token_social = social_data[token.get("address")]
                
            # Check if token qualifies as early-stage
            if await self.qualify_early_token(token):
                # Generate signal
                signal = await self.generate_signal(token, token_social)
                
                if signal:
                    signals.append(signal)
                    
                    # Mark as processed and add to early tokens
                    token_tracking.add_early_token(token)
                    
            else:
                # Token doesn't qualify as early-stage, but still mark as seen
                # and add to normal tokens for standard pipeline
                token_tracking.add_normal_token(token)
        
        logger.info(f"Generated {len(signals)} early-stage signals")
        token_counts = token_tracking.get_token_counts()
        logger.info(f"Token tracking counts: {token_counts}")
        
        return signals

async def test_early_signals():
    """Test the early token signal generator."""
    generator = EarlyTokenSignalGenerator()
    
    # Sample tokens
    tokens = [
        {
            "symbol": "TIME", 
            "name": "What if you could buy Time?", 
            "address": "XVKWh9d3CtfkmGWe22sNdj9pE7sexZ6xiR9uqt1pump",
            "market_cap": 103116.0,
            "_parsed_volume_5m": 2138.57,
            "age_hours": 23.0
        },
        {
            "symbol": "IMT", 
            "name": "INTERNET MONEY THINGYS", 
            "address": "3EMheh5MPVWpAGDdXnGBgs6uaukKL29zv65uuXxspump",
            "market_cap": 185164.0,
            "_parsed_volume_5m": 304.5,
            "age_hours": 24.5
        },
        {
            "symbol": "WOOLLY", 
            "name": "New X Crypto Account", 
            "address": "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump",
            "market_cap": 1581242.0,  # Too high for early-stage
            "_parsed_volume_5m": 20083.27,
            "age_hours": 60.5  # Too old for early-stage
        }
    ]
    
    # Mock social data
    social_data = {
        "XVKWh9d3CtfkmGWe22sNdj9pE7sexZ6xiR9uqt1pump": {
            "mention_count": 3,
            "unique_accounts": 2
        },
        "3EMheh5MPVWpAGDdXnGBgs6uaukKL29zv65uuXxspump": {
            "mention_count": 1,
            "unique_accounts": 1
        }
    }
    
    # Process tokens
    signals = await generator.process_token_batch(tokens, social_data)
    
    # Print results
    for signal in signals:
        print(f"Signal for {signal['symbol']} ({signal['name']})")
        print(f"  Confidence: {signal['confidence']:.1f}%")
        print(f"  Market Cap: ${signal['market_cap']:,.2f}")
        print(f"  Volume 5m: ${signal['volume_5m']:,.2f}")
        print(f"  Age: {signal['age_hours']:,.1f} hours")
        print("-" * 50)

if __name__ == "__main__":
    asyncio.run(test_early_signals())
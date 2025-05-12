"""
Signal Generator for Token Pipeline

This module generates trading signals for tokens that have passed all verification stages.
"""

import os
import time
import json
import logging
import asyncio
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    filename="signal_generator.log"
)
logger = logging.getLogger("signal_generator")

# Signal thresholds
CONFIDENCE_THRESHOLD = 70  # Minimum confidence score for buy signal
TAKE_PROFIT_THRESHOLD = 100  # Take profit at 100% gain (2x)
STOP_LOSS_PERCENT = 20  # Stop loss at 20% loss
VOLUME_DECREASE_THRESHOLD = 10.0  # Volume decrease percentage to trigger sell
PRICE_DECREASE_RATE = 0.5  # Percent decrease per minute to trigger sell

class SignalGenerator:
    """
    Generates buy, sell, and take-profit signals for verified tokens
    """
    
    def __init__(self):
        """Initialize the signal generator with default thresholds"""
        logger.info("Initializing signal generator")
        
        # Directory to store generated signals
        self.signals_dir = "signals"
        os.makedirs(self.signals_dir, exist_ok=True)
        
        # Signals history - track tokens we've already signaled
        self.signaled_tokens = set()
        self._load_signal_history()
        
        # API clients will be initialized when needed
        self.price_client = None
    
    def _load_signal_history(self):
        """Load signal history to avoid duplicate signals"""
        try:
            signal_history_file = os.path.join(self.signals_dir, "signal_history.json")
            if os.path.exists(signal_history_file):
                with open(signal_history_file, "r") as f:
                    data = json.load(f)
                    self.signaled_tokens = set(data.get("signaled_tokens", []))
                logger.info(f"Loaded {len(self.signaled_tokens)} signaled tokens from history")
        except Exception as e:
            logger.error(f"Error loading signal history: {e}")
    
    def _save_signal_history(self):
        """Save signal history"""
        try:
            signal_history_file = os.path.join(self.signals_dir, "signal_history.json")
            with open(signal_history_file, "w") as f:
                json.dump({
                    "signaled_tokens": list(self.signaled_tokens),
                    "last_updated": datetime.now().isoformat()
                }, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving signal history: {e}")
    
    async def ensure_price_client(self):
        """Ensure we have an active price API client"""
        # In a real implementation, we would initialize the price API client here
        # For now, we'll simulate it
        await asyncio.sleep(0.1)  # Simulate API client initialization
        return True
    
    def _calculate_confidence_score(self, token: Dict[str, Any]) -> int:
        """
        Calculate confidence score for a token (0-100)
        
        Higher scores indicate higher confidence in the token's potential
        
        Args:
            token: Token data dictionary
            
        Returns:
            Confidence score (0-100)
        """
        # This is where we would implement sophisticated scoring logic
        # based on a combination of factors like:
        # - Market cap (lower is often better for explosive growth potential)
        # - Liquidity (needs enough, but not too much)
        # - Volume trends (sharp increases are good)
        # - Age (newer tokens have more potential)
        # - Social metrics (high engagement is good)
        # - Holder count and distribution
        
        # For now, we'll implement a simplified scoring model
        base_score = 50  # Start with a neutral score
        
        # Market cap scoring (smaller market caps get higher scores)
        market_cap = token.get("market_cap", 1000000)
        if market_cap < 100000:
            base_score += 15  # Very small cap
        elif market_cap < 500000:
            base_score += 10  # Small cap
        elif market_cap < 2000000:
            base_score += 5   # Medium cap
        
        # Age scoring (newer tokens get higher scores)
        age_hours = token.get("age_hours", 48)
        if age_hours < 6:
            base_score += 15  # Very new token
        elif age_hours < 12:
            base_score += 10  # New token
        elif age_hours < 24:
            base_score += 5   # Day-old token
        
        # Volume scoring (higher volume gets higher scores)
        volume = token.get("volume_24h", 0)
        if volume > 1000000:
            base_score += 15  # Very high volume
        elif volume > 500000:
            base_score += 10  # High volume
        elif volume > 100000:
            base_score += 5   # Medium volume
        
        # Social metrics scoring
        social_score = token.get("social_score", 0)
        if social_score > 80:
            base_score += 15  # Excellent social presence
        elif social_score > 60:
            base_score += 10  # Strong social presence
        elif social_score > 40:
            base_score += 5   # Decent social presence
        
        # Cap the score at 100
        return min(100, base_score)
    
    async def _save_signal(self, signal: Dict[str, Any]):
        """Save a signal to file and potentially send it"""
        try:
            # Create a unique filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            token_address = signal.get("token_address", "unknown")
            signal_type = signal.get("type", "unknown")
            filename = f"{signal_type}_{token_address}_{timestamp}.json"
            file_path = os.path.join(self.signals_dir, filename)
            
            # Save signal to file
            with open(file_path, "w") as f:
                json.dump(signal, f, indent=2)
            
            logger.info(f"Saved {signal_type} signal for {token_address} to {file_path}")
            
            # In a real implementation, we would send the signal to a messaging service
            # or other notification channels here
        except Exception as e:
            logger.error(f"Error saving signal: {e}")
    
    async def generate_buy_signal(self, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Generate a buy signal for a token if it meets criteria
        
        Args:
            token: Token data dictionary
            
        Returns:
            Signal dictionary or None if no signal
        """
        token_address = token.get("address")
        
        # Skip tokens we've already signaled
        if token_address in self.signaled_tokens:
            return None
        
        # Calculate confidence score
        confidence_score = self._calculate_confidence_score(token)
        
        # Check if token meets our buy criteria
        if confidence_score >= CONFIDENCE_THRESHOLD:
            # Create buy signal
            signal = {
                "type": "buy",
                "token_address": token_address,
                "token_name": token.get("name", "Unknown"),
                "token_symbol": token.get("symbol", "???"),
                "confidence": confidence_score,
                "market_cap": token.get("market_cap"),
                "price": token.get("price", 0),
                "volume_24h": token.get("volume_24h", 0),
                "liquidity": token.get("liquidity", 0),
                "age_hours": token.get("age_hours", 0),
                "social_score": token.get("social_score", 0),
                "timestamp": datetime.now().isoformat(),
                "reason": f"Passed all criteria with {confidence_score}% confidence"
            }
            
            # Save token to signaled list
            self.signaled_tokens.add(token_address)
            self._save_signal_history()
            
            # Save and return the signal
            await self._save_signal(signal)
            return signal
        
        return None
    
    async def generate_signals(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate signals for a list of tokens
        
        Args:
            tokens: List of token data dictionaries
            
        Returns:
            List of generated signals
        """
        logger.info(f"Generating signals for {len(tokens)} tokens")
        
        # Ensure we have price client
        await self.ensure_price_client()
        
        # Generate signals for each token
        all_signals = []
        
        for token in tokens:
            try:
                # Generate buy signal
                buy_signal = await self.generate_buy_signal(token)
                if buy_signal:
                    all_signals.append(buy_signal)
            except Exception as e:
                logger.error(f"Error generating signal for token {token.get('address')}: {e}")
        
        logger.info(f"Generated {len(all_signals)} signals")
        return all_signals
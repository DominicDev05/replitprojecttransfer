#!/usr/bin/env python3
"""
Signal Generator Module

This module analyzes token metrics and generates buy, sell, and take profit signals
based on configurable criteria and advanced analysis algorithms.

Key features:
1. Comprehensive buy signal generation
2. Smart take profit triggers
3. Advanced sell signal detection
4. Configurable signal thresholds
5. Multi-factor analysis algorithm
"""

import os
import time
import json
import logging
import random
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("signal_generator")

# Constants
DATA_DIR = "data"
SIGNALS_DIR = os.path.join(DATA_DIR, "signals")
HISTORY_FILE = os.path.join(DATA_DIR, "signal_history.json")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(SIGNALS_DIR, exist_ok=True)

# Default signal thresholds
DEFAULT_BUY_CONFIDENCE_THRESHOLD = 70  # Minimum confidence score for buy signals
DEFAULT_TAKE_PROFIT_THRESHOLD = 100  # Default take profit percentage
DEFAULT_SELL_VOLUME_CHANGE_THRESHOLD = -10.0  # Volume change percentage for sell
DEFAULT_SELL_PRICE_CHANGE_THRESHOLD = -0.5  # Price change percentage per minute

class SignalGenerator:
    """
    Generate trading signals based on token metrics and analysis.
    
    Features:
    - Buy signals based on comprehensive token analysis
    - Take profit signals for existing positions
    - Sell signals to exit declining positions
    """
    
    def __init__(self, 
                 buy_confidence_threshold: int = DEFAULT_BUY_CONFIDENCE_THRESHOLD,
                 take_profit_threshold: float = DEFAULT_TAKE_PROFIT_THRESHOLD,
                 sell_volume_change_threshold: float = DEFAULT_SELL_VOLUME_CHANGE_THRESHOLD,
                 sell_price_change_threshold: float = DEFAULT_SELL_PRICE_CHANGE_THRESHOLD):
        """
        Initialize the signal generator.
        
        Args:
            buy_confidence_threshold: Minimum confidence score for buy signals
            take_profit_threshold: Default take profit percentage
            sell_volume_change_threshold: Volume change percentage for sell signals
            sell_price_change_threshold: Price change percentage per minute for sell signals
        """
        self.buy_confidence_threshold = buy_confidence_threshold
        self.take_profit_threshold = take_profit_threshold
        self.sell_volume_change_threshold = sell_volume_change_threshold
        self.sell_price_change_threshold = sell_price_change_threshold
        
        # Load signal history
        self.signal_history = self._load_signal_history()
        
        logger.info(f"Signal generator initialized with thresholds: buy={buy_confidence_threshold}, " +
                    f"take_profit={take_profit_threshold}%, " +
                    f"sell_volume={sell_volume_change_threshold}%, " +
                    f"sell_price={sell_price_change_threshold}%/min")
    
    def _load_signal_history(self) -> Dict[str, Dict[str, Any]]:
        """
        Load signal history from file.
        
        Returns:
            Dictionary with signal history by token address
        """
        try:
            if os.path.exists(HISTORY_FILE):
                with open(HISTORY_FILE, "r") as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"Error loading signal history: {e}")
            return {}
    
    def _save_signal_history(self):
        """Save signal history to file"""
        try:
            with open(HISTORY_FILE, "w") as f:
                json.dump(self.signal_history, f, indent=2)
            logger.info(f"Saved signal history for {len(self.signal_history)} tokens")
        except Exception as e:
            logger.error(f"Error saving signal history: {e}")
    
    def _save_signal(self, signal: Dict[str, Any]):
        """
        Save a signal to a file for processing by the dispatcher.
        
        Args:
            signal: Signal dictionary
        """
        try:
            signal_id = signal.get("signal_id")
            if not signal_id:
                signal_id = f"{int(time.time())}-{random.randint(1000, 9999)}"
                signal["signal_id"] = signal_id
            
            signal_file = os.path.join(SIGNALS_DIR, f"{signal_id}.json")
            with open(signal_file, "w") as f:
                json.dump(signal, f, indent=2)
            
            logger.info(f"Saved {signal.get('signal_type')} signal for {signal.get('token_symbol')} to {signal_file}")
            
        except Exception as e:
            logger.error(f"Error saving signal: {e}")
    
    async def generate_signals(self, tokens: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Generate signals for a list of tokens.
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            Dictionary with signals by type ('buy', 'sell', 'take_profit')
        """
        if not tokens:
            return {"buy": [], "sell": [], "take_profit": []}
        
        logger.info(f"Generating signals for {len(tokens)} tokens")
        
        buy_signals = []
        sell_signals = []
        take_profit_signals = []
        
        # Process each token
        for token in tokens:
            # Check if token already has buy signal in history
            token_address = token.get("address")
            token_history = self.signal_history.get(token_address, {})
            
            if token_history.get("buy_signal_sent"):
                # Token already has buy signal, check for sell or take profit
                if self._should_take_profit(token, token_history):
                    take_profit_signal = self._generate_take_profit_signal(token, token_history)
                    take_profit_signals.append(take_profit_signal)
                    self._save_signal(take_profit_signal)
                    
                    # Update signal history
                    token_history["take_profit_signal_sent"] = True
                    token_history["take_profit_signal_time"] = int(time.time())
                    self.signal_history[token_address] = token_history
                
                elif self._should_sell(token, token_history):
                    sell_signal = self._generate_sell_signal(token, token_history)
                    sell_signals.append(sell_signal)
                    self._save_signal(sell_signal)
                    
                    # Update signal history
                    token_history["sell_signal_sent"] = True
                    token_history["sell_signal_time"] = int(time.time())
                    self.signal_history[token_address] = token_history
            
            else:
                # Check if token qualifies for buy signal
                if self._should_buy(token):
                    buy_signal = self._generate_buy_signal(token)
                    buy_signals.append(buy_signal)
                    self._save_signal(buy_signal)
                    
                    # Update signal history
                    if token_address not in self.signal_history:
                        self.signal_history[token_address] = {}
                    
                    token_history = self.signal_history[token_address]
                    token_history["buy_signal_sent"] = True
                    token_history["buy_signal_time"] = int(time.time())
                    token_history["entry_price"] = token.get("price", 0)
                    self.signal_history[token_address] = token_history
        
        # Save signal history
        self._save_signal_history()
        
        logger.info(f"Generated {len(buy_signals)} buy, {len(sell_signals)} sell, " +
                   f"{len(take_profit_signals)} take profit signals")
        
        return {
            "buy": buy_signals,
            "sell": sell_signals,
            "take_profit": take_profit_signals
        }
    
    def _should_buy(self, token: Dict[str, Any]) -> bool:
        """
        Determine if a token should receive a buy signal.
        
        Args:
            token: Token dictionary
            
        Returns:
            True if token should receive buy signal, False otherwise
        """
        # Calculate confidence score
        confidence_score = self._calculate_buy_confidence(token)
        
        # Check if confidence score exceeds threshold
        return confidence_score >= self.buy_confidence_threshold
    
    def _should_sell(self, token: Dict[str, Any], token_history: Dict[str, Any]) -> bool:
        """
        Determine if a token should receive a sell signal.
        
        Args:
            token: Token dictionary
            token_history: Token signal history
            
        Returns:
            True if token should receive sell signal, False otherwise
        """
        # Skip if take profit signal already sent
        if token_history.get("take_profit_signal_sent"):
            return False
        
        # Skip if sell signal already sent
        if token_history.get("sell_signal_sent"):
            return False
        
        # Check price trend
        price_change_rate = token.get("price_change_per_minute", 0)
        if price_change_rate < self.sell_price_change_threshold:
            return True
        
        # Check volume trend
        volume_change = token.get("volume_change_24h", 0)
        if volume_change < self.sell_volume_change_threshold:
            return True
        
        return False
    
    def _should_take_profit(self, token: Dict[str, Any], token_history: Dict[str, Any]) -> bool:
        """
        Determine if a token should receive a take profit signal.
        
        Args:
            token: Token dictionary
            token_history: Token signal history
            
        Returns:
            True if token should receive take profit signal, False otherwise
        """
        # Skip if take profit or sell signal already sent
        if token_history.get("take_profit_signal_sent") or token_history.get("sell_signal_sent"):
            return False
        
        # Calculate profit percentage
        entry_price = token_history.get("entry_price", 0)
        current_price = token.get("price", 0)
        
        if entry_price <= 0 or current_price <= 0:
            return False
        
        profit_percent = (current_price - entry_price) / entry_price * 100
        
        # Check if profit exceeds threshold
        return profit_percent >= self.take_profit_threshold
    
    def _calculate_buy_confidence(self, token: Dict[str, Any]) -> int:
        """
        Calculate buy confidence score for a token.
        
        Args:
            token: Token dictionary
            
        Returns:
            Confidence score (0-100)
        """
        # Extract metrics from token
        liquidity = token.get("liquidity", 0)
        volume_24h = token.get("volume_24h", 0)
        market_cap = token.get("market_cap", 0)
        age_hours = token.get("age_hours", 0)
        
        # Get social score if available
        social_info = token.get("social_info", {})
        social_score = social_info.get("social_score", 0)
        
        # Get security info if available
        security_info = token.get("security_info", {})
        is_open_source = security_info.get("is_open_source", False)
        is_honeypot = security_info.get("is_honeypot", False)
        owner_percent = security_info.get("owner_percent", 100)
        
        # Start with base confidence
        confidence = 50
        
        # Immediate disqualifiers
        if is_honeypot:
            return 0
        
        # Age factor - newer tokens get higher scores
        if age_hours < 6:
            confidence += 15
        elif age_hours < 12:
            confidence += 10
        elif age_hours < 24:
            confidence += 5
        elif age_hours > 36:
            confidence -= 10
        
        # Liquidity factor
        if liquidity > 200000:
            confidence += 10
        elif liquidity > 100000:
            confidence += 5
        elif liquidity < 20000:
            confidence -= 10
        
        # Volume factor
        if volume_24h > 1000000:
            confidence += 15
        elif volume_24h > 500000:
            confidence += 10
        elif volume_24h > 200000:
            confidence += 5
        elif volume_24h < 50000:
            confidence -= 10
        
        # Market cap factor
        if 200000 <= market_cap <= 2000000:
            confidence += 10  # Sweet spot for new memecoins
        elif market_cap > 5000000:
            confidence -= 5  # Already pumped
        
        # Security factors
        if is_open_source:
            confidence += 10
        else:
            confidence -= 10
        
        if owner_percent < 20:
            confidence += 10
        elif owner_percent > 50:
            confidence -= 15
        
        # Social score factor
        if social_score >= 80:
            confidence += 15
        elif social_score >= 60:
            confidence += 10
        elif social_score >= 40:
            confidence += 5
        
        # Ensure confidence is in range 0-100
        confidence = max(0, min(100, confidence))
        
        return confidence
    
    def _generate_buy_signal(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate buy signal for a token.
        
        Args:
            token: Token dictionary
            
        Returns:
            Buy signal dictionary
        """
        # Calculate confidence score
        confidence_score = self._calculate_buy_confidence(token)
        
        # Extract token data
        token_address = token.get("address", "")
        token_symbol = token.get("symbol", "")
        token_name = token.get("name", "")
        token_price = token.get("price", 0)
        market_cap = token.get("market_cap", 0)
        volume_24h = token.get("volume_24h", 0)
        liquidity = token.get("liquidity", 0)
        age_hours = token.get("age_hours", 0)
        
        # Build reason for signal
        reasons = []
        
        if age_hours < 24:
            reasons.append(f"New token ({age_hours:.1f}h old)")
        
        if confidence_score >= 90:
            reasons.append("Extremely high confidence")
        elif confidence_score >= 80:
            reasons.append("Very high confidence")
        elif confidence_score >= 70:
            reasons.append("High confidence")
        
        social_info = token.get("social_info", {})
        social_score = social_info.get("social_score", 0)
        if social_score >= 70:
            reasons.append("Strong social metrics")
        
        volume_liquidity_ratio = volume_24h / liquidity if liquidity > 0 else 0
        if volume_liquidity_ratio > 3:
            reasons.append("High trading volume relative to liquidity")
        
        security_info = token.get("security_info", {})
        if security_info.get("is_open_source", False):
            reasons.append("Open source contract")
        
        reason = ", ".join(reasons) if reasons else "Meets buy criteria"
        
        # Generate signal
        signal = {
            "signal_id": f"buy-{token_address}-{int(time.time())}",
            "signal_type": "buy",
            "token_address": token_address,
            "token_symbol": token_symbol,
            "token_name": token_name,
            "token_price": token_price,
            "market_cap": market_cap,
            "volume_24h": volume_24h,
            "liquidity": liquidity,
            "age_hours": age_hours,
            "confidence": confidence_score,
            "reason": reason,
            "timestamp": int(time.time()),
            "data": {
                "social_score": social_score,
                "take_profit_target": self.take_profit_threshold,
                "security_info": security_info
            }
        }
        
        return signal
    
    def _generate_sell_signal(self, token: Dict[str, Any], token_history: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate sell signal for a token.
        
        Args:
            token: Token dictionary
            token_history: Token signal history
            
        Returns:
            Sell signal dictionary
        """
        # Extract token data
        token_address = token.get("address", "")
        token_symbol = token.get("symbol", "")
        token_name = token.get("name", "")
        token_price = token.get("price", 0)
        
        # Calculate profit/loss since entry
        entry_price = token_history.get("entry_price", 0)
        if entry_price > 0:
            pnl_percent = (token_price - entry_price) / entry_price * 100
        else:
            pnl_percent = 0
        
        # Build reason for signal
        reasons = []
        
        price_change_rate = token.get("price_change_per_minute", 0)
        if price_change_rate < self.sell_price_change_threshold:
            reasons.append(f"Price dropping {price_change_rate:.2f}% per minute")
        
        volume_change = token.get("volume_change_24h", 0)
        if volume_change < self.sell_volume_change_threshold:
            reasons.append(f"Volume decreased by {abs(volume_change):.1f}%")
        
        if "buy_signal_time" in token_history:
            hold_time_seconds = int(time.time()) - token_history["buy_signal_time"]
            hold_time_hours = hold_time_seconds / 3600
            if hold_time_hours > 24 and pnl_percent < 20:
                reasons.append(f"Limited performance after {hold_time_hours:.1f}h")
        
        reason = ", ".join(reasons) if reasons else "Bearish momentum detected"
        
        # Generate signal
        signal = {
            "signal_id": f"sell-{token_address}-{int(time.time())}",
            "signal_type": "sell",
            "token_address": token_address,
            "token_symbol": token_symbol,
            "token_name": token_name,
            "token_price": token_price,
            "entry_price": entry_price,
            "pnl_percent": pnl_percent,
            "reason": reason,
            "timestamp": int(time.time()),
            "data": {
                "price_change_rate": price_change_rate,
                "volume_change": volume_change,
                "buy_signal_time": token_history.get("buy_signal_time")
            }
        }
        
        return signal
    
    def _generate_take_profit_signal(self, token: Dict[str, Any], token_history: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate take profit signal for a token.
        
        Args:
            token: Token dictionary
            token_history: Token signal history
            
        Returns:
            Take profit signal dictionary
        """
        # Extract token data
        token_address = token.get("address", "")
        token_symbol = token.get("symbol", "")
        token_name = token.get("name", "")
        token_price = token.get("price", 0)
        
        # Calculate profit since entry
        entry_price = token_history.get("entry_price", 0)
        if entry_price > 0:
            profit_percent = (token_price - entry_price) / entry_price * 100
        else:
            profit_percent = 0
        
        # Calculate hold time
        buy_signal_time = token_history.get("buy_signal_time", 0)
        hold_time_seconds = int(time.time()) - buy_signal_time
        hold_time_hours = hold_time_seconds / 3600
        
        # Build reason for signal
        reason = f"Take profit target reached: {profit_percent:.1f}% gain in {hold_time_hours:.1f}h"
        
        # Generate signal
        signal = {
            "signal_id": f"take_profit-{token_address}-{int(time.time())}",
            "signal_type": "take_profit",
            "token_address": token_address,
            "token_symbol": token_symbol,
            "token_name": token_name,
            "token_price": token_price,
            "entry_price": entry_price,
            "profit_percent": profit_percent,
            "hold_time_hours": hold_time_hours,
            "reason": reason,
            "timestamp": int(time.time()),
            "data": {
                "buy_signal_time": buy_signal_time,
                "profit_threshold": self.take_profit_threshold
            }
        }
        
        return signal

# Test function
def test_generator():
    """Test the signal generator"""
    # Create generator
    generator = SignalGenerator()
    
    # Test tokens
    test_tokens = [
        {
            "address": "test_token_1",
            "name": "Test Token 1",
            "symbol": "TEST1",
            "price": 0.01,
            "market_cap": 1000000,
            "volume_24h": 500000,
            "liquidity": 100000,
            "age_hours": 12,
            "social_info": {
                "social_score": 80
            },
            "security_info": {
                "is_open_source": True,
                "is_honeypot": False,
                "owner_percent": 20
            }
        },
        {
            "address": "test_token_2",
            "name": "Test Token 2",
            "symbol": "TEST2",
            "price": 0.005,
            "market_cap": 500000,
            "volume_24h": 100000,
            "liquidity": 50000,
            "age_hours": 24,
            "social_info": {
                "social_score": 60
            },
            "security_info": {
                "is_open_source": False,
                "is_honeypot": False,
                "owner_percent": 40
            }
        }
    ]
    
    # Simulate async call
    import asyncio
    signals = asyncio.run(generator.generate_signals(test_tokens))
    
    # Print results
    print(f"Buy signals: {len(signals['buy'])}")
    for signal in signals['buy']:
        print(f"  {signal['token_symbol']}: {signal['confidence']}% - {signal['reason']}")
    
    print(f"Sell signals: {len(signals['sell'])}")
    for signal in signals['sell']:
        print(f"  {signal['token_symbol']}: {signal['reason']}")
    
    print(f"Take profit signals: {len(signals['take_profit'])}")
    for signal in signals['take_profit']:
        print(f"  {signal['token_symbol']}: {signal['reason']}")

if __name__ == "__main__":
    test_generator()
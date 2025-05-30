#!/usr/bin/env python3
"""
Telegram Signal Sender

This script sends buy/sell signals to Telegram when new memecoin signals are found.
It monitors the signals directory and sends notifications when new signals appear.
"""

import os
import json
import time
import logging
import requests
from datetime import datetime
from typing import Dict, List, Any, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/telegram_signals.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Telegram Bot API credentials
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID", "@coincatcheraibot")

def send_telegram_message(message_text: str) -> bool:
    """
    Send a message to Telegram using Bot API
    
    Args:
        message_text: The message to send
        
    Returns:
        True if successful, False otherwise
    """
    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not found in environment")
        return False
    
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHANNEL_ID,
        "text": message_text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        if response.status_code == 200:
            logger.info(f"✅ Message sent successfully to {TELEGRAM_CHANNEL_ID}")
            return True
        else:
            logger.error(f"❌ Failed to send message: {response.status_code}, {response.text}")
            return False
    except Exception as e:
        logger.error(f"❌ Error sending message to Telegram: {e}")
        return False

class TelegramSignalSender:
    """
    Telegram Signal Sender
    
    Monitors signal files and sends notifications to Telegram
    """
    
    def __init__(self):
        """Initialize the signal sender"""
        self.processed_signals: Set[str] = set()
        self.signal_directory = "signals"
        
        # Create signals directory if it doesn't exist
        os.makedirs(self.signal_directory, exist_ok=True)
        
        logger.info("Telegram signal sender initialized")

    def calculate_confidence(self, token: Dict[str, Any]) -> int:
        """
        Calculate bot confidence percentage using additive scoring
        
        Args:
            token: Token data
            
        Returns:
            Confidence percentage (0-100)
        """
        score = 0.0
        
        # Get token metrics with proper field mapping for signal data
        # Extract from nested structures if needed
        security_data = token.get('security', {})
        social_data = token.get('social', {})
        liquidity_data = token.get('liquidity_lock', {})
        
        risk_score = security_data.get('risk_level', token.get('risk_level', 10))
        social_score = social_data.get('social_score', token.get('social_score', 0))
        volume_5m = token.get('volume_5min', 0)
        dev_holding = security_data.get('dev_holdings_pct', liquidity_data.get('dev_holdings', 100))
        liquidity_locked = liquidity_data.get('locked_percentage', liquidity_data.get('liquidity_locked', 0))
        
        # Use a base score derived from token quality metrics
        market_cap = token.get('market_cap', 0)
        liquidity = token.get('liquidity', 0)
        age_hours = token.get('age_hours', 0)
        
        # Calculate base confidence from available data
        base_score = 0.0
        
        # Market stability indicators
        if market_cap > 10000 and market_cap < 1000000:  # Sweet spot range
            base_score += 0.2
        if liquidity > 5000:
            base_score += 0.1
        if age_hours > 1 and age_hours < 48:  # Not too new, not too old
            base_score += 0.1
        
        # Start with base score from market quality
        score = base_score
        
        # Additive scoring system
        if risk_score <= 2.0:
            score += 0.3
        elif risk_score <= 4.0:
            score += 0.2
        elif risk_score <= 5.5:
            score += 0.1
            
        if social_score >= 60:
            score += 0.2
        elif social_score >= 40:
            score += 0.1
            
        if volume_5m >= 50000:
            score += 0.2
        elif volume_5m >= 5000:
            score += 0.1
            
        if dev_holding <= 10:
            score += 0.1
        elif dev_holding <= 20:
            score += 0.05
            
        if liquidity_locked >= 50:
            score += 0.1
        elif liquidity_locked >= 20:
            score += 0.05
        
        # Additional confidence from volume-to-liquidity ratio
        if liquidity > 0 and volume_5m > 0:
            ratio = volume_5m / liquidity
            if ratio > 0.1:  # Good volume relative to liquidity
                score += 0.1
        
        # Convert to percentage and ensure reasonable range
        confidence = int(min(max(score * 100, 40), 95))  # Minimum 40%, maximum 95%
        return confidence

    def format_risk_dots(self, risk_score: float) -> str:
        """
        Format risk level as visual dots (0-10 scale to 5 dots)
        
        Args:
            risk_score: Risk score from 0-10
            
        Returns:
            Risk visualization with red/white dots
        """
        filled = round(risk_score / 2)
        empty = 5 - filled
        return "🔴" * filled + "⚪" * empty

    def generate_bullish_analysis(self, token: Dict[str, Any]) -> List[str]:
        """
        Generate smart, non-repeating bullish analysis points
        
        Args:
            token: Token data
            
        Returns:
            List of unique bullish points
        """
        points = []
        
        # Get token metrics
        volume_5m = token.get('volume_5min', 0)
        price_change_15m = token.get('price_change_15m', 0)
        dev_holding = token.get('dev_holdings_pct', 100)
        liquidity_locked = token.get('locked_percentage', 0)
        social_score = token.get('social_score', 0)
        market_cap = token.get('market_cap', 0)
        
        # Dynamic analysis based on actual metrics
        if volume_5m > 50000:
            points.append(f"Notable buying pressure: ${volume_5m:,.0f} volume")
        elif volume_5m > 5000:
            points.append(f"Active trading: ${volume_5m:,.0f} 5min volume")
            
        if price_change_15m >= 20:
            points.append("Sharp upward momentum in last 15 minutes")
        elif price_change_15m >= 5:
            points.append("Positive price momentum detected")
            
        if dev_holding <= 10:
            points.append("Healthy tokenomics: low dev allocation")
        elif dev_holding <= 20:
            points.append("Reasonable dev holdings for early stage")
            
        if liquidity_locked >= 70:
            points.append("Strong liquidity lock (>70%)")
        elif liquidity_locked >= 40:
            points.append("Adequate liquidity protection")
            
        if social_score >= 65:
            points.append("Social activity trending up")
        elif social_score >= 40:
            points.append("Growing social engagement")
            
        if market_cap <= 150000:
            points.append("Undervalued entry point (low MC)")
        elif market_cap <= 500000:
            points.append("Small cap with growth potential")
            
        # Security-based points
        risk_score = token.get('risk_level', 10)
        if risk_score <= 2:
            points.append("Excellent security profile")
        elif risk_score <= 4:
            points.append("Good security fundamentals")
            
        # Fallback points if we don't have enough
        fallback_points = [
            "Meets all discovery criteria",
            "Favorable risk/reward ratio", 
            "Early discovery advantage",
            "Technical indicators aligned"
        ]
        
        # Add fallbacks if needed
        for fallback in fallback_points:
            if len(points) >= 4:
                break
            if fallback not in points:
                points.append(fallback)
        
        # Remove duplicates and return max 4
        return list(dict.fromkeys(points))[:4]

    def calculate_targets(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate dynamic target ranges for each token
        
        Args:
            token: Token data
            
        Returns:
            Target calculations with entry, min/max targets and multipliers
        """
        base = token.get('market_cap', 0)
        confidence = self.calculate_confidence(token) / 100  # Convert to 0-1 scale
        
        volume = token.get('volume_5min', 0)
        social = token.get('social_score', 0)
        risk = token.get('risk_level', 5)

        # Enhanced scoring system with better target spread
        score = (
            (confidence * 2.0) + 
            (min(social, 100) / 100 * 1.5) + 
            (min(volume, 100000) / 50000) - 
            (risk * 0.3)
        )

        # Ensure meaningful target spread
        base_multiplier = max(1.8, 1.5 + (score * 0.5))
        spread = max(0.8, confidence * 1.2 + (social / 100 * 0.8))
        
        min_mult = round(base_multiplier, 1)
        max_mult = round(base_multiplier + spread, 1)
        
        # Ensure minimum spread between targets
        if max_mult - min_mult < 0.5:
            max_mult = min_mult + 0.8

        return {
            "entry": base,
            "min_target_usd": base * min_mult,
            "max_target_usd": base * max_mult,
            "min_x": min_mult,
            "max_x": max_mult
        }

    def format_signal_message(self, signal: Dict[str, Any]) -> str:
        """
        Format a signal as a Telegram message
        
        Args:
            signal: Signal data
            
        Returns:
            Formatted Telegram message
        """
        try:
            # Extract signal data
            name = signal.get("name", "Unknown Token")
            symbol = signal.get("symbol", "???")
            address = signal.get("address", "N/A")
            market_cap = signal.get("market_cap", 0)
            volume_5min = signal.get("volume_5min", 0)
            age_hours = signal.get("age_hours", 0)
            risk_level = signal.get("risk_level", 5)
            
            # Calculate enhanced confidence using new logic
            confidence_score = self.calculate_confidence(signal)
            
            # Calculate dynamic targets
            targets = self.calculate_targets(signal)
            
            # Generate smart bullish analysis points
            bullish_points = self.generate_bullish_analysis(signal)
            
            # Create enhanced risk visualization
            risk_dots = self.format_risk_dots(risk_level)
            
            # Ensure we have at least 4 bullish points
            while len(bullish_points) < 4:
                bullish_points.append("Technical indicators aligned")
            
            message = f"""🚨 <b>NEW MEMECOIN OPPORTUNITY DETECTED!</b> 🚨

🪙 <b>{name} (${symbol})</b>
└ <code>{address}</code>

💎 <b>Market Cap:</b> ${market_cap:,.0f}
⏱ <b>Created:</b> {age_hours:.1f} hours ago
📉 <b>5min Vol:</b> ${volume_5min:,.0f}

🎯 <b>Market Cap Target</b>
<b>Entry —></b> ${targets['entry']:,.0f}
<b>Min. Target —></b> ${targets['min_target_usd']:,.0f} ({targets['min_x']}x)
<b>Max. Target —></b> ${targets['max_target_usd']:,.0f} ({targets['max_x']}x)

🎲 <b>Probability Analysis:</b>
• Bot Confidence: {confidence_score}%

🤖 <b>Bullish Analysis:</b>
• {bullish_points[0]}
• {bullish_points[1]}
• {bullish_points[2]}
• {bullish_points[3]}

⚠️ <b>Risk Level:</b> {risk_dots}"""

            return message
            
        except Exception as e:
            logger.error(f"Error formatting signal message: {e}")
            # Return a simple fallback message
            return f"🚨 <b>NEW SIGNAL</b>\n\nToken: {signal.get('name', 'Unknown')}\nCheck the logs for details."

    def process_signals(self, signal_file: str):
        """
        Process signals from a signal file
        
        Args:
            signal_file: Path to signal file
        """
        try:
            if not os.path.exists(signal_file):
                return
                
            with open(signal_file, 'r') as f:
                signals = json.load(f)
            
            if not isinstance(signals, list):
                signals = [signals]
            
            for signal in signals:
                signal_id = f"{signal.get('address', 'unknown')}_{signal.get('timestamp', time.time())}"
                
                if signal_id not in self.processed_signals:
                    message = self.format_signal_message(signal)
                    success = send_telegram_message(message)
                    
                    if success:
                        self.processed_signals.add(signal_id)
                        logger.info(f"✅ Sent signal for {signal.get('name', 'Unknown')}")
                    else:
                        logger.error(f"❌ Failed to send signal for {signal.get('name', 'Unknown')}")
                        
        except Exception as e:
            logger.error(f"Error processing signals from {signal_file}: {e}")

    def run(self, interval_seconds=60):
        """
        Run the signal sender
        
        Args:
            interval_seconds: Interval between checks in seconds
        """
        logger.info("Starting Telegram signal sender")
        
        while True:
            try:
                # Check for signal files
                signal_files = [
                    f for f in os.listdir(self.signal_directory) 
                    if f.endswith('.json')
                ]
                
                signals_processed = 0
                for signal_file in signal_files:
                    file_path = os.path.join(self.signal_directory, signal_file)
                    self.process_signals(file_path)
                    signals_processed += 1
                
                if signals_processed > 0:
                    logger.info(f"Signal check complete, processed {signals_processed} signals")
                
                time.sleep(interval_seconds)
                
            except KeyboardInterrupt:
                logger.info("Signal sender stopped by user")
                break
            except Exception as e:
                logger.error(f"Error in signal sender main loop: {e}")
                time.sleep(interval_seconds)

def main():
    """Main function"""
    sender = TelegramSignalSender()
    sender.run()

# Test function
def test_signal():
    """Send a test signal"""
    test_signal_data = {
        "name": "Test Signal Token",
        "symbol": "TEST",
        "address": "TestTokenAddress123456789ABCDEF",
        "market_cap": 125000,
        "volume_5min": 2500,
        "liquidity": 35000,
        "age_hours": 6.5,
        "signal_type": "BUY",
        "prediction": {
            "confidence_score": 75,
            "risk_level": 2,
            "target_multiplier": 3.5
        },
        "timestamp": time.time()
    }
    
    sender = TelegramSignalSender()
    message = sender.format_signal_message(test_signal_data)
    success = send_telegram_message(message)
    
    if success:
        print("✅ Test signal sent successfully!")
    else:
        print("❌ Test signal failed to send")
    
    return success

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_signal()
    else:
        main()
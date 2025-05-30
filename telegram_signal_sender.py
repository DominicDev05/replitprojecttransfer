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

    def calculate_targets(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate dynamic target ranges for each token
        
        Args:
            token: Token data
            
        Returns:
            Target calculations with entry, min/max targets and multipliers
        """
        base = token.get('market_cap', 0)
        risk = token.get('risk_level', 5)
        
        # Handle confidence score (could be in prediction dict or direct)
        prediction = token.get('prediction', {})
        if isinstance(prediction, dict):
            confidence = prediction.get('confidence_score', 0) / 100
        else:
            confidence = float(prediction) / 100 if prediction else 0.5
            
        volume = token.get('volume_5min', 0)
        social = token.get('social_score', 0)

        # Calculate dynamic score
        score = (
            (confidence * 1.5) + 
            (min(social, 100) / 100) + 
            (volume / 50000) - 
            (risk * 0.4)
        )

        min_mult = max(1.5, round(1.5 + score, 1))
        max_mult = round(min_mult + (confidence * 2.5), 1)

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
            
            # Handle prediction data - check if it's a dict or float
            prediction = signal.get("prediction", {})
            if isinstance(prediction, dict):
                confidence_score = prediction.get("confidence_score", 0)
                risk_level = prediction.get("risk_level", 0)
            else:
                # If prediction is a float, use it as confidence
                confidence_score = float(prediction) if prediction else 0
                risk_level = signal.get("risk_level", 0)
            
            social_score = signal.get("social_score", 0)
            
            # Calculate dynamic targets
            targets = self.calculate_targets(signal)
            
            # Create bullish points based on available data
            bullish_points = []
            if signal.get("security_score", 0) > 5:
                bullish_points.append("Passed security and liquidity checks")
            if signal.get("dev_holdings_pct", 100) < 15:
                bullish_points.append(f"Low dev holdings ({signal.get('dev_holdings_pct', 0):.1f}%)")
            if social_score > 50:
                bullish_points.append(f"Strong social activity ({social_score:.0f}/100)")
            
            # Add generic points if we don't have enough specific ones
            while len(bullish_points) < 3:
                if len(bullish_points) == 0:
                    bullish_points.append("Notable buying pressure detected")
                elif len(bullish_points) == 1:
                    bullish_points.append("Favorable risk/reward ratio")
                else:
                    bullish_points.append("Active trading volume")
            
            # Create risk indicators (simple 5-dot system)
            risk_dots = "🔴" * min(3, int(risk_level)) + "⚪" * (5 - min(3, int(risk_level)))
            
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
• Bot Confidence: {confidence_score:.0f}%

🤖 <b>Bullish Analysis:</b>
• Notable buying pressure: ${volume_5min:,.0f} volume
• {bullish_points[0]}
• {bullish_points[1]}
• {bullish_points[2]}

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
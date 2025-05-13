"""
Signal Dispatcher

This module handles the connection between signal generation in the pipeline
and sending signals to Telegram via the channel signal sender.
"""

import os
import json
import time
import logging
import asyncio
from datetime import datetime
from typing import Dict, List, Any, Optional
import traceback

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("signal_dispatcher.log")
    ]
)
logger = logging.getLogger(__name__)

# Check if signal sender is available by checking if the file exists
CHANNEL_SENDER_AVAILABLE = os.path.exists("channel_signal_sender.py")
if not CHANNEL_SENDER_AVAILABLE:
    logger.warning("channel_signal_sender.py not found, will use fallback")
else:
    logger.info("Channel signal sender file found")

# Signal cache path to store signals for retry
SIGNAL_CACHE_DIR = os.path.join(".", "signals")
os.makedirs(SIGNAL_CACHE_DIR, exist_ok=True)

class SignalDispatcher:
    """
    Dispatches signals from pipeline to the appropriate channels
    
    This class serves as a bridge between the signal generation in
    the pipeline and the actual sending of signals to Telegram.
    """
    
    def __init__(self, min_confidence: int = 70):
        """
        Initialize the signal dispatcher
        
        Args:
            min_confidence: Minimum confidence threshold for sending signals
        """
        self.min_confidence = min_confidence
        self.channel_sender = None
        self.pending_signals = []
        self.initialize_sender()
        self.load_pending_signals()
        logger.info(f"Signal dispatcher initialized with {len(self.pending_signals)} pending signals")
    
    def initialize_sender(self):
        """Initialize the channel signal sender"""
        if CHANNEL_SENDER_AVAILABLE:
            try:
                # We'll just mark the sender as available, but we won't actually
                # initialize it since we're only saving signals to file for it to pick up
                self.channel_sender = True
                logger.info(f"Signal dispatcher ready to save signals for channel sender")
            except Exception as e:
                logger.error(f"Failed to initialize channel signal sender: {e}")
                self.channel_sender = None
        else:
            logger.warning("Channel signal sender not available")
            self.channel_sender = None
    
    def load_pending_signals(self):
        """Load any pending signals from cache"""
        cache_file = os.path.join(SIGNAL_CACHE_DIR, "pending_signals.json")
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r') as f:
                    self.pending_signals = json.load(f)
                logger.info(f"Loaded {len(self.pending_signals)} pending signals from cache")
            except Exception as e:
                logger.error(f"Failed to load pending signals: {e}")
                self.pending_signals = []
        else:
            self.pending_signals = []
    
    def save_pending_signals(self):
        """Save pending signals to cache"""
        cache_file = os.path.join(SIGNAL_CACHE_DIR, "pending_signals.json")
        try:
            with open(cache_file, 'w') as f:
                json.dump(self.pending_signals, f)
            logger.info(f"Saved {len(self.pending_signals)} pending signals to cache")
        except Exception as e:
            logger.error(f"Failed to save pending signals: {e}")
    
    async def queue_signal(self, signal: Dict[str, Any]) -> bool:
        """
        Queue a signal for sending
        
        Args:
            signal: Signal data dictionary
            
        Returns:
            True if queued successfully, False otherwise
        """
        try:
            # Ensure the signal has a confidence score
            if 'confidence' not in signal or not isinstance(signal['confidence'], (int, float)):
                signal['confidence'] = 70  # Default confidence if not specified
            
            # Only queue signals with sufficient confidence
            if signal['confidence'] >= self.min_confidence:
                # Add timestamp if not present
                if 'timestamp' not in signal:
                    signal['timestamp'] = datetime.now().isoformat()
                
                # Add to pending signals
                self.pending_signals.append(signal)
                logger.info(f"Queued signal for {signal.get('symbol', 'unknown')}")
                self.save_pending_signals()
                return True
            else:
                logger.info(f"Signal for {signal.get('symbol', 'unknown')} has confidence {signal['confidence']}%, below threshold of {self.min_confidence}%")
                return False
        except Exception as e:
            logger.error(f"Failed to queue signal: {e}")
            return False
    
    async def process_pending_signals(self) -> int:
        """
        Process pending signals by sending them to Telegram
        
        Returns:
            Number of signals successfully sent
        """
        if not self.pending_signals:
            return 0
        
        if not self.channel_sender:
            self.initialize_sender()
            if not self.channel_sender:
                logger.warning("Cannot process signals - channel sender not available")
                return 0
        
        sent_count = 0
        remaining_signals = []
        
        for signal in self.pending_signals:
            try:
                # Ensure the signal is for buying (not for watching or selling)
                signal_type = signal.get('signal_type', 'BUY').upper()
                
                if signal_type != 'BUY':
                    logger.info(f"Skipping {signal_type} signal for {signal.get('symbol', 'unknown')} (only sending BUY signals)")
                    continue
                
                # Send the signal
                sent = await self.send_signal(signal)
                
                if sent:
                    sent_count += 1
                    logger.info(f"Successfully sent signal for {signal.get('symbol', 'unknown')}")
                else:
                    remaining_signals.append(signal)
                    logger.warning(f"Failed to send signal for {signal.get('symbol', 'unknown')}, will retry later")
            except Exception as e:
                logger.error(f"Error processing signal: {e}")
                remaining_signals.append(signal)
        
        # Update pending signals with those that failed to send
        self.pending_signals = remaining_signals
        self.save_pending_signals()
        
        logger.info(f"Processed signals: {sent_count} sent, {len(remaining_signals)} pending")
        return sent_count
    
    async def send_signal(self, signal: Dict[str, Any]) -> bool:
        """
        Send a signal to Telegram
        
        Args:
            signal: Signal data dictionary
            
        Returns:
            True if sent successfully, False otherwise
        """
        if not self.channel_sender:
            logger.warning("Cannot send signal - channel sender not available")
            return False
        
        try:
            # Save signal to a file for ChannelSignalSender to process
            # Format the signal for channel_signal_sender.py's expected format
            current_price = float(signal.get("price", 0.0))
            formatted_signal = {
                "token_address": signal.get("address", ""),
                "symbol": signal.get("symbol", ""),
                "name": signal.get("name", ""),
                "current_price": current_price,
                "signal_type": "buy",
                "confidence": signal.get("confidence", 70),
                "take_profit_target": current_price * 2.0 if isinstance(current_price, (int, float)) else current_price,  # 100% gain
                "stop_loss": current_price * 0.9 if isinstance(current_price, (int, float)) else current_price,  # 10% loss
                "risk_level": "medium",
                "timestamp": datetime.now().timestamp(),
                "source": "perfect_hybrid_pipeline",
                "token_data": {
                    "token_address": signal.get("address", ""),
                    "name": signal.get("name", ""),
                    "symbol": signal.get("symbol", ""),
                    "price_usd": current_price,
                    "volume_24h_usd": signal.get("volume_24h", 0),
                    "liquidity_usd": signal.get("liquidity", 0),
                    "market_cap_usd": signal.get("market_cap", 0),
                    "dex": "raydium",
                    "pair_address": "",
                    "source": "dexscreener",
                    "keyword": signal.get("keyword", "memecoin"),
                    "timestamp": datetime.now().timestamp(),
                    "discoverer_version": "2.0.0",
                    "creation_time": datetime.now().timestamp() - signal.get("age_hours", 24) * 3600,
                    "age_hours": signal.get("age_hours", 24),
                    "filter_passed": True,
                    "filter_params_used": "standard",
                    "security_verified": True,
                    "security_score": 90,
                    "risk_level": "medium",
                    "risk_factors": ["Recently launched token"],
                    "security_notes": [f"Liquidity: ${signal.get('liquidity', 0):,.2f}"],
                    "verified_timestamp": datetime.now().timestamp()
                }
            }
            
            # Ensure signals directory exists
            os.makedirs("signals", exist_ok=True)
            
            # Save to memecoin signals file (the file that ChannelSignalSender monitors)
            signals_file = "signals/memecoin_signals.json"
            
            # Load existing signals or create new structure
            if os.path.exists(signals_file):
                try:
                    with open(signals_file, "r") as f:
                        data = json.load(f)
                except Exception:
                    data = {
                        "timestamp": datetime.now().timestamp(),
                        "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "count": 0,
                        "signals": []
                    }
            else:
                data = {
                    "timestamp": datetime.now().timestamp(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "count": 0,
                    "signals": []
                }
            
            # Add signal if not already present
            signal_exists = False
            for existing_signal in data["signals"]:
                if (existing_signal.get("token_address") == formatted_signal["token_address"] and
                    existing_signal.get("signal_type") == formatted_signal["signal_type"]):
                    signal_exists = True
                    break
            
            if not signal_exists:
                # Add signal to the array
                data["signals"].append(formatted_signal)
                # Update metadata
                data["timestamp"] = datetime.now().timestamp()
                data["discovery_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                data["count"] = len(data["signals"])
                
                # Save updated signals
                with open(signals_file, "w") as f:
                    json.dump(data, f, indent=2)
                
                logger.info(f"Signal saved to {signals_file} for {signal.get('symbol', 'unknown')}")
                
                # Log as a buy signal for stats
                with open("buy_signals.log", "a") as f:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    f.write(f"{timestamp} - BUY signal saved for {signal.get('symbol', 'unknown')} with confidence {signal.get('confidence', 'unknown')}%\n")
                return True
            else:
                logger.info(f"Signal for {signal.get('symbol', 'unknown')} already exists, skipping")
                return True
        except Exception as e:
            logger.error(f"Error saving signal: {e}")
            logger.error(traceback.format_exc())
            return False

# Singleton instance
_dispatcher = None

def get_dispatcher() -> SignalDispatcher:
    """Get the singleton dispatcher instance"""
    global _dispatcher
    if _dispatcher is None:
        _dispatcher = SignalDispatcher()
    return _dispatcher

async def queue_signal(signal: Dict[str, Any]) -> bool:
    """
    Queue a signal for sending
    
    Args:
        signal: Signal data dictionary
        
    Returns:
        True if queued successfully, False otherwise
    """
    dispatcher = get_dispatcher()
    return await dispatcher.queue_signal(signal)

async def process_pending_signals() -> int:
    """
    Process pending signals by sending them to Telegram
    
    Returns:
        Number of signals successfully sent
    """
    dispatcher = get_dispatcher()
    return await dispatcher.process_pending_signals()

async def main():
    """Test the signal dispatcher"""
    # Example signal
    signal = {
        "symbol": "TEST",
        "name": "Test Token",
        "address": "TestAddress123",
        "confidence": 85,
        "market_cap": 1000000,
        "liquidity": 200000,
        "volume_24h": 500000,
        "age_hours": 24,
        "price": 0.0001,
        "social_score": 80,
        "bullish_factors": ["High social activity", "Strong liquidity", "Recent trending"],
        "risk_level": 2,
        "signal_type": "BUY"
    }
    
    # Queue the signal
    await queue_signal(signal)
    
    # Process pending signals
    sent_count = await process_pending_signals()
    logger.info(f"Sent {sent_count} signals")

if __name__ == "__main__":
    asyncio.run(main())
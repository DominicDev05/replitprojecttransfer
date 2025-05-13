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

# Import the channel signal sender
try:
    from channel_signal_sender import ChannelSignalSender
    CHANNEL_SENDER_AVAILABLE = True
except ImportError:
    logger.warning("ChannelSignalSender import failed, will use fallback")
    CHANNEL_SENDER_AVAILABLE = False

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
                self.channel_sender = ChannelSignalSender()
                logger.info("Channel signal sender initialized")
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
            # Send the signal
            success = await self.channel_sender.send_signal(signal)
            
            if success:
                logger.info(f"Signal sent for {signal.get('symbol', 'unknown')}")
                # Log as a buy signal for stats
                with open("buy_signals.log", "a") as f:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    f.write(f"{timestamp} - BUY signal sent for {signal.get('symbol', 'unknown')} with confidence {signal.get('confidence', 'unknown')}%\n")
                return True
            else:
                logger.warning(f"Failed to send signal for {signal.get('symbol', 'unknown')}")
                return False
        except Exception as e:
            logger.error(f"Error sending signal: {e}")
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
"""
Connect Early Signals to Dispatcher

This script connects the early token signals to the signal dispatch system,
ensuring that early-stage opportunities are properly sent to notification channels.
"""

import os
import sys
import json
import asyncio
import logging
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("connect_early_signals")

# Constants
EARLY_SIGNALS_DIR = "signals/early_stage"
MAIN_SIGNALS_DIR = "signals"

async def connect_to_dispatcher():
    """Connect early signals to the main signal dispatcher."""
    
    # Get early signals
    early_signals = get_early_signals()
    if not early_signals:
        logger.info("No early signals found to dispatch")
        return
    
    logger.info(f"Found {len(early_signals)} early signals to dispatch")
    
    # Create signals directory structure
    buy_signals_dir = os.path.join(MAIN_SIGNALS_DIR, "buy")
    os.makedirs(buy_signals_dir, exist_ok=True)
    
    # Convert early signals to regular buy signals
    dispatched_count = 0
    for signal in early_signals:
        try:
            # Format as buy signal
            signal_data = format_as_buy_signal(signal)
            
            # Create a unique filename based on symbol and timestamp
            timestamp = int(asyncio.get_event_loop().time())
            filename = f"{signal_data['symbol']}_{timestamp}.json"
            target_file = os.path.join(buy_signals_dir, filename)
            
            # Save as a regular buy signal
            with open(target_file, "w") as f:
                json.dump(signal_data, f, indent=2)
            
            logger.info(f"Converted early signal to buy signal: {target_file}")
            dispatched_count += 1
            
            # Mark original as dispatched to avoid duplicate notifications
            mark_as_dispatched(signal["file_path"])
            
        except Exception as e:
            logger.error(f"Error dispatching signal for {signal.get('symbol')}: {e}")
    
    logger.info(f"Successfully processed {dispatched_count} early signals")

def get_early_signals() -> List[Dict[str, Any]]:
    """
    Get all early-stage signals that haven't been dispatched yet.
    
    Returns:
        List of early signal data
    """
    signals = []
    
    os.makedirs(EARLY_SIGNALS_DIR, exist_ok=True)
    
    for filename in os.listdir(EARLY_SIGNALS_DIR):
        if not filename.endswith(".json"):
            continue
            
        file_path = os.path.join(EARLY_SIGNALS_DIR, filename)
        
        # Skip signals that have already been dispatched
        if is_already_dispatched(file_path):
            continue
            
        try:
            with open(file_path, "r") as f:
                signal_data = json.load(f)
                
            # Add file path for reference
            signal_data["file_path"] = file_path
            signals.append(signal_data)
        except Exception as e:
            logger.error(f"Error loading signal from {file_path}: {e}")
    
    return signals

def format_as_buy_signal(signal: Dict[str, Any]) -> Dict[str, Any]:
    """
    Format early signal as a standard buy signal.
    
    Args:
        signal: Early signal data
        
    Returns:
        Formatted buy signal
    """
    return {
        "type": "buy",
        "symbol": signal.get("symbol"),
        "name": signal.get("name"),
        "address": signal.get("address"),
        "market_cap": signal.get("market_cap"),
        "volume_5m": signal.get("volume_5m"),
        "age_hours": signal.get("age_hours"),
        "confidence_score": signal.get("confidence_score", 0),
        "early_stage": True,
        "message": f"🔥 EARLY STAGE BUY SIGNAL: {signal.get('symbol')} 🔥\n\n"
                  f"💰 Market Cap: ${signal.get('market_cap', 0):,.2f}\n"
                  f"📊 Volume (5m): ${signal.get('volume_5m', 0):,.2f}\n"
                  f"⏱️ Age: {signal.get('age_hours', 0):.1f} hours\n"
                  f"✨ Confidence: {signal.get('confidence_score', 0):.1f}%\n\n"
                  f"🔍 {signal.get('name')}\n"
                  f"📝 Address: {signal.get('address')}\n\n"
                  f"This is an early-stage opportunity with high growth potential."
    }

def is_already_dispatched(file_path: str) -> bool:
    """
    Check if signal has already been dispatched.
    
    Args:
        file_path: Path to signal file
        
    Returns:
        True if already dispatched, False otherwise
    """
    dispatch_mark = f"{file_path}.dispatched"
    return os.path.exists(dispatch_mark)

def mark_as_dispatched(file_path: str) -> None:
    """
    Mark signal as dispatched.
    
    Args:
        file_path: Path to signal file
    """
    dispatch_mark = f"{file_path}.dispatched"
    try:
        with open(dispatch_mark, "w") as f:
            f.write(str(json.dumps({"dispatched_at": 
                              str(int(asyncio.get_event_loop().time()))})))
    except Exception as e:
        logger.error(f"Error marking signal as dispatched: {e}")

if __name__ == "__main__":
    asyncio.run(connect_to_dispatcher())
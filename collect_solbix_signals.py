"""
Collect Solbix Signals

This script retrieves Solbix signals from the Telegram channel without requiring 
verification codes (after initial session setup).
"""

import os
import asyncio
import logging
import json
from datetime import datetime
from telethon import TelegramClient, errors
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, TARGET_CHANNEL
from message_parser import parse_signal_message

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Create output directory if it doesn't exist
os.makedirs('data', exist_ok=True)

async def collect_signals(limit=100, save_to_file=True):
    """
    Collect signals from the Solbix channel
    
    Parameters:
    - limit: Number of messages to retrieve (max)
    - save_to_file: Whether to save the results to a file
    
    Returns:
    - List of parsed signals
    """
    # Use persistent session name
    session_name = 'memecoin_signal_bot'
    
    try:
        logger.info(f"Connecting to Telegram with session '{session_name}'")
        client = TelegramClient(session_name, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        async with client:
            if not await client.is_user_authorized():
                logger.error("Not authenticated. Please run telegram_session_setup.py first.")
                return []
            
            logger.info(f"Retrieving up to {limit} messages from {TARGET_CHANNEL}")
            
            try:
                # Get channel entity
                channel = await client.get_entity(TARGET_CHANNEL)
                logger.info(f"Successfully found channel: {getattr(channel, 'title', TARGET_CHANNEL)}")
                
                # Get messages
                messages = await client.get_messages(channel, limit=limit)
                logger.info(f"Retrieved {len(messages)} messages")
                
                # Parse signals
                signals = []
                for msg in messages:
                    if not msg.text:
                        continue
                        
                    try:
                        # Check if message looks like a signal
                        if "🚨" in msg.text or "signal" in msg.text.lower() or "alert" in msg.text.lower():
                            signal_data = parse_signal_message(msg.text)
                            
                            if signal_data:
                                # Add message date
                                signal_data['message_date'] = msg.date.isoformat()
                                signals.append(signal_data)
                                
                    except Exception as e:
                        logger.error(f"Error parsing message: {e}")
                        continue
                
                logger.info(f"Successfully parsed {len(signals)} signals")
                
                # Save to file if requested
                if save_to_file and signals:
                    filename = f"data/solbix_signals_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                    with open(filename, 'w') as f:
                        # Handle datetime serialization
                        json.dump(signals, f, indent=2, default=str)
                    logger.info(f"Saved {len(signals)} signals to {filename}")
                
                return signals
                
            except errors.ChannelPrivateError:
                logger.error(f"Cannot access private channel. Please join {TARGET_CHANNEL} first.")
                return []
            except Exception as e:
                logger.error(f"Error retrieving signals: {e}", exc_info=True)
                return []
    
    except Exception as e:
        logger.error(f"Error connecting to Telegram: {e}", exc_info=True)
        return []

async def main():
    """Main function"""
    signals = await collect_signals(limit=100)
    
    if signals:
        logger.info(f"Successfully collected {len(signals)} signals")
        
        # Print a sample signal
        if len(signals) > 0:
            sample = signals[0]
            logger.info(f"Sample signal: {sample.get('name')} ({sample.get('symbol')}) - Market cap: ${sample.get('market_cap', 0):,.2f}")
    else:
        logger.warning("No signals collected")

if __name__ == "__main__":
    asyncio.run(main())
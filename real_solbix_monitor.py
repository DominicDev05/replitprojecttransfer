"""
Real Solbix Monitor

This script connects to Telegram and monitors the Solbix Signals channel in real-time.
When a new signal is detected, it parses the message, analyzes the token, and
sends appropriate trade signals through our bot.

Uses a combination of Telethon for fetching messages and our custom signal analyzer.
"""

import os
import sys
import time
import asyncio
import logging
import traceback
import json
from datetime import datetime, timedelta
from telethon import TelegramClient, events
from telethon.tl.types import PeerChannel
from telethon.errors import SessionPasswordNeededError
from dotenv import load_dotenv

# Import our modules
from message_parser import parse_signal_message
from simplified_telegram_bot import send_message, send_buy_signal, send_take_profit_signal, send_sell_signal
from enhanced_signal_analyzer import analyze_token_signals
from token_tracker import TokenTracker

# Load environment variables
load_dotenv()

# Get API credentials from environment
API_ID = os.environ.get('TELEGRAM_API_ID')
API_HASH = os.environ.get('TELEGRAM_API_HASH')
CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID') or '7426699378'
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')

# Define the Solbix channel username
SOLBIX_CHANNEL = 'solbix_bot'

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("solbix_monitor.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("solbix_monitor")

# Global configuration
CONFIG = {
    "confidence_threshold": 70,  # Minimum confidence score (%)
    "min_market_cap": 100000,    # Minimum market cap ($)
    "max_market_cap": 11000000,  # Maximum market cap ($)
    "min_social_score": 50,      # Minimum social score
    "max_risk_level": 2,         # Maximum risk level (1-5)
    "min_volume_5min": 10000,    # Minimum 5-minute volume ($)
    "debug_mode": False,         # Print extra debugging info
}

# Token tracker to manage our signals
token_tracker = TokenTracker()

# Store processed message IDs to avoid duplicates
processed_messages = set()

# In-memory database for recent tokens
recent_tokens = []
MAX_RECENT_TOKENS = 500

def load_processed_messages():
    """Load previously processed message IDs from file"""
    try:
        if os.path.exists('processed_messages.json'):
            with open('processed_messages.json', 'r') as f:
                return set(json.load(f))
    except Exception as e:
        logger.error(f"Error loading processed messages: {e}")
    return set()

def save_processed_messages():
    """Save processed message IDs to file"""
    try:
        with open('processed_messages.json', 'w') as f:
            json.dump(list(processed_messages), f)
    except Exception as e:
        logger.error(f"Error saving processed messages: {e}")

async def initialize_telegram_client():
    """Initialize and connect to the Telegram client"""
    try:
        # Create the client without connecting
        client = TelegramClient('solbix_history_analyzer', API_ID, API_HASH)
        
        # Connect to the client
        await client.connect()
        logger.info("Connected to Telegram")
        
        # Check if we're already authorized
        if not await client.is_user_authorized():
            logger.warning("Not authorized. Authentication process required.")
            try:
                # Use the active bot token instead of phone
                await client.start(bot_token=BOT_TOKEN)
                logger.info("Authentication completed successfully using bot token")
            except SessionPasswordNeededError:
                logger.error("Two-factor authentication is enabled but not supported")
                return None
            except Exception as e:
                logger.error(f"Authentication failed: {e}")
                return None
        
        logger.info("Successfully authorized with Telegram")
        return client
    
    except Exception as e:
        logger.error(f"Error initializing Telegram client: {e}")
        logger.error(traceback.format_exc())
        return None

async def get_solbix_entity(client):
    """Get the Solbix channel entity"""
    try:
        # Try to find the Solbix channel
        solbix_entity = await client.get_entity(SOLBIX_CHANNEL)
        logger.info(f"Found Solbix channel: {solbix_entity.title if hasattr(solbix_entity, 'title') else SOLBIX_CHANNEL}")
        return solbix_entity
    except Exception as e:
        logger.error(f"Error finding Solbix channel: {e}")
        return None

async def process_historical_messages(client, solbix_entity, limit=10):
    """Process recent historical messages to catch up"""
    global processed_messages
    
    try:
        logger.info(f"Fetching {limit} most recent messages from Solbix channel")
        messages = await client.get_messages(solbix_entity, limit=limit)
        
        # Process messages in chronological order (oldest first)
        for message in reversed(messages):
            if message.id in processed_messages:
                continue
                
            # Process the message
            if message.text:
                await handle_signal_message(message.id, message.text)
                processed_messages.add(message.id)
        
        save_processed_messages()
        logger.info(f"Processed {len(messages)} historical messages")
    
    except Exception as e:
        logger.error(f"Error processing historical messages: {e}")
        logger.error(traceback.format_exc())

async def setup_message_handler(client, solbix_entity):
    """Set up a handler for new messages"""
    @client.on(events.NewMessage(chats=solbix_entity))
    async def handle_new_message(event):
        """Handle new message event"""
        try:
            message_id = event.message.id
            
            # Skip if already processed
            if message_id in processed_messages:
                return
                
            logger.info(f"Received new message (ID: {message_id})")
            
            if event.message.text:
                await handle_signal_message(message_id, event.message.text)
                processed_messages.add(message_id)
                save_processed_messages()
            
        except Exception as e:
            logger.error(f"Error handling new message: {e}")
            logger.error(traceback.format_exc())
    
    logger.info("Message handler set up successfully")

async def handle_signal_message(message_id, message_text):
    """Process and analyze a signal message"""
    try:
        # Parse the message
        token_data = parse_signal_message(message_text)
        
        if not token_data:
            logger.warning(f"Could not parse message (ID: {message_id})")
            return
            
        # Log the discovered token
        logger.info(f"Parsed token: {token_data.get('symbol')} - {token_data.get('name')} - Market Cap: ${token_data.get('market_cap')}")
        
        # Add to recent tokens
        recent_tokens.append(token_data)
        if len(recent_tokens) > MAX_RECENT_TOKENS:
            recent_tokens.pop(0)
        
        # Apply our filtering criteria
        if meets_criteria(token_data):
            # Analyze the token
            logger.info(f"Token {token_data.get('symbol')} meets criteria, generating buy signal")
            
            # Calculate confidence score
            confidence_score = calculate_confidence_score(token_data)
            token_data['confidence_score'] = confidence_score
            
            # Add to token tracker
            token_address = token_data.get('contract_address')
            if token_address:
                token_tracker.add_token(
                    token_data.get('name', 'Unknown'),
                    token_data.get('symbol', 'UNKNOWN'),
                    token_address,
                    token_data.get('market_cap', 0),
                    confidence_score,
                    social_score=token_data.get('social_score', 50),
                    risk_level=token_data.get('risk_level', 3)
                )
                
                # Send buy signal
                await send_buy_signal(
                    CHAT_ID,
                    token_data.get('symbol', 'UNKNOWN'),
                    token_data.get('name', 'Unknown'),
                    token_data.get('contract_address', 'UNKNOWN'),
                    confidence_score,
                    token_data.get('market_cap', 0)
                )
                
                # Save screenshot if available
                if 'image_url' in token_data and token_data['image_url']:
                    logger.info(f"Token has chart image: {token_data['image_url']}")
                    # Implement image sending here if needed
        else:
            # Log tokens that don't meet criteria
            reasons = get_rejection_reasons(token_data)
            logger.info(f"Token {token_data.get('symbol')} rejected: {', '.join(reasons)}")
    
    except Exception as e:
        logger.error(f"Error processing signal message: {e}")
        logger.error(traceback.format_exc())

def meets_criteria(token_data):
    """Check if a token meets our filtering criteria"""
    
    # Extract key metrics
    market_cap = token_data.get('market_cap', 0)
    vol_5min = token_data.get('volume_5min', 0)
    social_score = token_data.get('social_score', 0)
    risk_level = token_data.get('risk_level', 5)
    top_holder_percentage = token_data.get('top_holder_percentage', 100)
    
    # Apply filtering rules
    if market_cap < CONFIG['min_market_cap']:
        return False
    
    if market_cap > CONFIG['max_market_cap']:
        return False
    
    if vol_5min < CONFIG['min_volume_5min']:
        return False
    
    if social_score < CONFIG['min_social_score']:
        return False
    
    if risk_level > CONFIG['max_risk_level']:
        return False
    
    if top_holder_percentage > 35:  # Top holder should own ≤35%
        return False
    
    return True

def get_rejection_reasons(token_data):
    """Get the reasons why a token was rejected"""
    reasons = []
    
    market_cap = token_data.get('market_cap', 0)
    vol_5min = token_data.get('volume_5min', 0) 
    social_score = token_data.get('social_score', 0)
    risk_level = token_data.get('risk_level', 5)
    top_holder_percentage = token_data.get('top_holder_percentage', 100)
    
    if market_cap < CONFIG['min_market_cap']:
        reasons.append(f"Market cap too low (${market_cap} < ${CONFIG['min_market_cap']})")
    
    if market_cap > CONFIG['max_market_cap']:
        reasons.append(f"Market cap too high (${market_cap} > ${CONFIG['max_market_cap']})")
    
    if vol_5min < CONFIG['min_volume_5min']:
        reasons.append(f"5-min volume too low (${vol_5min} < ${CONFIG['min_volume_5min']})")
    
    if social_score < CONFIG['min_social_score']:
        reasons.append(f"Social score too low ({social_score} < {CONFIG['min_social_score']})")
    
    if risk_level > CONFIG['max_risk_level']:
        reasons.append(f"Risk level too high ({risk_level} > {CONFIG['max_risk_level']})")
    
    if top_holder_percentage > 35:
        reasons.append(f"Top holder percentage too high ({top_holder_percentage}% > 35%)")
    
    return reasons

def calculate_confidence_score(token_data):
    """Calculate a confidence score for the token (0-100)"""
    score = 70  # Base score
    
    # Market cap factors
    market_cap = token_data.get('market_cap', 0)
    if market_cap < 500000:
        score -= 5
    elif market_cap > 5000000:
        score -= 10
    
    # Volume factors
    vol_5min = token_data.get('volume_5min', 0)
    if vol_5min > 50000:
        score += 5
    if vol_5min > 100000:
        score += 5
    
    # Social factors
    social_score = token_data.get('social_score', 0)
    if social_score > 70:
        score += 10
    
    # Risk factors
    risk_level = token_data.get('risk_level', 3)
    if risk_level == 1:
        score += 10
    elif risk_level == 2:
        score += 5
    
    # Age factors - newer tokens get a boost
    age_hours = token_data.get('age_hours', 48)
    if age_hours < 6:
        score += 10
    elif age_hours < 12:
        score += 5
    
    # Cap the score between 0 and 100
    return max(0, min(100, score))

async def check_tracked_tokens():
    """Periodically check the status of tracked tokens"""
    while True:
        try:
            # Get list of tokens we're tracking
            tokens = token_tracker.get_tokens()
            
            for token in tokens:
                # Skip tokens that we've already sent sell signals for
                if token.get('status') == 'sell':
                    continue
                
                # Get the latest token price data
                token_address = token.get('address')
                # TODO: Implement price check with API
                
                # For now, simulate price data (in a real implementation, we'd fetch this from an API)
                current_price = token.get('last_price', 0) * (1 + (0.1 * (hash(token_address) % 3 - 1)))
                current_volume = token.get('last_volume', 10000) * (1 + (0.1 * (hash(token_address) % 3 - 1)))
                
                # Update token data
                token_tracker.update_token_price(token_address, current_price, current_volume)
                
                # Check if we should send a take profit signal
                if token.get('status') == 'buy' and token.get('price_change_pct', 0) >= 100:
                    logger.info(f"Sending TAKE PROFIT signal for {token.get('symbol')} (100% gain reached)")
                    
                    # Send take profit signal
                    await send_take_profit_signal(
                        CHAT_ID,
                        token.get('symbol'),
                        token.get('name'),
                        token.get('address'),
                        token.get('price_change_pct', 0),
                        token.get('market_cap', 0)
                    )
                    
                    # Update token status
                    token_tracker.update_token_status(token_address, 'take_profit')
                
                # Check if we should send a sell signal
                elif (token.get('status') in ['buy', 'take_profit'] and 
                      token.get('price_change_rate', 0) <= -0.5 and
                      token.get('volume_change_pct', 0) <= -10.0):
                    
                    logger.info(f"Sending SELL signal for {token.get('symbol')} (price dropping -0.5%/min with -10% volume)")
                    
                    # Send sell signal
                    await send_sell_signal(
                        CHAT_ID,
                        token.get('symbol'),
                        token.get('name'),
                        token.get('address'),
                        token.get('price_change_pct', 0),
                        token.get('market_cap', 0)
                    )
                    
                    # Update token status
                    token_tracker.update_token_status(token_address, 'sell')
            
            # Wait before next check
            await asyncio.sleep(60)  # Check every minute
            
        except Exception as e:
            logger.error(f"Error checking tracked tokens: {e}")
            logger.error(traceback.format_exc())
            await asyncio.sleep(60)  # Wait before retrying

async def run_monitor():
    """Main function to run the Solbix monitor"""
    global processed_messages
    
    # Load previously processed messages
    processed_messages = load_processed_messages()
    logger.info(f"Loaded {len(processed_messages)} previously processed message IDs")
    
    # Initialize the client
    client = await initialize_telegram_client()
    if not client:
        logger.error("Failed to initialize Telegram client")
        return
    
    try:
        # Get the Solbix channel entity
        solbix_entity = await get_solbix_entity(client)
        if not solbix_entity:
            logger.error("Failed to find Solbix channel")
            await client.disconnect()
            return
        
        # Process recent historical messages
        await process_historical_messages(client, solbix_entity, limit=20)
        
        # Set up handler for new messages
        await setup_message_handler(client, solbix_entity)
        
        # Start token tracking task
        asyncio.create_task(check_tracked_tokens())
        
        # Confirm successful startup
        logger.info("Successfully started Solbix monitor")
        
        # Send confirmation message to user
        await send_message(
            CHAT_ID,
            "🤖 *Memecoin Signal Bot Started*\n\n"
            "I'm now monitoring the Solbix_Bot signal channel in real-time. "
            "You'll receive filtered buy, take profit, and sell signals based on "
            "our enhanced criteria.\n\n"
            "Monitoring with these filters:\n"
            f"- Market cap: ${CONFIG['min_market_cap']:,} to ${CONFIG['max_market_cap']:,}\n"
            f"- 5-min volume: ≥ ${CONFIG['min_volume_5min']:,}\n"
            f"- Social score: ≥ {CONFIG['min_social_score']}\n"
            f"- Risk level: ≤ {CONFIG['max_risk_level']}\n"
            f"- Top holder: ≤ 35%\n\n"
            "This bot should maintain 24/7 uptime with automatic recovery."
        )
        
        # Keep the connection alive
        while True:
            await asyncio.sleep(300)  # 5 minutes
            
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received. Shutting down...")
    except Exception as e:
        logger.error(f"Error in main loop: {e}")
        logger.error(traceback.format_exc())
    finally:
        # Clean up
        save_processed_messages()
        await client.disconnect()
        logger.info("Monitor stopped")

def main():
    """Entry point"""
    try:
        # Run the monitor
        asyncio.run(run_monitor())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received. Exiting...")
    except Exception as e:
        logger.error(f"Critical error: {e}")
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    main()
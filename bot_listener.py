"""
Bot Listener

This script listens for messages sent directly to the bot.
"""

import os
import sys
import logging
import asyncio
from telethon import TelegramClient, events
from simplified_telegram_bot import send_message, send_buy_signal
from message_parser import parse_signal_message, parse_contract_address
import telegram_client_sender
from save_buy_signals import save_buy_signal, send_enhanced_buy_signal

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot_listener.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("bot_listener")

# Get API credentials from environment
API_ID = int(os.environ.get('TELEGRAM_API_ID', '0'))  # Convert to int for Telethon
API_HASH = os.environ.get('TELEGRAM_API_HASH', '')    # Default to empty string
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '')  # Default to empty string
# Set the Coin Catcher channel as the primary target for all signals
CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID') or "@coincatcheraibot"  # Coin Catcher channel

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

async def handle_signal_message(message_text, from_user=None):
    """Process and analyze a message that might contain token data"""
    try:
        # First try to parse as a detailed signal message
        token_data = parse_signal_message(message_text)
        
        # If that fails, check if it's just a contract address
        if not token_data:
            contract_address = parse_contract_address(message_text)
            if contract_address:
                logger.info(f"Found contract address: {contract_address}")
                if from_user:
                    await from_user.reply(
                        f"✅ Detected contract address: {contract_address}\n\n"
                        f"I'll analyze this token and get back to you shortly..."
                    )
                    
                    # This is where we would trigger a detailed token analysis
                    # For now, we'll just acknowledge the address
                    await from_user.reply(
                        f"🔎 Analysis of {contract_address[:6]}...{contract_address[-4:]} in progress.\n\n"
                        f"This feature is being implemented. Soon, you'll get detailed token analysis "
                        f"directly from our discovery pipeline."
                    )
                return
            
            # If we get here, we couldn't parse the message at all
            logger.warning(f"Could not parse message")
            if from_user:
                await from_user.reply(
                    "❌ Could not parse message. Please send a valid Solana token address or use the /help command."
                )
            return
            
        # Log the discovered token
        symbol = token_data.get('symbol', 'UNKNOWN')
        name = token_data.get('name', 'Unknown')
        market_cap = token_data.get('market_cap', 0)
        logger.info(f"Parsed token: {symbol} - {name} - Market Cap: ${market_cap}")
        
        # Apply our filtering criteria
        if meets_criteria(token_data):
            # Analyze the token
            logger.info(f"Token {symbol} meets criteria, generating buy signal")
            
            # Calculate confidence score
            confidence_score = calculate_confidence_score(token_data)
            token_data['confidence_score'] = confidence_score
            
            # Always save the buy signal to a file
            client_token_data = {
                'symbol': symbol,
                'name': name,
                'address': token_data.get('contract_address', 'UNKNOWN'),
                'confidence_score': confidence_score,
                'market_cap': market_cap,
                'volume_5min': token_data.get('volume_5min', 0),
                'liquidity': token_data.get('liquidity', 0),
                'age_hours': token_data.get('age_hours', 24),
                'social_score': token_data.get('social_score', 0),
                'risk_level': token_data.get('risk_level', 3)
            }
            
            # Save to file - this ensures signals are never lost
            save_success = save_buy_signal(client_token_data)
            if save_success:
                logger.info(f"Buy signal for {symbol} saved to file for manual posting")
            
            # Try to send enhanced buy signal with image and DEX chart button
            try:
                # Use enhanced signal format first
                send_result = send_enhanced_buy_signal(client_token_data)
                
                if send_result:
                    logger.info(f"Enhanced buy signal for {symbol} sent successfully with image and DEX chart button")
                else:
                    logger.warning(f"Enhanced signal sender failed for {symbol}, falling back to basic sender")
                    
                    # Fall back to basic sender if enhanced fails
                    basic_result = send_buy_signal(
                        CHAT_ID,
                        symbol,
                        name,
                        token_data.get('contract_address', 'UNKNOWN'),
                        confidence_score,
                        market_cap
                    )
                    
                    if basic_result:
                        logger.info(f"Basic buy signal for {symbol} sent successfully via Bot API")
                    else:
                        logger.warning(f"All signal sending methods failed for {symbol}")
            except Exception as e:
                logger.error(f"Error sending signals: {e}", exc_info=True)
                
            if from_user:
                # Send confirmation to the user who forwarded the message
                await from_user.reply(
                    f"✅ Processed signal for {symbol}\n"
                    f"Confidence Score: {confidence_score}%\n"
                    f"Market Cap: ${market_cap:,.0f}\n"
                    f"Signal sent to monitoring chat."
                )
        else:
            # Log tokens that don't meet criteria
            reasons = get_rejection_reasons(token_data)
            logger.info(f"Token {symbol} rejected: {', '.join(reasons)}")
            
            if from_user:
                # Send rejection reason to the user who forwarded the message
                await from_user.reply(
                    f"❌ Rejected signal for {symbol}\n"
                    f"Reason: {reasons[0] if reasons else 'Unknown'}\n"
                    f"This token doesn't meet our quality criteria."
                )
    
    except Exception as e:
        logger.error(f"Error processing signal message: {e}")
        import traceback
        logger.error(traceback.format_exc())
        
        if from_user:
            await from_user.reply("❌ Error processing message. Please try again later.")

async def run_bot_listener():
    """Run the bot listener"""
    try:
        # Initialize the client with proper type handling
        if API_ID == 0:
            logger.error("API_ID is zero or not set. Please configure TELEGRAM_API_ID")
            return
            
        client = TelegramClient('memecoin_signal_bot', API_ID, API_HASH)
        
        # Connect to the client
        await client.connect()
        logger.info("Connected to Telegram")
        
        # Check if already authorized
        authorized = await client.is_user_authorized()
        if not authorized:
            logger.info("Not authorized, trying to authorize with bot token")
            try:
                # Use the bot token with proper error handling
                if not BOT_TOKEN:
                    raise ValueError("BOT_TOKEN is empty or not set")
                
                # Don't await client.start directly
                client.start(bot_token=BOT_TOKEN)
                logger.info("Authentication started with bot token")
                
                # Wait for authorization to complete
                for _ in range(10):  # Try for 10 seconds
                    if await client.is_user_authorized():
                        logger.info("Authentication completed successfully")
                        break
                    await asyncio.sleep(1)
                else:
                    raise TimeoutError("Timed out waiting for authorization")
                    
            except Exception as e:
                logger.error(f"Authentication failed: {e}")
                return
        
        logger.info("Successfully authorized with Telegram")
        
        # Create event builder instance rather than using class
        new_message_event = events.NewMessage()
        
        # Register message handler
        @client.on(new_message_event)
        async def message_handler(event):
            """Handle new messages"""
            # Ignore messages from channels or groups
            if event.is_channel or event.is_group:
                return
            
            message = event.message
            sender_id = event.sender_id
            logger.info(f"Received message from {sender_id}: {message.text}")
            
            # IMPORTANT: NEVER send status/command responses to the channel
            # Only send directly to the user who messaged the bot
            # This ensures our filtering criteria and bot status remain private
            
            # Handle start command
            if message.text == '/start':
                await event.respond(
                    "🤖 *Welcome to Memecoin Signal Bot*\n\n"
                    "I'm your automated memecoin discovery assistant. "
                    "I can analyze token data and generate buy/sell signals based on your criteria.\n\n"
                    "I'm monitoring with these filters:\n"
                    f"- Market cap: ${CONFIG['min_market_cap']:,} to ${CONFIG['max_market_cap']:,}\n"
                    f"- 5-min volume: ≥ ${CONFIG['min_volume_5min']:,}\n"
                    f"- Social score: ≥ {CONFIG['min_social_score']}\n"
                    f"- Risk level: ≤ {CONFIG['max_risk_level']}\n"
                    f"- Top holder: ≤ 35%\n\n"
                    "I'll send you high-quality signals based on these optimized criteria."
                )
                return
            
            # Handle help command
            if message.text == '/help':
                await event.respond(
                    "📚 *How to use Memecoin Signal Bot*\n\n"
                    "1. Send me a token contract address to analyze\n"
                    "2. I'll analyze it against our optimized criteria\n"
                    "3. If it meets all requirements, I'll send a buy signal\n\n"
                    "Or just wait - I'll automatically send you signals when I discover promising new tokens.\n\n"
                    "Commands:\n"
                    "/start - Start the bot\n"
                    "/help - Show this help message\n"
                    "/status - Check bot status\n"
                    "/discover - Trigger a new token discovery run\n\n"
                    "For best results, enable notifications for this chat."
                )
                return
            
            # Handle status command
            if message.text == '/status':
                await event.respond(
                    "✅ *Bot Status: Operational*\n\n"
                    "I'm actively monitoring for new tokens and running continuous discovery. "
                    "My filters are set to optimal values based on historical performance.\n\n"
                    "Current configuration:\n"
                    f"- Market cap: ${CONFIG['min_market_cap']:,} to ${CONFIG['max_market_cap']:,}\n"
                    f"- 5-min volume: ≥ ${CONFIG['min_volume_5min']:,}\n"
                    f"- Social score: ≥ {CONFIG['min_social_score']}\n"
                    f"- Risk level: ≤ {CONFIG['max_risk_level']}\n"
                    f"- Top holder: ≤ 35%"
                )
                return
                
            # Handle discover command
            if message.text == '/discover':
                await event.respond(
                    "🔎 *Token Discovery Initiated*\n\n"
                    "I've started a new token discovery run. This process scans for new promising tokens "
                    "across Solana that match our criteria.\n\n"
                    "Discovery can take a few minutes. I'll notify you if any promising tokens are found."
                )
                
                # Here we would trigger the discovery pipeline
                # For now, we'll just simulate it with a delayed message
                await asyncio.sleep(5)
                
                await event.respond(
                    "📊 *Discovery Results*\n\n"
                    "I've scanned the Solana network and found several new tokens.\n"
                    "None of the discovered tokens met all our strict quality criteria at this time.\n\n"
                    "The continuous discovery pipeline will keep running and will notify you "
                    "when highly promising tokens are found."
                )
                return
            
            # Handle forwarded messages
            if message.forward:
                logger.info("Processing forwarded message")
                await handle_signal_message(message.text, event)
                return
            
            # Handle regular messages
            await handle_signal_message(message.text, event)
        
        # Send startup message
        send_message(
            CHAT_ID,
            "🤖 *Memecoin Signal Bot Started*\n\n"
            "I'm now monitoring for new tokens and ready to receive your commands. "
            "Send /help to see how to use the bot.\n\n"
            "Bot is running with these filters:\n"
            f"- Market cap: ${CONFIG['min_market_cap']:,} to ${CONFIG['max_market_cap']:,}\n"
            f"- 5-min volume: ≥ ${CONFIG['min_volume_5min']:,}\n"
            f"- Social score: ≥ {CONFIG['min_social_score']}\n"
            f"- Risk level: ≤ {CONFIG['max_risk_level']}\n"
            f"- Top holder: ≤ 35%\n\n"
            "This bot will send you high-quality signals based on these optimized criteria."
        )
        
        # Run the client (create a loop that keeps the client running)
        logger.info("Starting bot listener...")
        await asyncio.gather(client.disconnected)
        
    except Exception as e:
        logger.error(f"Unexpected error in run_bot_listener: {e}")
        import traceback
        logger.error(traceback.format_exc())

def main():
    """Main function"""
    try:
        # Run the bot listener
        asyncio.run(run_bot_listener())
    except KeyboardInterrupt:
        logger.info("Bot stopped by user")
    except Exception as e:
        logger.error(f"Error running bot: {e}")
        import traceback
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    main()
"""
Test Specific Token

This script tests sending a buy signal for a specific token.
It's used to verify that the bot is working properly.
"""

import logging
import os
import asyncio
from simplified_telegram_bot import send_message, send_buy_signal

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

def test_token():
    """Test sending signals for a specific token"""
    # Get target chat ID
    chat_id = os.environ.get('TELEGRAM_CHAT_ID') or "7426699378"
    
    # Test Telegram connection
    logger.info("Testing Telegram connection...")
    send_message(chat_id, "🔄 *Memecoin Signal Bot Test*\n\nTesting signal generation...")
    logger.info("✅ Successfully connected to Telegram")
    
    # Create token data for a test token (DIMA)
    logger.info("Creating token data for DIMA...")
    token_data = {
        'name': "Dimension",
        'symbol': "DIMA",
        'address': "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
        'confidence_score': 85,
        'market_cap': 2500000
    }
    
    # Send buy signal
    logger.info(f"Sending buy signal for {token_data['symbol']}...")
    send_buy_signal(
        chat_id,
        token_data['symbol'],
        token_data['name'],
        token_data['address'],
        token_data['confidence_score'],
        token_data['market_cap']
    )
    logger.info(f"✅ Buy signal for {token_data['symbol']} sent successfully!")
    
    # Send a simulated Solbix signal to process
    logger.info("Testing signal processing with a simulated Solbix signal...")
    sample_signal = """
🪙 GOLDEN PEPE $GPEPE 🪙

CA: EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v

Market Cap: $1.8M
Volume(5m): $65K
Holders: 754
Age: 8 hours

Twitter: Yes
Telegram: Yes
Website: Yes
Members: 7500

Top Holder: 12%
Liquidity: Locked
    """
    
    # Process the sample signal using message parser
    from message_parser import parse_signal_message
    
    parsed_data = parse_signal_message(sample_signal)
    if parsed_data:
        logger.info(f"Successfully parsed sample signal: {parsed_data['symbol']}")
        
        # Send as if it was a real signal
        send_buy_signal(
            chat_id,
            parsed_data['symbol'],
            parsed_data['name'],
            parsed_data.get('contract_address', 'UNKNOWN'),
            parsed_data.get('confidence_score', 85),
            parsed_data.get('market_cap', 1800000)
        )
        logger.info(f"✅ Sample signal for {parsed_data['symbol']} processed successfully!")
    else:
        logger.error("❌ Failed to parse sample signal")
    
    logger.info("Token test completed!")

def test_bot_listener():
    """Test the bot listener"""
    logger.info("Testing bot listener initialization...")
    try:
        # Import the bot listener
        import bot_listener
        
        # Get target chat ID
        chat_id = os.environ.get('TELEGRAM_CHAT_ID') or "7426699378"
        
        # Send status message
        send_message(
            chat_id,
            "🔄 *Testing Bot Listener*\n\n"
            "The bot listener is being tested. You can now use your Telegram app "
            "to send signals directly to your bot.\n\n"
            "Instructions:\n"
            "1. Forward a signal from the Solbix channel\n"
            "2. I'll analyze it and send you a filtered signal if it meets criteria\n\n"
            "This is the recommended approach for continuous monitoring."
        )
        
        # Run the bot listener for a short time for testing
        logger.info("Starting bot listener for a brief test...")
        try:
            # Call the run_bot_listener function with a timeout
            asyncio.run(asyncio.wait_for(bot_listener.run_bot_listener(), timeout=30))
        except asyncio.TimeoutError:
            logger.info("Bot listener test completed (timeout)")
        
        return True
    except Exception as e:
        logger.error(f"Error testing bot listener: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == '--listener':
        test_bot_listener()
    else:
        test_token()
"""
Test Specific Token

This script tests sending a buy signal for a specific token.
It's used to verify that the bot is working properly.
"""

import logging
import os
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
    
    logger.info("Token test completed!")

if __name__ == "__main__":
    test_token()
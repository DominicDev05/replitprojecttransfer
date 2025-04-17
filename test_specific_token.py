"""
Test Specific Token

This script allows testing the bot with a specific token like $DIMA
"""

import os
import json
import logging
import asyncio
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our components
from simplified_telegram_bot import send_buy_signal, test_send_message

def create_dima_token_data():
    """Create data for the DIMA token"""
    return {
        'name': 'Dima',
        'symbol': 'DIMA',
        'address': 'SOLANA4XQxYeL8uXcXWxdjGWXsL27HY4G6Qqp3144ANMe',
        'market_cap': 7500000,  # $7.5M
        'vol_5min': 250000,  # $250K
        'top_holder_pct': 28,
        'liquidity_burned': True,
        'mint_disabled': True,
        'confidence_score': 85.2,
        'social_score': 92.5,
        'risk_level': 2,
        'token_age': '2 days',
        'has_viral_content': True,
        'is_pump_fun': False,
        'is_dex_screener_paid': True,
        'price_correlates_social': True,
        'min_target_mc': 37500000,  # 5x target
        'max_target_mc': 90000000,  # 12x target
        'signal_date': datetime.now().isoformat(),
        'token_id': 1234567  # For deterministic reason selection
    }

async def test_token_signal():
    """Test sending a buy signal for a specific token"""
    # Test Telegram connection
    logger.info("Testing Telegram connection...")
    connection_test = test_send_message()
    
    if not connection_test:
        logger.error("❌ Failed to connect to Telegram. Check your API credentials and internet connection.")
        return False
    
    logger.info("✅ Successfully connected to Telegram")
    
    # Create token data for DIMA
    logger.info("Creating token data for DIMA...")
    token_data = create_dima_token_data()
    
    # Send buy signal
    logger.info("Sending buy signal for DIMA...")
    success = send_buy_signal(token_data)
    
    if success:
        logger.info("✅ Buy signal for DIMA sent successfully!")
    else:
        logger.error("❌ Failed to send buy signal for DIMA")
        return False
    
    logger.info("Token test completed!")
    return True

if __name__ == "__main__":
    # Run the async function
    asyncio.run(test_token_signal())
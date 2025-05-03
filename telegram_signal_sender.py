"""
Telegram Signal Sender

This module provides functions for sending trading signals to Telegram via the bot.
"""

import os
import logging
import asyncio
from datetime import datetime
from typing import Dict, Any

from config import NOTIFICATION_TELEGRAM_ID
from simplified_telegram_bot import send_buy_signal, send_message

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("signals.log")
    ]
)
logger = logging.getLogger("telegram_signals")

async def send_token_buy_signal(token: Dict[str, Any]) -> bool:
    """
    Send a buy signal for a specific token to Telegram.
    
    Parameters:
    - token: Token data dictionary with all required information
    
    Returns:
    - bool: Success status
    """
    try:
        # Check if this is a test token, don't send actual notifications for test tokens
        if token.get("is_test_token") or token.get("address", "").startswith("Test"):
            logger.info(f"Test token detected, skipping Telegram notification: {token.get('name')}")
            return True
            
        # Extract token data
        symbol = token.get("symbol", "UNKNOWN")
        name = token.get("name", "Unknown Token")
        address = token.get("address", "")
        confidence = token.get("confidence_score", 75)
        market_cap = token.get("market_cap", 0)
        volume_5min = token.get("volume_5min", 0)
        liquidity = token.get("liquidity", 0)
        created_hours_ago = token.get("age_hours", 24)
        social_score = token.get("social_score", 0)
        risk_level = token.get("risk_level", 3)
        
        # Check if we have the required telegram ID
        chat_id = NOTIFICATION_TELEGRAM_ID
        if not chat_id:
            logger.error("No Telegram notification ID configured. Cannot send signal.")
            return False
            
        # Send the buy signal using our simplified bot
        logger.info(f"Sending buy signal for {name} ({symbol}) to Telegram")
        
        success = send_buy_signal(
            chat_id=chat_id,
            symbol=symbol,
            name=name,
            address=address,
            confidence=confidence,
            market_cap=market_cap,
            volume_5min=volume_5min,
            liquidity=liquidity,
            created_hours_ago=created_hours_ago,
            social_score=social_score,
            risk_level=risk_level
        )
        
        if success:
            logger.info(f"Buy signal sent successfully for {name}")
            return True
        else:
            logger.error(f"Failed to send buy signal for {name}")
            return False
            
    except Exception as e:
        logger.error(f"Error sending buy signal: {e}", exc_info=True)
        return False

# Simple test function
async def test_signal():
    """Test sending a sample signal"""
    test_token = {
        "symbol": "TEST",
        "name": "Test Token",
        "address": "TestTokenAddress123456789",
        "confidence_score": 85,
        "market_cap": 2500000,
        "volume_5min": 25000,
        "liquidity": 50000,
        "age_hours": 12,
        "social_score": 75,
        "risk_level": 2,
        "is_test_token": True
    }
    
    return await send_token_buy_signal(test_token)

if __name__ == "__main__":
    asyncio.run(test_signal())
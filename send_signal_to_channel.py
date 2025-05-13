#!/usr/bin/env python3
"""
Signal to Channel Sender

This script sends token signals to your Telegram channel.
"""
import os
import json
import logging
import argparse
import asyncio
from telethon import TelegramClient
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

# Telegram API credentials
API_ID = os.environ.get("TELEGRAM_API_ID")
API_HASH = os.environ.get("TELEGRAM_API_HASH")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

# IMPORTANT: Replace this with your channel's username or ID
# Format: Either "@YourChannelName" or the channel ID as a number
CHANNEL = "@your_channel_username"  # ⬅️ REPLACE THIS with your channel

async def format_signal_message(signal):
    """Format signal as a Telegram message"""
    # Signal emoji based on type
    if signal["signal_type"] == "buy":
        signal_emoji = "🚀"
        title = "BUY SIGNAL"
    elif signal["signal_type"] == "sell":
        signal_emoji = "🔴"
        title = "SELL SIGNAL"
    elif signal["signal_type"] == "take_profit":
        signal_emoji = "💰"
        title = "TAKE PROFIT"
    else:
        signal_emoji = "👀"
        title = "WATCH SIGNAL"
    
    # Format risk level with emoji
    risk_level = signal.get("risk_level", "unknown")
    if risk_level == "low":
        risk_emoji = "🟢"
    elif risk_level == "medium":
        risk_emoji = "🟡"
    elif risk_level == "high":
        risk_emoji = "🔴"
    else:
        risk_emoji = "⚪"
        
    # Format message
    message = f"""{signal_emoji} **{title}: {signal['symbol']}** {signal_emoji}

🪙 **{signal['name']}** ({signal['symbol']})
💰 **Price**: ${signal['current_price']:.8f}
✨ **Confidence**: {signal['confidence']}%
{risk_emoji} **Risk Level**: {risk_level.upper()}

📊 **Market Data**:
• Market Cap: ${signal['token_data']['market_cap_usd']:,.0f}
• Liquidity: ${signal['token_data']['liquidity_usd']:,.0f} 
• 24h Volume: ${signal['token_data']['volume_24h_usd']:,.0f}
• Age: {signal['token_data']['age_hours']:.1f} hours

📈 **Trade Parameters**:
• Take Profit Target: ${signal['take_profit_target']:.8f}
• Stop Loss: ${signal['stop_loss']:.8f}

🔍 **Risk Factors**:
{', '.join(signal['token_data']['risk_factors']) if 'risk_factors' in signal['token_data'] and signal['token_data']['risk_factors'] else 'None identified'}

🔗 **Trade Links**:
• [Raydium Swap](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={signal['token_address']})
• [Birdeye Chart](https://birdeye.so/token/{signal['token_address']}?chain=solana)
• [DexScreener](https://dexscreener.com/solana/{signal['token_data'].get('pair_address', signal['token_address'])})

🤖 Discovered by CoinCatcher | DYOR Before Trading
"""
    
    return message

async def send_signal_to_channel(signal_file=None, channel=CHANNEL):
    """Send signal to channel"""
    if not API_ID or not API_HASH or not BOT_TOKEN:
        logger.error("Missing Telegram API credentials. Please set TELEGRAM_API_ID, TELEGRAM_API_HASH, and TELEGRAM_BOT_TOKEN environment variables.")
        return False
    
    if channel == "@your_channel_username":
        logger.error("ERROR: Please update the CHANNEL variable in the script with your channel username or ID")
        logger.error("The channel should be in format '@YourChannelName' or a numeric channel ID")
        return False
        
    try:
        # Create client
        client = TelegramClient('signal_to_channel', int(API_ID), API_HASH)
        
        # Start client
        await client.start(bot_token=BOT_TOKEN)
        logger.info(f"Connected to Telegram API")

        # Either use provided signal file or the MEME token signal
        if signal_file and os.path.exists(signal_file):
            with open(signal_file, 'r') as f:
                data = json.load(f)
                signals = data.get('signals', [])
                
            if not signals:
                logger.warning(f"No signals found in {signal_file}")
                return False
                
            for signal in signals:
                message = await format_signal_message(signal)
                await client.send_message(channel, message, parse_mode='md')
                logger.info(f"Sent {signal['signal_type']} signal for {signal['symbol']} to {channel}")
        else:
            # Use the MEME token as a sample signal
            current_time = datetime.now().timestamp()
            
            # Sample MEME token signal
            sample_signal = {
                "token_address": "A48dYP295qQo8d89nWVXEBwBjJiet9KjEE3LofaRPump",
                "symbol": "MEME",
                "name": "Management & Ecology of Malaysia",
                "current_price": 2.851e-05,
                "signal_type": "buy",
                "confidence": 90,
                "take_profit_target": 5.702e-05,
                "stop_loss": 2.5659e-05,
                "risk_level": "low",
                "timestamp": current_time,
                "token_data": {
                    "token_address": "A48dYP295qQo8d89nWVXEBwBjJiet9KjEE3LofaRPump",
                    "name": "Management & Ecology of Malaysia",
                    "symbol": "MEME",
                    "price_usd": 2.851e-05,
                    "volume_24h_usd": 2803352.95,
                    "liquidity_usd": 41360.62,
                    "market_cap_usd": 285181.0,
                    "dex": "raydium",
                    "pair_address": "D7K4rce1V8eezzWj3Gq7MjfajaWYP8awqyuw7Ygfwb8z",
                    "source": "dexscreener",
                    "keyword": "meme",
                    "creation_time": current_time - 4158.0,  # About 1.15 hours old
                    "age_hours": 1.155,
                    "filter_passed": True,
                    "security_verified": True,
                    "security_score": 95,
                    "risk_factors": [
                        "Very new token (< 6 hours old)"
                    ]
                }
            }
            
            message = await format_signal_message(sample_signal)
            await client.send_message(channel, message, parse_mode='md')
            logger.info(f"Sent sample MEME token signal to {channel}")
            
        # Disconnect
        await client.disconnect()
        return True
        
    except Exception as e:
        logger.error(f"Error sending signal: {str(e)}")
        if "Chat not found" in str(e):
            logger.error(f"Channel {channel} not found. Please check the channel name/ID.")
            logger.error("Make sure the bot is an admin of this channel.")
        return False

async def main():
    parser = argparse.ArgumentParser(description="Send token signals to Telegram channel")
    parser.add_argument("--file", type=str, help="Path to signal file (JSON)")
    parser.add_argument("--channel", type=str, default=CHANNEL, help="Channel username or ID, e.g., @YourChannel")
    args = parser.parse_args()
    
    success = await send_signal_to_channel(args.file, args.channel)
    return 0 if success else 1

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    import sys
    sys.exit(exit_code)
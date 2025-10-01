#!/usr/bin/env python3
"""
Send Telegram Signal Now

SECURITY WARNING: This legacy direct sender bypasses all signal security controls.
Only the unified_sender should be used for new signals.
"""

import os
import json
import asyncio
import logging
import traceback
from telethon import TelegramClient
from datetime import datetime

def debug_trace(tag: str):
    """Trace Telegram send with full stack"""
    stack = "".join(traceback.format_stack(limit=5))
    print(f"\n🚨 TELEGRAM SEND TRACED [{tag}] 🚨\n{stack}\n")

# SECURITY GUARD: Block unauthorized signal sending
if not os.environ.get("FORCE_LEGACY_SENDER") == "1":
    logging.error("🚫 BLOCKED_LEGACY_SENDER: send_telegram_now.py blocked for security")
    logging.error("🔒 All signals must go through unified_sender with SignalSecurityMonitor validation")
    logging.error("💡 Use FORCE_LEGACY_SENDER=1 only for emergency testing")
    
    # Block further execution
    import sys
    sys.exit("🚫 Legacy sender blocked - use unified_sender instead")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Telegram API credentials
API_ID = os.environ.get("TELEGRAM_API_ID")
API_HASH = os.environ.get("TELEGRAM_API_HASH")
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

# Telegram target chat (your Telegram ID)
TARGET_CHAT = 7426699378  # Make sure this is an integer, not a string

async def format_signal_message(signal):
    """Format a signal as a Telegram message"""
    # Signal emoji based on type
    signal_emoji = "🚀" if signal["signal_type"] == "buy" else "👀"
    
    # Format message
    message = f"""
{signal_emoji} **{signal['signal_type'].upper()} Signal: {signal['symbol']}** {signal_emoji}

**Token:** {signal['name']}
**Address:** `{signal['token_address']}`
**Current Price:** ${signal['current_price']}
**Confidence:** {signal['confidence']}%
**Risk Level:** {signal['risk_level']}

**📊 Market Data:**
• Age: {signal['token_data']['age_hours']:.1f} hours
• Volume 24h: ${signal['token_data']['volume_24h_usd']:,.2f}
• Liquidity: ${signal['token_data']['liquidity_usd']:,.2f}
• Market Cap: ${signal['token_data']['market_cap_usd']:,.2f}

**📈 Trading Parameters:**
• Take Profit: ${signal['take_profit_target']}
• Stop Loss: ${signal['stop_loss']}

**🔍 Risk Factors:**
{', '.join(signal['token_data']['risk_factors']) if signal['token_data']['risk_factors'] else 'None identified'}

**🔗 Links:**
• [DexScreener](https://dexscreener.com/solana/{signal['token_data']['pair_address']})
• [Raydium](https://raydium.io/swap/?inputCurrency=sol&outputCurrency={signal['token_address']})

*Signal generated at {datetime.fromtimestamp(signal['timestamp']).strftime('%Y-%m-%d %H:%M:%S')}*
"""
    
    return message

async def main():
    """Main function to send signal to Telegram"""
    # Check if credentials exist
    if not API_ID or not API_HASH or not BOT_TOKEN:
        logger.error("Missing Telegram API credentials")
        return
    
    logger.info("Starting Telegram signal sender")
    
    # Path to signal file
    signal_file = "signals/test_signals.json"
    
    if not os.path.exists(signal_file):
        logger.error(f"Signal file not found: {signal_file}")
        return
    
    try:
        # Load signals
        with open(signal_file, "r") as f:
            data = json.load(f)
        
        if "signals" not in data or not data["signals"]:
            logger.error("No signals found in file")
            return
        
        # Create Telegram client
        client = TelegramClient('bot_test_sender', int(API_ID), API_HASH)
        await client.start(bot_token=BOT_TOKEN)
        
        logger.info("Telegram client started")
        
        # Send each signal
        for signal in data["signals"]:
            # Format message
            message = await format_signal_message(signal)
            
            # >>> TRACE LOGGING: Legacy send path
            token_address = signal.get('token_address', 'UNKNOWN')
            signal_type = signal.get('signal_type', 'UNKNOWN')
            print(f"\n>>> TELEGRAM SEND PATH TRIGGERED: [send_telegram_now.py] [main] token={token_address[:16]}... decision={signal_type}")
            print(f">>> MESSAGE PREVIEW (first 200 chars): {message[:200]}...\n")
            logger.info(f">>> TELEGRAM SEND PATH: [send_telegram_now.py] [main] token={token_address[:16]}... decision={signal_type}")
            
            # Send to Telegram
            debug_trace("send_telegram_now.py/main")
            await client.send_message(TARGET_CHAT, message, parse_mode='md')
            logger.info(f"Sent {signal['signal_type']} signal for {signal['symbol']} to Telegram")
        
        # Disconnect
        await client.disconnect()
        logger.info("Telegram client disconnected")
    except Exception as e:
        logger.error(f"Error: {str(e)}")

if __name__ == "__main__":
    asyncio.run(main())
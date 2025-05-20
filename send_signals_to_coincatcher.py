#!/usr/bin/env python3
"""
Send Signals to Coin Catcher Channel

This script sends all pending signals in the signals directory
to the Coin Catcher Telegram channel.
"""

import os
import json
import logging
import asyncio
import glob
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("signal_sender")

# Load environment variables
load_dotenv()

# Get credentials
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = "-1002560466410"  # Exact ID for Coin Catcher channel

async def send_message_via_bot(text, parse_mode="Markdown"):
    """
    Send a message to Telegram channel using the HTTP API directly
    This is the most reliable method as it doesn't depend on specific libraries
    """
    try:
        import requests
        
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": CHANNEL_ID,
            "text": text,
            "parse_mode": parse_mode,
            "disable_web_page_preview": True
        }
        
        response = requests.post(url, data=payload)
        
        if response.status_code == 200:
            logger.info(f"Message sent successfully via HTTP API")
            return True
        else:
            logger.error(f"Failed to send message: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error sending message via HTTP API: {e}")
        return False

async def format_signal_from_file(file_path):
    """
    Format a signal from a JSON file into a Telegram message
    """
    try:
        # Load the signal data
        with open(file_path, "r") as f:
            signal_data = json.load(f)
        
        # Extract token info
        token = signal_data.get("token", {})
        symbol = token.get("symbol", "UNKNOWN")
        name = token.get("name", "Unknown Token")
        address = token.get("address", "")
        market_cap = token.get("market_cap", 0)
        volume_5m = token.get("volume_5m", 0)
        age_hours = token.get("age_hours", 0)
        
        # Extract security and social info
        security = signal_data.get("security", {})
        social = signal_data.get("social", {})
        
        # Calculate target projections
        min_target_mc = market_cap * 5  # 5x
        max_target_mc = market_cap * 12  # 12x
        
        # Get confidence score
        confidence_score = signal_data.get("confidence_score", 0)
        social_score = social.get("social_score", 0)
        
        # Determine risk level display
        risk_level = security.get("risk_level", "medium")
        if risk_level == "low":
            risk_display = "🔴🔴⚪⚪⚪ (2/5)"
        elif risk_level == "medium":
            risk_display = "🔴🔴🔴⚪⚪ (3/5)"
        else:
            risk_display = "🔴🔴🔴🔴⚪ (4/5)"
        
        # Format the message using the new format
        message = (
            f"🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨\n\n"
            f"🪙 {name} (${symbol})\n"
            f"└`{address}`\n\n"
            f"💎 Market Cap: ${market_cap:,.0f}\n"
            f"🕙 Created: {age_hours:.1f} hours ago\n"
            f"📈 5min Vol: ${volume_5m:,.0f}\n\n"
            f"🎯 *Market Cap Target*\n"
            f"Entry —> ${market_cap:,.0f}\n"
            f"Min. Target —> ${min_target_mc:,.0f} (5x)\n"
            f"Max. Target —> ${max_target_mc:,.0f} (12x)\n\n"
            f"🎲 *Probability Analysis:*\n"
            f"• Bot Confidence: {confidence_score}%\n\n"
            f"🤖 *Bullish Analysis:*\n"
            f"• Social Score: {social_score}%\n\n"
            f"⚠️ Risk Level: {risk_display}\n\n"
            f"🔄 *Take Profit Target:* +100%\n"
            f"🛑 *Stop Loss:* -10% with -0.5%/min rate\n\n"
            f"💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={address})"
        )
        
        return message, symbol
    
    except Exception as e:
        logger.error(f"Error formatting signal from {file_path}: {e}")
        return None, None

async def process_signal_files():
    """
    Process all signal files and send them to the Telegram channel
    """
    # Create signals directory if it doesn't exist
    os.makedirs("signals", exist_ok=True)
    
    # Get all JSON files in the signals directory
    signal_files = glob.glob("signals/*.json")
    logger.info(f"Found {len(signal_files)} signal files")
    
    # Track successfully processed files
    processed_files = []
    
    # Process each file
    for file_path in signal_files:
        # Skip files that are already processed or are special files
        file_name = os.path.basename(file_path)
        if any(skip in file_name for skip in ["processed", "pending", "memecoin_signals"]):
            logger.info(f"Skipping {file_name} (already processed or special file)")
            continue
        
        # Format the signal
        message, symbol = await format_signal_from_file(file_path)
        if not message:
            logger.error(f"Failed to format signal from {file_path}")
            continue
        
        # Send the signal
        logger.info(f"Sending signal for {symbol} from {file_path}")
        success = await send_message_via_bot(message)
        
        if success:
            logger.info(f"Signal for {symbol} sent successfully")
            
            # Mark as processed by renaming
            processed_path = file_path.replace(".json", "_processed.json")
            try:
                os.rename(file_path, processed_path)
                logger.info(f"Renamed {file_path} to {processed_path}")
                processed_files.append(file_path)
            except Exception as e:
                logger.error(f"Error renaming file: {e}")
        else:
            logger.error(f"Failed to send signal for {symbol}")
    
    return len(processed_files)

async def main():
    # Check if we have a bot token
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN environment variable is not set")
        return
    
    logger.info(f"Starting signal sending to Coin Catcher channel {CHANNEL_ID}")
    
    # Process signal files
    processed_count = await process_signal_files()
    
    logger.info(f"Processed {processed_count} signal files")
    
    # Send a summary message about what we processed
    if processed_count > 0:
        summary_message = f"✅ Successfully sent {processed_count} signals to the Coin Catcher channel."
        logger.info(summary_message)
    else:
        logger.info("No new signals to send")

if __name__ == "__main__":
    asyncio.run(main())
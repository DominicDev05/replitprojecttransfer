#!/usr/bin/env python3
"""
🗑️ TELEGRAM SPAM DELETER - FINAL DEFENSE
================================================================

Monitors the Telegram channel and immediately DELETES any messages
matching the old format patterns. This works at the Telegram API level,
so it doesn't matter HOW or FROM WHERE the spam is sent.

This is the nuclear option - catch and destroy spam at the destination.
"""

import os
import asyncio
import logging
import time
from datetime import datetime
import requests

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("telegram_spam_deleter")

# Channel IDs
TRADING_CHANNEL = "-1002949350483"  # Ultimate Pump Club - Spam must be deleted here
BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")

# Spam patterns to delete (case-insensitive)
SPAM_PATTERNS = [
    "📊 conversion rates:",
    "conversion rates",
    "discovery → ai",
    "ai → signals",
    "• discovery → ai:",
    "• ai → signals:",
    "📊 hourly pipeline report",
    "⏰ 2025-",  # Combined with other patterns for safety
]

def is_spam_message(text: str) -> bool:
    """Check if message matches spam patterns"""
    if not text:
        return False
    
    text_lower = text.lower()
    
    # Must contain "conversion rates" OR both "hourly pipeline" + timing patterns
    has_conversion_rates = "conversion rates" in text_lower
    has_hourly_pipeline = "📊 hourly pipeline report" in text_lower or "hourly pipeline report" in text_lower
    has_discovery_ai = "discovery → ai" in text_lower or "• discovery → ai:" in text_lower
    
    # Spam if it has conversion rates or it's an hourly pipeline with discovery metrics
    return has_conversion_rates or (has_hourly_pipeline and has_discovery_ai)

async def get_recent_messages(limit=10):
    """Get recent messages from the trading channel"""
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not found")
        return []
    
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/getUpdates"
    params = {
        "limit": limit,
        "timeout": 1,
        "allowed_updates": ["channel_post"]
    }
    
    try:
        response = requests.get(url, params=params, timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data.get("ok"):
                return data.get("result", [])
        return []
    except Exception as e:
        logger.error(f"Error fetching updates: {e}")
        return []

async def delete_message(message_id: int) -> bool:
    """Delete a specific message from the trading channel"""
    if not BOT_TOKEN:
        return False
    
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/deleteMessage"
    data = {
        "chat_id": TRADING_CHANNEL,
        "message_id": message_id
    }
    
    try:
        response = requests.post(url, json=data, timeout=5)
        if response.status_code == 200 and response.json().get("ok"):
            return True
        else:
            logger.warning(f"Failed to delete message {message_id}: {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error deleting message {message_id}: {e}")
        return False

async def monitor_and_delete_spam():
    """Continuously monitor channel and delete spam messages"""
    logger.info("="*80)
    logger.info("🗑️ TELEGRAM SPAM DELETER ACTIVE")
    logger.info("="*80)
    logger.info(f"✅ Monitoring trading channel: {TRADING_CHANNEL}")
    logger.info("✅ Will immediately delete messages with 'CONVERSION RATES' pattern")
    logger.info("="*80)
    
    seen_message_ids = set()
    last_check = time.time()
    check_interval = 10  # Check every 10 seconds
    
    while True:
        try:
            # Get recent updates
            updates = await get_recent_messages(limit=20)
            
            for update in updates:
                # Only process channel posts (not private messages)
                if "channel_post" not in update:
                    continue
                
                channel_post = update["channel_post"]
                chat_id = str(channel_post.get("chat", {}).get("id", ""))
                message_id = channel_post.get("message_id")
                text = channel_post.get("text", "")
                
                # Only process messages from trading channel
                if chat_id != TRADING_CHANNEL:
                    continue
                
                # Skip if we've already processed this message
                if message_id in seen_message_ids:
                    continue
                
                seen_message_ids.add(message_id)
                
                # Check if it's spam
                if is_spam_message(text):
                    logger.error("="*80)
                    logger.error(f"🚨 SPAM DETECTED at {datetime.now()}")
                    logger.error(f"📍 Channel: {chat_id}")
                    logger.error(f"🆔 Message ID: {message_id}")
                    logger.error(f"📝 Content preview: {text[:150]}...")
                    logger.error("🗑️ DELETING NOW...")
                    
                    # DELETE THE SPAM
                    deleted = await delete_message(message_id)
                    
                    if deleted:
                        logger.error("✅ SPAM DELETED SUCCESSFULLY")
                    else:
                        logger.error("❌ FAILED TO DELETE - Bot may lack delete permissions")
                    
                    logger.error("="*80)
            
            # Clean up old message IDs to prevent memory growth
            current_time = time.time()
            if current_time - last_check > 3600:  # Every hour
                # Keep only last 1000 message IDs
                if len(seen_message_ids) > 1000:
                    seen_message_ids = set(list(seen_message_ids)[-1000:])
                last_check = current_time
            
            # Wait before next check
            await asyncio.sleep(check_interval)
            
        except Exception as e:
            logger.error(f"Error in spam monitor loop: {e}")
            await asyncio.sleep(30)  # Wait longer on error

async def main():
    """Main entry point"""
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not found in environment")
        logger.error("Cannot start spam deleter without bot token")
        return
    
    await monitor_and_delete_spam()

if __name__ == "__main__":
    asyncio.run(main())

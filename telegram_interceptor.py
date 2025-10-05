import requests
import logging
import traceback
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("telegram_interceptor")

# Store original post method
_original_post = requests.post

def intercepted_post(url, *args, **kwargs):
    """Intercept all Telegram API calls"""
    if "api.telegram.org" in url and "sendMessage" in url:
        data = kwargs.get('json', kwargs.get('data', {}))
        chat_id = data.get('chat_id', 'unknown')
        message_text = data.get('text', '')
        
        logger.info(f"\n{'='*80}")
        logger.info(f"🚨 TELEGRAM SEND INTERCEPTED at {datetime.now()}")
        logger.info(f"📍 Channel: {chat_id}")
        logger.info(f"📝 Message (first 300 chars):\n{message_text[:300]}...")
        logger.info(f"\n📋 CALL STACK:")
        
        # Print filtered stack trace
        for line in traceback.format_stack():
            if "/workspace/" in line and "telegram_interceptor" not in line:
                logger.info(line.strip())
        
        logger.info(f"{'='*80}\n")
    
    return _original_post(url, *args, **kwargs)

# Monkey patch requests.post
requests.post = intercepted_post
logger.info("✅ Telegram interceptor installed - will log ALL telegram sends")

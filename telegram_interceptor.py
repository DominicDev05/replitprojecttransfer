import requests
import logging
import traceback
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("telegram_interceptor")

# Store original post method
_original_post = requests.post

# Channel IDs
TRADING_CHANNEL = "-1002949350483"  # Ultimate Pump Club - Buy/TP/Sell ONLY
ADMIN_CHANNEL = "-1002792384211"     # Pump Club Admin - Hourly reports ONLY

def intercepted_post(url, *args, **kwargs):
    """Intercept all Telegram API calls and enforce channel rules"""
    if "api.telegram.org" in url and "sendMessage" in url:
        data = kwargs.get('json', kwargs.get('data', {}))
        chat_id = str(data.get('chat_id', 'unknown'))
        message_text = data.get('text', '')
        
        # SECURITY: Block hourly reports to trading channel (case-insensitive)
        message_lower = message_text.lower()
        is_hourly_report = (
            "hourly pipeline report" in message_lower or
            "conversion rates" in message_lower or
            "token funnel" in message_lower or
            "passed volume:" in message_lower or
            "passed security:" in message_lower or
            "🔍 discovered:" in message_lower
        )
        
        if is_hourly_report and chat_id == TRADING_CHANNEL:
            logger.error(f"\n{'='*80}")
            logger.error(f"🚫 BLOCKED ROGUE HOURLY REPORT at {datetime.now()}")
            logger.error(f"📍 Attempted Channel: {chat_id} (TRADING - BLOCKED)")
            logger.error(f"❌ Hourly reports ONLY allowed to admin channel: {ADMIN_CHANNEL}")
            logger.error(f"📝 Message (first 300 chars):\n{message_text[:300]}...")
            logger.error(f"\n📋 CALL STACK (identify source):")
            
            # Print stack trace to identify rogue source
            for line in traceback.format_stack():
                if "/workspace/" in line:
                    logger.error(line.strip())
            
            logger.error(f"{'='*80}\n")
            
            # Return proper fake response to prevent errors in caller
            class FakeResponse:
                status_code = 200
                ok = True
                text = '{"ok": true, "result": {"message_id": 0}}'
                
                def json(self):
                    return {"ok": True, "result": {"message_id": 0}}
                
                def raise_for_status(self):
                    pass
            
            return FakeResponse()
        
        # Log legitimate sends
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

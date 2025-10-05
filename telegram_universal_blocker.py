#!/usr/bin/env python3
"""
🚫 TELEGRAM UNIVERSAL BLOCKER - NUCLEAR OPTION
================================================================

Blocks ALL Telegram messages matching old format patterns, regardless of:
- Which library sends them (requests, python-telegram-bot, urllib, etc.)
- Which source file they come from
- What method they use

This is a CONTENT-BASED blocker that stops spam at multiple levels.
"""

import os
import sys
import logging
import traceback
import json
from datetime import datetime

# Configure logging immediately
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("telegram_universal_blocker")

# Channel IDs
TRADING_CHANNEL = "-1002949350483"  # Ultimate Pump Club - Buy/TP/Sell ONLY
ADMIN_CHANNEL = "-1002792384211"     # Pump Club Admin - Hourly reports ONLY

# OLD FORMAT PATTERNS TO BLOCK (case-insensitive)
BLOCKED_PATTERNS = [
    "conversion rates",
    "discovery → ai",
    "ai → signals",
    "📊 conversion rates:",
    "• discovery → ai:",
    "• ai → signals:"
]

def is_blocked_content(text: str) -> bool:
    """Check if message content matches blocked patterns"""
    if not text:
        return False
    
    text_lower = text.lower()
    for pattern in BLOCKED_PATTERNS:
        if pattern.lower() in text_lower:
            return True
    return False

def should_block_message(chat_id: str, text: str) -> bool:
    """Determine if a message should be blocked"""
    # Block old format reports to TRADING channel
    if str(chat_id) == TRADING_CHANNEL and is_blocked_content(text):
        return True
    
    # Block old format reports to ANY channel (spam prevention)
    if is_blocked_content(text):
        logger.warning(f"⚠️ Blocking old format report to channel {chat_id}")
        return True
    
    return False

# ============= PATCH LAYER 1: requests.post =============
try:
    import requests
    _original_requests_post = requests.post
    
    def _blocked_requests_post(*args, **kwargs):
        """Intercept requests.post and block spam"""
        url = args[0] if args else kwargs.get('url', '')
        
        if 'api.telegram.org' in str(url) and 'sendMessage' in str(url):
            data = kwargs.get('json', kwargs.get('data', {}))
            chat_id = str(data.get('chat_id', ''))
            text = data.get('text', '')
            
            if should_block_message(chat_id, text):
                logger.error(f"\n{'='*80}")
                logger.error(f"🚫 BLOCKED OLD FORMAT REPORT at {datetime.now()}")
                logger.error(f"📍 Target Channel: {chat_id}")
                logger.error(f"📝 Blocked content (first 200 chars):\n{text[:200]}...")
                logger.error(f"\n📋 SOURCE TRACE:")
                for line in traceback.format_stack():
                    if "/workspace/" in line:
                        logger.error(line.strip())
                logger.error(f"{'='*80}\n")
                
                # Return fake success
                class FakeResponse:
                    status_code = 200
                    ok = True
                    text = '{"ok": true, "result": {"message_id": 0}}'
                    def json(self):
                        return {"ok": True, "result": {"message_id": 0}}
                    def raise_for_status(self):
                        pass
                
                return FakeResponse()
        
        return _original_requests_post(*args, **kwargs)
    
    requests.post = _blocked_requests_post
    logger.info("✅ Layer 1: requests.post patched")
except Exception as e:
    logger.error(f"Failed to patch requests.post: {e}")

# ============= PATCH LAYER 2: urllib.request =============
try:
    import urllib.request
    _original_urlopen = urllib.request.urlopen
    
    def _blocked_urlopen(url, data=None, *args, **kwargs):
        """Intercept urllib.request.urlopen and block spam"""
        url_str = str(url) if hasattr(url, '__str__') else ''
        
        if 'api.telegram.org' in url_str and 'sendMessage' in url_str:
            # Try to decode data if present
            try:
                if data:
                    import urllib.parse
                    decoded_data = urllib.parse.parse_qs(data.decode() if isinstance(data, bytes) else data)
                    chat_id = decoded_data.get('chat_id', [''])[0]
                    text = decoded_data.get('text', [''])[0]
                    
                    if should_block_message(chat_id, text):
                        logger.error(f"🚫 BLOCKED via urllib at {datetime.now()}: {text[:100]}...")
                        
                        # Return fake response
                        import io
                        fake_response = io.BytesIO(b'{"ok": true, "result": {"message_id": 0}}')
                        return fake_response
            except Exception as e:
                logger.debug(f"urllib decode error: {e}")
        
        return _original_urlopen(url, data, *args, **kwargs)
    
    urllib.request.urlopen = _blocked_urlopen
    logger.info("✅ Layer 2: urllib.request.urlopen patched")
except Exception as e:
    logger.error(f"Failed to patch urllib: {e}")

# ============= PATCH LAYER 3: http.client =============
try:
    import http.client
    _original_request = http.client.HTTPConnection.request
    
    def _blocked_http_request(self, method, url, body=None, headers=None, *args, **kwargs):
        """Intercept http.client requests and block spam"""
        if 'api.telegram.org' in str(self.host) and 'sendMessage' in str(url):
            try:
                if body:
                    # Try to parse body
                    if isinstance(body, str):
                        body_str = body
                    elif isinstance(body, bytes):
                        body_str = body.decode('utf-8', errors='ignore')
                    else:
                        body_str = str(body)
                    
                    # Check if it contains blocked patterns
                    if any(pattern.lower() in body_str.lower() for pattern in BLOCKED_PATTERNS):
                        logger.error(f"🚫 BLOCKED via http.client at {datetime.now()}")
                        logger.error(f"Body preview: {body_str[:150]}...")
                        # Don't make the request
                        return
            except Exception as e:
                logger.debug(f"http.client parse error: {e}")
        
        return _original_request(self, method, url, body, headers, *args, **kwargs)
    
    http.client.HTTPConnection.request = _blocked_http_request
    logger.info("✅ Layer 3: http.client patched")
except Exception as e:
    logger.error(f"Failed to patch http.client: {e}")

# ============= PATCH LAYER 4: python-telegram-bot =============
try:
    # Try to patch python-telegram-bot if installed
    import telegram
    from telegram import Bot
    
    _original_send_message = Bot.send_message
    
    async def _blocked_send_message(self, chat_id, text, *args, **kwargs):
        """Intercept python-telegram-bot and block spam"""
        if should_block_message(str(chat_id), str(text)):
            logger.error(f"🚫 BLOCKED via python-telegram-bot at {datetime.now()}")
            logger.error(f"📍 Channel: {chat_id}")
            logger.error(f"📝 Text preview: {text[:150]}...")
            
            # Return fake message object
            class FakeMessage:
                message_id = 0
                chat_id = chat_id
                text = ""
            
            return FakeMessage()
        
        return await _original_send_message(self, chat_id, text, *args, **kwargs)
    
    Bot.send_message = _blocked_send_message
    logger.info("✅ Layer 4: python-telegram-bot patched")
except ImportError:
    logger.info("⏭️ python-telegram-bot not installed, skipping")
except Exception as e:
    logger.error(f"Failed to patch python-telegram-bot: {e}")

print("="*80)
print("🚫 TELEGRAM UNIVERSAL BLOCKER ACTIVE")
print("="*80)
print("✅ Blocking old format reports with 'CONVERSION RATES' across ALL libraries")
print(f"✅ Trading channel ({TRADING_CHANNEL}) protected from spam")
print("="*80)

logger.info("="*80)
logger.info("🚫 TELEGRAM UNIVERSAL BLOCKER ACTIVE")
logger.info("="*80)
logger.info("✅ Blocking old format reports with 'CONVERSION RATES' across ALL libraries")
logger.info(f"✅ Trading channel ({TRADING_CHANNEL}) protected from spam")
logger.info("="*80)

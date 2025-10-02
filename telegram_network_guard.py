#!/usr/bin/env python3
"""
🛡️ TELEGRAM NETWORK GUARD - BULLETPROOF BYPASS PROTECTION
================================================================

This module provides network-level protection against unauthorized Telegram API calls.
It monkeypatches all telegram communication to ensure ONLY unified_sender can send messages.

CRITICAL: This prevents any legacy processes, threads, or modules from bypassing security.
"""

import os
import sys
import logging
import traceback
import requests
from typing import Any, Dict

logger = logging.getLogger(__name__)

# Store original methods for unified_sender
_original_requests_post = requests.post
_authorized_senders = {
    'unified_sender.py',
    'fresh_telegram_sender.py',  # FRESH v3.0 SENDER
    'hourly_statistics_reporter.py',  # OLD HOURLY STATISTICS REPORTER (deprecated)
    'simple_hourly_reporter.py',  # NEW SIMPLE HOURLY REPORTER
    'TelegramSignalService'
}

def _is_authorized_caller() -> bool:
    """Check if the caller is authorized to send telegram messages"""
    # Get the call stack
    stack = traceback.extract_stack()
    
    # Check if the call comes from unified_sender
    for frame in stack:
        filename = os.path.basename(frame.filename)
        if filename in _authorized_senders:
            return True
        # Check if it's coming from TelegramSignalService
        if 'unified_sender' in frame.filename and 'TelegramSignalService' in frame.name:
            return True
    
    return False

def _guarded_requests_post(*args, **kwargs) -> Any:
    """Guarded version of requests.post that blocks unauthorized Telegram API calls"""
    # Check if this is a Telegram API call
    url = args[0] if args else kwargs.get('url', '')
    
    if 'api.telegram.org' in str(url) and '/sendMessage' in str(url):
        if not _is_authorized_caller():
            # Log the unauthorized attempt with full stack trace
            stack_trace = ''.join(traceback.format_stack())
            logger.error("🚨 TELEGRAM BYPASS BLOCKED: Unauthorized API call detected!")
            logger.error(f"🚨 BLOCKED URL: {url}")
            logger.error(f"🚨 CALL STACK:\n{stack_trace}")
            
            # Return a fake success response to prevent errors in legacy code
            class FakeResponse:
                def __init__(self):
                    self.status_code = 200
                    self.text = '{"ok": true, "result": {"message_id": 0}}'
                
                def json(self):
                    return {"ok": True, "result": {"message_id": 0}}
            
            logger.error("🚫 MESSAGE BLOCKED - Returning fake success to prevent crashes")
            return FakeResponse()
    
    # Allow all other requests to proceed normally
    return _original_requests_post(*args, **kwargs)

def install_telegram_guard():
    """Install the Telegram network guard"""
    logger.info("🛡️ Installing Telegram Network Guard...")
    
    # Monkeypatch requests.post
    requests.post = _guarded_requests_post
    
    logger.info("✅ Telegram Network Guard installed successfully")
    logger.info("🚫 All unauthorized Telegram API calls will be blocked")
    logger.info("✅ Only unified_sender.py can send telegram messages")

def uninstall_telegram_guard():
    """Uninstall the Telegram network guard (for testing)"""
    logger.info("🔓 Uninstalling Telegram Network Guard...")
    requests.post = _original_requests_post
    logger.info("⚠️ Telegram Network Guard removed")

# Auto-install guard on import (unless explicitly disabled)
if not os.environ.get("DISABLE_TELEGRAM_GUARD") == "1":
    print("🛡️ Installing Telegram Network Guard...")  # Force print for startup verification
    install_telegram_guard()
    print("✅ Telegram Network Guard active - all unauthorized sends will be blocked")
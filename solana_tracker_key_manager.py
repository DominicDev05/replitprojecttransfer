#!/usr/bin/env python3
"""
Solana Tracker API Key Manager with Automatic Fallback

This module manages API keys for Solana Tracker API with automatic fallback
when the primary key runs out of credits (403 error).
"""

import os
import time
import logging
from typing import Optional, Dict, Any
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("solana_tracker_key_manager")


class SolanaTrackerKeyManager:
    """
    Manages Solana Tracker API keys with automatic fallback on credit exhaustion.
    
    Usage:
        key_manager = SolanaTrackerKeyManager()
        api_key = key_manager.get_active_key()
        
        # If request fails with 403:
        key_manager.report_key_failure(403, "Insufficient credits")
        api_key = key_manager.get_active_key()  # Returns backup key
    """
    
    _instance = None
    
    def __new__(cls):
        """Singleton pattern to ensure all modules use the same key state"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self):
        """Initialize the key manager"""
        if self._initialized:
            return
            
        self.primary_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        self.backup_key = os.environ.get("SOLANA_TRACKER_API_KEY_BACKUP")
        
        if not self.primary_key:
            raise ValueError("CRITICAL: SOLANA_TRACKER_API_KEY environment variable must be set")
        
        self._active_key = "primary"
        self._primary_exhausted = False
        self._backup_exhausted = False
        self._primary_exhausted_time: Optional[datetime] = None
        self._backup_exhausted_time: Optional[datetime] = None
        self._failure_count = 0
        self._last_switch_time: Optional[datetime] = None
        
        self._initialized = True
        
        backup_status = "available" if self.backup_key else "NOT CONFIGURED"
        logger.info(f"🔑 Solana Tracker Key Manager initialized - Primary: active, Backup: {backup_status}")
    
    def get_active_key(self) -> str:
        """
        Get the currently active API key.
        
        Returns:
            The active API key string
            
        Raises:
            ValueError: If all keys are exhausted
        """
        # Check if all keys are exhausted
        backup_available = self.backup_key and not self._backup_exhausted
        
        if self._primary_exhausted and not backup_available:
            raise ValueError("CRITICAL: All Solana Tracker API keys are exhausted! Please add more credits.")
        
        if self._primary_exhausted and self._backup_exhausted:
            raise ValueError("CRITICAL: All Solana Tracker API keys are exhausted! Please add more credits.")
        
        # Return the appropriate key
        if not self._primary_exhausted:
            return self.primary_key
        elif backup_available:
            return self.backup_key
        
        # Fallback - should not reach here
        raise ValueError("CRITICAL: No valid API keys available!")
    
    def get_headers(self) -> Dict[str, str]:
        """
        Get HTTP headers with the active API key.
        
        Returns:
            Dictionary with x-api-key and Accept headers
        """
        return {
            "x-api-key": self.get_active_key(),
            "Accept": "application/json"
        }
    
    def report_key_failure(self, status_code: int, error_message: str = "") -> bool:
        """
        Report an API key failure. Switches to backup if 403 (insufficient credits).
        
        Args:
            status_code: HTTP status code from the failed request
            error_message: Error message from the API response
            
        Returns:
            True if switched to a new key, False if no fallback available
        """
        self._failure_count += 1
        
        is_credit_exhausted = (
            status_code == 403 and 
            ("insufficient credits" in error_message.lower() or 
             "credit" in error_message.lower())
        )
        
        if not is_credit_exhausted:
            logger.warning(f"⚠️ Solana Tracker API error {status_code}: {error_message}")
            return False
        
        current_key = self._active_key
        now = datetime.now()
        
        if current_key == "primary":
            self._primary_exhausted = True
            self._primary_exhausted_time = now
            
            if self.backup_key and not self._backup_exhausted:
                self._active_key = "backup"
                self._last_switch_time = now
                logger.warning(f"🔄 API KEY FALLBACK: Primary key exhausted, switching to BACKUP key")
                logger.info(f"   Primary exhausted at: {now.strftime('%Y-%m-%d %H:%M:%S')}")
                return True
            else:
                logger.error("❌ PRIMARY KEY EXHAUSTED - No backup key available!")
                return False
                
        elif current_key == "backup":
            self._backup_exhausted = True
            self._backup_exhausted_time = now
            logger.error("❌ BACKUP KEY EXHAUSTED - All API keys are exhausted!")
            logger.error("   Please add more credits to continue token discovery.")
            return False
        
        return False
    
    def get_status(self) -> Dict[str, Any]:
        """
        Get the current status of all API keys.
        
        Returns:
            Dictionary with key status information
        """
        return {
            "active_key": self._active_key,
            "primary_available": not self._primary_exhausted,
            "backup_available": self.backup_key is not None and not self._backup_exhausted,
            "backup_configured": self.backup_key is not None,
            "primary_exhausted_time": self._primary_exhausted_time.isoformat() if self._primary_exhausted_time else None,
            "backup_exhausted_time": self._backup_exhausted_time.isoformat() if self._backup_exhausted_time else None,
            "total_failures": self._failure_count,
            "last_switch_time": self._last_switch_time.isoformat() if self._last_switch_time else None
        }
    
    def reset_key(self, key_type: str = "all"):
        """
        Reset key exhaustion status (e.g., after adding credits).
        
        Args:
            key_type: "primary", "backup", or "all"
        """
        if key_type in ("primary", "all"):
            self._primary_exhausted = False
            self._primary_exhausted_time = None
            logger.info("🔄 Primary key reset - now available")
            
        if key_type in ("backup", "all"):
            self._backup_exhausted = False
            self._backup_exhausted_time = None
            logger.info("🔄 Backup key reset - now available")
            
        if key_type == "all":
            self._active_key = "primary"
            self._failure_count = 0
            logger.info("🔄 All keys reset - switched back to primary")


# Global singleton instance
_key_manager: Optional[SolanaTrackerKeyManager] = None

def get_key_manager() -> SolanaTrackerKeyManager:
    """
    Get the global key manager instance.
    
    Returns:
        The singleton SolanaTrackerKeyManager instance
    """
    global _key_manager
    if _key_manager is None:
        _key_manager = SolanaTrackerKeyManager()
    return _key_manager

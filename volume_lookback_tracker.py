#!/usr/bin/env python3
"""
Volume Lookback Tracker

This module tracks the highest 5-minute volume for tokens over a lookback window.
It helps capture tokens with high trading activity even when they temporarily
dip below volume thresholds.
"""

import os
import json
import time
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta
import logging

# Configure logging
logger = logging.getLogger("volume_tracker")

class VolumeLookbackTracker:
    """
    Tracks highest volume figures for tokens over a lookback window.
    Helps identify high-potential tokens even during temporary volume lulls.
    """
    
    def __init__(self, 
                 lookback_hours: int = 1, 
                 cache_file: str = "data/volume_lookback_cache.json"):
        """
        Initialize the volume lookback tracker.
        
        Args:
            lookback_hours: Number of hours to look back for highest volume
            cache_file: Path to cache file
        """
        self.lookback_hours = lookback_hours
        self.cache_file = cache_file
        self.volume_cache = {}  # token_address -> {'timestamp': ..., 'volume_5m': ...}
        
        # Ensure data directory exists
        os.makedirs(os.path.dirname(cache_file), exist_ok=True)
        
        # Load cache if exists
        self._load_cache()
    
    def _load_cache(self) -> None:
        """Load the volume cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r') as f:
                    self.volume_cache = json.load(f)
                logger.info(f"Loaded volume lookback cache with {len(self.volume_cache)} tokens")
        except Exception as e:
            logger.error(f"Error loading volume lookback cache: {e}")
            self.volume_cache = {}
    
    def _save_cache(self) -> None:
        """Save the volume cache to file"""
        try:
            with open(self.cache_file, 'w') as f:
                json.dump(self.volume_cache, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving volume lookback cache: {e}")
    
    def update_token_volume(self, token_address: str, current_volume_5m: float) -> None:
        """
        Update the volume for a token if the current volume is higher.
        
        Args:
            token_address: Token address
            current_volume_5m: Current 5-minute volume
        """
        now = datetime.now().timestamp()
        
        # If token not in cache or current volume is higher, update it
        if token_address not in self.volume_cache or \
           self.volume_cache[token_address].get('volume_5m', 0) < current_volume_5m:
            self.volume_cache[token_address] = {
                'timestamp': now,
                'volume_5m': current_volume_5m
            }
            logger.debug(f"Updated highest volume for {token_address}: ${current_volume_5m}")
    
    def get_highest_volume(self, token_address: str) -> float:
        """
        Get the highest volume for a token within the lookback window.
        
        Args:
            token_address: Token address
            
        Returns:
            Highest 5-minute volume within lookback window or 0 if not found
        """
        if token_address not in self.volume_cache:
            return 0
        
        # Check if the cached volume is within the lookback window
        record = self.volume_cache[token_address]
        timestamp = record.get('timestamp', 0)
        now = datetime.now().timestamp()
        
        # Convert lookback_hours to seconds
        lookback_seconds = self.lookback_hours * 3600
        
        if now - timestamp <= lookback_seconds:
            return record.get('volume_5m', 0)
        else:
            # Expired entry
            return 0
    
    def cleanup_expired_entries(self) -> None:
        """Remove entries older than the lookback window"""
        now = datetime.now().timestamp()
        lookback_seconds = self.lookback_hours * 3600
        
        # Find expired entries
        expired_keys = []
        for token_address, record in self.volume_cache.items():
            timestamp = record.get('timestamp', 0)
            if now - timestamp > lookback_seconds:
                expired_keys.append(token_address)
        
        # Remove expired entries
        for key in expired_keys:
            del self.volume_cache[key]
        
        if expired_keys:
            logger.debug(f"Removed {len(expired_keys)} expired volume records")
            self._save_cache()
    
    def process_token_batch(self, tokens: List[Dict[str, Any]]) -> None:
        """
        Process a batch of tokens, updating their volume records.
        
        Args:
            tokens: List of token dictionaries with 'address' and 'volume_5m' fields
        """
        updates = 0
        for token in tokens:
            address = token.get('address')
            volume_5m = token.get('volume_5m', 0)
            
            if address and volume_5m:
                self.update_token_volume(address, volume_5m)
                updates += 1
        
        if updates > 0:
            logger.debug(f"Updated volume records for {updates} tokens")
            self._save_cache()
        
        # Periodically clean up expired entries (10% chance)
        if random.random() < 0.1:
            self.cleanup_expired_entries()
    
    def enhance_token_volumes(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Enhance token objects with highest volume data from the lookback window.
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            Enhanced list of token dictionaries with 'highest_volume_5m' field added
        """
        for token in tokens:
            address = token.get('address')
            if address:
                highest_volume = self.get_highest_volume(address)
                token['highest_volume_5m'] = highest_volume
                
                # For debug logging, if there's a significant difference
                current_volume = token.get('volume_5m', 0) 
                if highest_volume > current_volume * 2 and highest_volume >= 1000:
                    logger.info(f"Token {token.get('symbol')} has current volume ${current_volume} "
                                f"but highest volume ${highest_volume} in the past {self.lookback_hours}h")
        
        return tokens

# Create a global instance with a 1-hour lookback window
import random
volume_tracker = VolumeLookbackTracker(lookback_hours=1)
#!/usr/bin/env python3
"""
Token Memory Utilities

CRITICAL FIX: Now exclusively uses contract addresses as keys.
Legacy name-based keys are automatically cleaned out on load.
"""

import json
import time
import os
import logging

logger = logging.getLogger(__name__)

MEMORY_FILE = "token_memory_24h.json"

def _is_valid_contract_address(key: str) -> bool:
    """
    Check if a key is a valid Solana contract address.
    
    Valid addresses are 32-44 characters long and contain only base58 characters.
    This filters out token names like "High Calorie Human" or "Bitcoin".
    """
    if not key or len(key) < 32:
        return False
    
    # Solana addresses are typically 32-44 characters, base58 encoded
    # Base58 alphabet: 123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz
    base58_chars = set("123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz")
    return all(c in base58_chars for c in key) and len(key) >= 32

def load_discovered_token_memory():
    """
    Load discovered token memory from file.
    
    🔥 CRITICAL FIX: Automatically migrates legacy name-based keys to address-only format.
    - Keeps only valid contract addresses as keys
    - Removes token names and other invalid keys
    - Cleans expired entries (older than 24 hours)
    """
    try:
        if os.path.exists(MEMORY_FILE):
            with open(MEMORY_FILE, 'r') as f:
                raw_memory = json.load(f)
            
            current_time = time.time()
            cutoff_time = current_time - (24 * 60 * 60)  # 24 hours ago
            
            cleaned_memory = {}
            expired_count = 0
            migrated_count = 0
            
            for key, timestamp in raw_memory.items():
                # Skip expired entries
                if timestamp <= cutoff_time:
                    expired_count += 1
                    continue
                
                # 🔥 MIGRATION: Only keep valid contract addresses
                if _is_valid_contract_address(key):
                    cleaned_memory[key] = timestamp
                else:
                    # Legacy name-based key - discard it
                    migrated_count += 1
                    logger.debug(f"🧹 Migrating: Discarding legacy name-based key: {key[:30]}...")
            
            # Save cleaned memory back to file immediately if any cleanup happened
            if expired_count > 0 or migrated_count > 0:
                with open(MEMORY_FILE, 'w') as f:
                    json.dump(cleaned_memory, f, indent=2)
                
                if migrated_count > 0:
                    logger.info(f"✅ MIGRATION COMPLETE: Removed {migrated_count} legacy name-based keys")
                if expired_count > 0:
                    logger.info(f"🧹 Cleaned {expired_count} expired entries from token memory")
                
                logger.info(f"📊 Token memory now contains {len(cleaned_memory)} address-only entries")
            
            return cleaned_memory
        else:
            logger.info("📂 No token memory file found - starting fresh")
            return {}
    except Exception as e:
        logger.error(f"❌ Error loading token memory: {e}")
        return {}

def save_discovered_token_memory(memory):
    """
    Save discovered token memory to file.
    
    🔥 VALIDATION: Only saves valid contract addresses as keys.
    This ensures no legacy name-based keys can be re-introduced.
    """
    try:
        # Filter out any non-address keys before saving (defensive programming)
        address_only_memory = {
            key: timestamp 
            for key, timestamp in memory.items() 
            if _is_valid_contract_address(key)
        }
        
        # Log warning if any invalid keys were filtered out
        filtered_count = len(memory) - len(address_only_memory)
        if filtered_count > 0:
            logger.warning(f"⚠️ Filtered out {filtered_count} invalid keys before saving memory")
        
        with open(MEMORY_FILE, 'w') as f:
            json.dump(address_only_memory, f, indent=2)
            
    except Exception as e:
        logger.error(f"❌ Error saving token memory: {e}")
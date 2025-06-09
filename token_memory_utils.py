#!/usr/bin/env python3
"""
Token Memory Utilities
"""

import json
import time
import os

MEMORY_FILE = "token_memory_24h.json"

def load_discovered_token_memory():
    """Load discovered token memory from file"""
    try:
        if os.path.exists(MEMORY_FILE):
            with open(MEMORY_FILE, 'r') as f:
                memory = json.load(f)
            
            # Clean expired entries (older than 24 hours)
            current_time = time.time()
            cutoff_time = current_time - (24 * 60 * 60)  # 24 hours ago
            
            cleaned_memory = {}
            for token_name, timestamp in memory.items():
                if timestamp > cutoff_time:
                    cleaned_memory[token_name] = timestamp
            
            return cleaned_memory
        else:
            return {}
    except Exception as e:
        print(f"Error loading token memory: {e}")
        return {}

def save_discovered_token_memory(memory):
    """Save discovered token memory to file"""
    try:
        with open(MEMORY_FILE, 'w') as f:
            json.dump(memory, f)
    except Exception as e:
        print(f"Error saving token memory: {e}")
#!/usr/bin/env python3
"""
Reset Token Tracking System

This script completely resets all token tracking data to start fresh.
"""

import os
import json
import glob

def reset_tracking_system():
    """Reset all token tracking data"""
    
    files_to_reset = [
        'token_memory_24h.json',
        'data/tracked_tokens.json',
        'data/verified_tokens.json',
        'data/social_verified_tokens.json',
        'data/security_verified_tokens.json',
        'data/filtered_tokens.json',
        'data/latest_tokens.json',
        'data/prefiltered_tokens.json'
    ]
    
    # Reset main tracking files
    for file_path in files_to_reset:
        if os.path.exists(file_path):
            with open(file_path, 'w') as f:
                json.dump({}, f)
            print(f"✅ Reset {file_path}")
    
    # Clear signals directory
    signal_files = glob.glob('signals/*.json')
    for file_path in signal_files:
        os.remove(file_path)
        print(f"🗑️ Removed {file_path}")
    
    # Clear data directory json files
    data_files = glob.glob('data/*.json')
    for file_path in data_files:
        os.remove(file_path)
        print(f"🗑️ Removed {file_path}")
    
    # Create fresh directories if they don't exist
    os.makedirs('data', exist_ok=True)
    os.makedirs('signals', exist_ok=True)
    
    print("\n🔄 Token tracking system completely reset")
    print("📊 All historical data cleared")
    print("🎯 Ready to track new tokens only")

if __name__ == "__main__":
    reset_tracking_system()
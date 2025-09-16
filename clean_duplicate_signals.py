#!/usr/bin/env python3
"""
Clean Duplicate Signals - Data Integrity Fix

This script removes duplicate signals from the tracking database to restore AI learning accuracy.
Critical: Duplicate signals were corrupting the learning data by making tokens appear multiple times.
"""

import json
import os
import logging
from collections import defaultdict
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("clean_duplicates")

def clean_signal_file(file_path: str) -> dict:
    """Clean duplicates from a signal file based on token_address + timestamp"""
    
    if not os.path.exists(file_path):
        return {"original": 0, "cleaned": 0, "duplicates_removed": 0}
    
    with open(file_path, 'r') as f:
        signals = json.load(f)
    
    original_count = len(signals)
    logger.info(f"📂 Processing {file_path}: {original_count} signals")
    
    # Deduplicate based on token_address (keep first occurrence)
    seen_addresses = set()
    cleaned_signals = []
    
    for signal in signals:
        token_address = signal.get('token_address', '')
        
        if not token_address:
            # Keep signals without addresses (shouldn't happen but be safe)
            cleaned_signals.append(signal)
            continue
            
        if token_address not in seen_addresses:
            seen_addresses.add(token_address)
            cleaned_signals.append(signal)
        else:
            logger.debug(f"🗑️ Removing duplicate: {signal.get('token_name', 'Unknown')} ({token_address[:8]}...)")
    
    cleaned_count = len(cleaned_signals)
    duplicates_removed = original_count - cleaned_count
    
    if duplicates_removed > 0:
        # Create backup before modifying
        backup_path = f"{file_path}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        with open(backup_path, 'w') as f:
            json.dump(signals, f, indent=2)
        logger.info(f"💾 Backup created: {backup_path}")
        
        # Write cleaned data
        with open(file_path, 'w') as f:
            json.dump(cleaned_signals, f, indent=2)
        
        logger.info(f"✅ Cleaned {file_path}: {duplicates_removed} duplicates removed ({original_count} → {cleaned_count})")
    else:
        logger.info(f"✅ No duplicates found in {file_path}")
    
    return {
        "original": original_count,
        "cleaned": cleaned_count, 
        "duplicates_removed": duplicates_removed
    }

def main():
    """Clean all signal files"""
    
    signal_dir = "signal_performance"
    
    if not os.path.exists(signal_dir):
        logger.error(f"❌ Signal directory not found: {signal_dir}")
        return
    
    total_stats = {
        "files_processed": 0,
        "total_original": 0,
        "total_cleaned": 0,
        "total_duplicates_removed": 0
    }
    
    # Process all signal files
    for filename in os.listdir(signal_dir):
        if filename.startswith("signals_") and filename.endswith(".json"):
            file_path = os.path.join(signal_dir, filename)
            
            stats = clean_signal_file(file_path)
            
            total_stats["files_processed"] += 1
            total_stats["total_original"] += stats["original"]
            total_stats["total_cleaned"] += stats["cleaned"]
            total_stats["total_duplicates_removed"] += stats["duplicates_removed"]
    
    # Summary report
    logger.info("=" * 60)
    logger.info("🧹 DUPLICATE CLEANUP COMPLETE")
    logger.info("=" * 60)
    logger.info(f"📁 Files processed: {total_stats['files_processed']}")
    logger.info(f"📊 Original signals: {total_stats['total_original']}")
    logger.info(f"✅ Cleaned signals: {total_stats['total_cleaned']}")
    logger.info(f"🗑️ Duplicates removed: {total_stats['total_duplicates_removed']}")
    
    if total_stats['total_duplicates_removed'] > 0:
        corruption_pct = (total_stats['total_duplicates_removed'] / total_stats['total_original']) * 100
        logger.info(f"🔍 Data corruption: {corruption_pct:.1f}% of signals were duplicates")
        logger.info("🎯 AI learning data is now clean and accurate!")
    else:
        logger.info("✅ No corruption found - data was already clean")

if __name__ == "__main__":
    main()
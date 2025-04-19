#!/usr/bin/env python3
"""
Check Collected Data

This script checks the data collected by the continuous pipeline.
"""

import os
import sys
import json
import time
import datetime
from typing import Dict, List, Any

# Path constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
REPORTS_DIR = os.path.join(DATA_DIR, "reports")
PID_FILE = "continuous_pipeline.pid"

def format_timestamp(timestamp):
    """Format a timestamp as a human-readable date"""
    if not timestamp:
        return "Unknown"
    try:
        dt = datetime.datetime.fromtimestamp(timestamp)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except:
        return str(timestamp)

def check_pipeline_status():
    """Check if the pipeline is running"""
    if not os.path.exists(PID_FILE):
        print("Pipeline is not running (no PID file found)")
        return False
    
    try:
        with open(PID_FILE, 'r') as f:
            pid = int(f.read().strip())
        
        # Try to check if the process exists
        try:
            os.kill(pid, 0)  # Signal 0 just checks process existence
            print(f"Pipeline is running with PID {pid}")
            return True
        except OSError:
            print(f"Pipeline is not running (PID {pid} not found)")
            return False
    except Exception as e:
        print(f"Error checking pipeline status: {e}")
        return False

def load_tokens():
    """Load discovered tokens"""
    if not os.path.exists(TOKENS_FILE):
        print("No tokens file found")
        return []
    
    try:
        with open(TOKENS_FILE, 'r') as f:
            tokens = json.load(f)
        print(f"Loaded {len(tokens)} tokens from {TOKENS_FILE}")
        return tokens
    except Exception as e:
        print(f"Error loading tokens: {e}")
        return []

def count_reports():
    """Count the number of reports"""
    if not os.path.exists(REPORTS_DIR):
        print("No reports directory found")
        return 0
    
    reports = [f for f in os.listdir(REPORTS_DIR) if f.startswith("report_") and f.endswith(".json")]
    return len(reports)

def analyze_tokens(tokens):
    """Analyze the collected tokens"""
    if not tokens:
        print("No tokens to analyze")
        return
    
    # Get the timestamp of the oldest and newest tokens
    timestamps = [token.get("discovery_time", 0) for token in tokens if "discovery_time" in token]
    
    if not timestamps:
        print("No discovery timestamps found in tokens")
        return
    
    oldest = min(timestamps)
    newest = max(timestamps)
    
    print(f"First token discovered: {format_timestamp(oldest)}")
    print(f"Last token discovered: {format_timestamp(newest)}")
    print(f"Collection period: {format_timestamp(newest - oldest)}")
    
    # Count tokens by age
    now = time.time()
    age_buckets = {
        "0-6h": 0,
        "6-12h": 0,
        "12-24h": 0,
        "24-48h": 0,
        "older": 0
    }
    
    for token in tokens:
        creation_time = token.get("creation_time", 0)
        age_hours = (now - creation_time) / 3600
        
        if age_hours <= 6:
            age_buckets["0-6h"] += 1
        elif age_hours <= 12:
            age_buckets["6-12h"] += 1
        elif age_hours <= 24:
            age_buckets["12-24h"] += 1
        elif age_hours <= 48:
            age_buckets["24-48h"] += 1
        else:
            age_buckets["older"] += 1
    
    print("\nTokens by Age:")
    for bucket, count in age_buckets.items():
        print(f"  {bucket}: {count}")
    
    # Analyze token metrics
    market_caps = [token.get("market_cap", 0) for token in tokens if "market_cap" in token]
    volumes = [token.get("volume_24h", 0) for token in tokens if "volume_24h" in token]
    liquidities = [token.get("liquidity", 0) for token in tokens if "liquidity" in token]
    
    if market_caps:
        avg_market_cap = sum(market_caps) / len(market_caps)
        max_market_cap = max(market_caps)
        min_market_cap = min(market_caps)
        
        print("\nMarket Cap Statistics:")
        print(f"  Average: ${avg_market_cap:.2f}")
        print(f"  Maximum: ${max_market_cap:.2f}")
        print(f"  Minimum: ${min_market_cap:.2f}")
    
    if volumes:
        avg_volume = sum(volumes) / len(volumes)
        max_volume = max(volumes)
        min_volume = min(volumes)
        
        print("\n24h Volume Statistics:")
        print(f"  Average: ${avg_volume:.2f}")
        print(f"  Maximum: ${max_volume:.2f}")
        print(f"  Minimum: ${min_volume:.2f}")
    
    if liquidities:
        avg_liquidity = sum(liquidities) / len(liquidities)
        max_liquidity = max(liquidities)
        min_liquidity = min(liquidities)
        
        print("\nLiquidity Statistics:")
        print(f"  Average: ${avg_liquidity:.2f}")
        print(f"  Maximum: ${max_liquidity:.2f}")
        print(f"  Minimum: ${min_liquidity:.2f}")

def main():
    """Main function"""
    print("\n===== Continuous Pipeline Data Check =====\n")
    
    # Check if the pipeline is running
    check_pipeline_status()
    
    # Load and analyze tokens
    tokens = load_tokens()
    
    # Count reports
    report_count = count_reports()
    print(f"Found {report_count} reports in {REPORTS_DIR}")
    
    # Analyze tokens
    print("\n===== Token Analysis =====\n")
    analyze_tokens(tokens)
    
    print("\n===== End of Data Check =====\n")

if __name__ == "__main__":
    main()
"""
Real-time Pipeline Counter

This module provides functionality to track token counts in real-time
as they move through different stages of the pipeline.
"""

import os
import json
import time
import logging
from typing import Dict, Any
from threading import Lock

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger("realtime_counter")

# Constants
COUNTER_FILE = 'data/realtime_counter.json'
os.makedirs('data', exist_ok=True)

# Thread safety for counter updates
counter_lock = Lock()

def initialize_counter():
    """Initialize the counter file if it doesn't exist"""
    if not os.path.exists(COUNTER_FILE):
        with counter_lock:
            with open(COUNTER_FILE, 'w') as f:
                json.dump({
                    'timestamp': int(time.time()),
                    'discovered': 0,
                    'filtered': 0, 
                    'security_verified': 0,
                    'social_verified': 0,
                    'buy_signals': 0,
                    'token_history': []
                }, f, indent=2)
        logger.info("Initialized realtime counter file")

def get_counter() -> Dict[str, Any]:
    """Get the current counter values"""
    initialize_counter()
    try:
        with open(COUNTER_FILE, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error reading counter file: {e}")
        return {
            'timestamp': int(time.time()),
            'discovered': 0,
            'filtered': 0,
            'security_verified': 0, 
            'social_verified': 0,
            'buy_signals': 0,
            'token_history': []
        }

def save_counter(counter: Dict[str, Any]):
    """Save the counter values"""
    with counter_lock:
        counter['timestamp'] = int(time.time())
        try:
            with open(COUNTER_FILE, 'w') as f:
                json.dump(counter, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving counter file: {e}")

def increment_counter(stage: str, token_address: str = "", token_name: str = ""):
    """
    Increment the counter for a specific pipeline stage
    
    Parameters:
        stage: The pipeline stage ('discovered', 'filtered', 'security_verified', 'social_verified', 'buy_signal')
        token_address: Optional token address for tracking
        token_name: Optional token name for better identification
    """
    # Map stage names to counter keys
    stage_mapping = {
        'discovered': 'discovered',
        'filtered': 'filtered',
        'security': 'security_verified',
        'security_verified': 'security_verified',
        'social': 'social_verified',
        'social_verified': 'social_verified',
        'buy_signal': 'buy_signals',
        'buy': 'buy_signals'
    }
    
    if stage not in stage_mapping:
        logger.warning(f"Unknown counter stage: {stage}")
        return
        
    counter_key = stage_mapping[stage]
    
    # Get current counter
    counter = get_counter()
    
    # Increment the counter
    counter[counter_key] = counter.get(counter_key, 0) + 1
    
    # Track token through pipeline if address is provided
    if token_address:
        # Find existing token entry or create new one
        token_entry = None
        for entry in counter.get('token_history', []):
            if entry.get('address') == token_address:
                token_entry = entry
                break
                
        if not token_entry:
            token_entry = {
                'address': token_address,
                'name': token_name or 'Unknown Token',
                'stages': [],
                'first_seen': int(time.time())
            }
            if 'token_history' not in counter:
                counter['token_history'] = []
            counter['token_history'].append(token_entry)
            
        # Add stage to token entry
        token_entry['stages'].append({
            'stage': counter_key,
            'timestamp': int(time.time())
        })
        
        # Limit history to 100 tokens
        if len(counter.get('token_history', [])) > 100:
            counter['token_history'] = counter['token_history'][-100:]
    
    # Save the updated counter
    save_counter(counter)
    
    # Also update the main stats file for the dashboard
    update_dashboard_stats(counter)
    
    logger.info(f"Incremented {counter_key} counter to {counter[counter_key]}")
    
def update_dashboard_stats(counter: Dict[str, Any]):
    """Update the dashboard stats file with realtime counter data"""
    try:
        stats_file = "data/discovery_stats.json"
        stats = {}
        
        # Load existing stats if available 
        if os.path.exists(stats_file):
            with open(stats_file, 'r') as f:
                stats = json.load(f)
        
        # Initialize stats structure if needed
        if "discoveries" not in stats:
            stats["discoveries"] = {"total": 0, "latest": 0}
        if "filtered" not in stats:
            stats["filtered"] = {"total_passed": 0, "pass_rate": 0}
        if "verified" not in stats:
            stats["verified"] = {"total_passed": 0, "pass_rate": 0}
        if "social_verified" not in stats:
            stats["social_verified"] = {"total_passed": 0, "pass_rate": 0}
        
        # Update from realtime counter
        stats["discoveries"]["total"] = counter.get('discovered', 0)
        stats["filtered"]["total_passed"] = counter.get('filtered', 0)
        stats["verified"]["total_passed"] = counter.get('security_verified', 0)
        stats["social_verified"]["total_passed"] = counter.get('social_verified', 0)
        
        # Calculate pass rates
        if stats["discoveries"]["total"] > 0:
            stats["filtered"]["pass_rate"] = round((stats["filtered"]["total_passed"] / stats["discoveries"]["total"]) * 100)
        
        if stats["filtered"]["total_passed"] > 0:
            stats["verified"]["pass_rate"] = round((stats["verified"]["total_passed"] / stats["filtered"]["total_passed"]) * 100)
            
        if stats["verified"]["total_passed"] > 0:
            stats["social_verified"]["pass_rate"] = round((stats["social_verified"]["total_passed"] / stats["verified"]["total_passed"]) * 100)
            
        # Add timestamp
        stats["timestamp"] = int(time.time())
        
        # Save updated stats 
        with open(stats_file, 'w') as f:
            json.dump(stats, f, indent=2)
    except Exception as e:
        logger.error(f"Error updating dashboard stats: {e}")

def reset_counter():
    """Reset all counters to zero"""
    with counter_lock:
        try:
            with open(COUNTER_FILE, 'w') as f:
                json.dump({
                    'timestamp': int(time.time()),
                    'discovered': 0,
                    'filtered': 0,
                    'security_verified': 0,
                    'social_verified': 0,
                    'buy_signals': 0,
                    'token_history': []
                }, f, indent=2)
            logger.info("Reset all counters to zero")
        except Exception as e:
            logger.error(f"Error resetting counters: {e}")

if __name__ == "__main__":
    # Initialize the counter
    initialize_counter()
    
    # Test the counter
    print("Current counter values:", get_counter())
    
    # Increment different stages
    increment_counter('discovered', 'test_address_1', 'Test Token 1')
    increment_counter('filtered', 'test_address_1', 'Test Token 1')
    increment_counter('security_verified', 'test_address_1', 'Test Token 1')
    increment_counter('social_verified', 'test_address_1', 'Test Token 1')
    
    # Show the updated counter
    print("Updated counter values:", get_counter())
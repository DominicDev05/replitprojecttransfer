"""
Reset Realtime Counters

This script resets the realtime counters and cleans up test tokens 
from the counter history.
"""

import json
import os
import re
import logging
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("reset_counters")

def is_test_token(address, name, symbol):
    """
    Check if a token is a test token
    
    Parameters:
    - address: Token address
    - name: Token name
    - symbol: Token symbol
    
    Returns:
    - bool: True if it's a test token
    """
    # Check address patterns
    if address and (address.startswith("Test") or "TestTok" in address):
        return True
        
    # Check name
    if name and ((name.lower().startswith("test") and "perfecttest" in name.lower()) or 
                 re.search(r'test.*\d{4}', name.lower())):
        return True
        
    # Check symbol
    if symbol and symbol.lower().startswith("test"):
        return True
        
    return False

def clean_realtime_counter():
    """Clean the realtime counter and remove test tokens"""
    counter_file = "data/realtime_counter.json"
    
    try:
        if os.path.exists(counter_file):
            # Load existing counter
            with open(counter_file, "r") as f:
                counter = json.load(f)
            
            # Count items before cleaning
            total_tokens_before = len(counter.get("token_history", []))
            
            # Filter out test tokens
            token_history = counter.get("token_history", [])
            filtered_history = []
            
            test_token_count = 0
            for token in token_history:
                address = token.get("address", "")
                name = token.get("name", "")
                symbol = token.get("symbol", "")
                
                if not is_test_token(address, name, symbol):
                    filtered_history.append(token)
                else:
                    test_token_count += 1
            
            # Replace token history
            counter["token_history"] = filtered_history
            
            # Recalculate stage counters
            discovered = 0
            filtered = 0
            security_verified = 0
            social_verified = 0
            buy_signals = 0
            
            for token in filtered_history:
                stages = token.get("stages", [])
                discovered += 1
                
                # Check the latest stage for each token
                for stage in stages:
                    stage_name = stage.get("stage")
                    if stage_name == "filtered":
                        filtered += 1
                    elif stage_name == "security_verified":
                        security_verified += 1
                    elif stage_name == "social_verified":
                        social_verified += 1
                    elif stage_name == "buy_signals":
                        buy_signals += 1
            
            # Update the counters
            counter["discovered"] = discovered
            counter["filtered"] = filtered
            counter["security_verified"] = security_verified
            counter["social_verified"] = social_verified
            counter["buy_signals"] = buy_signals
            counter["timestamp"] = int(time.time())
            
            # Save the cleaned counter
            with open(counter_file, "w") as f:
                json.dump(counter, f, indent=2)
            
            logger.info(f"Successfully cleaned realtime counter. Removed {test_token_count} test tokens.")
            logger.info(f"Updated counters: {discovered} discovered, {filtered} filtered, {security_verified} security verified, {social_verified} social verified, {buy_signals} buy signals")
            
            return True
        else:
            logger.warning(f"Counter file {counter_file} does not exist")
            return False
    except Exception as e:
        logger.error(f"Error cleaning realtime counter: {e}")
        return False

def main():
    """Main function"""
    success = clean_realtime_counter()
    if success:
        print("✅ Successfully cleaned realtime counters and removed test tokens")
    else:
        print("❌ Failed to clean realtime counters. See log for details.")

if __name__ == "__main__":
    main()
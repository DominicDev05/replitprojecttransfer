"""
Simple Threading Discovery Loop

This uses basic Python threading which is compatible with Flask/Gunicorn.
No asyncio complications - just a simple thread that runs every 5 minutes.
"""

import threading
import time
import logging
import json
import os
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("simple_discovery")

def discovery_cycle():
    """Single discovery cycle - processes tokens synchronously"""
    try:
        logger.info("🔄 STARTING NEW DISCOVERY CYCLE")
        
        # Import discovery modules
        from solana_tracker_filtered_discovery import SolanaTrackerDiscovery
        
        # Initialize discovery
        discovery = SolanaTrackerDiscovery()
        
        # Load 24-hour memory
        memory_file = "token_memory_24h.json"
        discovered_token_memory = {}
        
        try:
            if os.path.exists(memory_file):
                with open(memory_file, 'r') as f:
                    discovered_token_memory = json.load(f)
                logger.info(f"📂 Loaded {len(discovered_token_memory)} tokens from memory")
        except Exception as e:
            logger.error(f"Error loading memory: {e}")
        
        # Clean up old tokens (older than 24 hours)
        current_time = time.time()
        tokens_to_remove = []
        for token_name, timestamp in discovered_token_memory.items():
            if current_time - timestamp > 86400:  # 24 hours
                tokens_to_remove.append(token_name)
        
        for token_name in tokens_to_remove:
            del discovered_token_memory[token_name]
            logger.info(f"🗑️ Removed {token_name} from memory")
        
        # Get tokens from discovery
        filtered_tokens = discovery.discover_tokens()
        
        if filtered_tokens:
            logger.info(f"✅ Found {len(filtered_tokens)} tokens from Solana Tracker")
            
            # Process tokens
            new_tokens_found = 0
            for token_data in filtered_tokens:
                token_name = token_data.get("name", "")
                token_address = token_data.get("address", "")
                
                # Skip invalid tokens
                if not token_name or not token_address:
                    continue
                
                # Skip if already processed
                if token_name in discovered_token_memory:
                    continue
                
                # Found new token
                new_tokens_found += 1
                logger.info(f"🎯 NEW TOKEN: {token_name}")
                
                # Add to memory
                discovered_token_memory[token_name] = current_time
                
                # Save memory file
                try:
                    with open(memory_file, 'w') as f:
                        json.dump(discovered_token_memory, f)
                except Exception as e:
                    logger.error(f"Error saving memory: {e}")
                
                # Basic security check (sync version)
                try:
                    from integrated_security_verifier import IntegratedSecurityVerifier
                    security_verifier = IntegratedSecurityVerifier()
                    
                    # Note: This would need to be converted to sync calls
                    logger.info(f"🔒 Would verify security for {token_name}")
                    logger.info(f"📊 Token processed: {token_name}")
                    
                except Exception as e:
                    logger.error(f"Error in security check: {e}")
            
            logger.info(f"📈 Discovery cycle complete - {new_tokens_found} new tokens found")
        else:
            logger.info("❌ No tokens found in this cycle")
            
    except Exception as e:
        logger.error(f"❌ Error in discovery cycle: {e}")

def discovery_loop():
    """Main discovery loop that runs every 5 minutes"""
    logger.info("🚀 Starting simple discovery loop")
    
    cycle_count = 0
    while True:
        try:
            cycle_count += 1
            logger.info(f"📊 Starting cycle #{cycle_count}")
            
            # Run discovery cycle
            discovery_cycle()
            
            # Wait 5 minutes
            logger.info("⏱️ Waiting 5 minutes before next cycle...")
            time.sleep(300)  # 5 minutes
            logger.info("⏰ Wait complete, starting next cycle...")
            
        except Exception as e:
            logger.error(f"❌ Error in main loop: {e}")
            time.sleep(30)  # Wait 30 seconds on error

def start_discovery_thread():
    """Start the discovery loop in a background thread"""
    thread = threading.Thread(target=discovery_loop, daemon=True)
    thread.start()
    logger.info("✅ Discovery thread started")
    return thread

if __name__ == "__main__":
    # Test run
    start_discovery_thread()
    
    # Keep main thread alive for testing
    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        logger.info("👋 Stopping discovery")
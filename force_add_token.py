#!/usr/bin/env python3
"""
Force Token Addition - Direct Pipeline Injection

This script directly removes a token from the 24-hour memory so it gets processed
in the next discovery cycle.
"""

import json
import time
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("force_token")

def force_token_processing(token_address: str):
    """
    Force a token to be processed by removing it from the 24-hour memory.
    This makes the system think it hasn't been processed yet.
    """
    try:
        # Load the current memory file
        with open("token_memory_24h.json", "r") as f:
            memory_data = json.load(f)
        
        logger.info(f"🔍 Current memory contains {len(memory_data)} entries")
        
        # Check if token is in memory and remove it
        tokens_removed = 0
        for key in list(memory_data.keys()):
            if token_address in key or key == token_address:
                del memory_data[key]
                tokens_removed += 1
                logger.info(f"🗑️  Removed {key} from memory")
        
        # Also check for partial matches
        for key in list(memory_data.keys()):
            if token_address[:8] in key:  # Check first 8 characters
                del memory_data[key]
                tokens_removed += 1
                logger.info(f"🗑️  Removed partial match {key} from memory")
        
        # Save the updated memory
        with open("token_memory_24h.json", "w") as f:
            json.dump(memory_data, f, indent=2)
        
        logger.info(f"✅ Removed {tokens_removed} entries for token {token_address}")
        logger.info(f"📝 Updated memory now contains {len(memory_data)} entries")
        logger.info(f"🚀 Token will be processed in next discovery cycle (within 5 minutes)")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        return False

if __name__ == "__main__":
    token_address = "LZboYF8CPRYiswZFLSQusXEaMMwMxuSA5VtjGPtpump"
    
    logger.info(f"🎯 Forcing processing for token: {token_address}")
    
    success = force_token_processing(token_address)
    
    if success:
        logger.info(f"✅ SUCCESS! Token will be picked up in next discovery cycle")
        logger.info(f"🔄 Watch the logs for processing in about 2-3 minutes")
    else:
        logger.error(f"❌ Failed to force token processing")
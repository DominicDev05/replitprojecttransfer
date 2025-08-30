#!/usr/bin/env python3
"""
Manual Token Addition Script

Adds a specific token to the discovery pipeline for immediate processing.
"""

import json
import time
import logging
from typing import Dict, Any

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("manual_token")

def add_token_to_memory(token_address: str, token_name: str = "Manual Token") -> bool:
    """
    Add a token to the 24-hour memory system so it gets processed immediately.
    
    Args:
        token_address: The token contract address
        token_name: Display name for the token
        
    Returns:
        True if successfully added
    """
    try:
        # Load existing memory
        try:
            with open("token_memory_24h.json", "r") as f:
                memory = json.load(f)
        except FileNotFoundError:
            memory = {"processed_tokens": {}, "last_cleanup": time.time()}
        
        # Add the token with current timestamp (so it's considered new)
        current_time = time.time()
        
        # Create token entry
        token_data = {
            "name": token_name,
            "address": token_address,
            "processed_at": current_time - 86400,  # Make it 24 hours old so it gets reprocessed
            "manual_addition": True,
            "priority": "high"
        }
        
        # Remove from memory if it exists (to force reprocessing)
        if token_address in memory["processed_tokens"]:
            del memory["processed_tokens"][token_address]
            logger.info(f"🔄 Removed {token_address} from memory to force reprocessing")
        
        # Force immediate processing by not adding to memory
        logger.info(f"✅ Token {token_address} ({token_name}) will be processed in next cycle")
        logger.info(f"📅 Token marked for immediate processing")
        
        # Save memory (without the token so it gets picked up)
        with open("token_memory_24h.json", "w") as f:
            json.dump(memory, f, indent=2)
        
        return True
        
    except Exception as e:
        logger.error(f"Error adding token to memory: {e}")
        return False

def create_manual_token_signal(token_address: str) -> Dict[str, Any]:
    """
    Create a manual token entry for the discovery pipeline.
    
    Args:
        token_address: Token contract address
        
    Returns:
        Token data dictionary
    """
    return {
        "address": token_address,
        "name": f"Manual Token ({token_address[:8]})",
        "symbol": "MANUAL",
        "market_cap": 100000,  # Will be validated by market validator
        "liquidity": 50000,
        "age_hours": 12,
        "manual_addition": True,
        "priority": "high",
        "source": "manual_addition",
        "added_at": time.time()
    }

if __name__ == "__main__":
    logger.warning("🔒 MANUAL TOKEN ADDITION - SECURITY NOTICE")
    logger.warning("📊 All manually added tokens MUST pass conviction scoring")
    logger.warning("✅ Minimum required: 7 conviction points")
    logger.warning("🚨 No bypass signals allowed")
    
    # Add Kiri token for reprocessing
    token_address = "MrTwBDuwMHbevZYceWhqEWJbCeLj6FkFiqfATWMpump"
    token_name = "Kiri"
    
    logger.info(f"🎯 Adding token {token_address} for immediate processing")
    logger.info(f"🔒 Token will go through FULL quality pipeline")
    
    success = add_token_to_memory(token_address, token_name)
    
    if success:
        logger.info(f"✅ Token successfully prepared for processing")
        logger.info(f"🔄 The token will be picked up in the next discovery cycle (within 5 minutes)")
        logger.info(f"📊 It will go through: Market → Security → Liquidity → Social → Decision")
        logger.warning(f"⚠️  NO BYPASS: Token must score ≥7 conviction points to generate signal")
    else:
        logger.error(f"❌ Failed to add token")
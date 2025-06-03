#!/usr/bin/env python3
"""
Reprocess Top 30 Tokens from Past 12 Hours
Extract tokens from memory and reprocess them through the V2 scoring pipeline
"""

import json
import time
import asyncio
import logging
from typing import List, Dict, Any

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def extract_recent_tokens() -> List[str]:
    """Extract tokens processed in past 12 hours"""
    try:
        with open('token_memory_24h.json', 'r') as f:
            memory_data = json.load(f)
        
        # Filter tokens from past 12 hours
        cutoff_time = time.time() - (12 * 3600)  # 12 hours ago
        recent_tokens = []
        
        for token_name, timestamp in memory_data.items():
            if timestamp > cutoff_time:
                recent_tokens.append({
                    'name': token_name,
                    'timestamp': timestamp,
                    'age_hours': (time.time() - timestamp) / 3600
                })
        
        # Sort by timestamp (most recent first) and take top 30
        recent_tokens.sort(key=lambda x: x['timestamp'], reverse=True)
        top_30 = recent_tokens[:30]
        
        logger.info(f"Found {len(recent_tokens)} tokens from past 12 hours")
        logger.info(f"Selected top 30 for reprocessing")
        
        return [token['name'] for token in top_30]
        
    except Exception as e:
        logger.error(f"Error loading token memory: {e}")
        return []

def clear_token_memory():
    """Clear token memory to force reprocessing"""
    try:
        # Clear the memory file
        with open('token_memory_24h.json', 'w') as f:
            json.dump({}, f)
        logger.info("Cleared token memory to force reprocessing")
    except Exception as e:
        logger.error(f"Error clearing token memory: {e}")

def restore_token_memory(original_data: Dict[str, float]):
    """Restore original token memory"""
    try:
        with open('token_memory_24h.json', 'w') as f:
            json.dump(original_data, f)
        logger.info("Restored original token memory")
    except Exception as e:
        logger.error(f"Error restoring token memory: {e}")

async def main():
    """Main reprocessing function"""
    logger.info("=" * 60)
    logger.info("REPROCESSING TOP 30 TOKENS FOR V2 SCORING TEST")
    logger.info("=" * 60)
    
    # Extract top 30 tokens
    top_tokens = extract_recent_tokens()
    
    if not top_tokens:
        logger.error("No recent tokens found to reprocess")
        return
    
    # Backup original memory
    try:
        with open('token_memory_24h.json', 'r') as f:
            original_memory = json.load(f)
    except:
        original_memory = {}
    
    logger.info(f"Top 30 tokens to reprocess:")
    for i, token in enumerate(top_tokens, 1):
        logger.info(f"{i:2d}. {token}")
    
    # Clear memory for the selected tokens only
    try:
        with open('token_memory_24h.json', 'r') as f:
            memory_data = json.load(f)
        
        # Remove only the top 30 tokens from memory
        for token in top_tokens:
            if token in memory_data:
                del memory_data[token]
        
        with open('token_memory_24h.json', 'w') as f:
            json.dump(memory_data, f)
        
        logger.info("Cleared top 30 tokens from memory - they will be reprocessed in next discovery cycle")
        
    except Exception as e:
        logger.error(f"Error modifying token memory: {e}")
    
    logger.info("=" * 60)
    logger.info("Tokens cleared from memory. Monitor the main pipeline logs to see:")
    logger.info("1. Security verification using AlphaMemeAnalyzer")
    logger.info("2. V2 conviction scoring (0-12 points)")
    logger.info("3. Signal generation (Sniper ≥10, Early Entry ≥6)")
    logger.info("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())
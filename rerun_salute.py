#!/usr/bin/env python3
"""
Rerun SALUTE Token Through V2 Pipeline
Clear SALUTE from memory to force reprocessing with complete V2 scoring
"""

import json
import logging

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def clear_salute_from_memory():
    """Clear SALUTE from token memory to force reprocessing"""
    try:
        # Load current memory
        with open('token_memory_24h.json', 'r') as f:
            memory_data = json.load(f)
        
        # Remove SALUTE if present
        if "SALUTE" in memory_data:
            del memory_data["SALUTE"]
            logger.info("Removed SALUTE from memory")
        else:
            logger.info("SALUTE not found in memory")
        
        # Save updated memory
        with open('token_memory_24h.json', 'w') as f:
            json.dump(memory_data, f)
        
        logger.info("SALUTE cleared from memory - will be reprocessed in next discovery cycle")
        logger.info("Monitor logs for complete V2 scoring breakdown with all 7 factors")
        
    except Exception as e:
        logger.error(f"Error clearing SALUTE from memory: {e}")

if __name__ == "__main__":
    clear_salute_from_memory()
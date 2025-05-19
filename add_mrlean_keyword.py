#!/usr/bin/env python3
"""
Add MrLean keyword to the token discovery system
"""

import json
import logging
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("keyword_adder")

# Keyword files
KEYWORDS_FILE = "alt_keywords.json"

def add_mrlean_keyword():
    """Add MrLean to the keywords list for token discovery"""
    try:
        # Load existing keywords
        with open(KEYWORDS_FILE, "r") as f:
            keywords_data = json.load(f)
        
        # Check if keywords_data is a dictionary with 'active' key
        if isinstance(keywords_data, dict) and 'active' in keywords_data:
            active_keywords = keywords_data['active']
        else:
            # If it's a list or doesn't have expected structure
            active_keywords = keywords_data if isinstance(keywords_data, list) else []
        
        # Check if keyword already exists
        if "MrLean" in active_keywords:
            logger.info("Keyword 'MrLean' already exists")
            return
        
        # Add new keyword
        active_keywords.append("MrLean")
        logger.info(f"Added new keyword: 'MrLean'")
        
        # Save updated keywords
        if isinstance(keywords_data, dict) and 'active' in keywords_data:
            keywords_data['active'] = active_keywords
            with open(KEYWORDS_FILE, "w") as f:
                json.dump(keywords_data, f)
        else:
            with open(KEYWORDS_FILE, "w") as f:
                json.dump(active_keywords, f)
        
        logger.info(f"Saved {len(active_keywords)} keywords")
        
    except Exception as e:
        logger.error(f"Error adding keyword: {e}")

if __name__ == "__main__":
    add_mrlean_keyword()
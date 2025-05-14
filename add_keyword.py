#!/usr/bin/env python3
import json
import os
import sys
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("keyword_adder")

def add_keyword(keyword):
    """
    Add a keyword to the dynamic keyword generator's active keywords list
    """
    try:
        # Path to the keywords JSON file
        keywords_file = 'alt_keywords.json'
        
        # Load existing keywords
        if os.path.exists(keywords_file):
            with open(keywords_file, 'r') as f:
                keywords_data = json.load(f)
        else:
            keywords_data = {"active_keywords": [], "used_keywords": [], "blacklisted_keywords": []}
        
        # Check if keyword already exists
        if keyword in keywords_data.get("active_keywords", []):
            logger.info(f"Keyword '{keyword}' already exists in active keywords")
            return
        
        # Add the keyword to active keywords
        keywords_data.setdefault("active_keywords", []).append(keyword)
        logger.info(f"Added keyword '{keyword}' to active keywords")
        
        # Save the updated keywords
        with open(keywords_file, 'w') as f:
            json.dump(keywords_data, f, indent=2)
        logger.info(f"Saved {len(keywords_data.get('active_keywords', []))} active keywords")
        
        return True
    
    except Exception as e:
        logger.error(f"Error adding keyword: {str(e)}")
        return False

if __name__ == "__main__":
    keyword = "uber"
    if len(sys.argv) > 1:
        keyword = sys.argv[1]
    
    add_keyword(keyword)
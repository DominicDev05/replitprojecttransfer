#!/usr/bin/env python3
"""
Fix BirdEye API Client

This script fixes the endpoint health structure in the BirdEye API client
to ensure all required keys are present.
"""

import os
import json
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("fix_birdeye_api")

# Constants
ENDPOINT_HEALTH_FILE = "data/birdeye_health.json"
ENDPOINTS = [
    "https://public-api.birdeye.so/v1",
    "https://public-api.birdeye.so/v2",
    "https://public-api.birdeye.so/public",
    "https://public-api.birdeye.so/defi",
    "https://api.birdeye.so/v1"
]

def fix_birdeye_health_file():
    """Fix the BirdEye health file to ensure all keys are present"""
    logger.info("Fixing BirdEye health file")
    
    # Create data directory if needed
    os.makedirs("data", exist_ok=True)
    
    # Initialize or load existing health data
    endpoint_health = {}
    if os.path.exists(ENDPOINT_HEALTH_FILE):
        try:
            with open(ENDPOINT_HEALTH_FILE, "r") as f:
                endpoint_health = json.load(f)
            logger.info(f"Loaded existing health data from {ENDPOINT_HEALTH_FILE}")
        except Exception as e:
            logger.error(f"Error loading health data: {e}")
    
    # Ensure all endpoints have complete data structure
    for endpoint in ENDPOINTS:
        if endpoint not in endpoint_health:
            endpoint_health[endpoint] = {}
        
        # Ensure all required fields are present
        required_fields = {
            "healthy": True,
            "last_checked": 0,
            "failures": 0,
            "last_status_code": None,
            "error_streak": 0,     # Track consecutive errors
            "response_times": []   # Last 5 response times for trending
        }
        
        for field, default_value in required_fields.items():
            if field not in endpoint_health[endpoint]:
                endpoint_health[endpoint][field] = default_value
                logger.info(f"Added missing field '{field}' to endpoint {endpoint}")
    
    # Save updated health data
    try:
        with open(ENDPOINT_HEALTH_FILE, "w") as f:
            json.dump(endpoint_health, f, indent=2)
        logger.info(f"Saved fixed health data to {ENDPOINT_HEALTH_FILE}")
    except Exception as e:
        logger.error(f"Error saving health data: {e}")

if __name__ == "__main__":
    fix_birdeye_health_file()
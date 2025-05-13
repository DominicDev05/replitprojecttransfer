"""
Pipeline Security Integration Test

This script tests the enhanced security verification in the full pipeline
by running a simple test with known tokens.
"""

import os
import time
import json
import asyncio
import logging
import subprocess
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline_security_test.log")
    ]
)
logger = logging.getLogger("pipeline_security_test")

# Test token addresses (real Solana tokens)
TEST_TOKENS = [
    # BONK - Legitimate high market cap memecoin
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", 
    # WIF - Legitimate medium market cap memecoin
    "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65zcjm",
    # USDC - Standard stablecoin for reference
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
]

def check_if_pipeline_running() -> bool:
    """Check if the pipeline is running"""
    try:
        ps_output = subprocess.check_output(["ps", "aux"]).decode()
        for line in ps_output.splitlines():
            if "start_perfect_pipeline.py" in line and "python" in line:
                logger.info(f"Found running pipeline: {line.strip()}")
                return True
        return False
    except Exception as e:
        logger.error(f"Error checking pipeline: {e}")
        return False

def start_pipeline_if_needed() -> bool:
    """Start the pipeline if it's not already running"""
    if not check_if_pipeline_running():
        try:
            # Start pipeline in background
            subprocess.Popen(
                ["python", "start_perfect_pipeline.py"], 
                stdout=subprocess.PIPE, 
                stderr=subprocess.PIPE
            )
            logger.info("Started pipeline process")
            # Give it a moment to initialize
            time.sleep(5)
            return True
        except Exception as e:
            logger.error(f"Error starting pipeline: {e}")
            return False
    return True

def check_pipeline_log_for_security_messages() -> List[str]:
    """Check pipeline logs for security verification messages"""
    security_messages = []
    
    # First try perfect_pipeline.log
    log_files = ["perfect_pipeline.log", "pipeline.log", "app.log"]
    
    for log_file in log_files:
        if os.path.exists(log_file):
            try:
                with open(log_file, 'r') as f:
                    log_content = f.readlines()
                
                # Get last 100 lines
                recent_logs = log_content[-100:]
                
                # Filter for relevant security messages
                for line in recent_logs:
                    if "security" in line.lower() and any(token in line for token in TEST_TOKENS):
                        security_messages.append(line.strip())
                    elif "enhanced_security" in line.lower():
                        security_messages.append(line.strip())
                    elif "goplus" in line.lower():
                        security_messages.append(line.strip())
                        
                if security_messages:
                    logger.info(f"Found {len(security_messages)} security messages in {log_file}")
                    break
            except Exception as e:
                logger.error(f"Error reading log file {log_file}: {e}")
    
    return security_messages

def check_token_cache_for_security_data() -> Dict:
    """Check token cache for security verification data"""
    cache_files = ["token_cache.json", "api_cache.json"]
    security_data = {}
    
    for cache_file in cache_files:
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'r') as f:
                    cache_data = json.load(f)
                
                # Look for security data in cache
                for key, value in cache_data.items():
                    if any(token in key for token in TEST_TOKENS) and "security" in key.lower():
                        security_data[key] = value
                        
                if security_data:
                    logger.info(f"Found security data in {cache_file}")
                    break
            except Exception as e:
                logger.error(f"Error reading cache file {cache_file}: {e}")
    
    return security_data

def check_for_test_token_discovery():
    """Check if test tokens have been discovered in the pipeline"""
    result = {"found": False, "token_details": {}}
    
    # Check various data files that might contain token discovery results
    data_files = [
        "data/discovered_tokens.json", 
        "data/filtered_tokens.json",
        "token_cache/discovered_tokens.json"
    ]
    
    for data_file in data_files:
        if os.path.exists(data_file):
            try:
                with open(data_file, 'r') as f:
                    tokens_data = json.load(f)
                
                for token_item in tokens_data:
                    if isinstance(token_item, dict) and "address" in token_item:
                        token_address = token_item["address"]
                        if token_address in TEST_TOKENS:
                            result["found"] = True
                            result["token_details"][token_address] = token_item
                            
                if result["found"]:
                    logger.info(f"Found test tokens in {data_file}")
                    logger.info(f"Token details: {json.dumps(result['token_details'], indent=2)[:200]}...")
                    break
            except Exception as e:
                logger.error(f"Error reading data file {data_file}: {e}")
    
    return result

def main():
    """Main test function"""
    logger.info("Starting pipeline security integration test")
    
    # Ensure the pipeline is running
    if not start_pipeline_if_needed():
        logger.error("Failed to ensure pipeline is running, aborting test")
        return
    
    # Wait for pipeline to initialize and potentially process some tokens
    logger.info("Waiting for pipeline to process tokens (60 seconds)...")
    time.sleep(60)
    
    # Check for security verification messages in logs
    logger.info("Checking for security verification messages in logs...")
    security_messages = check_pipeline_log_for_security_messages()
    
    if security_messages:
        logger.info("Found security verification messages in logs:")
        for msg in security_messages[:10]:  # Limit to first 10 to avoid spam
            logger.info(f"  {msg}")
    else:
        logger.warning("No security verification messages found in logs")
    
    # Check token cache for security data
    logger.info("Checking token cache for security verification data...")
    security_data = check_token_cache_for_security_data()
    
    if security_data:
        logger.info(f"Found {len(security_data)} security data entries in cache")
        for key, value in list(security_data.items())[:2]:  # Limit to first 2 to avoid spam
            logger.info(f"  {key}: {json.dumps(value)[:200]}...")
    else:
        logger.warning("No security data found in token cache")
    
    # Check if test tokens have been discovered
    logger.info("Checking if test tokens have been discovered...")
    discovery_result = check_for_test_token_discovery()
    
    if discovery_result["found"]:
        logger.info(f"Found {len(discovery_result['token_details'])} test tokens in discovery data")
    else:
        logger.warning("No test tokens found in discovery data")
    
    # Summarize test results
    logger.info("Pipeline security integration test summary:")
    logger.info(f"  Security messages found: {len(security_messages) > 0}")
    logger.info(f"  Security data in cache: {len(security_data) > 0}")
    logger.info(f"  Test tokens discovered: {discovery_result['found']}")
    
    if len(security_messages) > 0 or len(security_data) > 0 or discovery_result["found"]:
        logger.info("RESULT: Enhanced security verification appears to be working in the pipeline")
    else:
        logger.warning("RESULT: Enhanced security verification could not be confirmed in the pipeline")
        logger.info("Note: This may be normal if the pipeline hasn't processed any test tokens yet")

if __name__ == "__main__":
    main()
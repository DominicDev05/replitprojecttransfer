"""
System Status Check

This script checks the status of all system components.
"""

import os
import sys
import json
import logging
import time
import psutil

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

def check_pipeline_status():
    """Check if the pipeline is running"""
    # Check PID file
    if not os.path.exists("pipeline.pid"):
        return False, "Pipeline PID file not found"
    
    try:
        # Read PID from file
        with open("pipeline.pid", "r") as f:
            pid = int(f.read().strip())
        
        # Check if process exists
        process = psutil.Process(pid)
        if process.is_running():
            # Get runtime
            runtime = time.time() - process.create_time()
            runtime_str = f"{int(runtime // 3600)}h {int((runtime % 3600) // 60)}m {int(runtime % 60)}s"
            
            return True, f"Pipeline running (PID: {pid}, Uptime: {runtime_str})"
        else:
            return False, f"Pipeline process exists but not running (PID: {pid})"
    except Exception as e:
        return False, f"Error checking pipeline: {e}"

def check_bot_status():
    """Check if the Telegram bot is running"""
    # Check PID file
    if not os.path.exists("bot_process.pid"):
        return False, "Bot PID file not found"
    
    try:
        # Read PID from file
        with open("bot_process.pid", "r") as f:
            pid = int(f.read().strip())
        
        # Check if process exists
        process = psutil.Process(pid)
        if process.is_running():
            # Get runtime
            runtime = time.time() - process.create_time()
            runtime_str = f"{int(runtime // 3600)}h {int((runtime % 3600) // 60)}m {int(runtime % 60)}s"
            
            # Check if sent messages
            message_sent = False
            if os.path.exists("bot_error.log"):
                with open("bot_error.log", "r") as f:
                    if "Telegram message sent successfully!" in f.read():
                        message_sent = True
            
            status = "running and sending messages" if message_sent else "running but not sending messages"
            return True, f"Bot {status} (PID: {pid}, Uptime: {runtime_str})"
        else:
            return False, f"Bot process exists but not running (PID: {pid})"
    except Exception as e:
        return False, f"Error checking bot: {e}"

def check_api_status():
    """Check API health status"""
    try:
        # Check if API status file exists
        if os.path.exists("api_health_status.json"):
            with open("api_health_status.json", "r") as f:
                api_status = json.load(f)
                
            return True, api_status
        else:
            # Provide default status
            return False, {
                "birdeye": "unknown",
                "dexscreener": "unknown",
                "jupiter": "unknown",
                "solscan": "unknown"
            }
    except Exception as e:
        return False, f"Error checking API status: {e}"

def check_token_discovery():
    """Check most recent token discovery results"""
    try:
        # Check discovered tokens
        discovered_count = 0
        filtered_count = 0
        last_discovery = "unknown"
        
        # Try different files
        for file_path in ["discovered_tokens.json", "data/latest_discovered.json"]:
            if os.path.exists(file_path):
                with open(file_path, "r") as f:
                    data = json.load(f)
                    
                    if isinstance(data, dict) and "discovered_tokens" in data:
                        discovered_count = len(data.get("discovered_tokens", []))
                        filtered_count = len(data.get("filtered_tokens", []))
                        last_discovery = data.get("timestamp", "unknown")
                    elif isinstance(data, list):
                        discovered_count = len(data)
                
                # Use the first file found
                break
        
        return True, {
            "discovered_tokens": discovered_count,
            "filtered_tokens": filtered_count,
            "last_discovery": last_discovery
        }
    except Exception as e:
        return False, f"Error checking token discovery: {e}"

def main():
    """Main function"""
    logger.info("Checking system status...")
    
    # Check pipeline
    pipeline_ok, pipeline_status = check_pipeline_status()
    logger.info(f"Pipeline: {'✅' if pipeline_ok else '❌'} {pipeline_status}")
    
    # Check bot
    bot_ok, bot_status = check_bot_status()
    logger.info(f"Telegram Bot: {'✅' if bot_ok else '❌'} {bot_status}")
    
    # Check API health
    api_ok, api_status = check_api_status()
    if isinstance(api_status, dict):
        logger.info("API Status:")
        for api, status in api_status.items():
            status_icon = "✅" if status == "healthy" else "⚠️" if status == "degraded" else "❌" if status == "down" else "❓"
            logger.info(f"  {status_icon} {api}: {status}")
    else:
        logger.info(f"API Status: {'✅' if api_ok else '❌'} {api_status}")
    
    # Check token discovery
    discovery_ok, discovery_status = check_token_discovery()
    if isinstance(discovery_status, dict):
        logger.info("Token Discovery:")
        logger.info(f"  📊 Discovered: {discovery_status.get('discovered_tokens', 0)} tokens")
        logger.info(f"  🔎 Filtered: {discovery_status.get('filtered_tokens', 0)} tokens")
        logger.info(f"  🕒 Last run: {discovery_status.get('last_discovery', 'unknown')}")
    else:
        logger.info(f"Token Discovery: {'✅' if discovery_ok else '❌'} {discovery_status}")
    
    # Overall status
    overall = pipeline_ok and bot_ok
    logger.info(f"\nOverall System Status: {'✅ Operational' if overall else '❌ Issues Detected'}")
    
    # Return overall status
    return overall

if __name__ == "__main__":
    main()
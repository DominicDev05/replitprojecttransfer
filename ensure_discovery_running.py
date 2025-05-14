#!/usr/bin/env python3
"""
Ensure Discovery Running Utility

This script checks if the discovery process is running and starts it if not.
It's designed to be run as a cron job every few minutes to ensure continuous
token discovery.
"""

import os
import sys
import time
import json
import logging
import subprocess
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="discovery_monitor.log"
)
logger = logging.getLogger("discovery_monitor")

def is_discovery_active():
    """Check if discovery process is running"""
    try:
        # First check with pgrep
        result = subprocess.run(
            ["pgrep", "-f", "continuous_discovery.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        if result.returncode == 0:
            return True
            
        # Fall back to checking the heartbeat file
        heartbeat_file = "discovery_heartbeat.txt"
        if os.path.exists(heartbeat_file):
            # Check if heartbeat is recent (within last 5 minutes)
            mod_time = os.path.getmtime(heartbeat_file)
            if time.time() - mod_time < 300:  # 5 minutes
                logger.info("Discovery active based on recent heartbeat file")
                return True
                
        # Also check if new tokens are being discovered
        tokens_file = os.path.join("data", "discovered_tokens.json")
        if os.path.exists(tokens_file):
            mod_time = os.path.getmtime(tokens_file)
            if time.time() - mod_time < 900:  # 15 minutes
                logger.info("Discovery active based on recent token updates")
                return True
                
        return False
    except Exception as e:
        logger.error(f"Error checking discovery status: {e}")
        return False

def get_latest_discovery_time():
    """Get latest discovery time"""
    try:
        tokens_file = os.path.join("data", "discovered_tokens.json")
        if os.path.exists(tokens_file):
            with open(tokens_file, "r") as f:
                data = json.load(f)
                return data.get("last_discovery", 0)
    except Exception as e:
        logger.error(f"Error loading latest discovery time: {e}")
    
    return 0

def is_discovery_stalled():
    """Check if discovery is stalled (no discoveries in last 15 minutes)"""
    latest_discovery = get_latest_discovery_time()
    if latest_discovery == 0:
        # No discoveries yet, not stalled
        return False
    
    # Check if more than 15 minutes since last discovery
    return time.time() - latest_discovery > 900  # 15 minutes

def start_discovery():
    """Start the discovery process"""
    try:
        logger.info("Starting discovery process")
        
        # Start discovery as a subprocess
        cmd = [sys.executable, 'continuous_discovery.py']
        process = subprocess.Popen(
            cmd,
            stdout=open("discovery_output.log", "a"),
            stderr=subprocess.STDOUT,
        )
        
        logger.info(f"Started discovery process with PID {process.pid}")
        return True
    except Exception as e:
        logger.error(f"Error starting discovery process: {e}")
        return False

def main():
    """Main function"""
    # Check if discovery is active
    active = is_discovery_active()
    
    if active:
        logger.info("Discovery process is active")
        
        # Check if discovery is stalled
        if is_discovery_stalled():
            logger.warning("Discovery seems stalled, restarting")
            
            # Kill existing process
            subprocess.run(
                ["pkill", "-f", "continuous_discovery.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            
            # Start discovery process
            start_discovery()
    else:
        logger.warning("Discovery process is not active, starting")
        
        # Start discovery process
        start_discovery()

if __name__ == "__main__":
    main()
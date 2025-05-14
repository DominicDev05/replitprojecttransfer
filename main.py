#!/usr/bin/env python3
"""
Main Application Entry Point

This module provides a Flask web interface and starts the Continuous Discovery
process for Solana token discovery, verification, and signal generation.
"""

import os
import sys
import json
import time
import threading
import subprocess
import logging
from datetime import datetime, timedelta
from flask import Flask, jsonify, request

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("app.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("main")

# Constants
DATA_DIR = "data"
MAX_TOKEN_AGE_HOURS = 48  # Maximum age of tokens to discover (in hours)
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
LATEST_TOKENS_FILE = os.path.join(DATA_DIR, "latest_tokens.json")
DISCOVERY_LOG_FILE = "continuous_discovery.log"

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Create Flask app
app = Flask(__name__)

@app.route('/')
def index():
    """Render status page"""
    return jsonify({
        "status": "OK",
        "message": "The Continuous Discovery pipeline is running. Use /api/discovery/status for status updates."
    })

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({"status": "healthy"})

@app.route('/api/discovery/status')
def discovery_status():
    """Get discovery status"""
    discovery_active = is_discovery_active()
    tokens_count = get_tokens_count()
    latest_discovery = get_latest_discovery_time()
    
    return jsonify({
        "active": discovery_active,
        "tokens_count": tokens_count,
        "latest_discovery": latest_discovery,
        "latest_discovery_time": format_time_ago(latest_discovery) if latest_discovery else "Never"
    })

@app.route('/api/discovery/tokens')
def get_discovered_tokens():
    """Get discovered tokens"""
    limit = request.args.get('limit', default=20, type=int)
    
    # Load latest tokens
    tokens = []
    try:
        if os.path.exists(LATEST_TOKENS_FILE):
            with open(LATEST_TOKENS_FILE, "r") as f:
                data = json.load(f)
                tokens = data.get("tokens", [])[:limit]
    except Exception as e:
        logger.error(f"Error loading latest tokens: {e}")
    
    return jsonify({
        "count": len(tokens),
        "tokens": tokens
    })

@app.route('/api/discovery/logs')
def get_discovery_logs():
    """Get discovery logs"""
    lines = request.args.get('lines', default=50, type=int)
    
    # Get logs
    logs = []
    try:
        if os.path.exists(DISCOVERY_LOG_FILE):
            with open(DISCOVERY_LOG_FILE, "r") as f:
                logs = f.readlines()
                logs = logs[-lines:]  # Get last N lines
    except Exception as e:
        logger.error(f"Error loading discovery logs: {e}")
    
    return jsonify({
        "count": len(logs),
        "logs": logs
    })

def is_discovery_active():
    """Check if discovery is active"""
    try:
        # Check if discovery process is running
        result = subprocess.run(["pgrep", "-f", "continuous_discovery.py"], 
                               stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE)
        return result.returncode == 0
    except Exception as e:
        logger.error(f"Error checking discovery status: {e}")
        return False

def get_tokens_count():
    """Get discovered tokens count"""
    try:
        if os.path.exists(TOKENS_FILE):
            with open(TOKENS_FILE, "r") as f:
                data = json.load(f)
                return data.get("count", 0)
    except Exception as e:
        logger.error(f"Error loading tokens count: {e}")
    
    return 0

def get_latest_discovery_time():
    """Get latest discovery time"""
    try:
        if os.path.exists(TOKENS_FILE):
            with open(TOKENS_FILE, "r") as f:
                data = json.load(f)
                return data.get("last_discovery", 0)
    except Exception as e:
        logger.error(f"Error loading latest discovery time: {e}")
    
    return 0

def format_time_ago(timestamp):
    """Format time ago"""
    if not timestamp:
        return "Never"
    
    seconds_ago = time.time() - timestamp
    
    if seconds_ago < 60:
        return f"{int(seconds_ago)} seconds ago"
    elif seconds_ago < 3600:
        return f"{int(seconds_ago / 60)} minutes ago"
    elif seconds_ago < 86400:
        return f"{int(seconds_ago / 3600)} hours ago"
    else:
        return f"{int(seconds_ago / 86400)} days ago"

def start_continuous_discovery():
    """Start the Continuous Discovery process"""
    logger.info("Starting Continuous Discovery")
    
    try:
        # Record start time
        with open("app_start_time.txt", "w") as f:
            f.write(datetime.now().isoformat())
        
        # Start discovery as a subprocess
        cmd = [sys.executable, 'continuous_discovery.py']
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        
        logger.info(f"Started Continuous Discovery with PID {process.pid}")
        return process
    
    except Exception as e:
        logger.error(f"Error starting Continuous Discovery: {e}")
        return None

def run_discovery():
    """Run the Continuous Discovery in a background thread"""
    # Check if discovery is already running
    if is_discovery_active():
        logger.info("Continuous Discovery is already running")
        return
    
    discovery_process = start_continuous_discovery()
    
    if discovery_process:
        try:
            # Wait for process to complete
            discovery_process.wait()
            logger.info("Continuous Discovery process completed")
        except Exception as e:
            logger.error(f"Discovery error: {e}")
            try:
                discovery_process.terminate()
                discovery_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                logger.warning("Discovery did not terminate, forcing kill")
                discovery_process.kill()
    else:
        logger.error("Failed to start Continuous Discovery")

if __name__ == '__main__':
    # Start discovery in a background thread
    discovery_thread = threading.Thread(target=run_discovery)
    discovery_thread.daemon = True
    discovery_thread.start()
    
    # Run Flask app
    app.run(host='0.0.0.0', port=5000, debug=True)
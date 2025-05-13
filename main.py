#!/usr/bin/env python3
"""
Main Application Entry Point

This module provides a Flask web interface and starts the Ultimate Pipeline
for Solana token discovery, verification, and signal generation.
"""

import os
import sys
import threading
import subprocess
import logging
from datetime import datetime
from flask import Flask, jsonify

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

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

# Create Flask app
app = Flask(__name__)

@app.route('/')
def index():
    """Render status page"""
    return jsonify({
        "status": "OK",
        "message": "The Ultimate Pipeline is running as a background process. Web interface has been removed as requested."
    })

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({"status": "healthy"})

def start_ultimate_pipeline():
    """Start the Ultimate Pipeline"""
    logger.info("Starting Ultimate Pipeline")
    
    try:
        # Record start time
        with open("app_start_time.txt", "w") as f:
            f.write(datetime.now().isoformat())
        
        # Start pipeline as a subprocess
        cmd = [sys.executable, 'start_ultimate_pipeline.py', str(MAX_TOKEN_AGE_HOURS)]
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        
        logger.info(f"Started Ultimate Pipeline with PID {process.pid}")
        return process
    
    except Exception as e:
        logger.error(f"Error starting Ultimate Pipeline: {e}")
        return None

def run_pipeline():
    """Run the Ultimate Pipeline in a background thread"""
    pipeline_process = start_ultimate_pipeline()
    
    if pipeline_process:
        try:
            # Wait for process to complete
            pipeline_process.wait()
            logger.info("Ultimate Pipeline process completed")
        except Exception as e:
            logger.error(f"Pipeline error: {e}")
            try:
                pipeline_process.terminate()
                pipeline_process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                logger.warning("Pipeline did not terminate, forcing kill")
                pipeline_process.kill()
    else:
        logger.error("Failed to start Ultimate Pipeline")

if __name__ == '__main__':
    # Start pipeline in a background thread
    pipeline_thread = threading.Thread(target=run_pipeline)
    pipeline_thread.daemon = True
    pipeline_thread.start()
    
    # Run Flask app
    app.run(host='0.0.0.0', port=5000, debug=True)
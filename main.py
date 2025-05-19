import os
import sys
import json
import time
import random
import logging
import requests
import threading
import asyncio
from datetime import datetime
from typing import Dict, List, Any
from flask import Flask, jsonify, render_template, request, Response

# Import the pipeline adapter for UltimatePipeline
from ultimate_pipeline_adapter import get_pipeline

# Import the rapid token discovery system
from auto_start_discovery import start_discovery_thread

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("discovery.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("discovery")

# Create flask app
app = Flask(__name__)

# Start the workflow watchdog in the background
def start_watchdog():
    """Start the workflow watchdog in the background"""
    try:
        import subprocess
        subprocess.Popen(
            ["python", "workflow_watchdog.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        logger.info("Started workflow watchdog")
    except Exception as e:
        logger.error(f"Failed to start workflow watchdog: {e}")

# Start the watchdog when the application starts
threading.Thread(target=start_watchdog).start()

# Initialize function to start pipeline
def init_app():
    """Initialize the app"""
    with app.app_context():
        # Start pipeline
        pipeline = get_pipeline()
        pipeline.start()
        logger.info("Pipeline started")

# Routes
@app.route('/')
def index():
    """Index page"""
    pipeline = get_pipeline()
    
    return render_template('index.html', 
                          tokens=pipeline.get_processed_tokens(50),
                          latest=pipeline.get_latest_tokens(),
                          stats=pipeline.stats,
                          pipeline_running=pipeline.running,
                          queue_sizes=pipeline.get_queue_sizes())

@app.route('/api/tokens')
def api_tokens():
    """API endpoint for all tokens"""
    pipeline = get_pipeline()
    processed_tokens = pipeline.get_processed_tokens()
    
    return jsonify({
        "tokens": processed_tokens,
        "count": len(processed_tokens),
        "stats": pipeline.stats
    })

@app.route('/api/latest')
def api_latest():
    """API endpoint for latest discovered tokens"""
    pipeline = get_pipeline()
    latest_tokens = pipeline.get_latest_tokens()
    
    return jsonify({
        "tokens": latest_tokens,
        "count": len(latest_tokens),
        "discovered_at": pipeline.stats.get("last_discovery_time")
    })

@app.route('/api/rejected')
def api_rejected():
    """API endpoint for rejected tokens"""
    pipeline = get_pipeline()
    # The UltimatePipeline might not track rejected tokens in the same way
    # So we'll return an empty list for now or implement a proper method later
    rejected_tokens = []
    
    return jsonify({
        "tokens": rejected_tokens,
        "count": len(rejected_tokens)
    })

@app.route('/api/status')
def api_status():
    """API endpoint for pipeline status"""
    pipeline = get_pipeline()
    
    return jsonify({
        "running": pipeline.running,
        "stats": pipeline.stats,
        "queue_sizes": pipeline.get_queue_sizes()
    })

@app.route('/api/start', methods=['POST'])
def api_start():
    """API endpoint to start pipeline"""
    pipeline = get_pipeline()
    success = pipeline.start()
    
    return jsonify({
        "success": success,
        "running": pipeline.running
    })

@app.route('/api/stop', methods=['POST'])
def api_stop():
    """API endpoint to stop pipeline"""
    pipeline = get_pipeline()
    success = pipeline.stop()
    
    return jsonify({
        "success": success,
        "running": pipeline.running
    })

@app.route('/api/health')
def api_health():
    """API endpoint for API health status"""
    try:
        # Load healing configuration
        config_file = os.path.join("data", "api_healing_config.json")
        if os.path.exists(config_file):
            with open(config_file, "r") as f:
                config = json.load(f)
        else:
            config = {}
            
        # Format data for the dashboard
        result = {
            "jupiter": {
                "status": "failed",
                "working_endpoints": [],
                "failed_endpoints": []
            },
            "birdeye": {
                "status": "failed",
                "working_endpoints": [],
                "failed_endpoints": []
            }
        }
        
        # Process Jupiter data
        if "jupiter" in config:
            jupiter_data = config["jupiter"]
            working_endpoints = jupiter_data.get("working_endpoints", [])
            failed_endpoints = jupiter_data.get("failed_endpoints", [])
            
            if len(working_endpoints) > 0:
                result["jupiter"]["status"] = "healthy"
            elif len(working_endpoints) == 0 and len(failed_endpoints) > 0:
                result["jupiter"]["status"] = "failed"
                
            result["jupiter"]["working_endpoints"] = working_endpoints
            result["jupiter"]["failed_endpoints"] = failed_endpoints
            
        # Process BirdEye data
        if "birdeye" in config:
            birdeye_data = config["birdeye"]
            working_endpoints = birdeye_data.get("working_endpoints", [])
            failed_endpoints = birdeye_data.get("failed_endpoints", [])
            
            if len(working_endpoints) > 0:
                result["birdeye"]["status"] = "healthy"
            elif len(working_endpoints) == 0 and len(failed_endpoints) > 0:
                result["birdeye"]["status"] = "failed"
                
            result["birdeye"]["working_endpoints"] = working_endpoints
            result["birdeye"]["failed_endpoints"] = failed_endpoints
            
        return jsonify(result)
    except Exception as e:
        logger.error(f"Error retrieving API health: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/heal', methods=['POST'])
def api_heal():
    """API endpoint to run API healing process"""
    try:
        # Execute the API healing process
        # We'll use subprocess to run it in the background
        import subprocess
        subprocess.Popen(["python", "enhanced_api_healing.py"])
        
        return jsonify({
            "success": True,
            "message": "API healing process started"
        })
    except Exception as e:
        logger.error(f"Error starting API healing: {e}")
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500

@app.route('/api/dashboard')
def api_dashboard():
    """API health dashboard"""
    return render_template('api_health.html')

@app.route('/logs')
def logs():
    """Stream logs"""
    def generate():
        with open('pipeline.log', 'r') as f:
            # Go to the end of file
            f.seek(0, 2)
            while True:
                line = f.readline()
                if not line:
                    time.sleep(0.1)
                    continue
                yield line
    
    return Response(generate(), mimetype='text/plain')

# Pipeline watchdog to ensure it stays running
def pipeline_watchdog():
    """Watchdog to ensure the pipeline stays running"""
    logger.info("Starting pipeline watchdog thread")
    while True:
        try:
            # Check if pipeline is running every 60 seconds
            time.sleep(60)
            pipeline = get_pipeline()
            
            if not pipeline.running:
                logger.warning("Pipeline not running, attempting to restart")
                pipeline.start()
                logger.info("Pipeline restarted by watchdog")
        except Exception as e:
            logger.error(f"Error in pipeline watchdog: {e}")
            # Even if there's an error, keep the watchdog running
            time.sleep(10)  # Brief pause before retrying

# Start pipeline
init_app()

# Start watchdog in a separate thread
watchdog_thread = threading.Thread(target=pipeline_watchdog, daemon=True)
watchdog_thread.start()
logger.info("Pipeline watchdog started")

# Start rapid token discovery system (scanning every 30 seconds)
try:
    discovery_thread = start_discovery_thread()
    logger.info("High-frequency token discovery system started")
except Exception as e:
    logger.error(f"Failed to start high-frequency token discovery: {e}")

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
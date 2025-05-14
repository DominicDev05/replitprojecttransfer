import os
import sys
import json
import time
import random
import logging
import requests
import threading
from datetime import datetime
from typing import Dict, List, Any
from flask import Flask, jsonify, render_template, request, Response

# Import the pipeline adapter for UltimatePipeline
from ultimate_pipeline_adapter import get_pipeline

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

# Start pipeline
init_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
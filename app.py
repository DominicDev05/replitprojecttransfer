#!/usr/bin/env python3
"""
Flask Web Application for Monitoring Pipeline Status

This module provides a minimal Flask web application for gunicorn to start.
"""

import os
import logging
import sys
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
logger = logging.getLogger("app")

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

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
#!/usr/bin/env python3
"""
Main Application Entry Point

This module implements a Flask web interface for monitoring and controlling
the Solana token discovery pipeline.
"""

import os
import sys
import time
import json
import asyncio
import logging
import threading
import subprocess
from datetime import datetime, timedelta
from flask import Flask, render_template, jsonify, request, redirect, url_for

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
STATS_FILE = os.path.join(DATA_DIR, "pipeline_stats.json")
PIPELINE_PROCESS = None
AUTO_RESTART_MONITOR = None

# Create Flask app
app = Flask(__name__)

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

@app.route('/')
def index():
    """Render dashboard page"""
    # Get pipeline status
    pipeline_status = get_pipeline_status()
    
    # Get pipeline statistics
    stats = load_pipeline_stats()
    
    # Format statistics for display
    formatted_stats = {
        "tokens_discovered": stats.get("tokens_discovered", 0),
        "tokens_processed": stats.get("tokens_processed", 0),
        "security_checks_passed": stats.get("security_checks_passed", 0),
        "security_checks_failed": stats.get("security_checks_failed", 0),
        "social_checks_passed": stats.get("social_checks_passed", 0),
        "social_checks_failed": stats.get("social_checks_failed", 0),
        "buy_signals": stats.get("buy_signals_generated", 0),
        "sell_signals": stats.get("sell_signals_generated", 0),
        "take_profit_signals": stats.get("take_profit_signals_generated", 0),
        "signals_dispatched": stats.get("signals_dispatched", 0),
        "errors": stats.get("errors", 0)
    }
    
    # Calculate statistics for charts
    if stats.get("security_checks_passed", 0) + stats.get("security_checks_failed", 0) > 0:
        security_pass_rate = (stats.get("security_checks_passed", 0) / 
                             (stats.get("security_checks_passed", 0) + stats.get("security_checks_failed", 0))) * 100
    else:
        security_pass_rate = 0
    
    if stats.get("social_checks_passed", 0) + stats.get("social_checks_failed", 0) > 0:
        social_pass_rate = (stats.get("social_checks_passed", 0) / 
                           (stats.get("social_checks_passed", 0) + stats.get("social_checks_failed", 0))) * 100
    else:
        social_pass_rate = 0
    
    chart_data = {
        "security_pass_rate": round(security_pass_rate, 1),
        "social_pass_rate": round(social_pass_rate, 1),
        "signal_distribution": {
            "buy": stats.get("buy_signals_generated", 0),
            "sell": stats.get("sell_signals_generated", 0),
            "take_profit": stats.get("take_profit_signals_generated", 0)
        }
    }
    
    # Get recent tokens
    recent_tokens = get_recent_tokens()
    
    return render_template('index.html', 
                          pipeline_status=pipeline_status,
                          stats=formatted_stats,
                          chart_data=chart_data,
                          recent_tokens=recent_tokens)

@app.route('/api/status')
def api_status():
    """API endpoint for pipeline status"""
    return jsonify({
        "pipeline_status": get_pipeline_status(),
        "stats": load_pipeline_stats()
    })

@app.route('/api/start', methods=['POST'])
def api_start_pipeline():
    """API endpoint to start the pipeline"""
    max_token_age = request.form.get('max_token_age', '48')
    try:
        max_token_age = int(max_token_age)
    except ValueError:
        return jsonify({"status": "error", "message": f"Invalid max token age: {max_token_age}"})
    
    # Start pipeline
    result = start_pipeline(max_token_age)
    
    return jsonify(result)

@app.route('/api/stop', methods=['POST'])
def api_stop_pipeline():
    """API endpoint to stop the pipeline"""
    # Stop pipeline
    result = stop_pipeline()
    
    return jsonify(result)

@app.route('/api/restart', methods=['POST'])
def api_restart_pipeline():
    """API endpoint to restart the pipeline"""
    # Stop pipeline
    stop_result = stop_pipeline()
    
    # Start pipeline
    max_token_age = request.form.get('max_token_age', '48')
    try:
        max_token_age = int(max_token_age)
    except ValueError:
        return jsonify({"status": "error", "message": f"Invalid max token age: {max_token_age}"})
    
    start_result = start_pipeline(max_token_age)
    
    return jsonify({
        "stop": stop_result,
        "start": start_result
    })

def get_pipeline_status():
    """
    Get current pipeline status.
    
    Returns:
        Status string: 'running', 'stopped', or 'error'
    """
    global PIPELINE_PROCESS
    
    if PIPELINE_PROCESS is None:
        return 'stopped'
    
    # Check if process is still running
    if PIPELINE_PROCESS.poll() is None:
        # Check if pipeline has written to the app_start_time.txt file recently
        try:
            if os.path.exists('app_start_time.txt'):
                with open('app_start_time.txt', 'r') as f:
                    start_time_str = f.read().strip()
                    start_time = datetime.fromisoformat(start_time_str)
                    
                    # Check if start time is in the last hour
                    if datetime.now() - start_time < timedelta(hours=1):
                        return 'running'
            
            # If we get here, the process is running but hasn't updated the start time file
            return 'error'
        except Exception as e:
            logger.error(f"Error checking pipeline start time: {e}")
            return 'error'
    else:
        # Process has exited
        PIPELINE_PROCESS = None
        return 'stopped'

def load_pipeline_stats():
    """
    Load pipeline statistics from file.
    
    Returns:
        Dictionary with pipeline statistics
    """
    try:
        if os.path.exists(STATS_FILE):
            with open(STATS_FILE, 'r') as f:
                return json.load(f)
        return {}
    except Exception as e:
        logger.error(f"Error loading pipeline statistics: {e}")
        return {}

def get_recent_tokens():
    """
    Get list of recently discovered tokens.
    
    Returns:
        List of token dictionaries
    """
    # For now, just return a placeholder
    # In a real implementation, this would query the token registry
    try:
        registry_file = os.path.join(DATA_DIR, "token_registry.json")
        if os.path.exists(registry_file):
            with open(registry_file, 'r') as f:
                registry = json.load(f)
                
                # Convert dictionary to list
                tokens = [token for _, token in registry.items()]
                
                # Sort by registration time (most recent first)
                tokens.sort(key=lambda x: x.get('first_registered', 0), reverse=True)
                
                # Take top 10
                return tokens[:10]
        return []
    except Exception as e:
        logger.error(f"Error getting recent tokens: {e}")
        return []

def start_pipeline(max_token_age_hours=48):
    """
    Start the Ultimate Pipeline.
    
    Args:
        max_token_age_hours: Maximum age of tokens to discover (in hours)
        
    Returns:
        Dictionary with status and message
    """
    global PIPELINE_PROCESS
    
    # Check if pipeline is already running
    if PIPELINE_PROCESS is not None and PIPELINE_PROCESS.poll() is None:
        return {"status": "error", "message": "Pipeline is already running"}
    
    try:
        # Start pipeline as a subprocess
        cmd = [sys.executable, 'start_ultimate_pipeline.py', str(max_token_age_hours)]
        PIPELINE_PROCESS = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True
        )
        
        logger.info(f"Started pipeline with PID {PIPELINE_PROCESS.pid}")
        
        # Start auto-restart monitor
        start_auto_restart_monitor()
        
        return {"status": "success", "message": f"Pipeline started with max token age {max_token_age_hours} hours"}
    
    except Exception as e:
        logger.error(f"Error starting pipeline: {e}")
        return {"status": "error", "message": f"Error starting pipeline: {str(e)}"}

def stop_pipeline():
    """
    Stop the running pipeline.
    
    Returns:
        Dictionary with status and message
    """
    global PIPELINE_PROCESS
    
    # Check if pipeline is running
    if PIPELINE_PROCESS is None or PIPELINE_PROCESS.poll() is not None:
        return {"status": "error", "message": "Pipeline is not running"}
    
    try:
        # Stop auto-restart monitor
        stop_auto_restart_monitor()
        
        # Send SIGTERM to pipeline process
        PIPELINE_PROCESS.terminate()
        
        # Wait for process to exit
        try:
            PIPELINE_PROCESS.wait(timeout=10)
            logger.info(f"Pipeline process {PIPELINE_PROCESS.pid} terminated")
        except subprocess.TimeoutExpired:
            # Process didn't exit, force kill
            PIPELINE_PROCESS.kill()
            logger.warning(f"Pipeline process {PIPELINE_PROCESS.pid} killed")
        
        # Reset process variable
        PIPELINE_PROCESS = None
        
        return {"status": "success", "message": "Pipeline stopped"}
    
    except Exception as e:
        logger.error(f"Error stopping pipeline: {e}")
        return {"status": "error", "message": f"Error stopping pipeline: {str(e)}"}

def auto_restart_monitor():
    """Monitor pipeline and restart if it crashes"""
    global PIPELINE_PROCESS
    
    while True:
        # Check if we should exit
        if getattr(threading.current_thread(), "stop_flag", False):
            logger.info("Auto-restart monitor stopping")
            break
        
        # Check if pipeline is running
        if PIPELINE_PROCESS is not None:
            # Check if process has exited
            if PIPELINE_PROCESS.poll() is not None:
                logger.warning(f"Pipeline process {PIPELINE_PROCESS.pid} exited with code {PIPELINE_PROCESS.returncode}")
                
                # Restart pipeline
                try:
                    # Start pipeline as a subprocess
                    cmd = [sys.executable, 'start_ultimate_pipeline.py', '48']
                    PIPELINE_PROCESS = subprocess.Popen(
                        cmd,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        universal_newlines=True
                    )
                    
                    logger.info(f"Auto-restarted pipeline with PID {PIPELINE_PROCESS.pid}")
                
                except Exception as e:
                    logger.error(f"Error auto-restarting pipeline: {e}")
        
        # Sleep before next check
        time.sleep(30)

def start_auto_restart_monitor():
    """Start the auto-restart monitor thread"""
    global AUTO_RESTART_MONITOR
    
    # Stop existing monitor if running
    stop_auto_restart_monitor()
    
    # Start new monitor thread
    AUTO_RESTART_MONITOR = threading.Thread(target=auto_restart_monitor)
    AUTO_RESTART_MONITOR.daemon = True
    AUTO_RESTART_MONITOR.start()
    
    logger.info("Started auto-restart monitor")

def stop_auto_restart_monitor():
    """Stop the auto-restart monitor thread"""
    global AUTO_RESTART_MONITOR
    
    if AUTO_RESTART_MONITOR is not None and AUTO_RESTART_MONITOR.is_alive():
        # Set stop flag
        setattr(AUTO_RESTART_MONITOR, "stop_flag", True)
        
        # Wait for thread to exit
        AUTO_RESTART_MONITOR.join(timeout=5)
        
        logger.info("Stopped auto-restart monitor")
    
    AUTO_RESTART_MONITOR = None

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    os.makedirs('templates', exist_ok=True)
    
    # Start Ultimate Pipeline automatically
    start_pipeline()
    
    # Run Flask app
    app.run(host='0.0.0.0', port=5000, debug=True)
"""
Flask Web Application for Solana Token Discovery

Provides a web interface for monitoring the Solana token discovery pipeline
and viewing the results.
"""

import os
import logging
import threading
import time
import json
from datetime import datetime
from typing import Dict, Any, List

from flask import Flask, render_template, jsonify, request

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("main")

# Create Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "solana-token-discovery-secret")

# Global state for pipeline
pipeline_thread = None
pipeline_running = False
last_pipeline_results = {}
pipeline_start_time = None
pipeline_iterations = 0
pipeline_errors = 0

# Sample data for the demo
sample_tokens = [
    {
        "address": "AbC123xyz456",
        "name": "DogeMoon",
        "symbol": "DOGEM",
        "status": "tracking",
        "price_usd": 0.000123,
        "market_cap": 125000,
        "volume_24h": 75000,
        "liquidity_usd": 45000,
        "discovery_time": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat()
    },
    {
        "address": "Xyz789abc123",
        "name": "ShibaRocket",
        "symbol": "SHIBAR",
        "status": "fully_verified",
        "price_usd": 0.000056,
        "market_cap": 85000,
        "volume_24h": 32000,
        "liquidity_usd": 28000,
        "discovery_time": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat()
    },
    {
        "address": "Def456ghi789",
        "name": "CatMoon",
        "symbol": "CATM",
        "status": "rejected",
        "price_usd": 0.0000089,
        "market_cap": 15000,
        "volume_24h": 8000,
        "liquidity_usd": 5000,
        "discovery_time": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat()
    }
]

sample_signals = [
    {
        "token_address": "AbC123xyz456",
        "token_name": "DogeMoon",
        "token_symbol": "DOGEM",
        "signal_type": "buy",
        "price_usd": 0.000085,
        "confidence_score": 85,
        "timestamp": datetime.utcnow().isoformat(),
        "sent_notification": True,
        "justification": "Strong volume increase with positive social sentiment"
    },
    {
        "token_address": "AbC123xyz456",
        "token_name": "DogeMoon",
        "token_symbol": "DOGEM",
        "signal_type": "take_profit",
        "price_usd": 0.000123,
        "confidence_score": 90,
        "timestamp": datetime.utcnow().isoformat(),
        "sent_notification": False,
        "justification": "Price increased by 45% from entry"
    }
]

def run_pipeline_thread():
    """Function to run the pipeline in a background thread (demo version)"""
    global pipeline_running, last_pipeline_results, pipeline_start_time, pipeline_iterations, pipeline_errors
    
    pipeline_start_time = datetime.utcnow()
    logger.info("Starting pipeline thread")
    
    while pipeline_running:
        try:
            # Simulate running a pipeline iteration
            results = {
                "discovery": {
                    "discovered_tokens": 3,
                    "elapsed_seconds": 2.5
                },
                "initial_filtering": {
                    "accepted_tokens": 2,
                    "rejected_tokens": 1,
                    "elapsed_seconds": 1.2
                },
                "security_verification": {
                    "accepted_tokens": 2,
                    "rejected_tokens": 0,
                    "elapsed_seconds": 3.4
                },
                "social_verification": {
                    "accepted_tokens": 1,
                    "rejected_tokens": 1,
                    "elapsed_seconds": 2.8
                },
                "final_verification": {
                    "accepted_tokens": 1,
                    "rejected_tokens": 0,
                    "elapsed_seconds": 1.9
                },
                "signal_generation": {
                    "signals_generated": 1,
                    "elapsed_seconds": 0.8
                },
                "tracking": {
                    "take_profit_signals": 1,
                    "sell_signals": 0,
                    "elapsed_seconds": 0.6
                },
                "notifications": {
                    "notifications_sent": 1,
                    "elapsed_seconds": 0.3
                },
                "total_elapsed_seconds": 13.5
            }
            
            # Update state
            pipeline_iterations += 1
            last_pipeline_results = results
            
            # Wait for a short time before next iteration
            time.sleep(5)
        except Exception as e:
            logger.error(f"Error in pipeline thread: {str(e)}")
            pipeline_errors += 1
            time.sleep(10)  # Sleep longer after an error
    
    logger.info("Pipeline thread stopped")

@app.route('/')
def index():
    """Render the dashboard page"""
    return render_template(
        'index.html',
        pipeline_running=pipeline_running,
        pipeline_start_time=pipeline_start_time,
        pipeline_iterations=pipeline_iterations,
        pipeline_errors=pipeline_errors
    )

@app.route('/api/pipeline/start', methods=['POST'])
def start_pipeline():
    """Start the pipeline"""
    global pipeline_thread, pipeline_running
    
    if not pipeline_running:
        pipeline_running = True
        pipeline_thread = threading.Thread(target=run_pipeline_thread)
        pipeline_thread.daemon = True  # Thread will exit when main thread exits
        pipeline_thread.start()
        
        logger.info("Pipeline started")
        return jsonify({"status": "success", "message": "Pipeline started"})
    else:
        return jsonify({"status": "error", "message": "Pipeline is already running"})

@app.route('/api/pipeline/stop', methods=['POST'])
def stop_pipeline():
    """Stop the pipeline"""
    global pipeline_running
    
    if pipeline_running:
        pipeline_running = False
        # Wait for thread to complete (with timeout)
        if pipeline_thread and pipeline_thread.is_alive():
            pipeline_thread.join(timeout=5)
        
        logger.info("Pipeline stopped")
        return jsonify({"status": "success", "message": "Pipeline stopped"})
    else:
        return jsonify({"status": "error", "message": "Pipeline is not running"})

@app.route('/api/pipeline/status')
def pipeline_status():
    """Get the pipeline status"""
    global pipeline_running, pipeline_start_time, pipeline_iterations, pipeline_errors, last_pipeline_results
    
    # Calculate uptime
    uptime_seconds = 0
    if pipeline_start_time:
        uptime_seconds = (datetime.utcnow() - pipeline_start_time).total_seconds()
    
    return jsonify({
        "running": pipeline_running,
        "start_time": pipeline_start_time.isoformat() if pipeline_start_time else None,
        "uptime_seconds": uptime_seconds,
        "iterations": pipeline_iterations,
        "errors": pipeline_errors,
        "last_results": last_pipeline_results
    })

@app.route('/api/tokens')
def get_tokens():
    """Get tokens from the database (demo version)"""
    status = request.args.get('status', None)
    limit = int(request.args.get('limit', 50))
    offset = int(request.args.get('offset', 0))
    
    # Filter tokens by status if specified
    filtered_tokens = sample_tokens
    if status and status != 'all':
        filtered_tokens = [t for t in sample_tokens if t['status'] == status]
    
    # Apply pagination
    paginated_tokens = filtered_tokens[offset:offset + limit]
    
    # Count total tokens by status
    counts = {}
    for status_type in ['discovered', 'tentative', 'fully_verified', 'tracking', 'rejected']:
        counts[status_type] = len([t for t in sample_tokens if t['status'] == status_type])
    
    return jsonify({
        "tokens": paginated_tokens,
        "counts": counts,
        "total": len(paginated_tokens),
        "limit": limit,
        "offset": offset
    })

@app.route('/api/signals')
def get_signals():
    """Get signals from the database (demo version)"""
    signal_type = request.args.get('type', None)
    limit = int(request.args.get('limit', 50))
    offset = int(request.args.get('offset', 0))
    
    # Filter signals by type if specified
    filtered_signals = sample_signals
    if signal_type:
        filtered_signals = [s for s in sample_signals if s['signal_type'] == signal_type]
    
    # Apply pagination
    paginated_signals = filtered_signals[offset:offset + limit]
    
    # Count total signals by type
    counts = {}
    for signal_type in ['buy', 'sell', 'take_profit']:
        counts[signal_type] = len([s for s in sample_signals if s['signal_type'] == signal_type])
    
    return jsonify({
        "signals": paginated_signals,
        "counts": counts,
        "total": len(paginated_signals),
        "limit": limit,
        "offset": offset
    })

@app.route('/api/run_once', methods=['POST'])
def run_once():
    """Run the pipeline once (demo version)"""
    try:
        # Simulate running a pipeline iteration
        results = {
            "discovery": {
                "discovered_tokens": 3,
                "elapsed_seconds": 2.5
            },
            "initial_filtering": {
                "accepted_tokens": 2,
                "rejected_tokens": 1,
                "elapsed_seconds": 1.2
            },
            "security_verification": {
                "accepted_tokens": 2,
                "rejected_tokens": 0,
                "elapsed_seconds": 3.4
            },
            "social_verification": {
                "accepted_tokens": 1,
                "rejected_tokens": 1,
                "elapsed_seconds": 2.8
            },
            "final_verification": {
                "accepted_tokens": 1,
                "rejected_tokens": 0,
                "elapsed_seconds": 1.9
            },
            "signal_generation": {
                "signals_generated": 1,
                "elapsed_seconds": 0.8
            },
            "tracking": {
                "take_profit_signals": 1,
                "sell_signals": 0,
                "elapsed_seconds": 0.6
            },
            "notifications": {
                "notifications_sent": 1,
                "elapsed_seconds": 0.3
            },
            "total_elapsed_seconds": 13.5
        }
        
        global pipeline_iterations
        pipeline_iterations += 1
        
        return jsonify({
            "status": "success",
            "message": "Pipeline executed successfully",
            "results": results
        })
    except Exception as e:
        logger.error(f"Error running pipeline once: {str(e)}")
        return jsonify({
            "status": "error",
            "message": f"Error running pipeline: {str(e)}"
        })

@app.route('/api/token/<token_address>')
def get_token_details(token_address):
    """Get detailed information about a token (demo version)"""
    # Find the token in our sample data
    token = None
    for t in sample_tokens:
        if t['address'] == token_address:
            token = t
            break
    
    if not token:
        return jsonify({"status": "error", "message": "Token not found"})
    
    # Get signals for this token
    signals = [s for s in sample_signals if s['token_address'] == token_address]
    
    # Sample snapshots data
    snapshots = [
        {
            "token_address": token_address,
            "token_symbol": token["symbol"],
            "pipeline_stage": "initial_filtering",
            "timestamp": datetime.utcnow().isoformat(),
            "price_usd": token["price_usd"] * 0.95,  # Earlier price
            "market_cap": token["market_cap"] * 0.95,
            "liquidity_usd": token["liquidity_usd"] * 0.9,
            "volume_24h": token["volume_24h"] * 0.8,
            "social_score": 75,
            "security_score": 85
        },
        {
            "token_address": token_address,
            "token_symbol": token["symbol"],
            "pipeline_stage": "social_verification",
            "timestamp": datetime.utcnow().isoformat(),
            "price_usd": token["price_usd"],
            "market_cap": token["market_cap"],
            "liquidity_usd": token["liquidity_usd"],
            "volume_24h": token["volume_24h"],
            "social_score": 82,
            "security_score": 85
        }
    ]
    
    # Sample audit logs
    audit_logs = [
        {
            "token_address": token_address,
            "timestamp": datetime.utcnow().isoformat(),
            "action": "discovered",
            "pipeline_stage": "discovery",
            "details": "Token discovered via new pair creation",
            "success": True
        },
        {
            "token_address": token_address,
            "timestamp": datetime.utcnow().isoformat(),
            "action": "verified",
            "pipeline_stage": "security_verification",
            "details": "Token passed security checks",
            "success": True
        }
    ]
    
    return jsonify({
        "token": token,
        "signals": signals,
        "snapshots": snapshots,
        "audit_logs": audit_logs
    })

def init_system():
    """Initialize the system on startup"""
    logger.info("System initialized")

# Initialize the system
init_system()

# Set debug mode based on environment
debug_mode = os.environ.get("DEBUG", "False").lower() == "true"

if __name__ == '__main__':
    # Run the Flask app
    app.run(host='0.0.0.0', port=5000, debug=debug_mode)
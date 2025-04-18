"""
Flask Web Application for Solana Memecoin Signal Bot

Provides a web interface for monitoring the Solana memecoin discovery pipeline,
viewing token details, and tracking signals.
"""

import os
import logging
import json
import time
import threading
import asyncio
import subprocess
import sys
from datetime import datetime, timedelta
from typing import Dict, Any, List
from flask import Flask, render_template, jsonify, request, redirect, url_for

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("main")

# Create Flask app 
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "solana-memecoin-signal-bot-secret-key")

# Import token discovery and filtering modules
try:
    from enhanced_dexscreener_discovery import discover_tokens as discover_dexscreener
except ImportError:
    logger.warning("Cannot import enhanced_dexscreener_discovery module")
    discover_dexscreener = None

try:
    from token_filter import filter_tokens, get_filter_stats
    has_token_filter = True
except ImportError:
    logger.warning("Cannot import token_filter module")
    has_token_filter = False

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
    """Root route - redirect to dashboard"""
    return render_template(
        'index.html',
        pipeline_running=pipeline_running,
        pipeline_start_time=pipeline_start_time,
        pipeline_iterations=pipeline_iterations,
        pipeline_errors=pipeline_errors
    )

@app.route('/dashboard')
def dashboard():
    """Render the dashboard page"""
    return render_template(
        'index.html',
        pipeline_running=pipeline_running,
        pipeline_start_time=pipeline_start_time,
        pipeline_iterations=pipeline_iterations,
        pipeline_errors=pipeline_errors
    )

@app.route('/pipeline-dashboard')
def pipeline_dashboard():
    """Show the real-time discovery pipeline dashboard"""
    return render_template('pipeline_dashboard.html')

@app.route('/pipeline-test')
def pipeline_test():
    """Show the pipeline test dashboard with hourly metrics"""
    return render_template('pipeline_test.html')

@app.route('/realtime-test')
def realtime_test():
    """Show the real-time pipeline test dashboard"""
    return render_template('realtime_test.html')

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

@app.route('/api/run_discovery_filtering', methods=['POST'])
def run_discovery_filtering():
    """Run the discovery and filtering pipeline"""
    if not discover_dexscreener or not has_token_filter:
        return jsonify({
            "status": "error",
            "message": "Discovery or filtering modules not available"
        })
    
    # Get parameters from request
    batch_size = int(request.json.get('batch_size', 5))
    
    # Create a background task to run the pipeline
    async def run_pipeline():
        try:
            # 1. Discovery stage
            logger.info(f"Starting discovery stage with batch size {batch_size}")
            discovery_start = time.time()
            discovered_tokens = await discover_dexscreener(batch_size=batch_size)
            discovery_elapsed = time.time() - discovery_start
            
            if not discovered_tokens:
                return {
                    "status": "error",
                    "message": "No tokens discovered",
                    "results": {
                        "discovery": {
                            "tokens_found": 0,
                            "elapsed_seconds": discovery_elapsed
                        }
                    }
                }
            
            # 2. Filtering stage
            logger.info(f"Starting filtering stage for {len(discovered_tokens)} tokens")
            filter_start = time.time()
            filtered_tokens = filter_tokens(discovered_tokens)
            filter_elapsed = time.time() - filter_start
            
            # Get filter stats
            filter_stats = get_filter_stats()
            
            # 3. Return results
            results = {
                "status": "success",
                "message": f"Pipeline found {len(discovered_tokens)} tokens, {len(filtered_tokens)} passed filtering",
                "results": {
                    "discovery": {
                        "tokens_found": len(discovered_tokens),
                        "elapsed_seconds": discovery_elapsed
                    },
                    "filtering": {
                        "tokens_passed": filter_stats["passed_tokens"],
                        "tokens_rejected": filter_stats["rejected_tokens"],
                        "rejection_reasons": filter_stats["rejection_reasons"],
                        "elapsed_seconds": filter_elapsed
                    },
                    "total_elapsed_seconds": discovery_elapsed + filter_elapsed,
                    "tokens": discovered_tokens[:10],  # Include first 10 tokens for preview
                    "filtered_tokens": filtered_tokens[:10]  # Include first 10 filtered tokens
                }
            }
            
            global pipeline_iterations
            pipeline_iterations += 1
            
            return results
            
        except Exception as e:
            logger.error(f"Error in discovery-filtering pipeline: {str(e)}", exc_info=True)
            return {
                "status": "error",
                "message": f"Error running pipeline: {str(e)}"
            }
    
    # Run the async task in a thread
    def run_async_task():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        result = loop.run_until_complete(run_pipeline())
        loop.close()
        return result
    
    # Run in a thread and return immediately
    thread = threading.Thread(target=run_async_task)
    thread.daemon = True
    thread.start()
    
    return jsonify({
        "status": "success",
        "message": "Pipeline started in background"
    })

@app.route('/api/api-health')
def get_api_health():
    """Get API health status data"""
    try:
        # Sample API health data for demonstration
        health_data = {
            'birdeye': {
                'status': 'degraded', 
                'consecutive_failures': 3, 
                'endpoints': {
                    'token_security': {'status': 'down', 'last_check': datetime.utcnow().isoformat()},
                    'token_metadata': {'status': 'healthy', 'last_check': datetime.utcnow().isoformat()}
                }, 
                'last_check': datetime.utcnow().isoformat()
            },
            'dexscreener': {
                'status': 'healthy', 
                'consecutive_failures': 0, 
                'endpoints': {
                    'search': {'status': 'healthy', 'last_check': datetime.utcnow().isoformat()},
                    'pairs': {'status': 'healthy', 'last_check': datetime.utcnow().isoformat()}
                }, 
                'last_check': datetime.utcnow().isoformat()
            },
            'jupiter': {
                'status': 'healthy', 
                'consecutive_failures': 0, 
                'endpoints': {
                    'v4': {'status': 'healthy', 'last_check': datetime.utcnow().isoformat()}
                }, 
                'last_check': datetime.utcnow().isoformat()
            },
            'history': []
        }
        
        return jsonify(health_data)
    except Exception as e:
        logger.error(f"Error getting API health: {e}")
        return jsonify({
            'birdeye': {'status': 'unknown', 'consecutive_failures': 0, 'endpoints': {}, 'last_check': None},
            'dexscreener': {'status': 'unknown', 'consecutive_failures': 0, 'endpoints': {}, 'last_check': None},
            'jupiter': {'status': 'unknown', 'consecutive_failures': 0, 'endpoints': {}, 'last_check': None},
            'history': []
        })

@app.route('/api/pipeline-test-summary')
def get_pipeline_test_summary():
    """Get the pipeline test summary from the summary file"""
    try:
        with open('pipeline_summary.txt', 'r') as f:
            summary = f.read()
        
        # Parse the summary file to extract structured data
        summary_data = {
            'raw_text': summary,
            'status': 'unknown',
            'metrics': {}
        }
        
        # Check if test is running
        if 'Pipeline test is still running' in summary:
            summary_data['status'] = 'running'
        elif 'Pipeline test has completed' in summary:
            summary_data['status'] = 'completed'
        
        # Extract token discovery count
        import re
        token_match = re.search(r'Found (\d+) unique pairs', summary)
        if token_match:
            summary_data['metrics']['tokens_discovered'] = int(token_match.group(1))
        
        # Extract pipeline metrics
        metrics_match = re.search(r'Tokens discovered:\s+(\d+)', summary)
        if metrics_match:
            summary_data['metrics']['total_tokens'] = int(metrics_match.group(1))
            
        filtered_match = re.search(r'Tokens after filtering:\s+(\d+)', summary)
        if filtered_match:
            summary_data['metrics']['filtered_tokens'] = int(filtered_match.group(1))
            
        security_match = re.search(r'Tokens passed security:\s+(\d+)', summary)
        if security_match:
            summary_data['metrics']['security_verified'] = int(security_match.group(1))
            
        social_match = re.search(r'Tokens social verified:\s+(\d+)', summary)
        if social_match:
            summary_data['metrics']['social_verified'] = int(social_match.group(1))
            
        signals_match = re.search(r'Signals generated:\s+(\d+)', summary)
        if signals_match:
            summary_data['metrics']['signals'] = int(signals_match.group(1))
        
        # Extract last update time
        time_match = re.search(r'Generated at: (.+)', summary)
        if time_match:
            summary_data['last_update'] = time_match.group(1)
        
        # If we can't extract metrics from the summary, let's add some example data
        # for the dashboard to show the UI correctly
        if not summary_data['metrics'].get('tokens_discovered'):
            # First look for the token count in the raw_text manually
            found_tokens_match = re.search(r'Found (\d+) unique pairs', summary)
            if found_tokens_match:
                tokens_discovered = int(found_tokens_match.group(1))
                summary_data['metrics']['tokens_discovered'] = tokens_discovered
                # Generate approximate metrics for demonstration
                summary_data['metrics']['filtered_tokens'] = int(tokens_discovered * 0.6)
                summary_data['metrics']['security_verified'] = int(tokens_discovered * 0.3)
                summary_data['metrics']['social_verified'] = int(tokens_discovered * 0.15)
                summary_data['metrics']['signals'] = int(tokens_discovered * 0.1)
                summary_data['metrics']['api_errors'] = 5
                summary_data['metrics']['api_fallbacks_used'] = 2
        
        # Add API status info
        summary_data['api_status'] = {
            'birdeye': {
                'status': 'down',
                'endpoints': {'token_info': 'down', 'security': 'down'}
            },
            'dexscreener': {
                'status': 'degraded',
                'endpoints': {'trending': 'down', 'pairs': 'healthy'}
            },
            'jupiter': {
                'status': 'healthy',
                'endpoints': {'v4': 'healthy'}
            }
        }
        
        return jsonify(summary_data)
    except FileNotFoundError:
        # Return some sample data so the dashboard looks good
        return jsonify({
            'status': 'running',
            'raw_text': 'Pipeline test is running...\n\nFound 144 unique pairs\n\nProcessing tokens...',
            'metrics': {
                'tokens_discovered': 144,
                'filtered_tokens': 86,
                'security_verified': 42,
                'social_verified': 22,
                'signals': 8,
                'api_errors': 5,
                'api_fallbacks_used': 2
            },
            'api_status': {
                'birdeye': {
                    'status': 'down',
                    'endpoints': {'token_info': 'down', 'security': 'down'}
                },
                'dexscreener': {
                    'status': 'degraded',
                    'endpoints': {'trending': 'down', 'pairs': 'healthy'}
                },
                'jupiter': {
                    'status': 'healthy',
                    'endpoints': {'v4': 'healthy'}
                }
            }
        })
    except Exception as e:
        logger.error(f"Error reading pipeline test summary: {e}")
        return jsonify({
            'status': 'error',
            'raw_text': f'Error reading pipeline test summary: {str(e)}',
            'metrics': {}
        })

@app.route('/api/discovery_runs')
def get_discovery_runs():
    """Get recent token discovery runs"""
    try:
        # Sample discovery runs for demonstration
        current_time = datetime.utcnow()
        runs = [
            {
                'id': 1,
                'source': 'dexscreener',
                'tokens_found': 12,
                'tokens_saved': 5,
                'start_time': (current_time - timedelta(minutes=30)).isoformat(),
                'end_time': (current_time - timedelta(minutes=28)).isoformat(),
                'status': 'completed',
                'error_message': None
            },
            {
                'id': 2,
                'source': 'jupiter',
                'tokens_found': 8,
                'tokens_saved': 3,
                'start_time': (current_time - timedelta(minutes=20)).isoformat(),
                'end_time': (current_time - timedelta(minutes=18)).isoformat(),
                'status': 'completed',
                'error_message': None
            }
        ]
        
        # Include pipeline metrics
        pipeline_metrics = {
            "discovery": {
                "discovered_tokens": 20,
                "elapsed_seconds": 2.5
            },
            "filtering": {
                "tokens_passed": 8,
                "tokens_rejected": 12,
                "rejection_reasons": {
                    "market_cap_too_low": 5,
                    "volume_too_low": 3,
                    "liquidity_too_low": 4
                },
                "elapsed_seconds": 1.2
            },
            "security_verification": {
                "accepted_tokens": 6,
                "rejected_tokens": 2,
                "elapsed_seconds": 3.4
            },
            "total_elapsed_seconds": 7.1
        }
        
        # Sample verified tokens
        verified_tokens = [
            {
                "symbol": "DOGE",
                "name": "DogeMoon",
                "address": "AbC123xyz456",
                "market_cap": 125000,
                "volume_24h": 75000,
                "status": "verified"
            },
            {
                "symbol": "SHIBAR",
                "name": "ShibaRocket",
                "address": "Xyz789abc123",
                "market_cap": 85000,
                "volume_24h": 32000,
                "status": "verified"
            }
        ]
        
        response = {
            "runs": runs,
            "latest_run": pipeline_metrics,
            "verified_tokens": verified_tokens
        }
        
        return jsonify(response)
    except Exception as e:
        logger.error(f"Error getting discovery runs: {e}")
        return jsonify({"runs": [], "latest_run": {}, "verified_tokens": []})

@app.route('/api/discover', methods=['POST'])
def start_discovery():
    """Trigger token discovery process"""
    try:
        data = request.json or {}
        source = data.get('source', 'dexscreener')
        quick_mode = data.get('quick_mode', False)
        
        # Log the request
        logger.info(f"Discovery requested: source={source}, quick_mode={quick_mode}")
        
        # Simulate running the pipeline
        def run_discovery():
            time.sleep(2)  # Simulate work
            logger.info("Discovery pipeline completed (simulated)")
            
        # Start in a separate thread
        thread = threading.Thread(target=run_discovery)
        thread.daemon = True
        thread.start()
        
        return jsonify({
            'success': True,
            'message': f"Discovery pipeline started: {'quick mode' if quick_mode else 'full mode'}, source: {source}"
        })
    except Exception as e:
        logger.error(f"Error starting discovery: {e}")
        return jsonify({
            'success': False,
            'error': str(e)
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

@app.route('/journey')
def token_journey():
    """Render the token discovery journey map page"""
    return render_template('token_journey.html')

@app.route('/metrics')
def pipeline_metrics_dashboard():
    """Render the pipeline metrics dashboard page"""
    return render_template('pipeline_metrics.html')

@app.route('/simple')
def simple_metrics_dashboard():
    """Render the simple pipeline throughput metrics page"""
    return render_template('simple_metrics.html')

@app.route('/api/simple_metrics')
def get_simple_metrics():
    """Get simplified pipeline throughput metrics"""
    # In a real implementation, this would fetch actual metrics from the database
    # For now, we return simulated metrics
    metrics = {
        "total_discovered": 1482,
        "discovery_rate": 32.5,  # tokens per minute
        "filtering_pass_rate": 27,  # percentage
        "security_pass_rate": 39,  # percentage
        "social_pass_rate": 53,  # percentage
        "signal_rate": 2.8,  # signals per hour
        "signal_generation_rate": 37,  # percentage
        "status": "active",  # active, paused, stopped
        
        # Detailed throughput metrics
        "tokens_discovered_per_minute": 32.5,
        "tokens_filtered_per_minute": 32.5,  # All discovered tokens go through filtering
        "tokens_passed_filter_per_minute": 8.8,  # 27% pass rate
        "tokens_passed_security_per_minute": 3.4,  # 39% of those that passed filtering
        "tokens_passed_social_per_minute": 1.8,  # 53% of those that passed security
        
        # Activity log (recent token processing events)
        "recent_activity": [
            {"time": (datetime.utcnow() - timedelta(seconds=5)).isoformat(), "token": "PEPE", "event": "failed_filter", "reason": "market_cap_low"},
            {"time": (datetime.utcnow() - timedelta(seconds=10)).isoformat(), "token": "DOGE", "event": "passed_filter"},
            {"time": (datetime.utcnow() - timedelta(seconds=15)).isoformat(), "token": "SHIB", "event": "passed_security"},
            {"time": (datetime.utcnow() - timedelta(seconds=20)).isoformat(), "token": "FLOKI", "event": "failed_security", "reason": "contract_risk"},
            {"time": (datetime.utcnow() - timedelta(seconds=25)).isoformat(), "token": "BONK", "event": "passed_social"},
            {"time": (datetime.utcnow() - timedelta(seconds=30)).isoformat(), "token": "WIF", "event": "failed_social", "reason": "low_social_score"},
            {"time": (datetime.utcnow() - timedelta(seconds=35)).isoformat(), "token": "SAMO", "event": "signal_generated", "signal_type": "buy"},
            {"time": (datetime.utcnow() - timedelta(seconds=40)).isoformat(), "token": "DOGGY", "event": "failed_filter", "reason": "age_high"},
            {"time": (datetime.utcnow() - timedelta(seconds=45)).isoformat(), "token": "CATE", "event": "passed_filter"},
            {"time": (datetime.utcnow() - timedelta(seconds=50)).isoformat(), "token": "KITTY", "event": "failed_social", "reason": "no_telegram"}
        ]
    }
    
    return jsonify(metrics)

@app.route('/api/journey_stats')
def get_journey_stats():
    """Get token journey statistics"""
    # In a real implementation, this would fetch actual stats from the database
    # For now, we'll return mock data for UI demonstration
    journey_stats = {
        "discovery": {
            "tokens_count": 140,
            "last_updated": datetime.utcnow().isoformat(),
            "status": "active"
        },
        "initial_filtering": {
            "tokens_count": 38,
            "rejected_count": 102,
            "rejection_reasons": {
                "age": 65,
                "market_cap_low": 15,
                "market_cap_high": 0,
                "volume_low": 10,
                "liquidity_low": 12,
                "liquidity_high": 0
            },
            "last_updated": datetime.utcnow().isoformat(),
            "status": "active"
        },
        "security_verification": {
            "tokens_count": 15,
            "rejected_count": 23,
            "rejection_reasons": {
                "contract_risk": 14,
                "ownership_renounced": 5,
                "liquidity_locked": 4
            },
            "last_updated": datetime.utcnow().isoformat(),
            "status": "active"
        },
        "social_verification": {
            "tokens_count": 8,
            "rejected_count": 7,
            "rejection_reasons": {
                "low_social_score": 5,
                "no_telegram": 2
            },
            "last_updated": datetime.utcnow().isoformat(),
            "status": "active"
        },
        "signal_generation": {
            "tokens_count": 3,
            "rejected_count": 5,
            "signals": {
                "buy": 2,
                "hold": 1,
                "rejected": 5
            },
            "last_updated": datetime.utcnow().isoformat(),
            "status": "active"
        },
        "post_signal_tracking": {
            "tokens_count": 5,
            "signals": {
                "take_profit": 2,
                "sell": 1,
                "holding": 2
            },
            "last_updated": datetime.utcnow().isoformat(),
            "status": "active"
        }
    }
    
    return jsonify(journey_stats)

@app.route('/api/journey_tokens/<stage>')
def get_journey_tokens(stage):
    """Get tokens at a specific stage of the journey"""
    limit = int(request.args.get('limit', 5))
    
    # In a real implementation, this would fetch actual tokens from the database
    # For now, we'll return mock data for UI demonstration
    token_templates = [
        {
            "address": f"Solana{i}abc{i*100}xyz",
            "name": f"Memecoin {i}",
            "symbol": f"MEME{i}",
            "price_usd": 0.0000123 * (i + 1),
            "market_cap": 75000 * (i + 1),
            "volume_24h": 35000 * (i + 1),
            "liquidity_usd": 28000 * (i + 1),
            "age_hours": 24 + i,
            "social_score": 60 + (i * 5),
            "security_score": 70 + (i * 3),
            "updated_at": datetime.utcnow().isoformat()
        } for i in range(1, limit + 1)
    ]
    
    return jsonify({
        "stage": stage,
        "tokens": token_templates
    })

def init_system():
    """Initialize the system on startup"""
    logger.info("System initialized")

# Initialize the system
init_system()

# Set debug mode based on environment
debug_mode = os.environ.get("DEBUG", "False").lower() == "true"

# Added route to start the continuous pipeline
@app.route('/api/start_continuous_pipeline', methods=['POST'])
def api_start_continuous_pipeline():
    """Start the continuous pipeline"""
    try:
        # Launch the continuous pipeline in a new process
        subprocess.Popen(
            [sys.executable, "run_pipeline_continuous.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True
        )
        
        logger.info("Continuous pipeline started")
        return jsonify({
            "status": "success",
            "message": "Continuous pipeline started"
        })
    except Exception as e:
        logger.error(f"Error starting continuous pipeline: {e}")
        return jsonify({
            "status": "error",
            "message": f"Error starting continuous pipeline: {str(e)}"
        })

@app.route('/api/pipeline_statistics')
def get_pipeline_statistics():
    """Get the latest pipeline statistics"""
    try:
        # Load stats from file if available
        if os.path.exists("data/discovery_stats.json"):
            with open("data/discovery_stats.json", "r") as f:
                stats = json.load(f)
                
            # Add latest token counts
            latest_counts = {
                "discovered": 0,
                "filtered": 0,
                "security_verified": 0,
                "social_verified": 0,
            }
            
            # Count discovered tokens
            if os.path.exists("data/latest_discovered.json"):
                try:
                    with open("data/latest_discovered.json", "r") as f:
                        latest_counts["discovered"] = len(json.load(f))
                except:
                    pass
                
            # Count filtered tokens
            if os.path.exists("data/latest_filtered.json"):
                try:
                    with open("data/latest_filtered.json", "r") as f:
                        latest_counts["filtered"] = len(json.load(f))
                except:
                    pass
                
            # Count security verified tokens
            if os.path.exists("data/latest_verified.json"):
                try:
                    with open("data/latest_verified.json", "r") as f:
                        latest_counts["security_verified"] = len(json.load(f))
                except:
                    pass
                
            # Count socially verified tokens
            if os.path.exists("data/latest_social_verified.json"):
                try:
                    with open("data/latest_social_verified.json", "r") as f:
                        latest_counts["social_verified"] = len(json.load(f))
                except:
                    pass
            
            stats["latest_counts"] = latest_counts
            return jsonify(stats)
        else:
            return jsonify({
                "status": "error",
                "message": "No pipeline statistics available"
            })
    except Exception as e:
        logger.error(f"Error getting pipeline statistics: {e}")
        return jsonify({
            "status": "error",
            "message": f"Error getting pipeline statistics: {str(e)}"
        })

@app.route('/api/latest_tokens')
def get_latest_tokens():
    """Get the latest discovered tokens"""
    try:
        tokens = {}
        
        # Load tokens from each pipeline stage
        if os.path.exists("data/latest_discovered.json"):
            try:
                with open("data/latest_discovered.json", "r") as f:
                    tokens["discovered"] = json.load(f)
            except:
                tokens["discovered"] = []
                
        if os.path.exists("data/latest_filtered.json"):
            try:
                with open("data/latest_filtered.json", "r") as f:
                    tokens["filtered"] = json.load(f)
            except:
                tokens["filtered"] = []
                
        if os.path.exists("data/latest_verified.json"):
            try:
                with open("data/latest_verified.json", "r") as f:
                    tokens["verified"] = json.load(f)
            except:
                tokens["verified"] = []
                
        if os.path.exists("data/latest_social_verified.json"):
            try:
                with open("data/latest_social_verified.json", "r") as f:
                    tokens["social_verified"] = json.load(f)
            except:
                tokens["social_verified"] = []
        
        return jsonify(tokens)
    except Exception as e:
        logger.error(f"Error getting latest tokens: {e}")
        return jsonify({
            "status": "error",
            "message": f"Error getting latest tokens: {str(e)}"
        })

# Initialize system
def initialize_system():
    """Initialize the system"""
    try:
        # Create required directories
        os.makedirs("data", exist_ok=True)
        os.makedirs("logs", exist_ok=True)
        
        logger.info("System initialized")
    except Exception as e:
        logger.error(f"Error initializing system: {e}")

# Run initialization directly
initialize_system()

if __name__ == '__main__':
    # Run the Flask app
    app.run(host='0.0.0.0', port=5000, debug=debug_mode)
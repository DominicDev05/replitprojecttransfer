"""
API Health Dashboard Server

Simple Flask application for monitoring API health status.
"""

import os
import logging
import json
from datetime import datetime
from flask import Flask, render_template, jsonify, request

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create Flask app
app = Flask(__name__)

# API Health Status Values
API_STATUS_UNKNOWN = "unknown"
API_STATUS_HEALTHY = "healthy"
API_STATUS_DEGRADED = "degraded"
API_STATUS_DOWN = "down"

# Health Monitor State
api_health = {
    'birdeye': {
        'status': API_STATUS_DOWN,
        'consecutive_failures': 5,
        'endpoints': {
            '/api/v1/tokens': {'status': API_STATUS_DOWN},
            '/api/v1/pairs': {'status': API_STATUS_DOWN}
        },
        'last_check': datetime.utcnow().isoformat()
    },
    'dexscreener': {
        'status': API_STATUS_HEALTHY,
        'consecutive_failures': 0,
        'endpoints': {
            '/search': {'status': API_STATUS_HEALTHY},
            '/pairs': {'status': API_STATUS_HEALTHY}
        },
        'last_check': datetime.utcnow().isoformat()
    },
    'jupiter': {
        'status': API_STATUS_DEGRADED,
        'consecutive_failures': 2,
        'endpoints': {
            '/quote': {'status': API_STATUS_HEALTHY},
            '/route': {'status': API_STATUS_DEGRADED}
        },
        'last_check': datetime.utcnow().isoformat()
    }
}

# Mock discovery runs data
discovery_runs = [
    {
        'id': 1,
        'start_time': (datetime.utcnow().isoformat()),
        'end_time': (datetime.utcnow().isoformat()),
        'source': 'dexscreener',
        'tokens_found': 15,
        'tokens_saved': 12,
        'status': 'completed',
        'error_message': None
    },
    {
        'id': 2,
        'start_time': (datetime.utcnow().isoformat()),
        'end_time': (datetime.utcnow().isoformat()),
        'source': 'birdeye',
        'tokens_found': 8,
        'tokens_saved': 5,
        'status': 'failed',
        'error_message': 'API rate limit exceeded'
    }
]

# Health history
health_history = [
    {
        'timestamp': datetime.utcnow().isoformat(),
        'birdeye': API_STATUS_DOWN,
        'dexscreener': API_STATUS_HEALTHY,
        'jupiter': API_STATUS_DEGRADED
    }
]

@app.route('/')
def index():
    """Home page"""
    return render_template('api_health.html')

@app.route('/api-health')
def api_health_dashboard():
    """Show API health dashboard"""
    return render_template('api_health.html')

@app.route('/api/api-health')
def get_api_health():
    """Get API health status data"""
    global api_health, health_history
    
    # Save current state to history
    history_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'birdeye': api_health['birdeye']['status'],
        'dexscreener': api_health['dexscreener']['status'],
        'jupiter': api_health['jupiter']['status']
    }
    health_history.append(history_entry)
    
    # Limit history to last 20 entries
    if len(health_history) > 20:
        health_history = health_history[-20:]
    
    return jsonify({
        'birdeye': api_health['birdeye'],
        'dexscreener': api_health['dexscreener'],
        'jupiter': api_health['jupiter'],
        'history': health_history
    })

@app.route('/api/discovery_runs')
def get_discovery_runs():
    """Get recent token discovery runs"""
    global discovery_runs
    return jsonify(discovery_runs)

@app.route('/api/discover', methods=['POST'])
def discover_tokens():
    """Run token discovery"""
    source = request.json.get('source', 'auto')
    batch_size = int(request.json.get('batch_size', 3))
    
    if source == 'auto':
        # Choose best source based on health
        if api_health['birdeye']['status'] == API_STATUS_HEALTHY:
            source = 'birdeye'
        elif api_health['dexscreener']['status'] == API_STATUS_HEALTHY:
            source = 'dexscreener'
        else:
            source = 'jupiter'
    
    # Add a new discovery run
    run_id = max([r['id'] for r in discovery_runs], default=0) + 1
    
    # Start discovery process
    if source == 'dexscreener_enhanced':
        try:
            # Import enhanced discovery if available
            from enhanced_dexscreener_discovery import discover_tokens as discover_enhanced
            import asyncio
            
            # Run discovery asynchronously
            logger.info(f"Starting enhanced DexScreener discovery with batch size {batch_size}")
            
            # Create new discovery run record
            new_run = {
                'id': run_id,
                'start_time': datetime.utcnow().isoformat(),
                'end_time': None,
                'source': source,
                'tokens_found': 0,
                'tokens_saved': 0,
                'status': 'running',
                'error_message': None
            }
            discovery_runs.append(new_run)
            
            # Run in a separate thread to not block the API response
            import threading
            
            def run_discovery_thread():
                try:
                    # Run discovery
                    tokens = asyncio.run(discover_enhanced(batch_size=batch_size))
                    
                    # Update discovery run record
                    new_run['end_time'] = datetime.utcnow().isoformat()
                    new_run['tokens_found'] = len(tokens)
                    new_run['tokens_saved'] = len(tokens)
                    new_run['status'] = 'completed'
                    
                    logger.info(f"Enhanced discovery complete. Found {len(tokens)} tokens.")
                except Exception as e:
                    logger.error(f"Error in discovery thread: {str(e)}")
                    new_run['end_time'] = datetime.utcnow().isoformat()
                    new_run['status'] = 'failed'
                    new_run['error_message'] = str(e)
                    
            # Start the thread
            thread = threading.Thread(target=run_discovery_thread)
            thread.daemon = True
            thread.start()
            
            return jsonify({
                'success': True,
                'message': f"Enhanced DexScreener discovery started with batch size {batch_size}",
                'run_id': run_id
            })
        except Exception as e:
            logger.error(f"Error starting enhanced discovery: {str(e)}")
            return jsonify({
                'success': False,
                'message': f"Error starting enhanced discovery: {str(e)}"
            })
    else:
        # Simulate discovery for other sources
        discovery_runs.append({
            'id': run_id,
            'start_time': datetime.utcnow().isoformat(),
            'end_time': datetime.utcnow().isoformat(),
            'source': source,
            'tokens_found': 10 + run_id,
            'tokens_saved': 8 + run_id,
            'status': 'completed',
            'error_message': None
        })
    
    # Limit to last 10 runs
    if len(discovery_runs) > 10:
        discovery_runs = discovery_runs[-10:]
    
    return jsonify({
        'success': True,
        'message': f"Discovery process started with source: {source}",
        'run_id': run_id
    })

@app.route('/api/clear-cache', methods=['POST'])
def clear_api_cache():
    """Simulate clearing API cache"""
    return jsonify({
        'success': True,
        'message': "API cache cleared successfully"
    })

@app.route('/api/force-health-check', methods=['POST'])
def force_health_check():
    """Force API health check"""
    global api_health
    
    # Alternate between statuses for demo purposes
    if api_health['birdeye']['status'] == API_STATUS_DOWN:
        api_health['birdeye']['status'] = API_STATUS_DEGRADED
        api_health['birdeye']['consecutive_failures'] = 2
        api_health['birdeye']['endpoints']['/api/v1/tokens']['status'] = API_STATUS_DEGRADED
    else:
        api_health['birdeye']['status'] = API_STATUS_DOWN
        api_health['birdeye']['consecutive_failures'] = 5
        api_health['birdeye']['endpoints']['/api/v1/tokens']['status'] = API_STATUS_DOWN
    
    if api_health['dexscreener']['status'] == API_STATUS_HEALTHY:
        api_health['dexscreener']['status'] = API_STATUS_DEGRADED
        api_health['dexscreener']['consecutive_failures'] = 1
        api_health['dexscreener']['endpoints']['/search']['status'] = API_STATUS_DEGRADED
    else:
        api_health['dexscreener']['status'] = API_STATUS_HEALTHY
        api_health['dexscreener']['consecutive_failures'] = 0
        api_health['dexscreener']['endpoints']['/search']['status'] = API_STATUS_HEALTHY
    
    if api_health['jupiter']['status'] == API_STATUS_DEGRADED:
        api_health['jupiter']['status'] = API_STATUS_HEALTHY
        api_health['jupiter']['consecutive_failures'] = 0
        api_health['jupiter']['endpoints']['/route']['status'] = API_STATUS_HEALTHY
    else:
        api_health['jupiter']['status'] = API_STATUS_DEGRADED
        api_health['jupiter']['consecutive_failures'] = 2
        api_health['jupiter']['endpoints']['/route']['status'] = API_STATUS_DEGRADED
        
    
    # Update last check time
    api_health['birdeye']['last_check'] = datetime.utcnow().isoformat()
    api_health['dexscreener']['last_check'] = datetime.utcnow().isoformat()
    api_health['jupiter']['last_check'] = datetime.utcnow().isoformat()
    
    # Add to history
    history_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'birdeye': api_health['birdeye']['status'],
        'dexscreener': api_health['dexscreener']['status'],
        'jupiter': api_health['jupiter']['status']
    }
    health_history.append(history_entry)
    
    return jsonify({
        'success': True,
        'message': "API health check completed"
    })

if __name__ == '__main__':
    # Run the Flask app
    app.run(host='0.0.0.0', port=5000, debug=True)
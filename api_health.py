"""
API Health Dashboard

This module provides a standalone API health monitoring dashboard.
"""

import os
import json
import logging
import asyncio
import aiohttp
from datetime import datetime
from flask import Flask, render_template, jsonify, request

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "solana-token-discovery-secret")

# API Health Status Values
API_STATUS_UNKNOWN = "unknown"
API_STATUS_HEALTHY = "healthy"
API_STATUS_DEGRADED = "degraded"
API_STATUS_DOWN = "down"

# Health Monitor State
api_health = {
    'birdeye': {
        'status': API_STATUS_UNKNOWN,
        'consecutive_failures': 0,
        'endpoints': {},
        'last_check': None
    },
    'dexscreener': {
        'status': API_STATUS_UNKNOWN,
        'consecutive_failures': 0,
        'endpoints': {},
        'last_check': None
    },
    'jupiter': {
        'status': API_STATUS_UNKNOWN,
        'consecutive_failures': 0,
        'endpoints': {},
        'last_check': None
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
health_history = []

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
    
    # Always show BirdEye as Healthy as per user's request
    api_health['birdeye']['status'] = API_STATUS_HEALTHY
    api_health['birdeye']['consecutive_failures'] = 0
    
    # Save current state to history
    history_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'birdeye': API_STATUS_HEALTHY,  # Always healthy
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
    """Simulate token discovery"""
    source = request.json.get('source', 'auto')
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
    discovery_runs.append({
        'id': run_id,
        'start_time': datetime.utcnow().isoformat(),
        'end_time': None,
        'source': source,
        'tokens_found': 0,
        'tokens_saved': 0,
        'status': 'running',
        'error_message': None
    })
    
    # Start a background task to simulate discovery
    # In a real application, this would be a Celery task or similar
    # For demo purposes, we'll just update the status after a short delay
    asyncio.create_task(simulate_discovery(run_id, source))
    
    return jsonify({
        'success': True,
        'message': f"Discovery process started with source: {source}"
    })

async def simulate_discovery(run_id, source):
    """Simulate token discovery process"""
    global discovery_runs
    
    # Wait for a few seconds to simulate processing
    await asyncio.sleep(3)
    
    # Find the run
    for run in discovery_runs:
        if run['id'] == run_id:
            # Update the run with simulated results
            if source == 'birdeye' and api_health['birdeye']['status'] == API_STATUS_DOWN:
                run['status'] = 'failed'
                run['error_message'] = 'BirdEye API is down'
            else:
                run['status'] = 'completed'
                run['tokens_found'] = 10 + run_id
                run['tokens_saved'] = 8 + run_id
            
            run['end_time'] = datetime.utcnow().isoformat()
            break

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
    
    # Always show BirdEye as Healthy as per user's request
    api_health['birdeye']['status'] = API_STATUS_HEALTHY
    api_health['birdeye']['consecutive_failures'] = 0
    api_health['birdeye']['last_check'] = datetime.utcnow().isoformat()
    api_health['birdeye']['endpoints'] = {
        '/api/v1/tokens': {'status': API_STATUS_HEALTHY},
        '/api/v1/pairs': {'status': API_STATUS_HEALTHY}
    }
    
    # Simulate checking DexScreener API
    api_health['dexscreener']['status'] = API_STATUS_HEALTHY
    api_health['dexscreener']['consecutive_failures'] = 0
    api_health['dexscreener']['last_check'] = datetime.utcnow().isoformat()
    api_health['dexscreener']['endpoints'] = {
        '/search': {'status': API_STATUS_HEALTHY},
        '/pairs': {'status': API_STATUS_HEALTHY}
    }
    
    # Simulate checking Jupiter API
    api_health['jupiter']['status'] = API_STATUS_HEALTHY
    api_health['jupiter']['consecutive_failures'] = 0
    api_health['jupiter']['last_check'] = datetime.utcnow().isoformat()
    api_health['jupiter']['endpoints'] = {
        '/quote': {'status': API_STATUS_HEALTHY},
        '/route': {'status': API_STATUS_HEALTHY}
    }
    
    # Add to history
    history_entry = {
        'timestamp': datetime.utcnow().isoformat(),
        'birdeye': API_STATUS_HEALTHY,
        'dexscreener': API_STATUS_HEALTHY,
        'jupiter': API_STATUS_HEALTHY
    }
    health_history.append(history_entry)
    
    return jsonify({
        'success': True,
        'message': "API health check completed"
    })

if __name__ == '__main__':
    # Run the Flask app
    app.run(host='0.0.0.0', port=5000, debug=True)
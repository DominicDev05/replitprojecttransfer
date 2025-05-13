#!/usr/bin/env python3
"""
Flask Web Application for Monitoring Pipeline Status

This module provides a minimal Flask web application for gunicorn to start.
"""

import os
import time
import json
import logging
import sys
from flask import Flask, jsonify, render_template_string
import asyncio
import threading

# Import API integration
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
try:
    # Try to import new API self-healing system
    from api_self_healing_manager import api_manager
    from api_health_monitor import APIHealthMonitor
    NEW_API_SYSTEM_AVAILABLE = True
    logger.info("✅ New self-healing API system is available")
except ImportError:
    NEW_API_SYSTEM_AVAILABLE = False
    logger.warning("⚠️ New self-healing API system not available, will try legacy system")
    
    # Fall back to legacy API integration
    try:
        from self_healing_api_integration import api_integration
        from api_endpoint_discovery import api_discovery
        LEGACY_API_AVAILABLE = True
        logger.info("✅ Legacy API integration is available")
    except ImportError:
        LEGACY_API_AVAILABLE = False
        logger.error("❌ No API integration available")

# Determine overall API availability
API_INTEGRATION_AVAILABLE = NEW_API_SYSTEM_AVAILABLE or LEGACY_API_AVAILABLE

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

# Initialize the API integration in a separate thread
def init_api_integration():
    """Initialize the API integration"""
    if not API_INTEGRATION_AVAILABLE:
        logger.error("❌ No API integration available, skipping initialization")
        return
        
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    if NEW_API_SYSTEM_AVAILABLE:
        logger.info("Initializing new self-healing API system...")
        
        # Start the API manager
        loop.run_until_complete(api_manager.start())
        
        if api_manager.ready:
            logger.info("✅ Self-healing API system initialized successfully")
        else:
            logger.error("❌ Failed to initialize self-healing API system")
            
    elif LEGACY_API_AVAILABLE:
        logger.info("Initializing legacy API integration...")
        
        # Start API discovery
        loop.run_until_complete(api_discovery.start())
        
        # Start API integration
        loop.run_until_complete(api_integration.start())
        
        logger.info("✅ Legacy API integration initialized")

# Start initialization in a separate thread
if API_INTEGRATION_AVAILABLE:
    init_thread = threading.Thread(target=init_api_integration)
    init_thread.daemon = True
    init_thread.start()

# HTML template for the dashboard
DASHBOARD_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>API Health Dashboard</title>
    <link href="https://cdn.replit.com/agent/bootstrap-agent-dark-theme.min.css" rel="stylesheet">
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        .status-healthy { color: #28a745; }
        .status-warning { color: #ffc107; }
        .status-error { color: #dc3545; }
    </style>
</head>
<body>
    <div class="container mt-4">
        <h1 class="mb-4">API Health Dashboard</h1>
        
        <div class="row">
            <div class="col-md-12 mb-4">
                <div class="card">
                    <div class="card-header">
                        <h5 class="card-title">API Status Overview</h5>
                    </div>
                    <div class="card-body">
                        <div class="table-responsive">
                            <table class="table">
                                <thead>
                                    <tr>
                                        <th>Service</th>
                                        <th>Status</th>
                                        <th>Success Rate</th>
                                        <th>Response Time</th>
                                        <th>Last Success</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {% for service in services %}
                                    <tr>
                                        <td>{{ service.name }}</td>
                                        <td>
                                            {% if service.status == 'healthy' %}
                                                <span class="status-healthy">● Healthy</span>
                                            {% elif service.status == 'warning' %}
                                                <span class="status-warning">● Warning</span>
                                            {% else %}
                                                <span class="status-error">● Error</span>
                                            {% endif %}
                                        </td>
                                        <td>{{ service.success_rate }}%</td>
                                        <td>{{ service.response_time }}ms</td>
                                        <td>{{ service.last_success }}</td>
                                    </tr>
                                    {% endfor %}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <div class="row">
            <div class="col-md-6 mb-4">
                <div class="card">
                    <div class="card-header">
                        <h5 class="card-title">API Success Rate</h5>
                    </div>
                    <div class="card-body">
                        <canvas id="successRateChart" width="400" height="300"></canvas>
                    </div>
                </div>
            </div>
            
            <div class="col-md-6 mb-4">
                <div class="card">
                    <div class="card-header">
                        <h5 class="card-title">API Response Time</h5>
                    </div>
                    <div class="card-body">
                        <canvas id="responseTimeChart" width="400" height="300"></canvas>
                    </div>
                </div>
            </div>
        </div>
        
        <div class="row">
            <div class="col-md-12 mb-4">
                <div class="card">
                    <div class="card-header">
                        <h5 class="card-title">Working Endpoints</h5>
                    </div>
                    <div class="card-body">
                        <div class="table-responsive">
                            <table class="table">
                                <thead>
                                    <tr>
                                        <th>Service</th>
                                        <th>Endpoint Type</th>
                                        <th>URL</th>
                                        <th>Method</th>
                                        <th>Success Rate</th>
                                    </tr>
                                </thead>
                                <tbody>
                                    {% for endpoint in endpoints %}
                                    <tr>
                                        <td>{{ endpoint.service }}</td>
                                        <td>{{ endpoint.type }}</td>
                                        <td>{{ endpoint.url }}</td>
                                        <td>{{ endpoint.method }}</td>
                                        <td>{{ endpoint.success_rate }}%</td>
                                    </tr>
                                    {% endfor %}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <script>
        // Success Rate Chart
        var ctx1 = document.getElementById('successRateChart').getContext('2d');
        var successRateChart = new Chart(ctx1, {
            type: 'bar',
            data: {
                labels: {{ services_names|safe }},
                datasets: [{
                    label: 'Success Rate (%)',
                    data: {{ success_rates|safe }},
                    backgroundColor: {{ colors|safe }},
                    borderWidth: 1
                }]
            },
            options: {
                scales: {
                    y: {
                        beginAtZero: true,
                        max: 100
                    }
                }
            }
        });
        
        // Response Time Chart
        var ctx2 = document.getElementById('responseTimeChart').getContext('2d');
        var responseTimeChart = new Chart(ctx2, {
            type: 'bar',
            data: {
                labels: {{ services_names|safe }},
                datasets: [{
                    label: 'Response Time (ms)',
                    data: {{ response_times|safe }},
                    backgroundColor: {{ colors|safe }},
                    borderWidth: 1
                }]
            },
            options: {
                scales: {
                    y: {
                        beginAtZero: true
                    }
                }
            }
        });
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    """Render status page"""
    if not API_INTEGRATION_AVAILABLE:
        return jsonify({
            "status": "OK",
            "message": "The Ultimate Pipeline is running as a background process. API integration is not available."
        })
    
    # Get API stats
    services = []
    success_rates = []
    response_times = []
    services_names = []
    colors = []
    
    if hasattr(api_integration, 'stats') and 'clients' in api_integration.stats:
        for name, stats in api_integration.stats.get('clients', {}).items():
            # Calculate service stats
            success_count = stats.get('success_count', 0)
            failure_count = stats.get('failure_count', 0)
            total_count = success_count + failure_count
            
            if total_count > 0:
                success_rate = round((success_count / total_count) * 100, 2)
            else:
                success_rate = 0
            
            # Determine status
            if success_rate >= 80:
                status = 'healthy'
                color = 'rgba(40, 167, 69, 0.7)'  # green
            elif success_rate >= 50:
                status = 'warning'
                color = 'rgba(255, 193, 7, 0.7)'  # yellow
            else:
                status = 'error'
                color = 'rgba(220, 53, 69, 0.7)'  # red
            
            # Calculate average response time
            response_time = 0
            for endpoint_type, endpoint_stats in stats.get('endpoints', {}).items():
                if endpoint_stats.get('response_times'):
                    response_time += sum(endpoint_stats.get('response_times', [])) / len(endpoint_stats.get('response_times', []))
            
            if len(stats.get('endpoints', {})) > 0:
                response_time = round(response_time / len(stats.get('endpoints', {})) * 1000, 2)  # Convert to ms
            
            # Format last success time
            last_success = stats.get('last_success', 0)
            if last_success > 0:
                last_success_str = time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(last_success))
            else:
                last_success_str = 'Never'
            
            # Add to services list
            services.append({
                'name': name,
                'status': status,
                'success_rate': success_rate,
                'response_time': response_time,
                'last_success': last_success_str
            })
            
            # Add to chart data
            services_names.append(name)
            success_rates.append(success_rate)
            response_times.append(response_time)
            colors.append(color)
    
    # Get endpoint data
    endpoints = []
    
    if hasattr(api_discovery, 'endpoints'):
        for service, service_endpoints in api_discovery.endpoints.items():
            for endpoint_type, urls in service_endpoints.items():
                for url, stats in urls.items():
                    success_count = stats.get('success_count', 0)
                    failure_count = stats.get('failure_count', 0)
                    total_count = success_count + failure_count
                    
                    if total_count > 0:
                        success_rate = round((success_count / total_count) * 100, 2)
                    else:
                        success_rate = 0
                    
                    endpoints.append({
                        'service': service,
                        'type': endpoint_type,
                        'url': url,
                        'method': stats.get('method', 'GET'),
                        'success_rate': success_rate
                    })
    
    # Render dashboard
    return render_template_string(
        DASHBOARD_TEMPLATE,
        services=services,
        endpoints=endpoints,
        services_names=json.dumps(services_names),
        success_rates=json.dumps(success_rates),
        response_times=json.dumps(response_times),
        colors=json.dumps(colors)
    )

@app.route('/health')
def health():
    """Health check endpoint"""
    return jsonify({"status": "healthy"})

@app.route('/api/health')
def api_health():
    """API health check endpoint"""
    if not API_INTEGRATION_AVAILABLE:
        return jsonify({
            "status": "error",
            "message": "API integration is not available."
        })
    
    # Get API stats
    stats = {}
    
    if hasattr(api_integration, 'stats') and 'clients' in api_integration.stats:
        stats = api_integration.stats.get('clients', {})
    
    return jsonify({
        "status": "OK",
        "stats": stats
    })

@app.route('/api/endpoints')
def api_endpoints():
    """Get discovered API endpoints"""
    if not API_INTEGRATION_AVAILABLE:
        return jsonify({
            "status": "error",
            "message": "API integration is not available."
        })
    
    # Get endpoint data
    endpoints = {}
    
    if hasattr(api_discovery, 'endpoints'):
        endpoints = api_discovery.endpoints
    
    return jsonify({
        "status": "OK",
        "endpoints": endpoints
    })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
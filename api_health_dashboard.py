#!/usr/bin/env python3
"""
API Health Dashboard

This module provides a web-based dashboard for monitoring
the health of APIs used in the token discovery pipeline.
"""

import os
import sys
import time
import json
import logging
import asyncio
from typing import Dict, List, Any
from datetime import datetime
from flask import Flask, render_template, jsonify, request

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create Flask app
app = Flask(__name__)

# Constants
API_HEALTH_FILE = "api_health_status.json"
STATS_FILE = os.path.join("data", "pipeline_stats.json")
API_CHECK_INTERVAL = 60  # seconds

# Check API health in background
api_health_data = {
    "birdeye": {"status": "unknown", "last_check": 0, "success_rate": 0},
    "dexscreener": {"status": "unknown", "last_check": 0, "success_rate": 0},
    "jupiter": {"status": "unknown", "last_check": 0, "success_rate": 0},
    "solscan": {"status": "unknown", "last_check": 0, "success_rate": 0},
    "helius": {"status": "unknown", "last_check": 0, "success_rate": 0}
}

# Load API health data from file
def load_api_health():
    global api_health_data
    
    try:
        if os.path.exists(API_HEALTH_FILE):
            with open(API_HEALTH_FILE, "r") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    api_health_data = data
                    logger.info(f"Loaded API health data from {API_HEALTH_FILE}")
    except Exception as e:
        logger.warning(f"Error loading API health data: {e}")

# Save API health data to file
def save_api_health():
    try:
        with open(API_HEALTH_FILE, "w") as f:
            json.dump(api_health_data, f, indent=2)
            logger.debug(f"Saved API health data to {API_HEALTH_FILE}")
    except Exception as e:
        logger.warning(f"Error saving API health data: {e}")

# Load pipeline stats from file
def load_pipeline_stats():
    try:
        if os.path.exists(STATS_FILE):
            with open(STATS_FILE, "r") as f:
                stats = json.load(f)
                return stats
    except Exception as e:
        logger.warning(f"Error loading pipeline stats: {e}")
    
    return {}

# Check API health from external tool
async def check_api_health():
    # In a real implementation, this would use the optimized API clients
    # Here we just use the saved status from the pipeline
    stats = load_pipeline_stats()
    
    if stats and "api_status" in stats:
        api_status = stats["api_status"]
        
        # Update API health data
        for api, status in api_status.items():
            if api in api_health_data:
                api_health_data[api]["status"] = status
                api_health_data[api]["last_check"] = time.time()
                
                # Update success rate based on status
                if status == "healthy":
                    success_rate = 100
                elif status == "degraded":
                    success_rate = 50
                else:
                    success_rate = 0
                    
                api_health_data[api]["success_rate"] = success_rate

# Background task to periodically check API health
async def background_health_check():
    while True:
        try:
            await check_api_health()
            save_api_health()
        except Exception as e:
            logger.error(f"Error checking API health: {e}")
        
        # Sleep for check interval
        await asyncio.sleep(API_CHECK_INTERVAL)

# Start background task
def start_background_tasks():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.create_task(background_health_check())
    loop.run_forever()

# Create templates directory and index.html
def create_templates():
    os.makedirs("templates", exist_ok=True)
    
    # Create index.html
    index_html = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>API Health Dashboard</title>
    <link href="https://cdn.replit.com/agent/bootstrap-agent-dark-theme.min.css" rel="stylesheet">
    <style>
        body {
            padding-top: 2rem;
        }
        .card {
            margin-bottom: 1rem;
        }
        .badge-healthy {
            background-color: #28a745;
        }
        .badge-degraded {
            background-color: #ffc107;
        }
        .badge-down {
            background-color: #dc3545;
        }
        .badge-unknown {
            background-color: #6c757d;
        }
        .progress {
            height: 5px;
            margin-bottom: 0.5rem;
        }
        .timestamp {
            font-size: 0.8rem;
            color: #6c757d;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1 class="mb-4">API Health Dashboard</h1>
        
        <div class="row mb-4">
            <div class="col-md-6">
                <div class="card">
                    <div class="card-header d-flex justify-content-between align-items-center">
                        <h5 class="mb-0">Pipeline Status</h5>
                        <span id="pipeline-badge" class="badge"></span>
                    </div>
                    <div class="card-body">
                        <div class="row">
                            <div class="col-md-6">
                                <p><strong>Discovered Tokens:</strong> <span id="discovered-tokens">0</span></p>
                                <p><strong>Filtered Tokens:</strong> <span id="filtered-tokens">0</span></p>
                            </div>
                            <div class="col-md-6">
                                <p><strong>Security Verified:</strong> <span id="security-verified">0</span></p>
                                <p><strong>Social Verified:</strong> <span id="social-verified">0</span></p>
                            </div>
                        </div>
                        <p class="text-end timestamp">Last updated: <span id="stats-timestamp">-</span></p>
                    </div>
                </div>
            </div>
            
            <div class="col-md-6">
                <div class="card">
                    <div class="card-header">
                        <h5 class="mb-0">API Health Summary</h5>
                    </div>
                    <div class="card-body">
                        <div class="progress mb-3">
                            <div id="overall-health-bar" class="progress-bar" role="progressbar" style="width: 0%" aria-valuenow="0" aria-valuemin="0" aria-valuemax="100"></div>
                        </div>
                        <div class="row">
                            <div class="col-md-6">
                                <p><strong>Healthy APIs:</strong> <span id="healthy-apis">0</span></p>
                                <p><strong>Degraded APIs:</strong> <span id="degraded-apis">0</span></p>
                            </div>
                            <div class="col-md-6">
                                <p><strong>Down APIs:</strong> <span id="down-apis">0</span></p>
                                <p><strong>Unknown APIs:</strong> <span id="unknown-apis">0</span></p>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <h2 class="mb-3">API Status</h2>
        <div class="row" id="api-cards">
            <!-- API cards will be added here by JavaScript -->
        </div>
        
        <div class="text-end mt-3 mb-5">
            <button id="refresh-button" class="btn btn-primary">Refresh Data</button>
            <button id="force-check-button" class="btn btn-secondary">Force Health Check</button>
        </div>
    </div>
    
    <script>
        // Function to format timestamp
        function formatTimestamp(timestamp) {
            return new Date(timestamp * 1000).toLocaleString();
        }
        
        // Function to update API health data
        function updateApiHealth(data) {
            // Clear existing cards
            document.getElementById('api-cards').innerHTML = '';
            
            // Count API statuses
            let healthyCount = 0;
            let degradedCount = 0;
            let downCount = 0;
            let unknownCount = 0;
            let totalSuccessRate = 0;
            
            // Process each API
            Object.keys(data).forEach(api => {
                const apiData = data[api];
                const status = apiData.status;
                const successRate = apiData.success_rate || 0;
                const lastCheck = apiData.last_check || 0;
                
                // Update counts
                if (status === 'healthy') healthyCount++;
                else if (status === 'degraded') degradedCount++;
                else if (status === 'down') downCount++;
                else unknownCount++;
                
                totalSuccessRate += successRate;
                
                // Create API card
                const card = document.createElement('div');
                card.className = 'col-md-4 mb-3';
                card.innerHTML = `
                    <div class="card">
                        <div class="card-header d-flex justify-content-between align-items-center">
                            <h5 class="mb-0">${api.charAt(0).toUpperCase() + api.slice(1)}</h5>
                            <span class="badge badge-${status}">${status.toUpperCase()}</span>
                        </div>
                        <div class="card-body">
                            <div class="progress mb-2">
                                <div class="progress-bar" role="progressbar" style="width: ${successRate}%" 
                                     aria-valuenow="${successRate}" aria-valuemin="0" aria-valuemax="100"></div>
                            </div>
                            <p><strong>Success Rate:</strong> ${successRate}%</p>
                            <p class="text-end timestamp">Last check: ${formatTimestamp(lastCheck)}</p>
                        </div>
                    </div>
                `;
                
                document.getElementById('api-cards').appendChild(card);
            });
            
            // Update summary
            document.getElementById('healthy-apis').textContent = healthyCount;
            document.getElementById('degraded-apis').textContent = degradedCount;
            document.getElementById('down-apis').textContent = downCount;
            document.getElementById('unknown-apis').textContent = unknownCount;
            
            // Calculate overall health percentage
            const apiCount = Object.keys(data).length;
            const overallHealth = apiCount > 0 ? totalSuccessRate / apiCount : 0;
            
            // Update overall health bar
            const healthBar = document.getElementById('overall-health-bar');
            healthBar.style.width = overallHealth + '%';
            healthBar.setAttribute('aria-valuenow', overallHealth);
            
            // Set health bar color based on overall health
            if (overallHealth >= 80) {
                healthBar.className = 'progress-bar bg-success';
            } else if (overallHealth >= 50) {
                healthBar.className = 'progress-bar bg-warning';
            } else {
                healthBar.className = 'progress-bar bg-danger';
            }
        }
        
        // Function to update pipeline stats
        function updatePipelineStats(stats) {
            document.getElementById('discovered-tokens').textContent = stats.discovered_tokens || 0;
            document.getElementById('filtered-tokens').textContent = stats.filtered_tokens || 0;
            document.getElementById('security-verified').textContent = stats.security_verified || 0;
            document.getElementById('social-verified').textContent = stats.social_verified || 0;
            
            // Update timestamp
            document.getElementById('stats-timestamp').textContent = stats.last_update || '-';
            
            // Update pipeline status badge
            const pipelineBadge = document.getElementById('pipeline-badge');
            const pipelineStatus = stats.pipeline_status || 'unknown';
            
            pipelineBadge.textContent = pipelineStatus.toUpperCase();
            pipelineBadge.className = `badge badge-${pipelineStatus === 'active' ? 'healthy' : 'degraded'}`;
        }
        
        // Function to fetch API health data
        function fetchApiHealth() {
            fetch('/api/health')
                .then(response => response.json())
                .then(data => {
                    updateApiHealth(data);
                })
                .catch(error => {
                    console.error('Error fetching API health:', error);
                });
        }
        
        // Function to fetch pipeline stats
        function fetchPipelineStats() {
            fetch('/api/stats')
                .then(response => response.json())
                .then(data => {
                    updatePipelineStats(data);
                })
                .catch(error => {
                    console.error('Error fetching pipeline stats:', error);
                });
        }
        
        // Function to force health check
        function forceHealthCheck() {
            fetch('/api/force-check', { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        alert('Health check initiated');
                        // Refresh data after a short delay
                        setTimeout(() => {
                            fetchApiHealth();
                            fetchPipelineStats();
                        }, 2000);
                    } else {
                        alert('Failed to initiate health check');
                    }
                })
                .catch(error => {
                    console.error('Error initiating health check:', error);
                    alert('Error initiating health check');
                });
        }
        
        // Set up event listeners
        document.getElementById('refresh-button').addEventListener('click', () => {
            fetchApiHealth();
            fetchPipelineStats();
        });
        
        document.getElementById('force-check-button').addEventListener('click', () => {
            forceHealthCheck();
        });
        
        // Initial data load
        document.addEventListener('DOMContentLoaded', () => {
            fetchApiHealth();
            fetchPipelineStats();
            
            // Refresh data periodically
            setInterval(() => {
                fetchApiHealth();
                fetchPipelineStats();
            }, 30000); // Refresh every 30 seconds
        });
    </script>
</body>
</html>
"""
    
    with open(os.path.join("templates", "index.html"), "w") as f:
        f.write(index_html)

# Initialize
def init():
    # Load API health data
    load_api_health()
    
    # Create templates
    create_templates()
    
    # Start background tasks in a separate thread
    import threading
    bg_thread = threading.Thread(target=start_background_tasks, daemon=True)
    bg_thread.start()

# Routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/health')
def api_health():
    return jsonify(api_health_data)

@app.route('/api/stats')
def api_stats():
    return jsonify(load_pipeline_stats())

@app.route('/api/force-check', methods=['POST'])
def force_check():
    # Force health check
    asyncio.run(check_api_health())
    save_api_health()
    
    return jsonify({"success": True})

if __name__ == '__main__':
    init()
    app.run(debug=True, host='0.0.0.0', port=5001)
#!/usr/bin/env python3
"""
Stability Dashboard for CoinCatcher Bot

Web dashboard to monitor system health, stability metrics, and crash prevention status.
"""

from flask import Flask, render_template_string, jsonify
import json
import time
import os
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

def create_stability_dashboard(main_app):
    """Add stability monitoring routes to the main Flask app"""
    
    @main_app.route('/stability')
    def stability_dashboard():
        """Display stability monitoring dashboard"""
        
        dashboard_html = """
        <!DOCTYPE html>
        <html>
        <head>
            <title>CoinCatcher Stability Monitor</title>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <style>
                body { font-family: Arial, sans-serif; margin: 20px; background: #f5f5f5; }
                .container { max-width: 1200px; margin: 0 auto; }
                .card { background: white; padding: 20px; margin: 15px 0; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
                .status-healthy { color: #28a745; font-weight: bold; }
                .status-degraded { color: #ffc107; font-weight: bold; }
                .status-unstable { color: #fd7e14; font-weight: bold; }
                .status-critical { color: #dc3545; font-weight: bold; }
                .metric { display: inline-block; margin: 10px 20px 10px 0; }
                .metric-label { font-weight: bold; color: #666; }
                .metric-value { font-size: 1.2em; color: #333; }
                .error-log { background: #f8f9fa; border-left: 4px solid #dc3545; padding: 10px; margin: 10px 0; }
                .timestamp { color: #666; font-size: 0.9em; }
                .refresh-btn { background: #007bff; color: white; border: none; padding: 10px 20px; border-radius: 4px; cursor: pointer; }
                .refresh-btn:hover { background: #0056b3; }
                table { width: 100%; border-collapse: collapse; margin: 10px 0; }
                th, td { padding: 8px; text-align: left; border-bottom: 1px solid #ddd; }
                th { background-color: #f8f9fa; }
                .progress-bar { width: 100%; height: 20px; background: #e9ecef; border-radius: 10px; overflow: hidden; }
                .progress-fill { height: 100%; transition: width 0.3s ease; }
                .progress-success { background: #28a745; }
                .progress-warning { background: #ffc107; }
                .progress-danger { background: #dc3545; }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>CoinCatcher Stability Monitor</h1>
                <button class="refresh-btn" onclick="location.reload()">Refresh</button>
                
                <div class="card">
                    <h2>System Health Overview</h2>
                    <div id="health-status">Loading...</div>
                </div>
                
                <div class="card">
                    <h2>Discovery Pipeline Metrics</h2>
                    <div id="discovery-metrics">Loading...</div>
                </div>
                
                <div class="card">
                    <h2>Signal Generation Stats</h2>
                    <div id="signal-stats">Loading...</div>
                </div>
                
                <div class="card">
                    <h2>Recent API Errors</h2>
                    <div id="api-errors">Loading...</div>
                </div>
                
                <div class="card">
                    <h2>Performance Trends</h2>
                    <div id="performance-trends">Loading...</div>
                </div>
            </div>
            
            <script>
                async function loadStabilityData() {
                    try {
                        const response = await fetch('/api/stability-status');
                        const data = await response.json();
                        
                        // Update health status
                        const healthDiv = document.getElementById('health-status');
                        const statusClass = `status-${data.status.toLowerCase()}`;
                        healthDiv.innerHTML = `
                            <div class="metric">
                                <div class="metric-label">Overall Status:</div>
                                <div class="metric-value ${statusClass}">${data.status}</div>
                            </div>
                            <div class="metric">
                                <div class="metric-label">Uptime:</div>
                                <div class="metric-value">${data.uptime_hours.toFixed(1)} hours</div>
                            </div>
                            <div class="metric">
                                <div class="metric-label">Memory Usage:</div>
                                <div class="metric-value">${data.memory_usage_mb.toFixed(1)} MB</div>
                            </div>
                        `;
                        
                        // Update discovery metrics
                        const discoveryDiv = document.getElementById('discovery-metrics');
                        const successRate = data.overall_success_rate || 0;
                        const recentRate = data.recent_success_rate || 0;
                        
                        let progressClass = 'progress-success';
                        if (successRate < 70) progressClass = 'progress-warning';
                        if (successRate < 50) progressClass = 'progress-danger';
                        
                        discoveryDiv.innerHTML = `
                            <div class="metric">
                                <div class="metric-label">Total Cycles:</div>
                                <div class="metric-value">${data.discovery_cycles || 0}</div>
                            </div>
                            <div class="metric">
                                <div class="metric-label">Successful:</div>
                                <div class="metric-value">${data.successful_cycles || 0}</div>
                            </div>
                            <div class="metric">
                                <div class="metric-label">Failed:</div>
                                <div class="metric-value">${data.failed_cycles || 0}</div>
                            </div>
                            <div style="margin: 15px 0;">
                                <div class="metric-label">Success Rate: ${successRate.toFixed(1)}%</div>
                                <div class="progress-bar">
                                    <div class="progress-fill ${progressClass}" style="width: ${successRate}%"></div>
                                </div>
                            </div>
                            <div style="margin: 15px 0;">
                                <div class="metric-label">Recent Success Rate: ${recentRate.toFixed(1)}%</div>
                                <div class="progress-bar">
                                    <div class="progress-fill ${progressClass}" style="width: ${recentRate}%"></div>
                                </div>
                            </div>
                        `;
                        
                        // Update signal stats
                        const signalDiv = document.getElementById('signal-stats');
                        const lastSignal = data.last_signal_ago;
                        const lastSignalText = lastSignal ? `${(lastSignal / 3600).toFixed(1)} hours ago` : 'Never';
                        
                        signalDiv.innerHTML = `
                            <div class="metric">
                                <div class="metric-label">Total Signals Sent:</div>
                                <div class="metric-value">${data.signals_sent || 0}</div>
                            </div>
                            <div class="metric">
                                <div class="metric-label">Last Signal:</div>
                                <div class="metric-value">${lastSignalText}</div>
                            </div>
                            <div class="metric">
                                <div class="metric-label">Avg Cycle Duration:</div>
                                <div class="metric-value">${(data.average_cycle_duration || 0).toFixed(1)}s</div>
                            </div>
                        `;
                        
                        // Update API errors
                        const errorsDiv = document.getElementById('api-errors');
                        const apiErrors = data.api_errors || {};
                        let errorsHtml = '';
                        
                        if (Object.keys(apiErrors).length === 0) {
                            errorsHtml = '<p>No recent API errors</p>';
                        } else {
                            errorsHtml = '<table><tr><th>API</th><th>Error Count</th></tr>';
                            for (const [api, count] of Object.entries(apiErrors)) {
                                errorsHtml += `<tr><td>${api}</td><td>${count}</td></tr>`;
                            }
                            errorsHtml += '</table>';
                        }
                        
                        errorsDiv.innerHTML = errorsHtml;
                        
                        // Update timestamp
                        document.getElementById('last-updated').textContent = new Date().toLocaleString();
                        
                    } catch (error) {
                        console.error('Failed to load stability data:', error);
                    }
                }
                
                // Load data on page load
                loadStabilityData();
                
                // Auto-refresh every 30 seconds
                setInterval(loadStabilityData, 30000);
            </script>
            
            <div class="card">
                <div class="timestamp">Last updated: <span id="last-updated">Loading...</span></div>
            </div>
        </body>
        </html>
        """
        
        return dashboard_html
    
    @main_app.route('/api/stability-status')
    def api_stability_status():
        """API endpoint for stability status data"""
        try:
            # Try to load from system monitor if available
            try:
                from system_monitor import system_monitor
                status = system_monitor.get_health_status()
            except ImportError:
                # Fallback status if system monitor not available
                status = {
                    "status": "UNKNOWN",
                    "uptime_hours": (time.time() - main_app.start_time) / 3600 if hasattr(main_app, 'start_time') else 0,
                    "discovery_cycles": 0,
                    "successful_cycles": 0,
                    "failed_cycles": 0,
                    "overall_success_rate": 0,
                    "recent_success_rate": 0,
                    "signals_sent": 0,
                    "last_signal_ago": None,
                    "api_errors": {},
                    "memory_usage_mb": 0,
                    "average_cycle_duration": 0
                }
            
            # Try to load additional data from files
            try:
                if os.path.exists("system_monitor_status.json"):
                    with open("system_monitor_status.json", 'r') as f:
                        file_status = json.load(f)
                        status.update(file_status)
            except Exception:
                pass
            
            return jsonify(status)
            
        except Exception as e:
            logger.error(f"Error getting stability status: {e}")
            return jsonify({"error": "Failed to get stability status"}), 500
    
    @main_app.route('/api/stability-logs')
    def api_stability_logs():
        """API endpoint for recent stability logs"""
        try:
            logs = []
            
            # Read recent logs from files
            log_files = ["bot_error.log", "discovery.log"]
            
            for log_file in log_files:
                if os.path.exists(log_file):
                    try:
                        with open(log_file, 'r') as f:
                            lines = f.readlines()[-50:]  # Last 50 lines
                            for line in lines:
                                if any(keyword in line.lower() for keyword in ['error', 'exception', 'crash', 'failed']):
                                    logs.append({
                                        "source": log_file,
                                        "line": line.strip(),
                                        "timestamp": time.time()  # Approximate
                                    })
                    except Exception:
                        continue
            
            return jsonify({"logs": logs[-20:]})  # Return last 20 error logs
            
        except Exception as e:
            logger.error(f"Error getting stability logs: {e}")
            return jsonify({"error": "Failed to get stability logs"}), 500
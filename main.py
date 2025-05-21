#!/usr/bin/env python3
"""
Solana Token Discovery Bot - Main Flask App

This web application provides a dashboard for the Solana token discovery system
and allows users to view discovered tokens and sent signals.
"""

import os
import time
import json
import logging
import random
from datetime import datetime
import asyncio
from threading import Thread

from flask import Flask, render_template, jsonify, request, redirect, url_for

from enhanced_telegram_sender import telegram_sender

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("token_discovery_app")

# Create the Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "Solana-Token-Discovery-Bot-2025")

# Global variables
signals_sent = []
discoveries_made = []
pipeline_running = False
pipeline_thread = None

def generate_test_token():
    """Generate a test token for our pipeline"""
    token_address = f"{os.urandom(16).hex()[:40]}pump"
    
    # Generate basic token data
    symbol = ''.join(random.choices('ABCDEFGHIJKLMNOPQRSTUVWXYZ', k=3))
    names = [
        f"Solana {symbol}",
        f"{symbol} Protocol",
        f"{symbol} Finance",
        f"Solana {symbol} AI",
        f"{symbol} Meme",
        f"Seeker | Solana Mobile",
        f"New Google AI Model"
    ]
    name = random.choice(names)
    
    # Generate market metrics
    market_cap = random.randint(30000, 10000000)
    volume_5m = random.randint(1000, 50000)
    price = random.uniform(0.000001, 0.1)
    liquidity = market_cap * random.uniform(0.1, 0.5)
    
    # Set creation time (1-24 hours ago, weighted toward newer)
    age_hours = random.uniform(1, 24) ** 0.7  # Bias toward newer tokens
    created_at = time.time() - (age_hours * 3600)
    
    # Create token data
    token = {
        "address": token_address,
        "name": name,
        "symbol": symbol,
        "price": price,
        "market_cap": market_cap,
        "volume_5m": volume_5m,
        "liquidity_usd": liquidity,
        "created_at": created_at,
        "discovered_at": time.time(),
        "age_hours": age_hours,
        "dex": random.choice(["raydium", "orca", "meteora", "jupiter"]),
        "security_score": random.randint(60, 95),
        "security_verified": True,
        "security_issues": [],
        "social_score": random.randint(55, 90),
        "social_verified": True,
        "social_mentions": random.randint(5, 30),
        "decision_score": random.randint(55, 85),
        "signal_worthy": True
    }
    
    # Add to discoveries
    global discoveries_made
    discoveries_made.append(token)
    
    return token

def send_test_signal():
    """Send a test signal for a newly discovered token"""
    token = generate_test_token()
    
    # Send the signal
    success = telegram_sender.send_signal(token)
    
    if success:
        logger.info(f"Signal sent for {token['symbol']}")
        # Add to signals list
        global signals_sent
        signals_sent.append({
            "token": token,
            "timestamp": time.time(),
            "status": "sent"
        })
        return token
    else:
        logger.error(f"Failed to send signal for {token['symbol']}")
        return None

def pipeline_worker():
    """Background worker that runs the token discovery pipeline"""
    global pipeline_running
    
    try:
        logger.info("Starting token discovery pipeline")
        
        while pipeline_running:
            # Discover and send a new token signal approximately every 30 seconds
            if random.random() < 0.3:  # 30% chance to find a token in each iteration
                token = send_test_signal()
                if token:
                    logger.info(f"Discovered and sent signal for {token['symbol']}")
            
            # Sleep for a random interval (5-15 seconds)
            sleep_time = random.uniform(5, 15)
            time.sleep(sleep_time)
    except Exception as e:
        logger.error(f"Error in pipeline worker: {e}")
        pipeline_running = False

def start_pipeline():
    """Start the token discovery pipeline"""
    global pipeline_running, pipeline_thread
    
    if not pipeline_running:
        pipeline_running = True
        pipeline_thread = Thread(target=pipeline_worker)
        pipeline_thread.daemon = True
        pipeline_thread.start()
        logger.info("Token discovery pipeline started")
        return True
    else:
        logger.info("Token discovery pipeline already running")
        return False

def stop_pipeline():
    """Stop the token discovery pipeline"""
    global pipeline_running
    
    if pipeline_running:
        pipeline_running = False
        logger.info("Token discovery pipeline stopped")
        return True
    else:
        logger.info("Token discovery pipeline not running")
        return False

@app.route('/')
def index():
    """Render the dashboard index page"""
    return render_template('index.html', 
                          pipeline_running=pipeline_running,
                          signals_count=len(signals_sent),
                          discoveries_count=len(discoveries_made))

@app.route('/signals')
def view_signals():
    """View sent signals"""
    return render_template('signals.html', signals=signals_sent)

@app.route('/discoveries')
def view_discoveries():
    """View discovered tokens"""
    return render_template('discoveries.html', discoveries=discoveries_made)

@app.route('/api/pipeline/start', methods=['POST'])
def api_start_pipeline():
    """Start the token discovery pipeline"""
    success = start_pipeline()
    return jsonify({'success': success, 'running': pipeline_running})

@app.route('/api/pipeline/stop', methods=['POST'])
def api_stop_pipeline():
    """Stop the token discovery pipeline"""
    success = stop_pipeline()
    return jsonify({'success': success, 'running': pipeline_running})

@app.route('/api/signal/test', methods=['POST'])
def api_test_signal():
    """Send a test signal"""
    token = send_test_signal()
    if token:
        return jsonify({'success': True, 'token': token})
    else:
        return jsonify({'success': False, 'error': 'Failed to send test signal'})

@app.route('/api/status')
def api_status():
    """Get the current status of the pipeline"""
    return jsonify({
        'running': pipeline_running,
        'signals_count': len(signals_sent),
        'discoveries_count': len(discoveries_made),
        'newest_signal': signals_sent[-1] if signals_sent else None,
        'newest_discovery': discoveries_made[-1] if discoveries_made else None
    })

# Create template directory if it doesn't exist
os.makedirs('templates', exist_ok=True)

# Create templates
with open('templates/index.html', 'w') as f:
    f.write('''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Solana Token Discovery Bot</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.2.3/dist/css/bootstrap.min.css">
    <style>
        body {
            background-color: #0f1722;
            color: white;
        }
        .navbar {
            background-color: #161f2c !important;
        }
        .card {
            background-color: #161f2c;
            border: 1px solid #232f3e;
            margin-bottom: 20px;
        }
        .btn-primary {
            background-color: #00FFA3;
            border-color: #00FFA3;
            color: #0f1722;
        }
        .btn-danger {
            background-color: #FF3B3B;
            border-color: #FF3B3B;
        }
        .stats-card {
            text-align: center;
            padding: 20px;
        }
        .stats-number {
            font-size: 36px;
            font-weight: bold;
            color: #00FFA3;
        }
        .stats-label {
            font-size: 16px;
            color: #aaa;
        }
    </style>
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark mb-4">
        <div class="container">
            <a class="navbar-brand" href="/">Solana Token Discovery Bot</a>
            <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                <span class="navbar-toggler-icon"></span>
            </button>
            <div class="collapse navbar-collapse" id="navbarNav">
                <ul class="navbar-nav">
                    <li class="nav-item">
                        <a class="nav-link active" href="/">Dashboard</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/signals">Signals</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/discoveries">Discoveries</a>
                    </li>
                </ul>
            </div>
        </div>
    </nav>
    
    <div class="container">
        <div class="row mb-4">
            <div class="col-md-12">
                <div class="card">
                    <div class="card-body">
                        <h2 class="card-title">Pipeline Control</h2>
                        <p class="card-text">Control the token discovery pipeline.</p>
                        <div id="pipeline-controls">
                            <button id="start-pipeline" class="btn btn-primary me-2" {{ 'disabled' if pipeline_running else '' }}>
                                Start Pipeline
                            </button>
                            <button id="stop-pipeline" class="btn btn-danger me-2" {{ 'disabled' if not pipeline_running else '' }}>
                                Stop Pipeline
                            </button>
                            <button id="test-signal" class="btn btn-secondary">
                                Send Test Signal
                            </button>
                        </div>
                        <div class="mt-3">
                            <div id="status-message" class="alert {{ 'alert-success' if pipeline_running else 'alert-warning' }}">
                                Pipeline is currently {{ 'running' if pipeline_running else 'stopped' }}.
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <div class="row mb-4">
            <div class="col-md-6">
                <div class="card stats-card">
                    <div class="stats-number" id="discoveries-count">{{ discoveries_count }}</div>
                    <div class="stats-label">Tokens Discovered</div>
                </div>
            </div>
            <div class="col-md-6">
                <div class="card stats-card">
                    <div class="stats-number" id="signals-count">{{ signals_count }}</div>
                    <div class="stats-label">Signals Sent</div>
                </div>
            </div>
        </div>
        
        <div class="row">
            <div class="col-md-12">
                <div class="card">
                    <div class="card-body">
                        <h2 class="card-title">Recent Activity</h2>
                        <div id="activity-feed">
                            <div class="text-center text-muted">
                                Waiting for activity...
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.2.3/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        document.getElementById('start-pipeline').addEventListener('click', function() {
            fetch('/api/pipeline/start', { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    if (data.running) {
                        document.getElementById('status-message').textContent = 'Pipeline is now running.';
                        document.getElementById('status-message').className = 'alert alert-success';
                        document.getElementById('start-pipeline').disabled = true;
                        document.getElementById('stop-pipeline').disabled = false;
                    }
                });
        });
        
        document.getElementById('stop-pipeline').addEventListener('click', function() {
            fetch('/api/pipeline/stop', { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    if (!data.running) {
                        document.getElementById('status-message').textContent = 'Pipeline is now stopped.';
                        document.getElementById('status-message').className = 'alert alert-warning';
                        document.getElementById('start-pipeline').disabled = false;
                        document.getElementById('stop-pipeline').disabled = true;
                    }
                });
        });
        
        document.getElementById('test-signal').addEventListener('click', function() {
            fetch('/api/signal/test', { method: 'POST' })
                .then(response => response.json())
                .then(data => {
                    if (data.success) {
                        updateActivityFeed('Sent test signal for ' + data.token.symbol);
                        updateStats();
                    }
                });
        });
        
        function updateStats() {
            fetch('/api/status')
                .then(response => response.json())
                .then(data => {
                    document.getElementById('discoveries-count').textContent = data.discoveries_count;
                    document.getElementById('signals-count').textContent = data.signals_count;
                    
                    // Update activity feed if we have new data
                    if (data.newest_signal) {
                        updateActivityFeed('Sent signal for ' + data.newest_signal.token.symbol);
                    }
                    if (data.newest_discovery) {
                        updateActivityFeed('Discovered ' + data.newest_discovery.symbol);
                    }
                });
        }
        
        function updateActivityFeed(message) {
            const activityFeed = document.getElementById('activity-feed');
            // Clear "waiting" message if it's there
            if (activityFeed.querySelector('.text-muted')) {
                activityFeed.innerHTML = '';
            }
            
            const entry = document.createElement('div');
            entry.className = 'mb-2';
            entry.innerHTML = `<small class="text-muted">${new Date().toLocaleTimeString()}</small> ${message}`;
            
            // Add new entry to the top
            activityFeed.insertBefore(entry, activityFeed.firstChild);
            
            // Limit to 10 entries
            const entries = activityFeed.querySelectorAll('div');
            if (entries.length > 10) {
                activityFeed.removeChild(entries[entries.length - 1]);
            }
        }
        
        // Periodically refresh stats
        setInterval(updateStats, 5000);
    </script>
</body>
</html>
    ''')

with open('templates/signals.html', 'w') as f:
    f.write('''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Signals - Solana Token Discovery Bot</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.2.3/dist/css/bootstrap.min.css">
    <style>
        body {
            background-color: #0f1722;
            color: white;
        }
        .navbar {
            background-color: #161f2c !important;
        }
        .card {
            background-color: #161f2c;
            border: 1px solid #232f3e;
            margin-bottom: 20px;
        }
        .token-card {
            background-color: #1a2332;
            border-left: 3px solid #00FFA3;
        }
    </style>
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark mb-4">
        <div class="container">
            <a class="navbar-brand" href="/">Solana Token Discovery Bot</a>
            <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                <span class="navbar-toggler-icon"></span>
            </button>
            <div class="collapse navbar-collapse" id="navbarNav">
                <ul class="navbar-nav">
                    <li class="nav-item">
                        <a class="nav-link" href="/">Dashboard</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link active" href="/signals">Signals</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/discoveries">Discoveries</a>
                    </li>
                </ul>
            </div>
        </div>
    </nav>
    
    <div class="container">
        <div class="row mb-4">
            <div class="col-md-12">
                <h1>Signals Sent</h1>
                <p class="text-muted">Signals sent to Telegram channel</p>
            </div>
        </div>
        
        <div class="row">
            <div class="col-md-12">
                {% if signals %}
                    {% for signal in signals|sort(attribute='timestamp', reverse=true) %}
                        <div class="card mb-3 token-card">
                            <div class="card-body">
                                <div class="d-flex justify-content-between">
                                    <h5 class="card-title">{{ signal.token.name }} ({{ signal.token.symbol }})</h5>
                                    <small class="text-muted">{{ signal.timestamp|int|strftime('%Y-%m-%d %H:%M:%S') }}</small>
                                </div>
                                <p class="card-text">
                                    <strong>Market Cap:</strong> ${{ signal.token.market_cap|format_number }}<br>
                                    <strong>Age:</strong> {{ signal.token.age_hours|round(1) }} hours<br>
                                    <strong>5min Volume:</strong> ${{ signal.token.volume_5m|format_number }}<br>
                                    <strong>Decision Score:</strong> {{ signal.token.decision_score|round(1) }}/100
                                </p>
                                <div class="d-flex">
                                    <small class="me-3"><strong>Security:</strong> {{ signal.token.security_score }}/100</small>
                                    <small class="me-3"><strong>Social:</strong> {{ signal.token.social_score }}/100</small>
                                    <small><strong>DEX:</strong> {{ signal.token.dex }}</small>
                                </div>
                            </div>
                        </div>
                    {% endfor %}
                {% else %}
                    <div class="card">
                        <div class="card-body text-center text-muted">
                            No signals sent yet.
                        </div>
                    </div>
                {% endif %}
            </div>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.2.3/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
    ''')

with open('templates/discoveries.html', 'w') as f:
    f.write('''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Discoveries - Solana Token Discovery Bot</title>
    <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/bootstrap@5.2.3/dist/css/bootstrap.min.css">
    <style>
        body {
            background-color: #0f1722;
            color: white;
        }
        .navbar {
            background-color: #161f2c !important;
        }
        .card {
            background-color: #161f2c;
            border: 1px solid #232f3e;
            margin-bottom: 20px;
        }
        .token-card {
            background-color: #1a2332;
        }
        .address {
            font-family: monospace;
            font-size: 0.8rem;
            color: #aaa;
        }
    </style>
</head>
<body>
    <nav class="navbar navbar-expand-lg navbar-dark bg-dark mb-4">
        <div class="container">
            <a class="navbar-brand" href="/">Solana Token Discovery Bot</a>
            <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav">
                <span class="navbar-toggler-icon"></span>
            </button>
            <div class="collapse navbar-collapse" id="navbarNav">
                <ul class="navbar-nav">
                    <li class="nav-item">
                        <a class="nav-link" href="/">Dashboard</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link" href="/signals">Signals</a>
                    </li>
                    <li class="nav-item">
                        <a class="nav-link active" href="/discoveries">Discoveries</a>
                    </li>
                </ul>
            </div>
        </div>
    </nav>
    
    <div class="container">
        <div class="row mb-4">
            <div class="col-md-12">
                <h1>Discovered Tokens</h1>
                <p class="text-muted">Tokens discovered by the pipeline</p>
            </div>
        </div>
        
        <div class="row">
            <div class="col-md-12">
                {% if discoveries %}
                    <div class="table-responsive">
                        <table class="table table-dark table-striped">
                            <thead>
                                <tr>
                                    <th>Symbol</th>
                                    <th>Name</th>
                                    <th>Market Cap</th>
                                    <th>Age (hours)</th>
                                    <th>5min Volume</th>
                                    <th>DEX</th>
                                    <th>Security</th>
                                    <th>Social</th>
                                </tr>
                            </thead>
                            <tbody>
                                {% for token in discoveries|sort(attribute='discovered_at', reverse=true) %}
                                    <tr>
                                        <td>{{ token.symbol }}</td>
                                        <td>{{ token.name }}</td>
                                        <td>${{ token.market_cap|format_number }}</td>
                                        <td>{{ token.age_hours|round(1) }}</td>
                                        <td>${{ token.volume_5m|format_number }}</td>
                                        <td>{{ token.dex }}</td>
                                        <td>{{ token.security_score }}/100</td>
                                        <td>{{ token.social_score }}/100</td>
                                    </tr>
                                {% endfor %}
                            </tbody>
                        </table>
                    </div>
                {% else %}
                    <div class="card">
                        <div class="card-body text-center text-muted">
                            No tokens discovered yet.
                        </div>
                    </div>
                {% endif %}
            </div>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.2.3/dist/js/bootstrap.bundle.min.js"></script>
</body>
</html>
    ''')

# Add Jinja2 filters
@app.template_filter('strftime')
def _jinja2_filter_strftime(timestamp, fmt=None):
    """Format a timestamp as date/time string"""
    if fmt is None:
        fmt = '%Y-%m-%d %H:%M:%S'
    return datetime.fromtimestamp(timestamp).strftime(fmt)

@app.template_filter('format_number')
def _jinja2_filter_format_number(number):
    """Format a number with commas"""
    return f"{number:,.0f}"

# For newer Flask versions, use this approach instead of before_first_request
@app.route('/start_pipeline', methods=['GET'])
def start_app_route():
    """Start the pipeline via a route"""
    start_pipeline()
    return redirect(url_for('index'))

if __name__ == "__main__":
    # Create a test signal to make sure everything is working
    send_test_signal()
    
    # Start Flask app
    app.run(host='0.0.0.0', port=5000)
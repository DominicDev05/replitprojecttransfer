import os
import json
import time
import random
import logging
from datetime import datetime
from flask import Flask, render_template, jsonify

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Path constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
REPORTS_DIR = os.path.join(DATA_DIR, "reports")
PID_FILE = "continuous_pipeline.pid"

# Create the Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "development-key")

def load_tokens():
    """Load discovered tokens"""
    if not os.path.exists(TOKENS_FILE):
        return []
    
    try:
        with open(TOKENS_FILE, 'r') as f:
            tokens = json.load(f)
        return tokens
    except Exception as e:
        logger.error(f"Error loading tokens: {e}")
        return []

def count_reports():
    """Count the number of reports"""
    if not os.path.exists(REPORTS_DIR):
        return 0
    
    reports = [f for f in os.listdir(REPORTS_DIR) if f.startswith("report_") and f.endswith(".json")]
    return len(reports)

def check_pipeline_status():
    """Check if the pipeline is running"""
    if not os.path.exists(PID_FILE):
        return False
    
    try:
        with open(PID_FILE, 'r') as f:
            pid = int(f.read().strip())
        
        # Try to check if the process exists
        try:
            os.kill(pid, 0)  # Signal 0 just checks process existence
            return True
        except OSError:
            return False
    except Exception as e:
        logger.error(f"Error checking pipeline status: {e}")
        return False

def get_pipeline_stats():
    """Get pipeline statistics"""
    tokens = load_tokens()
    
    # Default stats
    stats = {
        "discovered_tokens": len(tokens),
        "filtered_tokens": 0,
        "security_verified": 0,
        "social_verified": 0,
        "last_update": datetime.now().strftime("%H:%M:%S %p"),
        "pipeline_status": "active" if check_pipeline_status() else "inactive",
        "api_status": {}
    }
    
    # Filter tokens for demonstration
    if tokens:
        # Simple filtering criteria for demonstration
        filtered = [t for t in tokens if 
                   "market_cap" in t and 
                   50000 <= t["market_cap"] <= 1000000 and
                   "liquidity" in t and
                   20000 <= t["liquidity"] <= 300000]
        
        stats["filtered_tokens"] = len(filtered)
        
        # Generate security verification stats
        security_verified = []
        for token in filtered:
            # Simulate security verification with 50% pass rate
            if random.random() <= 0.5:
                security_verified.append(token)
        
        stats["security_verified"] = len(security_verified)
        
        # Generate social verification stats
        social_verified = []
        for token in security_verified:
            # Simulate social verification with 40% pass rate
            if random.random() <= 0.4:
                social_verified.append(token)
        
        stats["social_verified"] = len(social_verified)
        
        # Calculate pass rates
        if stats["discovered_tokens"] > 0:
            stats["filtered_pass_rate"] = round(stats["filtered_tokens"] / stats["discovered_tokens"] * 100, 1)
        else:
            stats["filtered_pass_rate"] = 0
            
        if stats["filtered_tokens"] > 0:
            stats["security_pass_rate"] = round(stats["security_verified"] / stats["filtered_tokens"] * 100, 1)
        else:
            stats["security_pass_rate"] = 0
            
        if stats["security_verified"] > 0:
            stats["social_pass_rate"] = round(stats["social_verified"] / stats["security_verified"] * 100, 1)
        else:
            stats["social_pass_rate"] = 0
    
    # Simulate API statuses
    stats["api_status"] = {
        "birdeye": random.choice(["healthy", "degraded"]),
        "dexscreener": random.choice(["healthy", "degraded", "down"]),
        "jupiter": random.choice(["healthy", "degraded"]),
        "solscan": random.choice(["healthy", "down"])
    }
    
    return stats

@app.route('/')
def index():
    """Home page"""
    return render_template('index.html')

@app.route('/realtime-test')
def dashboard():
    """Dashboard page"""
    stats = get_pipeline_stats()
    return render_template('dashboard.html', stats=stats)

@app.route('/api/stats')
def api_stats():
    """API endpoint for pipeline stats"""
    stats = get_pipeline_stats()
    return jsonify(stats)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
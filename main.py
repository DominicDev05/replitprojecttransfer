import os
import json
import time
import random
import logging
import signal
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
    if os.path.exists("pipeline.pid"):
        try:
            with open("pipeline.pid", "r") as f:
                pid_str = f.read().strip()
                if not pid_str:
                    return False
                pid = int(pid_str)
            
            # Check if process with this PID exists
            try:
                os.kill(pid, 0)  # This will raise an exception if process doesn't exist
                return True
            except OSError:
                # Process not running
                return False
        except (ValueError, FileNotFoundError):
            # Process ID invalid or file issues
            return False
    return False

def get_pipeline_stats():
    """Get pipeline statistics"""
    timestamp = datetime.now().strftime("%H:%M:%S %p")
    
    # Try to read real stats from the pipeline_stats.json file
    stats_file = os.path.join(DATA_DIR, "pipeline_stats.json")
    
    if os.path.exists(stats_file):
        try:
            with open(stats_file, 'r') as f:
                pipeline_stats = json.load(f)
                
                stats = {
                    "discovered_tokens": pipeline_stats.get("total_discovered", 0),
                    "filtered_tokens": pipeline_stats.get("total_filtered", 0),
                    "security_verified": pipeline_stats.get("total_security_verified", 0),
                    "social_verified": pipeline_stats.get("total_social_verified", 0),
                    "last_update": timestamp,
                    "pipeline_status": "active" if check_pipeline_status() else "inactive"
                }
                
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
                
                # Get API statuses
                api_counts = pipeline_stats.get("api_success_counts", {})
                
                stats["api_status"] = {}
                for api, counts in api_counts.items():
                    success = counts.get("success", 0)
                    failure = counts.get("failure", 0)
                    
                    if success + failure == 0:
                        status = "unknown"
                    elif success / (success + failure) > 0.9:
                        status = "healthy"
                    elif success / (success + failure) > 0.7:
                        status = "degraded"
                    else:
                        status = "down"
                    
                    stats["api_status"][api] = status
                
                return stats
        except Exception as e:
            logger.error(f"Error reading pipeline stats: {e}")
    
    # If no stats file or error, use real tokens data but with zeros for other metrics
    # This ensures we only show real data, never mock data
    tokens = load_tokens()
    
    stats = {
        "discovered_tokens": len(tokens),
        "filtered_tokens": 0,
        "security_verified": 0,
        "social_verified": 0,
        "last_update": timestamp,
        "pipeline_status": "active" if check_pipeline_status() else "inactive",
        "api_status": {
            "birdeye": "unknown",
            "dexscreener": "unknown",
            "jupiter": "unknown",
            "solscan": "unknown"
        }
    }
    
    # Calculate percentages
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
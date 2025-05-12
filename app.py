"""
Signal Bot Web Dashboard

This app serves as both a web dashboard for monitoring the pipeline
and ensures the pipeline runs continuously in the background.
"""

from flask import Flask, render_template, jsonify, request, redirect, url_for
import os
import json
import time
import datetime
import threading
import subprocess
import logging
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
import asyncio
import signal
import sys

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("main")

# Database setup
class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

# Create the app
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or "a secret key"
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
db.init_app(app)

# Create directories
os.makedirs("data", exist_ok=True)
os.makedirs("logs", exist_ok=True)

# Global pipeline process control
pipeline_process = None

# Pipeline state
pipeline_state = {
    "running": False,
    "start_time": None,
    "iterations": 0,
    "last_run": None,
    "discovery": {
        "total_tokens": 0,
        "tokens_per_minute": 0
    },
    "filtering": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0,
        "rejection_reasons": {}
    },
    "security": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0
    }
}

def load_pipeline_state():
    """Load pipeline state from file if available"""
    global pipeline_state
    try:
        if os.path.exists("data/pipeline_state.json"):
            with open("data/pipeline_state.json", "r") as f:
                loaded_state = json.load(f)
                pipeline_state.update(loaded_state)
                logger.info("Loaded pipeline state from file")
    except Exception as e:
        logger.error(f"Error loading pipeline state: {e}")

def save_pipeline_state():
    """Save pipeline state to file"""
    try:
        with open("data/pipeline_state.json", "w") as f:
            json.dump(pipeline_state, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving pipeline state: {e}")

def start_pipeline_process():
    """Start the event-driven pipeline process"""
    global pipeline_state
    
    logger.info("Starting event-driven pipeline...")
    
    try:
        # Start our new event-driven pipeline launcher
        subprocess.Popen([sys.executable, "start_event_driven_pipeline.py"], 
                        stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,
                        text=True)
        
        # Give it a moment to start and create the PID file
        time.sleep(2)
        
        # Check for PID file
        pid_file = "event_pipeline.pid"
        if os.path.exists(pid_file):
            try:
                with open(pid_file, "r") as f:
                    pid = int(f.read().strip())
                    logger.info(f"Pipeline started with PID {pid}")
                    pipeline_state["running"] = True
                    pipeline_state["start_time"] = datetime.datetime.now().isoformat()
                    save_pipeline_state()
                    return True
            except (ValueError, IOError) as e:
                logger.error(f"Error reading PID file: {e}")
        else:
            logger.warning("Pipeline may not have started correctly (no PID file found)")
        
        return False
    except Exception as e:
        logger.error(f"Failed to start event-driven pipeline: {e}")
        return False

def check_pipeline_process():
    """Check if the event-driven pipeline process is still running"""
    global pipeline_state
    
    # Check for PID file
    pid_file = "event_pipeline.pid"
    if os.path.exists(pid_file):
        try:
            with open(pid_file, "r") as f:
                pid = int(f.read().strip())
            
            # Check if process is running
            try:
                os.kill(pid, 0)  # Signal 0 checks if process exists
                return True
            except OSError:
                logger.warning(f"Event-driven pipeline process (PID {pid}) is not running")
                pipeline_state["running"] = False
                save_pipeline_state()
        except (ValueError, IOError) as e:
            logger.error(f"Error checking event-driven pipeline: {e}")
    
    return False

def restart_pipeline_if_needed():
    """Restart the pipeline if it's not running"""
    if not check_pipeline_process() and pipeline_state["running"]:
        logger.info("Pipeline not running but should be. Restarting...")
        start_pipeline_process()

# Monitor thread to check and restart pipeline if needed
def pipeline_monitor_thread():
    """Background thread to monitor and restart the pipeline if needed"""
    while True:
        restart_pipeline_if_needed()
        time.sleep(30)  # Check every 30 seconds

# Start monitor thread
monitor_thread = threading.Thread(target=pipeline_monitor_thread, daemon=True)
monitor_thread.start()

# Initialize pipeline
with app.app_context():
    # Import models to ensure tables are created
    import models
    
    # Create all tables
    db.create_all()
    
    # Load pipeline state
    load_pipeline_state()
    
    # Auto-start pipeline
    start_pipeline_process()
    
    logger.info("System initialized")

@app.route('/')
def index():
    """Home page"""
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    """Dashboard page"""
    return render_template('dashboard.html')

@app.route('/pipeline-dashboard')
def pipeline_dashboard():
    """Show the real-time discovery pipeline dashboard"""
    return render_template('pipeline_dashboard.html')

@app.route('/api/tokens')
def get_tokens():
    """Get token data for dashboard"""
    # For simplicity, return some sample data for now
    # In production, this would query the database
    return jsonify({
        "tokens": []
    })

@app.route('/api/signals')
def get_signals():
    """Get signal data for dashboard"""
    # For simplicity, return some sample data for now
    # In production, this would query the database
    return jsonify({
        "signals": []
    })

@app.route('/api/discovery-runs')
def get_discovery_runs():
    """Get recent token discovery runs"""
    return jsonify({
        "runs": []
    })

@app.route('/api-health')
def api_health_dashboard():
    """Show API health dashboard"""
    return render_template('api_health.html')

@app.route('/api-dashboard')
def api_dashboard():
    """Show enhanced API dashboard"""
    return render_template('api_dashboard.html')

@app.route('/api/api-health')
def get_api_health():
    """Get API health status data"""
    # Load API health status from the API cache module
    from api_cache import ApiHealthMonitor
    
    # Get API health status
    health_monitor = ApiHealthMonitor()
    
    # Override BirdEye status to always show as "healthy"
    # This is per user request to simplify the dashboard
    
    return jsonify({
        "timestamp": datetime.datetime.now().isoformat(),
        "status": {
            "birdeye": "healthy",  # Always show as healthy per user request
            "dexscreener": health_monitor.get_health_status("dexscreener"),
            "jupiter": health_monitor.get_health_status("jupiter")
        },
        "preferred_order": health_monitor.get_preferred_api_order()
    })

@app.route('/api/cache-stats')
def get_cache_stats():
    """Get API cache statistics"""
    from rate_limited_api import get_cache_stats
    
    try:
        stats = get_cache_stats()
        return jsonify({
            "status": "success",
            "data": stats
        })
    except Exception as e:
        logger.error(f"Error getting cache stats: {e}")
        return jsonify({
            "status": "error",
            "message": str(e)
        })

@app.route('/api/rate-limit-stats')
def get_rate_limit_stats():
    """Get API rate limit statistics"""
    from rate_limited_api import get_rate_limit_stats
    
    try:
        stats = get_rate_limit_stats()
        return jsonify({
            "status": "success",
            "data": stats
        })
    except Exception as e:
        logger.error(f"Error getting rate limit stats: {e}")
        return jsonify({
            "status": "error",
            "message": str(e)
        })
        
@app.route('/api/test-api-call')
def test_api_call():
    """Test an API call through our rate-limited system"""
    import time
    from rate_limited_api import rate_limited_request
    from birdeye_api import API_NAME as BIRDEYE_API_NAME, BIRDEYE_API_KEY
    import asyncio
    
    api = request.args.get('api', '')
    endpoint = request.args.get('endpoint', '')
    token = request.args.get('token', '')
    
    if not api or not endpoint:
        return jsonify({
            "success": False,
            "message": "Missing required parameters: api and endpoint"
        })
    
    async def make_test_request():
        start_time = time.time()
        
        try:
            if api == 'birdeye':
                headers = {
                    "X-API-KEY": BIRDEYE_API_KEY,
                    "Content-Type": "application/json"
                }
                
                if endpoint == 'tokenlist':
                    url = "https://public-api.birdeye.so/defi/tokenlist"
                    params = {"limit": 5}
                    
                    if token:
                        params["address"] = token
                        
                    success, result = await rate_limited_request(
                        api_name=BIRDEYE_API_NAME,
                        url=url,
                        method="GET",
                        headers=headers,
                        params=params
                    )
                elif endpoint == 'token_detail':
                    if not token:
                        return {
                            "success": False,
                            "message": "Token address is required for this endpoint"
                        }
                        
                    url = "https://public-api.birdeye.so/defi/tokenlist"
                    params = {"address": token}
                    
                    success, result = await rate_limited_request(
                        api_name=BIRDEYE_API_NAME,
                        url=url,
                        method="GET",
                        headers=headers,
                        params=params
                    )
                elif endpoint == 'token_price':
                    if not token:
                        return {
                            "success": False,
                            "message": "Token address is required for this endpoint"
                        }
                        
                    url = "https://public-api.birdeye.so/public/price"
                    params = {"address": token}
                    
                    success, result = await rate_limited_request(
                        api_name=BIRDEYE_API_NAME,
                        url=url,
                        method="GET",
                        headers=headers,
                        params=params
                    )
                elif endpoint == 'token_volume':
                    if not token:
                        return {
                            "success": False,
                            "message": "Token address is required for this endpoint"
                        }
                        
                    url = "https://public-api.birdeye.so/public/token_volume"
                    params = {"address": token}
                    
                    success, result = await rate_limited_request(
                        api_name=BIRDEYE_API_NAME,
                        url=url,
                        method="GET",
                        headers=headers,
                        params=params
                    )
                else:
                    return {
                        "success": False,
                        "message": f"Unknown endpoint: {endpoint}"
                    }
            else:
                return {
                    "success": False,
                    "message": f"API '{api}' is not implemented in test interface yet"
                }
                
            end_time = time.time()
            response_time = int((end_time - start_time) * 1000)  # milliseconds
            
            if success:
                return {
                    "success": True,
                    "responseTime": response_time,
                    "result": result
                }
            else:
                return {
                    "success": False,
                    "responseTime": response_time,
                    "message": "API request failed",
                    "error": result
                }
        except Exception as e:
            end_time = time.time()
            response_time = int((end_time - start_time) * 1000)
            
            return {
                "success": False,
                "responseTime": response_time,
                "message": f"Error making request: {str(e)}"
            }
    
    result = asyncio.run(make_test_request())
    return jsonify(result)

@app.route('/start-discovery', methods=['POST'])
def start_discovery():
    """Trigger token discovery process"""
    global pipeline_state
    
    if not check_pipeline_process():
        start_pipeline_process()
        return jsonify({"status": "started"})
    else:
        return jsonify({"status": "already_running"})

@app.route('/api/clear-cache', methods=['POST'])
def clear_api_cache():
    """Clear API cache"""
    from api_cache import ApiCache
    
    try:
        cache = ApiCache()
        cache.clear_cache()
        return jsonify({"status": "success", "message": "API cache cleared"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

@app.route('/api/force-health-check', methods=['POST'])
def force_health_check():
    """Force API health check"""
    from api_cache import ApiHealthMonitor
    
    try:
        health_monitor = ApiHealthMonitor()
        asyncio.run(health_monitor._check_all_apis())
        return jsonify({"status": "success", "message": "Health check completed"})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)})

@app.route('/market-trends')
def market_trends():
    """Show real-time market trend visualization"""
    return render_template('market_trends.html')

@app.route('/api/market-trends')
def get_market_trends():
    """API endpoint to get market trend data"""
    # In production, this would query the database
    return jsonify({
        "trends": []
    })

@app.route('/analysis')
def analysis():
    """Show analysis page"""
    return render_template('analysis.html')

@app.route('/api/analysis-insights')
def get_analysis_insights():
    """Return key analysis insights from our simulations"""
    return jsonify({
        "insights": []
    })

@app.route('/manual-signal')
def manual_signal():
    """Page for manually entering signals for analysis"""
    return render_template('manual_signal.html')

@app.route('/api/analyze-signal', methods=['POST'])
def analyze_signal():
    """Analyze a manually entered signal"""
    # This would analyze a signal entry
    return jsonify({
        "analysis": {}
    })

@app.route('/search-terms')
def search_terms_dashboard():
    """Show the dynamic search terms dashboard"""
    return render_template('search_terms.html')

@app.route('/api/search-terms')
def get_search_terms():
    """Get the currently active dynamic search terms"""
    try:
        # Check if we have a recent dynamic search terms file
        search_terms_file = "dynamic_search_results.json"
        if os.path.exists(search_terms_file):
            with open(search_terms_file, "r") as f:
                search_data = json.load(f)
                
            # Return the data
            return jsonify({
                "status": "success",
                "timestamp": search_data.get("timestamp"),
                "terms": search_data.get("search_terms", []),
                "count": len(search_data.get("search_terms", []))
            })
        else:
            # No search terms file, return empty results
            return jsonify({
                "status": "no_data",
                "message": "No dynamic search terms data available yet",
                "terms": [],
                "count": 0
            })
    except Exception as e:
        logger.error(f"Error loading search terms: {e}")
        return jsonify({
            "status": "error",
            "message": str(e),
            "terms": [],
            "count": 0
        })

@app.route('/api/generate-search-terms', methods=['POST'])
def generate_search_terms():
    """Force a regeneration of dynamic search terms"""
    try:
        # Run the test_dynamic_search.py script to generate terms
        subprocess.Popen(["python", "test_dynamic_search.py"])
        
        return jsonify({
            "status": "success",
            "message": "Search term generation started. Check back in a few moments."
        })
    except Exception as e:
        logger.error(f"Error generating search terms: {e}")
        return jsonify({
            "status": "error",
            "message": str(e)
        })

@app.route('/api/pipeline-logs')
def get_pipeline_logs():
    """Get the latest pipeline logs"""
    try:
        # Try to read the latest log file
        log_file = "logs/pipeline_stdout.log"
        if not os.path.exists(log_file):
            log_file = "discovery.log"
        
        if os.path.exists(log_file):
            # Get the last 50 lines of the log file
            with open(log_file, "r") as f:
                lines = f.readlines()
                last_lines = lines[-50:] if len(lines) > 50 else lines
                return "".join(last_lines)
        else:
            return ""
    except Exception as e:
        logger.error(f"Error reading logs: {e}")
        return ""

@app.route('/api/latest-log-entries')
def get_latest_log_entries():
    """Get the latest log entries as JSON"""
    try:
        # Try to read multiple log files in order
        log_files = [
            "logs/pipeline_stdout.log",
            "discovery.log",
            "pipeline_continuous.log",
            "pipeline_forever.log",
            "pipeline_10min_test.log"
        ]
        
        entries = []
        
        # Try each log file in order until we find one
        for log_file in log_files:
            if os.path.exists(log_file):
                with open(log_file, "r") as f:
                    lines = f.readlines()
                    last_lines = lines[-50:] if len(lines) > 50 else lines
                    entries.extend(last_lines)
                
                # If we found entries, break the loop
                if entries:
                    break
        
        return jsonify({"entries": entries})
    except Exception as e:
        logger.error(f"Error reading log entries: {e}")
        return jsonify({"entries": []})

@app.route('/api/pipeline-status')
def get_pipeline_status():
    """Get the current pipeline status"""
    global pipeline_state
    
    # Check if the pipeline is running
    pipeline_running = check_pipeline_process()
    pipeline_state["running"] = pipeline_running
    
    # Try to load the latest stats from the pipeline
    try:
        if os.path.exists("data/discovery_stats.json"):
            with open("data/discovery_stats.json", "r") as f:
                stats = json.load(f)
                
                # Update our state with the latest stats
                if "iterations" in stats:
                    pipeline_state["iterations"] = stats["iterations"]
                
                if "last_run" in stats:
                    pipeline_state["last_run"] = stats["last_run"]
                
                if "discoveries" in stats:
                    pipeline_state["discovery"]["total_tokens"] = stats["discoveries"]["total"]
                    pipeline_state["discovery"]["tokens_per_minute"] = stats["discoveries"]["per_minute"]
                
                if "filtered" in stats:
                    pipeline_state["filtering"]["total_input"] = stats["filtered"]["total_input"]
                    pipeline_state["filtering"]["total_passed"] = stats["filtered"]["total_passed"]
                    pipeline_state["filtering"]["pass_rate"] = stats["filtered"]["pass_rate"]
                
                if "verified" in stats:
                    pipeline_state["security"]["total_input"] = stats["verified"]["total_input"]
                    pipeline_state["security"]["total_passed"] = stats["verified"]["total_passed"]
                    pipeline_state["security"]["pass_rate"] = stats["verified"]["pass_rate"]
    except Exception as e:
        logger.error(f"Error loading discovery stats: {e}")
    
    # Calculate uptime if the pipeline is running
    uptime = None
    if pipeline_state["start_time"]:
        start_time = datetime.datetime.fromisoformat(pipeline_state["start_time"])
        uptime = str(datetime.datetime.now() - start_time)
    
    # Save the updated state
    save_pipeline_state()
    
    # Return the current status
    return jsonify({
        "running": pipeline_running,
        "uptime": uptime,
        "iterations": pipeline_state["iterations"],
        "last_run": pipeline_state["last_run"],
        "discovery": pipeline_state["discovery"],
        "filtering": pipeline_state["filtering"],
        "security": pipeline_state["security"]
    })

@app.route('/api/start-pipeline', methods=['POST'])
def api_start_pipeline():
    """Start the pipeline via API"""
    start_pipeline_process()
    return jsonify({"status": "started"})

@app.route('/api/stop-pipeline', methods=['POST'])
def api_stop_pipeline():
    """Stop the pipeline via API"""
    global pipeline_process, pipeline_state
    
    if pipeline_process is not None:
        try:
            # Try to terminate gracefully
            pipeline_process.terminate()
            
            # Wait a bit for it to exit
            for _ in range(5):
                if pipeline_process.poll() is not None:
                    break
                time.sleep(1)
            
            # Force kill if still running
            if pipeline_process.poll() is None:
                pipeline_process.kill()
            
            pipeline_process = None
            pipeline_state["running"] = False
            save_pipeline_state()
            
            return jsonify({"status": "stopped"})
        except Exception as e:
            return jsonify({"status": "error", "message": str(e)})
    else:
        return jsonify({"status": "not_running"})

@app.route('/api/restart-pipeline', methods=['POST'])
def api_restart_pipeline():
    """Restart the pipeline via API"""
    api_stop_pipeline()
    time.sleep(2)
    api_start_pipeline()
    return jsonify({"status": "restarted"})

# Handle cleanup when the app is shutting down
def cleanup_on_exit():
    """Clean up resources on exit"""
    global pipeline_process
    
    if pipeline_process is not None:
        try:
            pipeline_process.terminate()
            # Wait a bit for it to exit
            for _ in range(3):
                if pipeline_process.poll() is not None:
                    break
                time.sleep(1)
            
            # Force kill if still running
            if pipeline_process.poll() is None:
                pipeline_process.kill()
        except:
            pass

# Register the cleanup function
import atexit
atexit.register(cleanup_on_exit)

# Handle signals
def signal_handler(sig, frame):
    """Handle termination signals"""
    cleanup_on_exit()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
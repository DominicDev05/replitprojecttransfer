"""
Main Application Entry Point

This script serves as the entry point for both the web dashboard
and the token discovery pipeline. It ensures that both components
are running properly.
"""

import os
import sys
import threading
import time
import logging
import subprocess
from flask import Flask, render_template, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('app.log')
    ]
)
logger = logging.getLogger(__name__)

# Initialize database
class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

# Create Flask application
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or "birdeyetweetscoutsolbix"

# Configure the database
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}

# Initialize the app with the extension
db.init_app(app)

# Global variables for pipeline management
pipeline_process = None
pipeline_running = False
pipeline_start_time = None

def start_pipeline():
    """Start the token discovery pipeline as a background process"""
    global pipeline_process, pipeline_running, pipeline_start_time
    
    # Make sure data directories exist
    os.makedirs('data/reports', exist_ok=True)
    os.makedirs('data/tokens', exist_ok=True)
    os.makedirs('data/security_results', exist_ok=True)
    os.makedirs('data/social_results', exist_ok=True)
    
    try:
        # Start the pipeline
        logger.info("Starting pipeline process...")
        pipeline_process = subprocess.Popen(
            ["python", "real_pipeline.py"],
            stdout=open("pipeline.log", "a"),
            stderr=subprocess.STDOUT
        )
        
        # Save the PID to a file
        with open("pipeline.pid", "w") as f:
            f.write(str(pipeline_process.pid))
        
        pipeline_running = True
        pipeline_start_time = time.time()
        logger.info(f"Pipeline started with PID {pipeline_process.pid}")
        return True
    except Exception as e:
        logger.error(f"Failed to start pipeline: {e}")
        return False

def check_pipeline():
    """Check if the pipeline is still running"""
    global pipeline_process, pipeline_running
    
    if pipeline_process is None:
        pipeline_running = False
        return False
    
    # Check if process is still running
    if pipeline_process.poll() is not None:
        logger.warning(f"Pipeline process exited with code {pipeline_process.returncode}")
        pipeline_running = False
        return False
    
    pipeline_running = True
    return True

def restart_pipeline_if_needed():
    """Restart the pipeline if it's not running"""
    if not check_pipeline():
        logger.info("Restarting pipeline...")
        return start_pipeline()
    return True

# Routes
@app.route('/')
def index():
    """Home page"""
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    """Dashboard page"""
    return render_template('dashboard.html')

@app.route('/api/status')
def get_status():
    """Get status of the pipeline"""
    uptime = time.time() - pipeline_start_time if pipeline_start_time else 0
    
    return jsonify({
        'status': 'running' if pipeline_running else 'stopped',
        'uptime': uptime,
        'uptime_formatted': f"{int(uptime // 3600)}h {int((uptime % 3600) // 60)}m {int(uptime % 60)}s"
    })

@app.route('/api/start-pipeline', methods=['POST'])
def api_start_pipeline():
    """Start the pipeline via API"""
    if start_pipeline():
        return jsonify({'success': True, 'message': 'Pipeline started successfully'})
    else:
        return jsonify({'success': False, 'message': 'Failed to start pipeline'}), 500

@app.route('/api/stop-pipeline', methods=['POST'])
def api_stop_pipeline():
    """Stop the pipeline via API"""
    global pipeline_process, pipeline_running
    
    if pipeline_process is not None:
        pipeline_process.terminate()
        pipeline_process.wait()
        pipeline_process = None
        pipeline_running = False
        return jsonify({'success': True, 'message': 'Pipeline stopped successfully'})
    else:
        return jsonify({'success': False, 'message': 'Pipeline is not running'}), 400

@app.route('/api/restart-pipeline', methods=['POST'])
def api_restart_pipeline():
    """Restart the pipeline via API"""
    api_stop_pipeline()
    time.sleep(1)
    if start_pipeline():
        return jsonify({'success': True, 'message': 'Pipeline restarted successfully'})
    else:
        return jsonify({'success': False, 'message': 'Failed to restart pipeline'}), 500

# Pipeline monitoring thread
def pipeline_monitor():
    """Background thread to monitor the pipeline"""
    while True:
        restart_pipeline_if_needed()
        time.sleep(60)  # Check every minute

# Start the pipeline when the app starts
with app.app_context():
    # Import and create database models
    try:
        import models
        db.create_all()
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Error creating database tables: {e}")
    
    # Start the pipeline
    start_pipeline()
    
    # Start the monitoring thread
    monitor_thread = threading.Thread(target=pipeline_monitor, daemon=True)
    monitor_thread.start()

# Run the app if executed directly
if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
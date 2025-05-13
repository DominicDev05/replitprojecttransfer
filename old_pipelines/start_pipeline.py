"""
Pipeline Starter

This script starts the 24/7 pipeline process running in the background.
It will keep running even if you close the terminal or browser session.
"""

import subprocess
import sys
import os
import time

def start_pipeline():
    """Start the continuous pipeline in the background"""
    print("Starting 24/7 pipeline process...")
    try:
        # Check if already running
        if os.path.exists("pipeline.pid"):
            with open("pipeline.pid", "r") as f:
                pid = f.read().strip()
            print(f"Pipeline already running with PID {pid}")
            print("If you believe this is incorrect, delete pipeline.pid and try again")
            return
        
        # Start the pipeline in the background
        subprocess.Popen(
            ["nohup", "python", "run_discovery_pipeline.py"],
            stdout=open("logs/pipeline_stdout.log", "a"),
            stderr=open("logs/pipeline_stderr.log", "a"),
            close_fds=True,
            start_new_session=True
        )
        
        # Wait a moment for it to start
        time.sleep(2)
        
        # Check if it's running
        if os.path.exists("pipeline.pid"):
            with open("pipeline.pid", "r") as f:
                pid = f.read().strip()
            print(f"Pipeline started successfully with PID {pid}")
            print(f"Logs will be written to logs/pipeline_stdout.log")
            print(f"Check dashboard at http://localhost:5000/pipeline-dashboard")
        else:
            print("Pipeline may not have started properly. Check logs for errors.")
            
    except Exception as e:
        print(f"Error starting pipeline: {e}")

def stop_pipeline():
    """Stop the running pipeline process"""
    print("Stopping 24/7 pipeline process...")
    
    if not os.path.exists("pipeline.pid"):
        print("No running pipeline found (pipeline.pid doesn't exist)")
        return
    
    try:
        with open("pipeline.pid", "r") as f:
            pid = f.read().strip()
        
        # Send termination signal
        os.system(f"kill {pid}")
        
        # Wait for it to stop
        for _ in range(5):
            if not os.path.exists("pipeline.pid"):
                print(f"Pipeline stopped successfully")
                return
            time.sleep(1)
        
        # Force kill if needed
        print("Pipeline didn't stop gracefully, forcing termination...")
        os.system(f"kill -9 {pid}")
        
        if os.path.exists("pipeline.pid"):
            os.remove("pipeline.pid")
        
        print("Pipeline terminated")
    except Exception as e:
        print(f"Error stopping pipeline: {e}")

def status_pipeline():
    """Show pipeline status"""
    if not os.path.exists("pipeline.pid"):
        print("Pipeline is not running")
        return
    
    try:
        with open("pipeline.pid", "r") as f:
            pid = f.read().strip()
        
        # Check if process exists
        exit_code = os.system(f"ps -p {pid} > /dev/null")
        if exit_code == 0:
            # Get process uptime
            ps_output = os.popen(f"ps -o etime= -p {pid}").read().strip()
            print(f"Pipeline is running with PID {pid}")
            print(f"Uptime: {ps_output}")
            
            # Show iterations if available
            if os.path.exists("data/discovery_stats.json"):
                import json
                try:
                    with open("data/discovery_stats.json", "r") as f:
                        stats = json.load(f)
                    print(f"Iterations completed: {stats.get('iterations', 0)}")
                    print(f"Tokens discovered: {stats.get('discoveries', {}).get('total', 0)}")
                except:
                    pass
        else:
            print(f"Pipeline with PID {pid} is not running (stale PID file)")
            print("You can safely remove pipeline.pid")
    except Exception as e:
        print(f"Error checking pipeline status: {e}")

if __name__ == "__main__":
    # Create needed directories
    os.makedirs("logs", exist_ok=True)
    os.makedirs("data", exist_ok=True)
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "start":
            start_pipeline()
        elif sys.argv[1] == "stop":
            stop_pipeline()
        elif sys.argv[1] == "status":
            status_pipeline()
        elif sys.argv[1] == "restart":
            stop_pipeline()
            time.sleep(2)
            start_pipeline()
        else:
            print(f"Unknown command: {sys.argv[1]}")
            print("Usage: python start_pipeline.py [start|stop|status|restart]")
    else:
        # Default action: show usage
        print("24/7 Pipeline Control")
        print("--------------------")
        print("Usage: python start_pipeline.py [start|stop|status|restart]")
        print("")
        print("Commands:")
        print("  start    - Start the pipeline in the background")
        print("  stop     - Stop the running pipeline")
        print("  status   - Show current pipeline status")
        print("  restart  - Restart the pipeline")
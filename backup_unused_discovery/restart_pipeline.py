#!/usr/bin/env python3
"""
Restart Pipeline Script

This script forcefully restarts the pipeline and monitors progress.
"""

import os
import time
import json
import subprocess
import signal
import sys

def kill_process(process_name):
    """Kill a process by name"""
    print(f"Killing any existing {process_name} processes...")
    os.system(f"pkill -f '{process_name}'")
    time.sleep(1)  # Give it time to shut down

def clear_status():
    """Reset pipeline status"""
    print("Resetting pipeline status...")
    os.makedirs('data', exist_ok=True)
    status = {
        "last_run": time.time(),
        "tokens_discovered": 73,  # Keep our discovered tokens
        "tokens_processed": 0,
        "tokens_security_verified": 0,
        "tokens_social_verified": 0,
        "tokens_passed_decision": 0,
        "signals_generated": 0
    }
    with open('data/pipeline_connector_status.json', 'w') as f:
        json.dump(status, f, indent=2)
        
    # Also clear processed tokens
    with open('data/pipeline_processed_tokens.json', 'w') as f:
        json.dump([], f)
        
    print("Pipeline status reset.")

def start_pipeline():
    """Start the pipeline connector"""
    print("Starting pipeline connector...")
    process = subprocess.Popen(
        [sys.executable, 'complete_pipeline_connector.py'],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True
    )
    return process

def monitor_progress(process, duration=60):
    """Monitor pipeline progress"""
    print(f"Monitoring progress for {duration} seconds...")
    start_time = time.time()
    
    while time.time() - start_time < duration:
        # Check if process is still running
        if process.poll() is not None:
            print(f"Pipeline stopped with code {process.returncode}")
            return
            
        # Check progress
        try:
            with open('data/pipeline_connector_status.json', 'r') as f:
                status = json.load(f)
                print("\nPipeline Status:")
                print(f"  Tokens Discovered: {status.get('tokens_discovered', 0)}")
                print(f"  Tokens Processed: {status.get('tokens_processed', 0)}")
                print(f"  Security Verified: {status.get('tokens_security_verified', 0)}")
                print(f"  Social Verified: {status.get('tokens_social_verified', 0)}")
                print(f"  Passed Decision: {status.get('tokens_passed_decision', 0)}")
                print(f"  Signals Generated: {status.get('signals_generated', 0)}")
        except (FileNotFoundError, json.JSONDecodeError):
            print("No status file found yet.")
            
        time.sleep(5)  # Check every 5 seconds
        
    print("\nMonitoring complete.")

if __name__ == "__main__":
    print("\n===== RESTARTING PIPELINE =====\n")
    
    # Kill any existing processes
    kill_process("complete_pipeline_connector.py")
    kill_process("pipeline_connector.py")
    
    # Reset status
    clear_status()
    
    # Start pipeline
    pipeline_process = start_pipeline()
    
    # Monitor progress
    try:
        monitor_progress(pipeline_process, 60)  # Monitor for 60 seconds
    except KeyboardInterrupt:
        print("\nMonitoring stopped by user.")
    
    print("\nProcess complete. Pipeline is running in the background.")
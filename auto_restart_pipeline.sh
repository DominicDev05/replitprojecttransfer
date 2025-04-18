#!/bin/bash

# Auto-Restart Pipeline Script
# This script automatically restarts the pipeline if it crashes
# It runs in an infinite loop, ensuring 24/7 operation

echo "==================================================="
echo "PIPELINE AUTO-RESTART DAEMON"
echo "This will ensure the pipeline runs continuously 24/7"
echo "==================================================="
echo "Started at $(date)"
echo "Log file: pipeline_daemon.log"
echo

# Create log directory if it doesn't exist
mkdir -p logs

while true; do
    # Check if pipeline is already running
    if [ -f pipeline.pid ]; then
        pid=$(cat pipeline.pid)
        if ps -p $pid > /dev/null; then
            echo "[$(date)] Pipeline already running with PID $pid"
            sleep 60
            continue
        else
            echo "[$(date)] Found stale PID file. Pipeline crashed. Restarting..."
            rm pipeline.pid
        fi
    fi
    
    # Start the pipeline
    echo "[$(date)] Starting pipeline process..."
    python run_discovery_pipeline.py >> logs/pipeline_stdout.log 2>> logs/pipeline_stderr.log &
    
    # Wait a bit to let it initialize
    sleep 5
    
    # Check if it's running
    if [ -f pipeline.pid ]; then
        pid=$(cat pipeline.pid)
        echo "[$(date)] Pipeline started with PID $pid"
    else
        echo "[$(date)] Pipeline failed to start properly"
    fi
    
    # Wait before checking again
    echo "[$(date)] Monitoring pipeline status. Will restart if it crashes."
    echo "Press Ctrl+C to stop the auto-restart daemon."
    sleep 60
done
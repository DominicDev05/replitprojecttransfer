#!/bin/bash

# Start Discovery Pipeline
# This script starts the token discovery pipeline as a background process with proper logging

# Ensure the script is executable
# chmod +x start_discovery_pipeline.sh

# Configuration
LOG_FILE="discovery_pipeline.log"
PID_FILE="discovery_process.pid"
INTERVAL=300  # 5 minutes in seconds (shorter for testing)
MAX_TOKENS=15

# Kill any existing process
if [ -f "$PID_FILE" ]; then
    OLD_PID=$(cat "$PID_FILE")
    if ps -p $OLD_PID > /dev/null; then
        echo "Stopping existing discovery process (PID: $OLD_PID)"
        kill $OLD_PID
        sleep 2
        # Force kill if still running
        if ps -p $OLD_PID > /dev/null; then
            echo "Force stopping discovery process"
            kill -9 $OLD_PID
        fi
    else
        echo "Old PID file found but process not running"
    fi
    rm -f "$PID_FILE"
fi

# Start the discovery pipeline
echo "Starting discovery pipeline (interval: ${INTERVAL}s, max tokens: ${MAX_TOKENS})"
echo "Logging to $LOG_FILE"

# Run in background with nohup
nohup python scheduled_discovery.py --interval $INTERVAL --max-tokens $MAX_TOKENS >> $LOG_FILE 2>&1 &

# Wait for PID file to be created
sleep 2
if [ -f "$PID_FILE" ]; then
    NEW_PID=$(cat "$PID_FILE")
    echo "Discovery pipeline started with PID: $NEW_PID"
    
    # Check if process is running
    if ps -p $NEW_PID > /dev/null; then
        echo "Process is running"
        exit 0
    else
        echo "Error: Process failed to start"
        exit 1
    fi
else
    echo "Error: PID file not created, process may have failed to start"
    exit 1
fi
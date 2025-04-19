#!/bin/bash

# This script starts the continuous pipeline in the background
# and restarts it if it stops running.

LOG_FILE="continuous_pipeline.log"
PID_FILE="continuous_pipeline.pid"
PIPELINE_SCRIPT="continuous_pipeline.py"

# Make the pipeline script executable
chmod +x "$PIPELINE_SCRIPT"

# Function to check if the pipeline is running
function is_pipeline_running() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p "$PID" > /dev/null; then
            return 0  # Pipeline is running
        fi
    fi
    return 1  # Pipeline is not running
}

# Function to start the pipeline
function start_pipeline() {
    echo "Starting pipeline at $(date)" >> "$LOG_FILE"
    python "$PIPELINE_SCRIPT" > /dev/null 2>&1 &
    echo "Pipeline started with PID $!" >> "$LOG_FILE"
    sleep 2  # Give the pipeline time to initialize
}

# Main loop
echo "Starting pipeline monitor at $(date)" >> "$LOG_FILE"

# Always start fresh
if is_pipeline_running; then
    PID=$(cat "$PID_FILE")
    echo "Stopping existing pipeline process (PID: $PID)" >> "$LOG_FILE"
    kill -TERM "$PID" 2>/dev/null
    sleep 2
fi

# Start the pipeline
start_pipeline

# Continuous monitoring
while true; do
    if ! is_pipeline_running; then
        echo "Pipeline is not running at $(date), restarting..." >> "$LOG_FILE"
        start_pipeline
    fi
    
    # Check again in 5 minutes
    sleep 300
done
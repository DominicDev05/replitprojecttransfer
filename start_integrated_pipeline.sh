#!/bin/bash

# Start Integrated Pipeline
# This script starts the pipeline with enhanced discovery

# Set up directories
LOG_DIR="logs"
mkdir -p $LOG_DIR

# Set up log files
PIPELINE_LOG="$LOG_DIR/integrated_pipeline_$(date +%Y%m%d).log"
STARTUP_LOG="$LOG_DIR/integrated_startup.log"

# Check if already running
if [ -f "pipeline.pid" ]; then
    PID=$(cat pipeline.pid)
    if ps -p $PID > /dev/null; then
        echo "Pipeline already running with PID $PID" | tee -a $STARTUP_LOG
        exit 1
    else
        echo "Stale PID file found, removing" | tee -a $STARTUP_LOG
        rm pipeline.pid
    fi
fi

# Function to clean up on exit
cleanup() {
    echo "Stopping pipeline..." | tee -a $STARTUP_LOG
    if [ -f "pipeline.pid" ]; then
        PID=$(cat pipeline.pid)
        if ps -p $PID > /dev/null; then
            echo "Sending SIGTERM to PID $PID" | tee -a $STARTUP_LOG
            kill -TERM $PID
            # Wait for process to terminate
            for i in {1..10}; do
                if ! ps -p $PID > /dev/null; then
                    break
                fi
                sleep 1
            done
            # Force kill if still running
            if ps -p $PID > /dev/null; then
                echo "Process didn't terminate gracefully, sending SIGKILL" | tee -a $STARTUP_LOG
                kill -KILL $PID
            fi
        fi
        rm pipeline.pid
    fi
}

# Set trap for cleanup
trap cleanup EXIT

# Start the pipeline
echo "Starting integrated pipeline at $(date)" | tee -a $STARTUP_LOG
python3 pipeline_integration.py >> $PIPELINE_LOG 2>&1 &

# Store PID
PID=$!
echo $PID > pipeline.pid
echo "Pipeline started with PID $PID" | tee -a $STARTUP_LOG

# Wait for a moment to ensure startup
sleep 2

# Check if process is still running
if ps -p $PID > /dev/null; then
    echo "Pipeline started successfully" | tee -a $STARTUP_LOG
    exit 0
else
    echo "Pipeline failed to start" | tee -a $STARTUP_LOG
    rm pipeline.pid
    exit 1
fi
#!/bin/bash
# Script to keep the pipeline running continuously

LOG_FILE="pipeline_supervisor.log"
PID_FILE="continuous_pipeline.pid"

log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a "$LOG_FILE"
}

check_running() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p "$PID" > /dev/null; then
            log "Pipeline is already running with PID $PID"
            return 0
        else
            log "PID file exists but process is not running (PID: $PID)"
            rm -f "$PID_FILE"
        fi
    fi
    return 1
}

start_pipeline() {
    log "Starting pipeline..."
    nohup python continuous_pipeline.py > continuous_pipeline_output.log 2>&1 &
    sleep 5
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        log "Pipeline started with PID $PID"
    else
        log "WARNING: Pipeline started but no PID file was created"
    fi
}

monitor_pipeline() {
    log "Starting pipeline monitor..."
    
    while true; do
        if ! check_running; then
            log "Pipeline is not running, restarting..."
            start_pipeline
        else
            log "Pipeline is running correctly"
        fi
        
        # Check every 5 minutes
        sleep 300
    done
}

# Create log directory if it doesn't exist
mkdir -p data

# Start the pipeline monitor
monitor_pipeline
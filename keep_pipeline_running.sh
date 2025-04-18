#!/bin/bash
# Keep Pipeline Running
# This script ensures the pipeline daemon keeps running by monitoring and restarting it if needed

LOG_FILE="logs/pipeline_supervisor.log"
MAX_RESTARTS=10
RESTART_COUNT=0
BACKOFF_TIME=300  # 5 minutes in seconds

mkdir -p logs

log() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" | tee -a "$LOG_FILE"
}

check_pid() {
    if [ -f "pipeline.pid" ]; then
        PID=$(cat pipeline.pid)
        if ps -p $PID > /dev/null; then
            return 0  # Process is running
        fi
    fi
    return 1  # Process is not running
}

start_pipeline() {
    log "Starting pipeline daemon..."
    python run_pipeline_daemon.py $@ >> logs/pipeline_stdout.log 2>> logs/pipeline_stderr.log &
    sleep 5
    if check_pid; then
        PID=$(cat pipeline.pid)
        log "Pipeline daemon started with PID: $PID"
    else
        log "Failed to start pipeline daemon"
    fi
}

log "Starting pipeline supervisor"

# Start the pipeline initially
start_pipeline $@

# Monitor and restart if needed
while true; do
    if ! check_pid; then
        RESTART_COUNT=$((RESTART_COUNT + 1))
        
        if [ $RESTART_COUNT -gt $MAX_RESTARTS ]; then
            log "Too many restarts ($RESTART_COUNT). Backing off for $BACKOFF_TIME seconds."
            sleep $BACKOFF_TIME
            RESTART_COUNT=0
        fi
        
        log "Pipeline daemon not running. Restarting (attempt $RESTART_COUNT of $MAX_RESTARTS)..."
        start_pipeline $@
    fi
    
    sleep 60  # Check every minute
done
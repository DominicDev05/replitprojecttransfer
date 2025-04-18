#!/bin/bash

# This script ensures the pipeline monitoring process stays running
# It checks if the process is running and restarts it if necessary

# Configuration
MONITOR_SCRIPT="continuous_pipeline.py"
PID_FILE="continuous_pipeline.pid"
RESTART_DELAY=30
CHECK_INTERVAL=300  # Check every 5 minutes
LOG_FILE="pipeline_monitor.log"

# Function to start the monitoring process
start_monitor() {
  echo "$(date) - Starting pipeline monitoring process" >> "$LOG_FILE"
  python3 "$MONITOR_SCRIPT" &
  MONITOR_PID=$!
  echo $MONITOR_PID > "$PID_FILE"
  echo "$(date) - Started monitoring process with PID $MONITOR_PID" >> "$LOG_FILE"
}

# Function to check if process is running
is_running() {
  if [ ! -f "$PID_FILE" ]; then
    return 1  # PID file doesn't exist
  fi
  
  PID=$(cat "$PID_FILE")
  if [ -z "$PID" ]; then
    return 1  # PID file is empty
  fi
  
  if ps -p "$PID" > /dev/null; then
    return 0  # Process is running
  else
    return 1  # Process is not running
  fi
}

# Main loop
echo "$(date) - Starting pipeline monitor watchdog" >> "$LOG_FILE"

while true; do
  if is_running; then
    echo "$(date) - Monitoring process is running (PID: $(cat $PID_FILE))" >> "$LOG_FILE"
  else
    echo "$(date) - Monitoring process is not running, restarting it" >> "$LOG_FILE"
    start_monitor
    sleep $RESTART_DELAY  # Give it time to start properly
  fi
  
  sleep $CHECK_INTERVAL
done
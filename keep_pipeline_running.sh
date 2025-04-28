#!/bin/bash
# This script ensures the discovery pipeline runs 24/7
# It will automatically restart the pipeline if it crashes

# Log file
LOG_FILE="pipeline_watchdog.log"

echo "$(date) - Starting pipeline watchdog" >> $LOG_FILE

while true; do
  # Check if the pipeline is running
  if ! pgrep -f "run_discovery_pipeline.py continuous" > /dev/null; then
    echo "$(date) - Pipeline not running. Starting..." >> $LOG_FILE
    
    # Kill any zombie processes
    pkill -f "run_discovery_pipeline.py" || true
    
    # Start the pipeline in the background
    python run_discovery_pipeline.py continuous &
    
    # Save the PID
    echo $! > pipeline.pid
    echo "$(date) - Started pipeline with PID $(cat pipeline.pid)" >> $LOG_FILE
  else
    echo "$(date) - Pipeline running normally" >> $LOG_FILE
  fi
  
  # Wait for 5 minutes before checking again
  sleep 300
done
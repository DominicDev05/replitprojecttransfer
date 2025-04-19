#!/bin/bash

# Script to check if the pipeline is running and restart if necessary

PID_FILE="pipeline.pid"
LOG_FILE="pipeline.log"

# Check if PID file exists
if [ ! -f "$PID_FILE" ]; then
    echo "$(date): PID file not found, starting pipeline..." >> "$LOG_FILE"
    nohup python run_24_7_pipeline.py >> "$LOG_FILE" 2>&1 &
    echo "$(date): Pipeline started with PID $!" >> "$LOG_FILE"
    exit 0
fi

# Read PID from file
PID=$(cat "$PID_FILE")

# Check if process is running
if ps -p "$PID" > /dev/null; then
    echo "$(date): Pipeline is running with PID $PID" >> "$LOG_FILE"
else
    echo "$(date): Pipeline process $PID not found, restarting..." >> "$LOG_FILE"
    nohup python run_24_7_pipeline.py >> "$LOG_FILE" 2>&1 &
    echo "$(date): Pipeline restarted with PID $!" >> "$LOG_FILE"
fi
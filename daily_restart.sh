#!/bin/bash
# This script performs a daily restart of the pipeline
# to ensure it runs with a fresh state

LOG_FILE="daily_restart.log"

echo "$(date) - Running daily restart" >> $LOG_FILE

# Kill any existing pipeline processes
pkill -f "run_discovery_pipeline.py" || true

echo "$(date) - Killed existing pipeline processes" >> $LOG_FILE

# Wait for processes to die
sleep 5

# Restart the pipeline watchdog
pkill -f "keep_pipeline_running.sh" || true
./keep_pipeline_running.sh &

echo "$(date) - Restarted pipeline watchdog with PID $!" >> $LOG_FILE
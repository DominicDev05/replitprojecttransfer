#!/bin/bash
# This script starts the continuous processor on Replit startup

# Log file for startup
LOG_FILE="startup.log"

# Redirect output to log
echo "Starting continuous processor at $(date)" > $LOG_FILE

# Check if processor is already running
if [ -f "continuous_processor.pid" ]; then
    PID=$(cat "continuous_processor.pid")
    if ps -p $PID > /dev/null; then
        echo "Processor already running with PID $PID" >> $LOG_FILE
        exit 0
    else
        echo "Stale PID file found, removing..." >> $LOG_FILE
        rm -f "continuous_processor.pid"
    fi
fi

# Make sure the pipeline PID file is also clean
if [ -f "continuous_pipeline.pid" ]; then
    PID=$(cat "continuous_pipeline.pid")
    if ! ps -p $PID > /dev/null; then
        echo "Stale pipeline PID file found, removing..." >> $LOG_FILE
        rm -f "continuous_pipeline.pid"
    fi
fi

# Start the processor in the background
echo "Starting processor..." >> $LOG_FILE
nohup python run_continuous_processor.py >> $LOG_FILE 2>&1 &

# Print success message
echo "Continuous processor started at $(date)" >> $LOG_FILE
echo "See continuous_processor.log for detailed logs" >> $LOG_FILE
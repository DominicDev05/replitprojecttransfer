#!/bin/bash

# Script to ensure pipeline stays running 24/7
# Even if the python process crashes, this will restart it

echo "Starting 24/7 pipeline monitor script"
echo "Started at $(date)"

# Create directory for logs if it doesn't exist
mkdir -p logs

# Infinite loop to keep restarting the pipeline if it crashes
while true; do
    echo "[$(date)] Starting/Restarting pipeline process..."
    
    # Start the pipeline in the foreground
    python run_24_7_pipeline.py >> logs/pipeline_stdout.log 2>> logs/pipeline_stderr.log
    
    # If we get here, the pipeline has crashed
    echo "[$(date)] Pipeline process stopped or crashed. Restarting in 10 seconds..."
    sleep 10
done
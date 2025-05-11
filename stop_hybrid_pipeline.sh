#!/bin/bash

# Stop script for Hybrid Token Pipeline
# This script safely stops the hybrid pipeline

if [ -f hybrid_pipeline.pid ]; then
    PID=$(cat hybrid_pipeline.pid)
    
    if ps -p $PID > /dev/null; then
        echo "Stopping hybrid pipeline (PID: $PID)..."
        kill $PID
        
        # Wait for process to exit
        for i in {1..10}; do
            if ! ps -p $PID > /dev/null; then
                break
            fi
            echo "Waiting for process to exit... ($i)"
            sleep 1
        done
        
        # Force kill if still running
        if ps -p $PID > /dev/null; then
            echo "Process did not exit gracefully, force killing..."
            kill -9 $PID
        fi
        
        echo "Hybrid pipeline stopped"
    else
        echo "No running process found with PID $PID"
    fi
    
    # Remove PID file
    rm hybrid_pipeline.pid
else
    echo "No PID file found. Hybrid pipeline might not be running."
fi
#!/bin/bash
# Start Event-Driven Pipeline
# This script launches the event-driven pipeline with improved error handling

# Kill any existing pipeline process
if [ -f event_pipeline.pid ]; then
    pid=$(cat event_pipeline.pid)
    if ps -p $pid > /dev/null; then
        echo "Stopping existing pipeline process ($pid)..."
        kill $pid
        sleep 3
        # Force kill if still running
        if ps -p $pid > /dev/null; then
            echo "Force killing pipeline process..."
            kill -9 $pid
        fi
    fi
    rm event_pipeline.pid
fi

# Launch the event-driven pipeline
echo "Starting event-driven pipeline..."
python3 launch_event_pipeline.py >> event_pipeline.log 2>&1 &

# Log startup
echo "Pipeline started at $(date)"
echo "Use 'tail -f event_pipeline.log' to monitor progress"
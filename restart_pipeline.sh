#!/bin/bash

echo "Stopping current pipeline process..."
if [ -f continuous_processor.pid ]; then
    pid=$(cat continuous_processor.pid)
    if ps -p $pid > /dev/null; then
        kill $pid
        echo "Process $pid terminated"
    else
        echo "Process $pid not found"
    fi
    rm continuous_processor.pid
fi

echo "Starting new pipeline process..."
python continuous_pipeline.py &
echo "Pipeline restarted."

#!/bin/bash
# This script restarts the continuous processor

echo "Restarting continuous processor..."

# Kill existing processes if running
if [ -f "continuous_processor.pid" ]; then
    PID=$(cat "continuous_processor.pid")
    if ps -p $PID > /dev/null; then
        echo "Killing running processor with PID $PID"
        kill $PID
        sleep 2
        # Force kill if it's still running
        if ps -p $PID > /dev/null; then
            echo "Processor didn't exit gracefully, force killing..."
            kill -9 $PID
        fi
    fi
    rm -f "continuous_processor.pid"
fi

if [ -f "continuous_pipeline.pid" ]; then
    PID=$(cat "continuous_pipeline.pid")
    if ps -p $PID > /dev/null; then
        echo "Killing running pipeline with PID $PID"
        kill $PID
        sleep 2
        # Force kill if it's still running
        if ps -p $PID > /dev/null; then
            echo "Pipeline didn't exit gracefully, force killing..."
            kill -9 $PID
        fi
    fi
    rm -f "continuous_pipeline.pid"
fi

# Start the processor using the startup script
./continuous_startup.sh

echo "Continuous processor restarted"
echo "Run 'tail -f continuous_processor.log' to see process logs"
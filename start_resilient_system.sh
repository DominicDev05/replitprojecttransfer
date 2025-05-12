#!/bin/bash

# Resilient Pipeline Startup Script
# This script starts the complete resilient token discovery system

# Set up environment
export PYTHONUNBUFFERED=1

# Check if we need to restart any existing processes
if [ -f "resilient_system.pid" ]; then
    echo "Existing system process found, stopping..."
    pid=$(cat resilient_system.pid)
    if ps -p $pid > /dev/null; then
        kill $pid
        sleep 2
    fi
    rm resilient_system.pid
fi

# Start the resilient system
echo "Starting resilient token discovery system..."
python3 start_resilient_system.py > logs/system_startup.log 2>&1 &

# Save the PID
echo $! > resilient_system.pid
echo "Resilient system started with PID $!"

#!/bin/bash

# Start DexScreener Discovery Pipeline
# This script starts the DexScreener discovery pipeline and ensures it keeps running

# First, force DexScreener to work
echo "Starting DexScreener fixer in the background..."
python3 dex_force_work.py --fix &
FIXER_PID=$!

# Wait for the fixer to complete
echo "Waiting for DexScreener fix to complete..."
wait $FIXER_PID
echo "DexScreener fix completed."

# Start continuous monitoring in the background
echo "Starting DexScreener monitoring in the background..."
python3 dex_force_work.py --monitor --interval 300 > dex_monitor.log 2>&1 &
MONITOR_PID=$!
echo "DexScreener monitor started with PID: $MONITOR_PID"
echo $MONITOR_PID > dex_monitor.pid

# Start the enhanced discovery pipeline
echo "Starting enhanced token discovery..."
python3 run_enhanced_discovery.py --continuous --interval 1800

# If the discovery exits, kill the monitor
if [ -f dex_monitor.pid ]; then
    MONITOR_PID=$(cat dex_monitor.pid)
    if ps -p $MONITOR_PID > /dev/null; then
        echo "Stopping DexScreener monitor (PID: $MONITOR_PID)..."
        kill $MONITOR_PID
    fi
    rm dex_monitor.pid
fi

echo "Discovery pipeline completed."
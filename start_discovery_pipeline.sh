#!/bin/bash

# Solana Memecoin Discovery Pipeline Launcher
# This script launches the enhanced DexScreener-focused discovery pipeline

# Make scripts executable
chmod +x start_dex_discovery.sh

echo "===== Starting Solana Memecoin Discovery Pipeline ====="
echo "Date: $(date)"
echo ""

# First, fix the API health monitoring system
echo "1. Fixing API health monitoring system..."
python3 api_health_fix.py --fix

# Wait a moment
echo "Waiting for API health monitoring to stabilize..."
sleep 5

# Start the continuous health checker in the background
echo "2. Starting continuous API health checker in the background..."
python3 api_health_fix.py --continuous --interval 900 > health_checker.log 2>&1 &
HEALTH_CHECKER_PID=$!
echo "Health checker started with PID: $HEALTH_CHECKER_PID"
echo $HEALTH_CHECKER_PID > health_checker.pid

# Start the DexScreener discovery pipeline
echo "3. Starting DexScreener discovery pipeline..."
./start_dex_discovery.sh

# If we get here, the discovery pipeline has exited
# Clean up the health checker
if [ -f health_checker.pid ]; then
    HEALTH_CHECKER_PID=$(cat health_checker.pid)
    if ps -p $HEALTH_CHECKER_PID > /dev/null; then
        echo "Stopping health checker (PID: $HEALTH_CHECKER_PID)..."
        kill $HEALTH_CHECKER_PID
    fi
    rm health_checker.pid
fi

echo "===== Discovery pipeline complete ====="
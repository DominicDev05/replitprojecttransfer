#!/bin/bash

# Start Discovery Pipeline Script
# This script starts all components of the token discovery pipeline with proper error handling

# Function to log messages with timestamps
log() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1"
}

# Kill any existing processes
cleanup() {
    log "Cleaning up existing processes..."
    pkill -f "api_watchdog.py" || true
    pkill -f "continuous_pipeline.py" || true
    sleep 2
}

# Set up environment if needed
setup_environment() {
    log "Setting up environment..."
    
    # Check for required API keys
    if [ -z "$BIRDEYE_API_KEY" ]; then
        log "WARNING: BIRDEYE_API_KEY not set in environment!"
    fi
    
    if [ -z "$SOLSCAN_API_KEY" ]; then
        log "WARNING: SOLSCAN_API_KEY not set in environment!"
    fi
    
    if [ -z "$TELEGRAM_BOT_TOKEN" ]; then
        log "WARNING: TELEGRAM_BOT_TOKEN not set in environment!"
    fi
}

# Start the API watchdog
start_api_watchdog() {
    log "Starting API watchdog..."
    
    # Start in background and record PID
    nohup python api_watchdog.py > api_watchdog.log 2>&1 &
    API_WATCHDOG_PID=$!
    echo $API_WATCHDOG_PID > api_watchdog.pid
    
    log "API watchdog started with PID $API_WATCHDOG_PID"
    sleep 5
    
    # Check if it's still running
    if ps -p $API_WATCHDOG_PID > /dev/null; then
        log "API watchdog running successfully"
    else
        log "ERROR: API watchdog failed to start!"
        return 1
    fi
    
    return 0
}

# Start the discovery pipeline
start_discovery_pipeline() {
    log "Starting token discovery pipeline..."
    
    # Start in background and record PID
    nohup python continuous_pipeline.py > continuous_pipeline.log 2>&1 &
    PIPELINE_PID=$!
    echo $PIPELINE_PID > continuous_pipeline.pid
    
    log "Discovery pipeline started with PID $PIPELINE_PID"
    sleep 5
    
    # Check if it's still running
    if ps -p $PIPELINE_PID > /dev/null; then
        log "Discovery pipeline running successfully"
    else
        log "ERROR: Discovery pipeline failed to start!"
        return 1
    fi
    
    return 0
}

# Monitor and restart processes if they die
setup_watchdog() {
    log "Setting up process watchdog..."
    
    # Create the watchdog script if it doesn't exist
    cat > keep_pipeline_running.sh << 'EOF'
#!/bin/bash

# Process watchdog script
while true; do
    # Check API watchdog
    if [ -f api_watchdog.pid ]; then
        PID=$(cat api_watchdog.pid)
        if ! ps -p $PID > /dev/null; then
            echo "[$(date '+%Y-%m-%d %H:%M:%S')] API watchdog died, restarting..."
            nohup python api_watchdog.py > api_watchdog.log 2>&1 &
            echo $! > api_watchdog.pid
        fi
    fi
    
    # Check discovery pipeline
    if [ -f continuous_pipeline.pid ]; then
        PID=$(cat continuous_pipeline.pid)
        if ! ps -p $PID > /dev/null; then
            echo "[$(date '+%Y-%m-%d %H:%M:%S')] Discovery pipeline died, restarting..."
            nohup python continuous_pipeline.py > continuous_pipeline.log 2>&1 &
            echo $! > continuous_pipeline.pid
        fi
    fi
    
    # Check every 60 seconds
    sleep 60
done
EOF
    
    chmod +x keep_pipeline_running.sh
    
    # Start the watchdog
    nohup ./keep_pipeline_running.sh > watchdog.log 2>&1 &
    WATCHDOG_PID=$!
    echo $WATCHDOG_PID > watchdog.pid
    
    log "Process watchdog started with PID $WATCHDOG_PID"
}

# Main execution
main() {
    log "Starting the token discovery system..."
    
    # Clean up existing processes
    cleanup
    
    # Set up environment
    setup_environment
    
    # Test all APIs first
    log "Testing API reliability..."
    python api_reliability_test.py
    
    # Start components
    if start_api_watchdog; then
        log "API watchdog started successfully"
    else
        log "Failed to start API watchdog, aborting startup"
        exit 1
    fi
    
    if start_discovery_pipeline; then
        log "Discovery pipeline started successfully"
    else
        log "Failed to start discovery pipeline, aborting startup"
        exit 1
    fi
    
    # Set up process watchdog
    setup_watchdog
    
    log "System startup complete. All components are running."
    log "Log files: api_watchdog.log, continuous_pipeline.log, watchdog.log"
}

# Run the main function
main
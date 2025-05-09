#!/bin/bash
# Pipeline Management Script
# Provides commands to start, stop, restart, and check status of the pipeline

# Configuration
PIPELINE_SCRIPT="run_optimized_pipeline.py"
SUPERVISOR_SCRIPT="pipeline_supervisor.py"
PID_FILE="pipeline.pid"
SUPERVISOR_PID_FILE="supervisor.pid"
LOG_DIR="logs"

# Ensure log directory exists
mkdir -p "$LOG_DIR"

# Function to check if process is running
check_running() {
    local pid_file=$1
    local process_name=$2
    
    if [[ -f "$pid_file" ]]; then
        pid=$(cat "$pid_file")
        if ps -p "$pid" > /dev/null; then
            echo "$process_name is running (PID: $pid)"
            return 0
        else
            echo "$process_name is not running (stale PID file)"
            rm -f "$pid_file"
            return 1
        fi
    else
        echo "$process_name is not running (no PID file)"
        return 1
    fi
}

# Function to start pipeline directly
start_pipeline() {
    if check_running "$PID_FILE" "Pipeline" > /dev/null; then
        echo "Pipeline is already running"
        return 1
    fi
    
    echo "Starting pipeline..."
    python "$PIPELINE_SCRIPT" > "$LOG_DIR/pipeline.log" 2>&1 &
    echo $! > "$PID_FILE"
    sleep 2
    
    if check_running "$PID_FILE" "Pipeline" > /dev/null; then
        echo "Pipeline started successfully"
        return 0
    else
        echo "Failed to start pipeline"
        return 1
    fi
}

# Function to start supervisor
start_supervisor() {
    if check_running "$SUPERVISOR_PID_FILE" "Supervisor" > /dev/null; then
        echo "Supervisor is already running"
        return 1
    fi
    
    echo "Starting pipeline supervisor..."
    python "$SUPERVISOR_SCRIPT" > "$LOG_DIR/supervisor.log" 2>&1 &
    echo $! > "$SUPERVISOR_PID_FILE"
    sleep 2
    
    if check_running "$SUPERVISOR_PID_FILE" "Supervisor" > /dev/null; then
        echo "Supervisor started successfully"
        return 0
    else
        echo "Failed to start supervisor"
        return 1
    fi
}

# Function to stop pipeline
stop_pipeline() {
    if [[ -f "$PID_FILE" ]]; then
        pid=$(cat "$PID_FILE")
        echo "Stopping pipeline (PID: $pid)..."
        kill -TERM "$pid" 2>/dev/null || true
        
        # Wait for process to exit
        for i in {1..10}; do
            if ! ps -p "$pid" > /dev/null; then
                break
            fi
            sleep 1
        done
        
        # Force kill if still running
        if ps -p "$pid" > /dev/null; then
            echo "Pipeline did not exit gracefully, forcing kill..."
            kill -9 "$pid" 2>/dev/null || true
        fi
        
        rm -f "$PID_FILE"
        echo "Pipeline stopped"
    else
        echo "Pipeline is not running (no PID file)"
    fi
}

# Function to stop supervisor
stop_supervisor() {
    if [[ -f "$SUPERVISOR_PID_FILE" ]]; then
        pid=$(cat "$SUPERVISOR_PID_FILE")
        echo "Stopping supervisor (PID: $pid)..."
        kill -TERM "$pid" 2>/dev/null || true
        
        # Wait for process to exit
        for i in {1..10}; do
            if ! ps -p "$pid" > /dev/null; then
                break
            fi
            sleep 1
        done
        
        # Force kill if still running
        if ps -p "$pid" > /dev/null; then
            echo "Supervisor did not exit gracefully, forcing kill..."
            kill -9 "$pid" 2>/dev/null || true
        fi
        
        rm -f "$SUPERVISOR_PID_FILE"
        echo "Supervisor stopped"
        
        # Also stop pipeline
        stop_pipeline
    else
        echo "Supervisor is not running (no PID file)"
    fi
}

# Function to show status
show_status() {
    echo "=== Pipeline Status ==="
    check_running "$PID_FILE" "Pipeline"
    
    echo "=== Supervisor Status ==="
    check_running "$SUPERVISOR_PID_FILE" "Supervisor"
    
    echo "=== Recent Logs ==="
    echo "Pipeline logs:"
    if [[ -f "$LOG_DIR/pipeline.log" ]]; then
        tail -n 5 "$LOG_DIR/pipeline.log"
    else
        echo "No pipeline logs found"
    fi
    
    echo "Supervisor logs:"
    if [[ -f "$LOG_DIR/supervisor.log" ]]; then
        tail -n 5 "$LOG_DIR/supervisor.log"
    else
        echo "No supervisor logs found"
    fi
    
    echo "=== Pipeline Stats ==="
    if [[ -f "data/pipeline_stats.json" ]]; then
        cat "data/pipeline_stats.json" | python -m json.tool
    else
        echo "No pipeline stats found"
    fi
}

# Function to test pipeline
test_pipeline() {
    echo "Running pipeline in test mode..."
    python "$PIPELINE_SCRIPT" --once --debug
    
    if [[ $? -eq 0 ]]; then
        echo "Pipeline test completed successfully"
    else
        echo "Pipeline test failed"
    fi
}

# Function to clean up
cleanup() {
    echo "Cleaning up temporary files..."
    rm -f "$PID_FILE" "$SUPERVISOR_PID_FILE"
    
    echo "Done"
}

# Main logic
case "$1" in
    start)
        start_supervisor
        ;;
    start-direct)
        start_pipeline
        ;;
    stop)
        stop_supervisor
        ;;
    restart)
        stop_supervisor
        sleep 2
        start_supervisor
        ;;
    status)
        show_status
        ;;
    test)
        test_pipeline
        ;;
    cleanup)
        cleanup
        ;;
    *)
        echo "Usage: $0 {start|start-direct|stop|restart|status|test|cleanup}"
        echo "  start        - Start pipeline with supervisor"
        echo "  start-direct - Start pipeline directly (without supervisor)"
        echo "  stop         - Stop pipeline and supervisor"
        echo "  restart      - Restart pipeline and supervisor"
        echo "  status       - Show pipeline and supervisor status"
        echo "  test         - Run pipeline in test mode (once)"
        echo "  cleanup      - Clean up temporary files"
        exit 1
        ;;
esac

exit 0
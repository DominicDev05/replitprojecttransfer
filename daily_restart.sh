#!/bin/bash

# Daily System Restart Script
# This script performs a clean restart of the entire system to ensure maximum reliability

echo "Starting daily system restart at $(date)"

# Log directory
LOGS_DIR="./logs"
mkdir -p "$LOGS_DIR"

# Kill all running processes
echo "Shutting down all components..."
pkill -f "python bot_listener.py" || echo "Bot was not running"
pkill -f "run_monitored_pipeline.py" || echo "Pipeline was not running"

# Cleanup any old PID files
rm -f bot_process.pid pipeline.pid

# Wait a moment for processes to fully terminate
sleep 5

# Archive logs
echo "Archiving logs..."
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
LOG_ARCHIVE="$LOGS_DIR/logs_$TIMESTAMP.tar.gz"
tar -czf "$LOG_ARCHIVE" *.log || echo "No logs to archive"

# Truncate large log files
echo "Truncating logs..."
for logfile in *.log; do
    if [ -f "$logfile" ] && [ $(stat -c%s "$logfile") -gt 1048576 ]; then
        echo "Truncating $logfile ($(stat -c%s "$logfile") bytes)"
        tail -n 1000 "$logfile" > "$logfile.tmp" && mv "$logfile.tmp" "$logfile"
    fi
done

# Restart the main application
echo "Restarting main application..."
REPLIT_WORKFLOW="Start application"
python -c '
import os
import time
print("Restarting workflow...")
os.system("pkill gunicorn || true")  # Try to kill gunicorn if running
time.sleep(2)  # Wait for processes to exit
os.system("gunicorn --bind 0.0.0.0:5000 --reuse-port --reload main:app &")
print("Workflow restarted successfully!")
'

echo "Daily system restart completed at $(date)"
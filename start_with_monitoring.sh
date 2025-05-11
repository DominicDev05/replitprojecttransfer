#!/bin/bash
# start_with_monitoring.sh
# Comprehensive startup script that launches the application with full monitoring

# Record start time
echo "Starting application with monitoring at $(date)"

# Make sure log directory exists
mkdir -p logs

# Kill any existing processes to ensure clean start
echo "Cleaning up any existing processes..."
pkill -f "gunicorn" || true
pkill -f "improved_token_pipeline.py" || true
pkill -f "api_watchdog.py" || true
pkill -f "telegram_bot.py" || true
pkill -f "auto_restart.py" || true

# Wait for processes to terminate
sleep 3

# Start gunicorn for the Flask app in the background
echo "Starting Flask application..."
gunicorn --bind 0.0.0.0:5000 --reuse-port --reload main:app > logs/gunicorn.log 2>&1 &
APP_PID=$!
echo "Flask app started with PID: $APP_PID"

# Record the app start time
date +%s > app_start_time.txt

# Give the app a moment to initialize
sleep 5

# Start the API watchdog in the background
echo "Starting API watchdog..."
python api_watchdog.py > logs/api_watchdog.log 2>&1 &
WATCHDOG_PID=$!
echo "API watchdog started with PID: $WATCHDOG_PID"

# Start the auto-restart monitor in the background
echo "Starting auto-restart monitor..."
python auto_restart.py > logs/auto_restart.log 2>&1 &
MONITOR_PID=$!
echo "Auto-restart monitor started with PID: $MONITOR_PID"

# Show startup summary
echo "Startup complete!"
echo "Main app PID: $APP_PID"
echo "API Watchdog PID: $WATCHDOG_PID"
echo "Auto-restart Monitor PID: $MONITOR_PID"
echo "Logs are available in the logs directory"
echo "Application is running at http://0.0.0.0:5000"
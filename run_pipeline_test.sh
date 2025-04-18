#!/bin/bash
# Run the pipeline test for a specified duration

# Set test duration in minutes (default: 15)
DURATION=${1:-15}

echo "Starting pipeline test at $(date)"
echo "This test will run in the background for $DURATION minutes"
echo "Check one_hour_test.log for results"

# Run in background with nohup
nohup python3 run_one_hour_test.py --duration $DURATION > /dev/null 2>&1 &

# Save PID
echo $! > one_hour_test.pid
echo "Test is running with PID $(cat one_hour_test.pid)"
echo "To check progress, use: tail -f one_hour_test.log"
echo "To stop the test early, use: kill $(cat one_hour_test.pid)"
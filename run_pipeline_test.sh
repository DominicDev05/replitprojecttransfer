#!/bin/bash
# Run the full pipeline test for 1 hour

echo "Starting one-hour pipeline test at $(date)"
echo "This test will run in the background for 60 minutes"
echo "Check one_hour_test.log for results"

# Run in background with nohup
nohup python3 run_one_hour_test.py > /dev/null 2>&1 &

# Save PID
echo $! > one_hour_test.pid
echo "Test is running with PID $(cat one_hour_test.pid)"
echo "To check progress, use: tail -f one_hour_test.log"
echo "To stop the test early, use: kill $(cat one_hour_test.pid)"
#!/bin/bash

# Cron Setup Script for Daily System Restart
# This script sets up a cron job to run the daily_restart.sh script at 4 AM UTC every day
# (In Replit, you might need to use a different approach like a continuous running script with a sleep timer)

echo "Setting up daily system restart cron job"

# Get the absolute path to the restart script
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RESTART_SCRIPT="$SCRIPT_DIR/daily_restart.sh"

# Check if the script exists and is executable
if [ ! -x "$RESTART_SCRIPT" ]; then
    echo "Error: $RESTART_SCRIPT doesn't exist or is not executable"
    exit 1
fi

# Create a continuous monitoring script that runs the restart once a day
cat > "$SCRIPT_DIR/continuous_restart_monitor.py" << EOL
#!/usr/bin/env python3
"""
Continuous Restart Monitor

This script runs in the background and executes the daily restart script 
at 4 AM UTC every day. This is an alternative to cron for environments 
where cron is not available.
"""

import os
import time
import logging
import datetime
import subprocess
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("restart_monitor.log")]
)
logger = logging.getLogger("restart_monitor")

# Get the restart script path
SCRIPT_DIR = Path(__file__).parent.absolute()
RESTART_SCRIPT = SCRIPT_DIR / "daily_restart.sh"

def should_restart():
    """Check if it's time to restart (4 AM UTC)"""
    now = datetime.datetime.utcnow()
    return now.hour == 4 and now.minute < 15  # Within first 15 minutes of 4 AM

def main():
    """Main loop"""
    logger.info("Restart monitor started")
    
    # Keep track of the last day we performed a restart
    last_restart_day = -1
    
    try:
        while True:
            now = datetime.datetime.utcnow()
            
            # Only restart once per day
            if should_restart() and now.day != last_restart_day:
                logger.info("Executing daily restart")
                try:
                    subprocess.run(
                        ["bash", str(RESTART_SCRIPT)],
                        check=True,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE
                    )
                    last_restart_day = now.day
                    logger.info("Daily restart completed")
                except subprocess.CalledProcessError as e:
                    logger.error(f"Restart failed: {e}")
                    logger.error(f"STDOUT: {e.stdout.decode()}")
                    logger.error(f"STDERR: {e.stderr.decode()}")
            
            # Sleep for 10 minutes before checking again
            time.sleep(600)
    except KeyboardInterrupt:
        logger.info("Restart monitor stopped by user")
    except Exception as e:
        logger.error(f"Error in restart monitor: {e}")

if __name__ == "__main__":
    main()
EOL

# Make the monitor script executable
chmod +x "$SCRIPT_DIR/continuous_restart_monitor.py"

# Start the monitor in the background
MONITOR_PID_FILE="$SCRIPT_DIR/restart_monitor.pid"

# Start the monitor in the background
echo "Starting continuous restart monitor..."
nohup python3 "$SCRIPT_DIR/continuous_restart_monitor.py" > /dev/null 2>&1 &
echo $! > "$MONITOR_PID_FILE"

echo "Daily system restart monitor started with PID $(cat $MONITOR_PID_FILE)"
echo "The system will automatically restart at 4 AM UTC daily"
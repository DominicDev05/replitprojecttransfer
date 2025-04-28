#!/bin/bash
# Setup daily restart cron job

# Add daily restart at 3:00 AM to crontab
(crontab -l 2>/dev/null || echo "") | grep -v "daily_restart.sh" | { cat; echo "0 3 * * * $(pwd)/daily_restart.sh"; } | crontab -

echo "Daily restart scheduled for 3:00 AM"

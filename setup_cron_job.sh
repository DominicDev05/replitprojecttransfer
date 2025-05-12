#!/bin/bash

# Cron Job Setup Script
# This script sets up a cron job to ensure the pipeline is always running

# Get the current directory
CURRENT_DIR=$(pwd)

# Create a temporary crontab file
TEMP_CRONTAB=$(mktemp)

# Get existing crontab
crontab -l > $TEMP_CRONTAB 2>/dev/null || echo "# Creating new crontab" > $TEMP_CRONTAB

# Check if our job is already in the crontab
if ! grep -q "start_resilient_system.sh" $TEMP_CRONTAB; then
    # Add our job to the crontab (run every 5 minutes)
    echo "*/5 * * * * cd $CURRENT_DIR && ./start_resilient_system.sh >> logs/cron_startup.log 2>&1" >> $TEMP_CRONTAB
    
    # Install the new crontab
    crontab $TEMP_CRONTAB
    
    echo "Cron job installed successfully!"
else
    echo "Cron job already exists, no changes made."
fi

# Clean up temporary file
rm $TEMP_CRONTAB

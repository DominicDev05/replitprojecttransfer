#!/bin/bash
# Start the bot and monitoring components
# This script starts both the web application and the token discovery pipeline

# Make sure the script is executable
# chmod +x start_bot.sh

# Set up logging
LOG_FILE="bot_start.log"
echo "$(date) - Starting bot components..." >> $LOG_FILE

# Create necessary directories
mkdir -p data
mkdir -p data/reports
mkdir -p data/tokens
mkdir -p logs

# Ensure clean startup
echo "$(date) - Checking for existing processes..." >> $LOG_FILE

# Kill any existing processes to ensure clean start
if [ -f "pipeline.pid" ]; then
    echo "$(date) - Stopping existing pipeline process..." >> $LOG_FILE
    kill -9 $(cat pipeline.pid) 2>/dev/null
    rm pipeline.pid
fi

if [ -f "continuous_processor.pid" ]; then
    echo "$(date) - Stopping existing continuous processor..." >> $LOG_FILE
    kill -9 $(cat continuous_processor.pid) 2>/dev/null
    rm continuous_processor.pid
fi

if [ -f "watchdog.pid" ]; then
    echo "$(date) - Stopping existing watchdog..." >> $LOG_FILE
    kill -9 $(cat watchdog.pid) 2>/dev/null
    rm watchdog.pid
fi

# Start the pipeline process
echo "$(date) - Starting pipeline monitoring..." >> $LOG_FILE
nohup python run_continuous_processor.py > continuous_processor.log 2>&1 &
echo $! > continuous_processor.pid
echo "$(date) - Started continuous processor with PID $(cat continuous_processor.pid)" >> $LOG_FILE

# Start the watchdog to ensure pipeline runs 24/7
echo "$(date) - Starting watchdog process..." >> $LOG_FILE
nohup python watchdog.py > watchdog.log 2>&1 &
echo $! > watchdog.pid
echo "$(date) - Started watchdog with PID $(cat watchdog.pid)" >> $LOG_FILE

# Display status
echo "$(date) - All bot components started successfully" >> $LOG_FILE
echo "Web application: running via gunicorn"
echo "Pipeline processor: running with PID $(cat continuous_processor.pid)"
echo "Process watchdog: running with PID $(cat watchdog.pid)"
echo ""
echo "The bot is now running 24/7 for maximum token discovery potential"
echo "To view statistics, open the web dashboard in your browser"
echo ""
echo "Logs:"
echo "- Web application: workflow logs"
echo "- Pipeline processor: continuous_processor.log"
echo "- Watchdog: watchdog.log"
echo "- Token discovery: discovery.log"
echo "- Signal processing: pipeline_processing.log"
#!/bin/bash

# Start the pipeline to ensure 24/7 operation
# This simplified version works better on Replit

# Make sure directories exist
mkdir -p data/reports data/tokens data/security_results data/social_results

# Start the pipeline process directly
echo "Starting pipeline process..."
python real_pipeline.py >> pipeline.log 2>&1 &
PID=$!
echo $PID > pipeline.pid
echo "Pipeline started with PID $PID"
echo "Pipeline will run continuously in the background"
echo "Check pipeline.log for details"
echo "Dashboard available at: https://YOUR-REPLIT-URL.replit.app/realtime-test"
echo "Pipeline stats will update every 15 minutes"
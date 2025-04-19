#!/bin/bash

# Start the 24/7 pipeline in the background
echo "Starting 24/7 pipeline process..."
nohup python run_24_7_pipeline.py > pipeline.log 2>&1 &
PIPELINE_PID=$!
echo "Pipeline started with PID $PIPELINE_PID"

# Start the watchdog in the background
echo "Starting pipeline watchdog..."
nohup python watchdog.py > watchdog.log 2>&1 &
WATCHDOG_PID=$!
echo "Watchdog started with PID $WATCHDOG_PID"

# Start the Flask web app
echo "Starting web dashboard..."
python main.py
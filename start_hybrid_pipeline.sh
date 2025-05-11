#!/bin/bash

# Start script for Hybrid Token Pipeline
# This script starts the hybrid pipeline in a separate process to test it
# alongside the existing pipeline

echo "Starting Hybrid Token Pipeline..."

# Create a log directory if it doesn't exist
mkdir -p logs

# Start the hybrid pipeline in the background, logging output to files
python hybrid_token_pipeline.py > logs/hybrid_pipeline.out 2> logs/hybrid_pipeline.err &

# Save the PID to allow for controlled shutdown
echo $! > hybrid_pipeline.pid

echo "Hybrid pipeline started with PID $(cat hybrid_pipeline.pid)"
echo "Logs are in logs/hybrid_pipeline.out and logs/hybrid_pipeline.err"
echo "To stop the pipeline: kill $(cat hybrid_pipeline.pid)"
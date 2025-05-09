#!/bin/bash
# Start the optimized pipeline and monitor it

echo "Starting optimized pipeline..."
echo "========================================"
echo "This script will start the optimized pipeline with all improvements:"
echo "1. Fixed SolScan API with robust error handling"
echo "2. Updated BirdEye API with working endpoints"
echo "3. Streaming Jupiter processor for memory efficiency"
echo "4. Token registry for deduplication"
echo "5. Proper resource management"
echo "========================================"

# Make sure the data directory exists
mkdir -p data

# Kill any existing pipeline processes
if [ -f optimized_pipeline.pid ]; then
  echo "Killing existing pipeline process..."
  PID=$(cat optimized_pipeline.pid)
  kill -9 $PID 2>/dev/null
  rm optimized_pipeline.pid
fi

# Start the optimized pipeline
echo "Starting optimized pipeline process..."
python optimized_continuous_pipeline.py > optimized_pipeline.log 2>&1 &
echo $! > optimized_pipeline.pid
echo "Pipeline started with PID $(cat optimized_pipeline.pid)"
echo "Logs available at optimized_pipeline.log"
echo "========================================"
echo "Use 'tail -f optimized_pipeline.log' to view logs"
echo "Use 'ps aux | grep optimized_continuous_pipeline' to check if running"
echo "========================================"

# Optional monitoring part
if [ "$1" == "--monitor" ]; then
  echo "Monitoring pipeline logs (Ctrl+C to exit)..."
  tail -f optimized_pipeline.log
fi
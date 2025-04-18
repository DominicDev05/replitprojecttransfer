#!/bin/bash

# This script runs the pipeline test in the background and regularly updates a summary file
echo "Starting pipeline test in background..."
python3 test_full_pipeline.py &
PID=$!
echo $PID > pipeline_test.pid
echo "Pipeline test started with PID: $PID"
echo "Check the full_pipeline_test.log file for detailed logs"
echo "A summary will be updated every 30 seconds in pipeline_summary.txt"

# Create a function to generate a summary of the pipeline test
generate_summary() {
  echo "=====================================" > pipeline_summary.txt
  echo "PIPELINE TEST SUMMARY" >> pipeline_summary.txt
  echo "=====================================" >> pipeline_summary.txt
  echo "Generated at: $(date)" >> pipeline_summary.txt
  echo "" >> pipeline_summary.txt
  
  # Add the first 5 lines of the log file
  echo "Test start:" >> pipeline_summary.txt
  head -n 5 full_pipeline_test.log >> pipeline_summary.txt
  echo "" >> pipeline_summary.txt
  
  # Add token discovery info
  echo "Token discovery:" >> pipeline_summary.txt
  grep "unique pairs found" full_pipeline_test.log | tail -n 1 >> pipeline_summary.txt
  echo "" >> pipeline_summary.txt
  
  # Add pipeline stage information
  echo "Pipeline stages:" >> pipeline_summary.txt
  grep "STEP" full_pipeline_test.log >> pipeline_summary.txt
  echo "" >> pipeline_summary.txt
  
  # Add metrics summary if available
  echo "Metrics summary:" >> pipeline_summary.txt
  grep -A 10 "PIPELINE METRICS SUMMARY" full_pipeline_test.log >> pipeline_summary.txt
  echo "" >> pipeline_summary.txt
  
  # Add signal information if available
  echo "Signals generated:" >> pipeline_summary.txt
  grep -A 2 "Signal " full_pipeline_test.log >> pipeline_summary.txt
  echo "" >> pipeline_summary.txt
  
  # Check if the process is still running
  if ps -p $PID > /dev/null; then
    echo "Status: Pipeline test is still running (PID: $PID)" >> pipeline_summary.txt
  else
    echo "Status: Pipeline test has completed" >> pipeline_summary.txt
    # Add completion info
    grep "COMPLETE" full_pipeline_test.log >> pipeline_summary.txt
  fi
}

# Generate summary every 30 seconds while the process is running
while ps -p $PID > /dev/null; do
  generate_summary
  echo "Updated summary file at $(date)"
  sleep 30
done

# Generate final summary
generate_summary
echo "Pipeline test has completed. Final summary generated."
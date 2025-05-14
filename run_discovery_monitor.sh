#!/bin/bash
# This script runs the discovery monitor repeatedly to ensure continuous token discovery

echo "Starting discovery monitor..."

# Run discovery monitor every 5 minutes
while true; do
  # Run the monitor
  python ensure_discovery_running.py
  
  # Wait 5 minutes
  sleep 300
done
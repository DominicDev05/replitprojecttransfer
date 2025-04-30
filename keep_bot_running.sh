#!/bin/bash

# Keep Bot Running Script
# This script ensures the bot stays running by restarting it if it crashes

echo "Starting bot monitoring at $(date)"

while true; do
  echo "Starting/restarting bot at $(date)"
  python bot_listener.py >> bot_output.log 2>> bot_error.log
  echo "Bot exited at $(date) with status $?, restarting in 10 seconds..."
  sleep 10
done

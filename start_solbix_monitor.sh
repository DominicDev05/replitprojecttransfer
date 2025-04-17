#!/bin/bash

# This script starts the Memecoin Signal Bot in 24/7 monitoring mode
# It will connect to the real Solbix channel and track token signals

echo "Starting Memecoin Signal Bot in 24/7 mode..."
echo "This will connect to the Solbix channel and monitor for signals"
echo "The bot will run continuously and restart automatically if any issues occur"
echo ""
echo "Press Ctrl+C to stop the bot"
echo ""

# Install required packages if needed
pip install python-dotenv telethon

# Start the monitoring process with the watchdog
python run_forever.py --mode real

# This script will keep running until you press Ctrl+C
#!/bin/bash
# Start Script for Solbix Monitoring Bot
# This script launches the Memecoin Signal Bot in 24/7 monitoring mode

echo "Starting Memecoin Signal Bot (Solbix Monitor)"
echo "============================================="
echo "The bot will run in the background and continue even if you close this terminal."
echo "Use 'python bot_control.py status' to check the bot status"
echo "Use 'python bot_control.py stop' to stop the bot"
echo

# Install required dependencies if not already installed
echo "Checking dependencies..."
pip install python-dotenv requests telethon asyncio

# Set execute permissions
chmod +x run_forever.py
chmod +x real_solbix_monitor.py
chmod +x bot_control.py

# Start the bot using the bot_control script
echo "Starting bot in real mode..."
python bot_control.py start --mode real

echo
echo "Bot started successfully!"
echo "Check 'bot_output.log' or 'solbix_monitor.log' for real-time logs"
echo
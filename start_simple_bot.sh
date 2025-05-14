#!/bin/bash

# Stop any existing discovery bot
pkill -f simple_dex_discovery.py || echo "No existing process found"

# Start the bot
echo "Starting simple token discovery bot..."
nohup python3 simple_dex_discovery.py > simple_dex.log 2>&1 &
BOT_PID=$!
echo "Bot started with PID: $BOT_PID"
echo $BOT_PID > simple_bot.pid

# Report status
echo "Discovery bot is now running with PID $BOT_PID"
echo "You can check logs with: tail -f simple_dex.log"
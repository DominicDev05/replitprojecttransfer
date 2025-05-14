#!/bin/bash

# Stop any existing discovery bot
pkill -f continuous_dex_discovery.py || echo "No existing process found"

# Start the bot
echo "Starting continuous token discovery bot..."
nohup python3 continuous_dex_discovery.py > continuous_dex.log 2>&1 &
BOT_PID=$!
echo "Bot started with PID: $BOT_PID"
echo $BOT_PID > bot.pid

# Wait a moment for logs to be generated
sleep 2
echo "Initial logs:"
tail -n 10 continuous_dex.log
echo ""
echo "Bot is now running. You can check logs anytime with: tail -f continuous_dex.log"
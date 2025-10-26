#!/bin/bash
# Start the trading bot in the background
cd "$(dirname "$0")"
nohup python -u start_bot.py > bot.log 2>&1 &
echo $! > bot.pid
echo "Trading bot started with PID: $(cat bot.pid)"
echo "Logs: tail -f bot.log"

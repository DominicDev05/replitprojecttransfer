#!/bin/bash
# Unified startup script - starts both Flask web app and trading bot

set -e  # Exit on error

echo "🚀 Starting all services..."

# Start Flask web app in background
echo "📱 Starting Flask web application..."
gunicorn --bind 0.0.0.0:5000 --reuse-port --reload main:app &
FLASK_PID=$!
echo "✅ Flask started (PID: $FLASK_PID)"

# Give Flask a moment to start
sleep 2

# Start trading bot in foreground (so logs are visible)
echo "🤖 Starting Solana memecoin trading bot..."
python start_bot.py

# If bot exits, kill Flask too
echo "⚠️ Bot stopped, shutting down Flask..."
kill $FLASK_PID 2>/dev/null || true

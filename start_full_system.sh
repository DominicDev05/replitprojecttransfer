#!/bin/bash
set -e

echo "=========================================="
echo "🚀 STARTING FULL 24/7 TRADING BOT SYSTEM"
echo "=========================================="

# Kill any existing processes to prevent duplicates
echo "🔧 Stopping existing processes..."
pkill -f "start_bot.py" || echo "  ✓ No existing bot found"
pkill -f "gunicorn.*main:app" || echo "  ✓ No existing Flask app found"

# Wait for processes to fully terminate
sleep 2

# Create logs directory if it doesn't exist
mkdir -p logs

echo ""
echo "=========================================="
echo "🗄️ INITIALIZING PRODUCTION DATABASE"
echo "=========================================="

# Initialize database tables (safe to run multiple times)
python3 init_production_db.py
DB_INIT_EXIT=$?

if [ $DB_INIT_EXIT -ne 0 ]; then
    echo "❌ DATABASE INITIALIZATION FAILED"
    echo "❌ Cannot start bot without database"
    exit 1
fi

echo "✅ Database initialization successful"
sleep 2

echo ""
echo "=========================================="
echo "📊 STARTING FLASK WEB DASHBOARD"
echo "=========================================="

# Start Flask web app in background
nohup gunicorn --bind 0.0.0.0:5000 --reuse-port --reload main:app > logs/flask_app.log 2>&1 &
FLASK_PID=$!
echo "✅ Flask app started with PID: $FLASK_PID"
echo $FLASK_PID > flask.pid

# Wait for Flask to initialize
sleep 3

echo ""
echo "=========================================="
echo "🤖 STARTING BOT DISCOVERY PIPELINE"
echo "=========================================="

# Start the discovery bot in background
nohup python3 start_bot.py > logs/discovery_bot.log 2>&1 &
BOT_PID=$!
echo "✅ Discovery bot started with PID: $BOT_PID"
echo $BOT_PID > bot.pid

# Wait for bot to initialize
sleep 5

echo ""
echo "=========================================="
echo "✅ SYSTEM STATUS"
echo "=========================================="

# Check if processes are running
if ps -p $FLASK_PID > /dev/null; then
    echo "✅ Flask App: RUNNING (PID: $FLASK_PID)"
else
    echo "❌ Flask App: FAILED TO START"
fi

if ps -p $BOT_PID > /dev/null; then
    echo "✅ Discovery Bot: RUNNING (PID: $BOT_PID)"
else
    echo "❌ Discovery Bot: FAILED TO START"
fi

echo ""
echo "📋 Log Files:"
echo "   Flask App: logs/flask_app.log"
echo "   Discovery Bot: logs/discovery_bot.log"
echo ""
echo "🔍 Quick Commands:"
echo "   Check Flask logs: tail -f logs/flask_app.log"
echo "   Check Bot logs: tail -f logs/discovery_bot.log"
echo "   Check processes: ps aux | grep -E '(start_bot|gunicorn)'"
echo ""
echo "=========================================="
echo "🎉 SYSTEM STARTED - RUNNING 24/7"
echo "=========================================="

# Keep the script running to prevent container exit
tail -f logs/discovery_bot.log

#!/bin/bash
# =============================================================================
# BOT FOREVER SCRIPT - External Watchdog for Auto-Restart
# =============================================================================
# This script runs OUTSIDE the Python process and will restart the bot
# if it crashes for any reason.
#
# Usage: ./run_bot_forever.sh
# To run in background: nohup ./run_bot_forever.sh > bot_watchdog.log 2>&1 &
# =============================================================================

LOG_FILE="bot_watchdog.log"
MAX_RESTARTS_PER_HOUR=10
RESTART_DELAY=5  # Seconds to wait before restart

# Track restarts
restart_count=0
hour_start=$(date +%s)

log_message() {
    echo "[$(date '+%Y-%m-%d %H:%M:%S')] $1" | tee -a "$LOG_FILE"
}

reset_hourly_counter() {
    current_time=$(date +%s)
    elapsed=$((current_time - hour_start))
    
    if [ $elapsed -ge 3600 ]; then
        log_message "📊 Hourly reset: $restart_count restarts in the last hour"
        restart_count=0
        hour_start=$current_time
    fi
}

log_message "🚀 Bot Forever Watchdog Starting..."
log_message "📍 Working directory: $(pwd)"

while true; do
    reset_hourly_counter
    
    # Check restart limit
    if [ $restart_count -ge $MAX_RESTARTS_PER_HOUR ]; then
        log_message "🚨 CRITICAL: $restart_count restarts in last hour - pausing for 10 minutes"
        sleep 600  # Wait 10 minutes before trying again
        restart_count=0
        hour_start=$(date +%s)
    fi
    
    log_message "🟢 Starting bot (restart #$restart_count)..."
    
    # Run the bot - this blocks until the bot exits
    python run_bot.py
    
    exit_code=$?
    log_message "⚠️ Bot exited with code: $exit_code"
    
    restart_count=$((restart_count + 1))
    
    log_message "⏳ Waiting $RESTART_DELAY seconds before restart..."
    sleep $RESTART_DELAY
    
    log_message "🔄 Auto-restarting bot..."
done

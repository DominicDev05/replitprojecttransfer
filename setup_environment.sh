#!/bin/bash

# Environment Setup Script
# This script sets up the environment variables required by the resilient system

# Usage: source setup_environment.sh

# API Keys
export BIRDEYE_API_KEY="${BIRDEYE_API_KEY:-}"
export SOLSCAN_API_KEY="${SOLSCAN_API_KEY:-}"
export HELIUS_API_KEY="${HELIUS_API_KEY:-}"

# Telegram Bot
export TELEGRAM_BOT_TOKEN="${TELEGRAM_BOT_TOKEN:-}"
export TELEGRAM_API_ID="${TELEGRAM_API_ID:-}"
export TELEGRAM_API_HASH="${TELEGRAM_API_HASH:-}"

# General Settings
export DISCORD_WEBHOOK_URL="${DISCORD_WEBHOOK_URL:-}"
export PYTHONUNBUFFERED=1

# Check for required API keys
missing_keys=()

if [ -z "$BIRDEYE_API_KEY" ]; then
    missing_keys+=("BIRDEYE_API_KEY")
fi

if [ -z "$SOLSCAN_API_KEY" ]; then
    missing_keys+=("SOLSCAN_API_KEY")
fi

if [ -z "$TELEGRAM_BOT_TOKEN" ]; then
    missing_keys+=("TELEGRAM_BOT_TOKEN")
fi

if [ ${#missing_keys[@]} -gt 0 ]; then
    echo "WARNING: Missing required API keys: ${missing_keys[*]}"
    echo "Please set these environment variables before starting the system."
else
    echo "Environment variables set successfully."
fi

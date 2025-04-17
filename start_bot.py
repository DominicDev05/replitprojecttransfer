"""
Start Bot

This script provides a simple way to start the Memecoin Signal Bot.
"""

import os
import sys
import logging
import argparse
import time
import subprocess
from bot_control import start_bot, stop_bot, is_bot_running

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot_start.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("bot_starter")

def print_banner():
    """Print bot banner"""
    print("""
╭──────────────────────────────────────────────────╮
│                                                  │
│   🚀 Memecoin Signal Bot - Solbix Monitor 🚀     │
│                                                  │
│   This bot monitors the Solbix channel for       │
│   signals and filters them based on your         │
│   optimized criteria:                            │
│                                                  │
│   • Market cap 70k-11m                          │
│   • 5-min volume 10k+                           │
│   • Top holder ≤35%                             │
│   • Risk level ≤2                               │
│   • Confidence score ≥70%                       │
│   • Social score ≥50                            │
│                                                  │
│   The bot will analyze each signal and only      │
│   send you the highest-quality opportunities.    │
│                                                  │
╰──────────────────────────────────────────────────╯
    """)

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Start the Memecoin Signal Bot')
    parser.add_argument('--mode', type=str, choices=['forever', 'listener', 'test'], 
                       default='listener', help='Bot mode')
    args = parser.parse_args()
    
    print_banner()
    
    # Check for required environment variables
    if not os.environ.get('TELEGRAM_BOT_TOKEN'):
        logger.error("TELEGRAM_BOT_TOKEN not set in environment")
        print("❌ Error: TELEGRAM_BOT_TOKEN not set in environment")
        print("Please set the environment variable and try again.")
        return False
    
    print(f"Starting in {args.mode} mode...")
    
    if args.mode == 'test':
        # Run test mode
        logger.info("Running in test mode...")
        subprocess.run([sys.executable, 'test_specific_token.py'])
        
    elif args.mode == 'listener':
        # Start the bot listener
        logger.info("Starting bot in listener mode...")
        
        # Check if bot is already running
        if is_bot_running():
            logger.warning("Bot is already running, stopping first...")
            stop_bot()
            time.sleep(1)
        
        # Start bot listener
        try:
            subprocess.run([sys.executable, 'bot_listener.py'])
        except KeyboardInterrupt:
            logger.info("Bot listener stopped by user")
        
    elif args.mode == 'forever':
        # Start the bot in 24/7 mode with auto-restart
        logger.info("Starting Solbix monitor in 24/7 mode with auto-restart...")
        start_bot(mode='real')
    
    return True

if __name__ == "__main__":
    main()
"""
Start Bot

This script starts the Memecoin Signal Bot to monitor Solbix signals.
"""

import os
import sys
import logging
import argparse
import asyncio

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

def start_monitor():
    """Start the Solbix monitor"""
    logger.info("Starting Solbix monitor...")
    try:
        # Test Telegram connection first
        logger.info("Testing Telegram connection...")
        import test_telegram_connection
        asyncio.run(test_telegram_connection.test_bot_messaging())
        
        # Start the real monitor
        logger.info("Starting real Solbix monitor...")
        import real_solbix_monitor
        real_solbix_monitor.main()
        
        return True
    except KeyboardInterrupt:
        logger.info("Monitoring stopped by user")
        return False
    except Exception as e:
        logger.error(f"Error starting monitor: {e}")
        return False

def start_24_7_monitor():
    """Start the Solbix monitor in 24/7 mode with auto-restart"""
    logger.info("Starting Solbix monitor in 24/7 mode with auto-restart...")
    try:
        # Run the monitor using run_forever.py
        import subprocess
        subprocess.run(["python", "run_forever.py", "--mode", "real"])
        return True
    except KeyboardInterrupt:
        logger.info("Startup cancelled by user")
        return False
    except Exception as e:
        logger.error(f"Error starting 24/7 monitor: {e}")
        return False

def main():
    """Main function"""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(description="Start the Memecoin Signal Bot")
    parser.add_argument("--mode", choices=["direct", "forever"], default="forever",
                      help="How to run the bot (direct=one-time, forever=24/7 with auto-restart)")
    args = parser.parse_args()
    
    # Print welcome message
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
    
    print(f"Starting in {args.mode} mode...\n")
    
    # Start the bot based on the selected mode
    if args.mode == "direct":
        if start_monitor():
            print("Successfully started Solbix monitor.")
        else:
            print("Failed to start Solbix monitor. Check logs for details.")
    else:
        if start_24_7_monitor():
            print("Successfully started Solbix monitor in 24/7 mode.")
        else:
            print("Failed to start Solbix monitor. Check logs for details.")

if __name__ == "__main__":
    main()
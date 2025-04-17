"""
Run Forever Script

This script runs the bot with automatic restart and crash handling.
It ensures 24/7 operation with exponential backoff for error recovery.
"""

import os
import sys
import time
import logging
import argparse
import subprocess
import random
import traceback

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("bot_supervisor.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("supervisor")

# Constants
MAX_RETRIES = 10000  # Effectively infinite
INITIAL_RETRY_DELAY = 5  # seconds
MAX_RETRY_DELAY = 300  # 5 minutes in seconds
RETRY_BACKOFF_FACTOR = 2  # Exponential backoff factor
JITTER_FACTOR = 0.1  # Random jitter to prevent synchronized retries

def run_bot_with_restart(mode="real"):
    """
    Run the bot with automatic restart on crashes
    
    Parameters:
    - mode: The mode to run in ('real', 'monitor', or 'analyze')
    """
    retry_count = 0
    retry_delay = INITIAL_RETRY_DELAY
    
    logger.info(f"Starting bot supervisor in {mode} mode")
    
    while retry_count < MAX_RETRIES:
        bot_process = None
        start_time = time.time()
        
        try:
            # Determine which script to run based on mode
            if mode == "real":
                script = "bot_listener.py"
            elif mode == "monitor":
                script = "webhook_monitor.py"
            elif mode == "analyze":
                script = "test_specific_token.py"
            else:
                logger.error(f"Invalid mode: {mode}")
                break
            
            # Start the bot process
            logger.info(f"Starting bot process (mode: {mode})")
            
            # Run the bot process
            bot_process = subprocess.Popen(
                [sys.executable, script],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                universal_newlines=True
            )
            
            # Monitor output in real-time using a separate thread
            def monitor_output():
                while bot_process.poll() is None:
                    # Read error output
                    error_line = bot_process.stderr.readline()
                    if error_line:
                        logger.error(f"Bot error: {error_line.strip()}")
                    
                    # Read standard output
                    output_line = bot_process.stdout.readline()
                    if output_line:
                        logger.info(f"Bot output: {output_line.strip()}")
                    
                    # Small sleep to prevent CPU hogging
                    time.sleep(0.1)
            
            # Start monitoring in a separate thread
            import threading
            monitor_thread = threading.Thread(target=monitor_output)
            monitor_thread.daemon = True
            monitor_thread.start()
            
            # Wait for completion
            exit_code = bot_process.wait()
            
            # Check runtime
            runtime = time.time() - start_time
            
            if exit_code == 0:
                # Process completed successfully
                logger.info(f"Bot process completed successfully after {runtime:.1f} seconds")
                if mode == "analyze":
                    # If in analyze mode, just run once and exit
                    logger.info("Analysis complete, exiting supervisor")
                    break
                
                # Reset retry parameters on successful completion
                retry_count = 0
                retry_delay = INITIAL_RETRY_DELAY
            else:
                # Process crashed or exited with error
                logger.error(f"Bot process exited with code {exit_code} after {runtime:.1f} seconds")
                
                if runtime < 5:
                    # If it crashed very quickly, increase retry delay more aggressively
                    logger.warning("Bot crashed too quickly, increasing retry delay")
                    retry_delay = min(retry_delay * RETRY_BACKOFF_FACTOR * 2, MAX_RETRY_DELAY)
                
                retry_count += 1
        
        except KeyboardInterrupt:
            logger.info("Bot supervisor stopped by user")
            
            # Clean up the bot process if it's still running
            if bot_process and bot_process.poll() is None:
                bot_process.terminate()
                logger.info("Bot process terminated")
            
            # Exit the supervisor
            break
            
        except Exception as e:
            logger.error(f"Error running bot process: {e}")
            logger.error(traceback.format_exc())
            retry_count += 1
        
        # Apply exponential backoff with jitter
        jitter = random.uniform(-JITTER_FACTOR, JITTER_FACTOR)
        adjusted_delay = retry_delay * (1 + jitter)
        
        logger.info(f"Restarting bot in {adjusted_delay:.1f} seconds (retry {retry_count}/{MAX_RETRIES})")
        time.sleep(adjusted_delay)
        
        # Increase delay for next retry using exponential backoff
        retry_delay = min(retry_delay * RETRY_BACKOFF_FACTOR, MAX_RETRY_DELAY)

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Run the Memecoin Signal Bot forever')
    parser.add_argument('--mode', type=str, choices=['real', 'monitor', 'analyze'], 
                       default='real', help='Bot mode')
    args = parser.parse_args()
    
    run_bot_with_restart(args.mode)

if __name__ == "__main__":
    main()
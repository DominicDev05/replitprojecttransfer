#!/usr/bin/env python3
"""
Daemon process to keep the trading bot running
"""
import subprocess
import time
import logging
import sys

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def run_bot():
    """Run the bot and keep it alive"""
    while True:
        try:
            logger.info("🚀 Starting trading bot...")
            process = subprocess.Popen(
                [sys.executable, "start_bot.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1
            )
            
            # Stream output
            with open('bot.log', 'a') as log_file:
                for line in process.stdout:
                    print(line, end='')
                    log_file.write(line)
                    log_file.flush()
            
            process.wait()
            logger.warning(f"⚠️ Bot exited with code {process.returncode}")
            time.sleep(5)  # Wait before restarting
            
        except KeyboardInterrupt:
            logger.info("🛑 Shutdown requested")
            if process:
                process.terminate()
            break
        except Exception as e:
            logger.error(f"❌ Error running bot: {e}")
            time.sleep(10)

if __name__ == "__main__":
    run_bot()

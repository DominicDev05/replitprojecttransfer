"""
Start Continuous Discovery

This script starts the continuous discovery daemon and 
keyword generation daemon as background processes.
"""

import os
import sys
import asyncio
import logging
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

from trending_keyword_generator import keyword_generation_daemon, generate_new_keywords
from continuous_token_discovery import discovery_daemon, get_stats

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("discovery_daemon.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("discovery_daemon")

# Create data directory
os.makedirs("logs", exist_ok=True)

async def run_daemons():
    """Run both daemons concurrently"""
    logger.info("Starting keyword generation and continuous discovery daemons")
    
    # Generate initial keywords
    logger.info("Generating initial keywords")
    initial_keywords = generate_new_keywords(50)
    logger.info(f"Generated {len(initial_keywords)} initial keywords")
    
    # Create tasks
    keyword_task = asyncio.create_task(keyword_generation_daemon())
    discovery_task = asyncio.create_task(discovery_daemon())
    
    # Run status report task
    async def report_status():
        while True:
            try:
                # Get stats
                stats = get_stats()
                
                logger.info(f"Discovery stats:")
                logger.info(f"  Total discovered: {stats.get('total_discovered', 0)}")
                logger.info(f"  Last hour: {stats.get('last_hour', 0)}")
                logger.info(f"  Last day: {stats.get('last_day', 0)}")
                
                if stats.get('keywords_used'):
                    logger.info(f"  Recent keywords: {', '.join(stats.get('keywords_used', [])[:5])}")
                
                last_run = stats.get('last_run', 0)
                if last_run > 0:
                    last_run_time = datetime.fromtimestamp(last_run).strftime('%Y-%m-%d %H:%M:%S')
                    logger.info(f"  Last run: {last_run_time}")
                    
            except Exception as e:
                logger.error(f"Error reporting status: {e}")
                
            # Sleep for 5 minutes
            await asyncio.sleep(300)
            
    status_task = asyncio.create_task(report_status())
    
    try:
        # Wait for tasks to complete (they should run indefinitely)
        await asyncio.gather(keyword_task, discovery_task, status_task)
    except asyncio.CancelledError:
        # Cancel tasks
        keyword_task.cancel()
        discovery_task.cancel()
        status_task.cancel()
        
        # Wait for tasks to complete cancellation
        try:
            await asyncio.gather(keyword_task, discovery_task, status_task, return_exceptions=True)
        except asyncio.CancelledError:
            pass
            
        logger.info("Daemons cancelled")
    except Exception as e:
        logger.error(f"Error running daemons: {e}")
        
        # Cancel tasks
        keyword_task.cancel()
        discovery_task.cancel()
        status_task.cancel()
        
        raise

def start_daemons():
    """Start daemons in a separate thread"""
    try:
        # Run asyncio event loop in a thread
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(asyncio.run, run_daemons())
            
            try:
                # Wait for future to complete (should run indefinitely)
                future.result()
            except KeyboardInterrupt:
                logger.info("Keyboard interrupt received, stopping daemons")
                future.cancel()
                
    except Exception as e:
        logger.error(f"Error running daemons: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start continuous discovery daemons")
    parser.add_argument("--daemon", action="store_true", help="Run as a daemon process")
    
    args = parser.parse_args()
    
    if args.daemon:
        logger.info("Starting as a daemon process")
        
        # Double fork to create a daemon
        try:
            pid = os.fork()
            if pid > 0:
                # Exit first parent
                sys.exit(0)
        except OSError as e:
            logger.error(f"First fork failed: {e}")
            sys.exit(1)
            
        # Decouple from parent environment
        os.chdir("/")
        os.setsid()
        os.umask(0)
        
        # Second fork
        try:
            pid = os.fork()
            if pid > 0:
                # Exit second parent
                sys.exit(0)
        except OSError as e:
            logger.error(f"Second fork failed: {e}")
            sys.exit(1)
            
        # Redirect standard file descriptors
        sys.stdout.flush()
        sys.stderr.flush()
        
        with open(os.devnull, "r") as f:
            os.dup2(f.fileno(), sys.stdin.fileno())
            
        with open("logs/daemon_stdout.log", "a+") as f:
            os.dup2(f.fileno(), sys.stdout.fileno())
            
        with open("logs/daemon_stderr.log", "a+") as f:
            os.dup2(f.fileno(), sys.stderr.fileno())
            
        # Write PID file
        with open("discovery_daemon.pid", "w") as f:
            f.write(str(os.getpid()))
            
        logger.info(f"Daemon started with PID {os.getpid()}")
        
        # Start daemons
        start_daemons()
    else:
        # Run in foreground
        logger.info("Starting in foreground")
        
        try:
            # Start daemons
            start_daemons()
        except KeyboardInterrupt:
            logger.info("Keyboard interrupt received, stopping daemons")
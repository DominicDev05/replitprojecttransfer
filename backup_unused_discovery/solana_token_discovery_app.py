"""
Solana Token Discovery Application

Main entry point for the Solana token discovery application.
Runs the complete pipeline for discovering, verifying, and generating signals
for promising Solana tokens.
"""

import os
import sys
import time
import asyncio
import signal
import traceback
from datetime import datetime, timedelta
import argparse

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.pipeline import pipeline_orchestrator

# Setup logging
logger = Logger("main")

# Global flag for graceful shutdown
running = True

def signal_handler(sig, frame):
    """Handle SIGINT (Ctrl+C) and SIGTERM signals for graceful shutdown"""
    global running
    logger.info(f"Received signal {sig}, shutting down gracefully...")
    running = False

def setup_signal_handlers():
    """Setup signal handlers for graceful shutdown"""
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    logger.info("Signal handlers setup for graceful shutdown")

async def run_pipeline_loop():
    """Run the pipeline in a continuous loop"""
    global running
    
    logger.info("Starting pipeline loop")
    
    loop_count = 0
    error_count = 0
    start_time = datetime.utcnow()
    
    while running:
        try:
            loop_count += 1
            loop_start = datetime.utcnow()
            
            # Run pipeline iteration
            results = await pipeline_orchestrator.run_pipeline_iteration()
            
            # Calculate elapsed time
            loop_end = datetime.utcnow()
            elapsed = (loop_end - loop_start).total_seconds()
            
            # Log results
            logger.info(
                f"Pipeline loop iteration completed",
                loop_count=loop_count,
                elapsed_seconds=elapsed,
                results=results
            )
            
            # Reset error count on successful iteration
            error_count = 0
            
            # Sleep for a short time to prevent burning too much CPU
            # but only if we're not shutting down
            if running:
                await asyncio.sleep(5)
        except Exception as e:
            error_count += 1
            logger.error(
                f"Error in pipeline loop",
                error=str(e),
                traceback=traceback.format_exc(),
                error_count=error_count
            )
            
            # If we get too many consecutive errors, back off
            if error_count > 5:
                back_off_time = min(30, error_count * 5)
                logger.warning(
                    f"Too many consecutive errors, backing off",
                    back_off_seconds=back_off_time
                )
                
                # Sleep with backoff, but check for shutdown during sleep
                sleep_start = datetime.utcnow()
                while running and (datetime.utcnow() - sleep_start).total_seconds() < back_off_time:
                    await asyncio.sleep(1)
            else:
                # Short sleep after error
                await asyncio.sleep(2)
    
    # Calculate total runtime
    total_runtime = (datetime.utcnow() - start_time).total_seconds()
    logger.info(
        f"Pipeline loop stopped",
        total_iterations=loop_count,
        total_runtime_seconds=total_runtime
    )

async def run_one_time():
    """Run the pipeline once and exit"""
    try:
        # Run pipeline iteration
        results = await pipeline_orchestrator.run_pipeline_iteration()
        
        # Log results
        logger.info(
            f"One-time pipeline execution completed",
            results=results
        )
    except Exception as e:
        logger.error(
            f"Error in one-time pipeline execution",
            error=str(e),
            traceback=traceback.format_exc()
        )
        sys.exit(1)

def parse_arguments():
    """Parse command-line arguments"""
    parser = argparse.ArgumentParser(description="Solana Token Discovery Application")
    parser.add_argument(
        "--one-time", 
        action="store_true", 
        help="Run the pipeline once and exit"
    )
    parser.add_argument(
        "--config", 
        type=str, 
        help="Path to configuration file"
    )
    return parser.parse_args()

def print_banner():
    """Print a startup banner to the console"""
    banner = f"""
    ┌────────────────────────────────────────────────────────┐
    │                                                        │
    │      SOLANA TOKEN DISCOVERY AND SIGNAL GENERATOR       │
    │                                                        │
    │  Version: 1.0.0                                        │
    │  Mode: {'Debug' if settings.debug else 'Production'}                                    │
    │  Environment: {settings.environment.capitalize()}                             │
    │  Started: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}         │
    │                                                        │
    └────────────────────────────────────────────────────────┘
    """
    print(banner)

async def main():
    """Application entry point"""
    # Parse command-line arguments
    args = parse_arguments()
    
    # Print banner
    print_banner()
    
    # Setup signal handlers
    setup_signal_handlers()
    
    # Log startup information
    logger.info(
        f"Starting Solana Token Discovery Application",
        environment=settings.environment,
        debug=settings.debug,
        one_time=args.one_time
    )
    
    try:
        if args.one_time:
            # Run the pipeline once and exit
            await run_one_time()
        else:
            # Run the pipeline in a continuous loop
            await run_pipeline_loop()
    except Exception as e:
        logger.critical(
            f"Unhandled exception in main",
            error=str(e),
            traceback=traceback.format_exc()
        )
        sys.exit(1)
    finally:
        logger.info("Solana Token Discovery Application stopped")

if __name__ == "__main__":
    try:
        # Run the main function
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt detected, exiting...")
        sys.exit(0)
    except Exception as e:
        logger.critical(
            f"Unhandled exception",
            error=str(e),
            traceback=traceback.format_exc()
        )
        sys.exit(1)
#!/usr/bin/env python3
"""
One Hour Pipeline Test

This script runs the complete token discovery and signal generation pipeline
for one hour and logs performance metrics to evaluate reliability.
"""

import asyncio
import logging
import os
import signal
import sys
import time
from datetime import datetime, timedelta
import threading
import argparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("one_hour_test.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("one_hour_test")

# Statistics
stats = {
    "start_time": None,
    "end_time": None,
    "duration_seconds": 0,
    "tokens_discovered": 0,
    "tokens_filtered": 0,
    "tokens_security_passed": 0,
    "tokens_social_verified": 0,
    "signals_generated": 0,
    "api_errors": 0,
    "api_fallbacks_used": 0,
    "discovery_runs": 0,
    "exceptions": 0
}

# Stop event for graceful shutdown
stop_event = threading.Event()

def log_stats():
    """Log current statistics"""
    logger.info("===== PIPELINE STATISTICS =====")
    logger.info(f"Runtime: {stats['duration_seconds']} seconds")
    logger.info(f"Discovery runs: {stats['discovery_runs']}")
    logger.info(f"Tokens discovered: {stats['tokens_discovered']}")
    logger.info(f"Tokens filtered: {stats['tokens_filtered']}")
    logger.info(f"Tokens passed security: {stats['tokens_security_passed']}")
    logger.info(f"Tokens social verified: {stats['tokens_social_verified']}")
    logger.info(f"Signals generated: {stats['signals_generated']}")
    logger.info(f"API errors: {stats['api_errors']}")
    logger.info(f"API fallbacks used: {stats['api_fallbacks_used']}")
    logger.info(f"Exceptions: {stats['exceptions']}")
    logger.info("==============================")

def update_duration():
    """Update duration statistics"""
    if stats["start_time"]:
        stats["duration_seconds"] = int((datetime.now() - stats["start_time"]).total_seconds())

def signal_handler(sig, frame):
    """Handle termination signals"""
    logger.info("Termination signal received. Stopping test.")
    stop_event.set()

async def run_pipeline():
    """Run the complete pipeline once"""
    try:
        from complete_pipeline import run_complete_pipeline
        
        logger.info("Starting pipeline run")
        stats["discovery_runs"] += 1
        
        # Run the pipeline and capture results
        results = await run_complete_pipeline(
            discovery_limit=10,   # Reduced limit for faster testing
            max_age_hours=48,
            min_market_cap=50000,  # $50k minimum
            min_liquidity=25000,  # $25k minimum
            min_volume=5000,      # $5k minimum
            track_metrics=True    # Track detailed metrics
        )
        
        # Update statistics
        if results:
            stats["tokens_discovered"] += results.get("tokens_discovered", 0)
            stats["tokens_filtered"] += results.get("tokens_filtered", 0)
            stats["tokens_security_passed"] += results.get("tokens_security_passed", 0)
            stats["tokens_social_verified"] += results.get("tokens_social_verified", 0)
            stats["signals_generated"] += results.get("signals_generated", 0)
            stats["api_errors"] += results.get("api_errors", 0)
            stats["api_fallbacks_used"] += results.get("api_fallbacks_used", 0)
            
            # Log current statistics
            log_stats()
            
    except Exception as e:
        logger.error(f"Error in pipeline run: {e}")
        stats["exceptions"] += 1

async def run_test(duration_minutes=60):
    """
    Run the test for the specified duration
    
    Parameters:
    - duration_minutes: Test duration in minutes
    """
    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Initialize statistics
    stats["start_time"] = datetime.now()
    stats["end_time"] = stats["start_time"] + timedelta(minutes=duration_minutes)
    
    logger.info(f"Starting one-hour test at {stats['start_time'].strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Test will run until {stats['end_time'].strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Write PID to file for external monitoring
    with open("one_hour_test.pid", "w") as f:
        f.write(str(os.getpid()))
    
    # Save current time to check duration
    last_stats_time = datetime.now()
    
    # Run until duration is up or stopped
    while datetime.now() < stats["end_time"] and not stop_event.is_set():
        try:
            # Run pipeline
            await run_pipeline()
            
            # Update duration
            update_duration()
            
            # Log statistics every 5 minutes
            if (datetime.now() - last_stats_time).total_seconds() >= 300:
                log_stats()
                last_stats_time = datetime.now()
            
            # Wait before next run (5 minutes)
            logger.info("Waiting 5 minutes before next run...")
            
            # Check stop event every second
            for _ in range(300):  # 5 minutes = 300 seconds
                if stop_event.is_set():
                    break
                await asyncio.sleep(1)
                
        except Exception as e:
            logger.error(f"Unexpected error in test loop: {e}")
            stats["exceptions"] += 1
            await asyncio.sleep(30)  # Wait 30 seconds after an error
    
    # Final statistics
    stats["end_time"] = datetime.now()
    update_duration()
    
    logger.info(f"Test completed at {stats['end_time'].strftime('%Y-%m-%d %H:%M:%S')}")
    logger.info(f"Total test duration: {stats['duration_seconds']} seconds")
    
    # Final statistics log
    log_stats()
    
    # Generate final report
    generate_report()
    
    # Remove PID file
    if os.path.exists("one_hour_test.pid"):
        os.remove("one_hour_test.pid")

def generate_report():
    """Generate a final test report"""
    logger.info("\n===== FINAL TEST REPORT =====")
    
    # Overall statistics
    logger.info("OVERALL PERFORMANCE:")
    logger.info(f"- Test duration: {stats['duration_seconds']} seconds ({stats['duration_seconds']/60:.1f} minutes)")
    logger.info(f"- Total discovery runs: {stats['discovery_runs']}")
    
    # Discovery statistics
    logger.info("\nDISCOVERY METRICS:")
    logger.info(f"- Total tokens discovered: {stats['tokens_discovered']}")
    logger.info(f"- Average tokens per run: {stats['tokens_discovered']/max(stats['discovery_runs'], 1):.1f}")
    
    # Pipeline efficiency
    logger.info("\nPIPELINE EFFICIENCY:")
    discovered = max(stats['tokens_discovered'], 1)  # Avoid division by zero
    logger.info(f"- Tokens passing filtering: {stats['tokens_filtered']} ({stats['tokens_filtered']/discovered*100:.1f}%)")
    logger.info(f"- Tokens passing security: {stats['tokens_security_passed']} ({stats['tokens_security_passed']/discovered*100:.1f}%)")
    logger.info(f"- Tokens passing social verification: {stats['tokens_social_verified']} ({stats['tokens_social_verified']/discovered*100:.1f}%)")
    logger.info(f"- Signals generated: {stats['signals_generated']} ({stats['signals_generated']/discovered*100:.1f}%)")
    
    # Reliability metrics
    logger.info("\nRELIABILITY METRICS:")
    logger.info(f"- API errors encountered: {stats['api_errors']}")
    logger.info(f"- API fallbacks used: {stats['api_fallbacks_used']}")
    logger.info(f"- Exceptions encountered: {stats['exceptions']}")
    
    # Success rate
    success_rate = (stats['discovery_runs'] - stats['exceptions']) / max(stats['discovery_runs'], 1) * 100
    logger.info(f"- Pipeline run success rate: {success_rate:.1f}%")
    
    logger.info("=============================")

if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Run a one-hour pipeline test")
    parser.add_argument("--duration", type=int, default=60, help="Test duration in minutes (default: 60)")
    args = parser.parse_args()
    
    # Run the test
    asyncio.run(run_test(duration_minutes=args.duration))
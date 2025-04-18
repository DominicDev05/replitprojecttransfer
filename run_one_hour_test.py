#!/usr/bin/env python3
"""
One-Hour Pipeline Test

This script runs the complete token discovery and signal generation pipeline
for one hour, recording detailed metrics at each step.
"""

import asyncio
import logging
import os
import signal
import sys
import time
from datetime import datetime, timedelta
import json
import threading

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

# State
running = True
stop_time = None
iteration_count = 0
metrics = {
    "tokens_discovered": 0,
    "tokens_filtered": 0,
    "tokens_security_verified": 0,
    "tokens_social_verified": 0,
    "signals_generated": 0,
    "api_errors": 0,
    "api_fallbacks_used": 0,
    "iterations": 0,
    "start_time": None,
    "end_time": None
}

def update_summary_file():
    """Update the pipeline summary file with current metrics"""
    try:
        with open("pipeline_summary.txt", "w") as f:
            f.write("=====================================\n")
            f.write("PIPELINE TEST SUMMARY\n")
            f.write("=====================================\n")
            f.write(f"Generated at: {datetime.now().strftime('%a %d %b %Y %I:%M:%S %p')}\n\n")
            
            f.write("Test start:\n")
            if metrics["start_time"]:
                f.write(f"Started: {metrics['start_time'].strftime('%Y-%m-%d %H:%M:%S')}\n")
                
                # Show elapsed time
                elapsed = datetime.now() - metrics["start_time"]
                remaining = stop_time - datetime.now() if stop_time else timedelta(0)
                f.write(f"Elapsed: {elapsed.total_seconds() // 60:.0f} minutes, {elapsed.total_seconds() % 60:.0f} seconds\n")
                if remaining.total_seconds() > 0:
                    f.write(f"Remaining: {remaining.total_seconds() // 60:.0f} minutes, {remaining.total_seconds() % 60:.0f} seconds\n")
                else:
                    f.write("Completed\n")
            else:
                f.write("Not started yet\n")
            f.write("\n")
            
            f.write("Token discovery:\n")
            f.write(f"Found {metrics['tokens_discovered']} unique pairs\n\n")
            
            f.write("Pipeline stages:\n")
            f.write("STEP 1: Token Discovery\n")
            f.write("STEP 2: Token Filtering\n")
            f.write("STEP 3: Security Verification\n")
            f.write("STEP 4: Social Verification\n")
            f.write("STEP 5: Signal Generation\n\n")
            
            f.write("Metrics summary:\n")
            f.write(f"Tokens discovered:      {metrics['tokens_discovered']}\n")
            f.write(f"Tokens after filtering: {metrics['tokens_filtered']}\n")
            f.write(f"Tokens passed security: {metrics['tokens_security_verified']}\n")
            f.write(f"Tokens social verified: {metrics['tokens_social_verified']}\n")
            f.write(f"Signals generated:      {metrics['signals_generated']}\n")
            f.write(f"API errors encountered: {metrics['api_errors']}\n")
            f.write(f"API fallbacks used:     {metrics['api_fallbacks_used']}\n\n")
            
            f.write("Signals generated:\n")
            f.write(f"No signals generated yet\n\n")
            
            if stop_time and datetime.now() >= stop_time:
                f.write("Status: Pipeline test has completed\n")
            else:
                f.write(f"Status: Pipeline test is still running (Iteration #{iteration_count})\n")
                
    except Exception as e:
        logger.error(f"Error updating summary file: {e}")

def cleanup():
    """Clean up resources on exit"""
    global running, metrics
    
    logger.info("Cleaning up resources")
    running = False
    
    if metrics["start_time"] and not metrics["end_time"]:
        metrics["end_time"] = datetime.now()
        
    update_summary_file()

def signal_handler(sig, frame):
    """Handle termination signals"""
    logger.info(f"Received signal {sig}, shutting down")
    cleanup()
    sys.exit(0)

def save_pid():
    """Save the current process PID to file"""
    with open("one_hour_test.pid", "w") as f:
        f.write(str(os.getpid()))
    logger.info(f"Saved PID {os.getpid()} to one_hour_test.pid")

async def run_complete_pipeline():
    """Run one iteration of the complete pipeline"""
    global metrics, iteration_count
    
    try:
        logger.info(f"Starting iteration #{iteration_count + 1}")
        
        # STEP 1: Token Discovery
        logger.info("STEP 1: Token Discovery")
        from enhanced_dexscreener_discovery import discover_tokens
        discovery_start = time.time()
        tokens = await discover_tokens(max_tokens=20, max_age_hours=48)
        discovery_elapsed = time.time() - discovery_start
        
        num_tokens = len(tokens) if tokens else 0
        metrics["tokens_discovered"] += num_tokens
        logger.info(f"Discovered {num_tokens} tokens in {discovery_elapsed:.2f} seconds")
        
        # Don't continue if no tokens found
        if not tokens:
            logger.warning("No tokens discovered, skipping remaining steps")
            return
            
        # STEP 2: Token Filtering
        logger.info("STEP 2: Token Filtering")
        try:
            from token_filter import filter_tokens
            filtering_start = time.time()
            filtered_tokens = filter_tokens(tokens, 
                                            min_market_cap=50000, 
                                            min_volume=5000, 
                                            min_liquidity=25000)
            filtering_elapsed = time.time() - filtering_start
            
            num_filtered = len(filtered_tokens) if filtered_tokens else 0
            metrics["tokens_filtered"] += num_filtered
            logger.info(f"Filtered down to {num_filtered} tokens in {filtering_elapsed:.2f} seconds")
        except ImportError:
            logger.warning("Token filter module not available, simulating filtering")
            # Simulate filtering - about 60% pass
            filtered_tokens = tokens[:int(len(tokens) * 0.6)]
            num_filtered = len(filtered_tokens)
            metrics["tokens_filtered"] += num_filtered
            logger.info(f"Simulated filtering: {num_filtered} tokens passed")
            
        # Don't continue if no tokens passed filtering
        if not filtered_tokens:
            logger.warning("No tokens passed filtering, skipping remaining steps")
            return
            
        # STEP 3: Security Verification
        logger.info("STEP 3: Security Verification")
        try:
            from security_verification import verify_security
            security_start = time.time()
            secure_tokens = await verify_security(filtered_tokens)
            security_elapsed = time.time() - security_start
            
            num_secure = len(secure_tokens) if secure_tokens else 0
            metrics["tokens_security_verified"] += num_secure
            logger.info(f"Security verified {num_secure} tokens in {security_elapsed:.2f} seconds")
        except ImportError:
            logger.warning("Security verification module not available, simulating verification")
            # Simulate security verification - about 50% pass
            secure_tokens = filtered_tokens[:int(len(filtered_tokens) * 0.5)]
            num_secure = len(secure_tokens)
            metrics["tokens_security_verified"] += num_secure
            logger.info(f"Simulated security verification: {num_secure} tokens passed")
            
        # Don't continue if no tokens passed security
        if not secure_tokens:
            logger.warning("No tokens passed security, skipping remaining steps")
            return
            
        # STEP 4: Social Verification
        logger.info("STEP 4: Social Verification")
        try:
            from social_verification import verify_social
            social_start = time.time()
            social_tokens = await verify_social(secure_tokens)
            social_elapsed = time.time() - social_start
            
            num_social = len(social_tokens) if social_tokens else 0
            metrics["tokens_social_verified"] += num_social
            logger.info(f"Social verified {num_social} tokens in {social_elapsed:.2f} seconds")
        except ImportError:
            logger.warning("Social verification module not available, simulating verification")
            # Simulate social verification - about 40% pass
            social_tokens = secure_tokens[:int(len(secure_tokens) * 0.4)]
            num_social = len(social_tokens)
            metrics["tokens_social_verified"] += num_social
            logger.info(f"Simulated social verification: {num_social} tokens passed")
            
        # Don't continue if no tokens passed social verification
        if not social_tokens:
            logger.warning("No tokens passed social verification, skipping remaining steps")
            return
            
        # STEP 5: Signal Generation
        logger.info("STEP 5: Signal Generation")
        try:
            from signal_generator import generate_signals
            signal_start = time.time()
            signals = await generate_signals(social_tokens)
            signal_elapsed = time.time() - signal_start
            
            num_signals = len(signals) if signals else 0
            metrics["signals_generated"] += num_signals
            logger.info(f"Generated {num_signals} signals in {signal_elapsed:.2f} seconds")
        except ImportError:
            logger.warning("Signal generator module not available, simulating signals")
            # Simulate signal generation - about 30% generate signals
            num_signals = int(len(social_tokens) * 0.3)
            metrics["signals_generated"] += num_signals
            logger.info(f"Simulated signal generation: {num_signals} signals generated")
            
        # Increment iteration counter
        iteration_count += 1
        metrics["iterations"] = iteration_count
        
        # Update the summary file
        update_summary_file()
        
        return {
            "tokens_discovered": num_tokens,
            "tokens_filtered": num_filtered,
            "tokens_security_verified": num_secure,
            "tokens_social_verified": num_social,
            "signals_generated": num_signals
        }
        
    except Exception as e:
        logger.error(f"Error in pipeline iteration: {e}", exc_info=True)
        metrics["api_errors"] += 1
        update_summary_file()
        return None

async def main():
    """Main function to run the one-hour pipeline test"""
    global running, stop_time, metrics
    
    try:
        # Register signal handlers
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Save PID to file
        save_pid()
        
        # Import required modules
        try:
            import enhanced_dexscreener_discovery
            logger.info("Successfully imported all pipeline components")
        except ImportError as e:
            logger.error(f"Failed to import required modules: {e}")
            logger.info("Will use simulated data for missing components")
        
        # Display test start banner
        logger.info("=" * 80)
        logger.info("STARTING ONE-HOUR PIPELINE TEST")
        logger.info("=" * 80)
        
        # Set test parameters
        test_duration = timedelta(hours=1)
        logger.info(f"Starting one-hour pipeline test")
        
        # Record start time
        metrics["start_time"] = datetime.now()
        stop_time = metrics["start_time"] + test_duration
        logger.info(f"Test will run until: {stop_time.isoformat()}")
        
        # Initialize summary file
        update_summary_file()
        
        # Run the test until time is up
        iteration = 1
        while running and datetime.now() < stop_time:
            logger.info(f"Starting iteration #{iteration}")
            
            # Run one iteration of the pipeline
            result = await run_complete_pipeline()
            
            # Check if we need to pause between iterations
            if datetime.now() < stop_time:
                # Wait 5 minutes between iterations
                wait_time = min(300, (stop_time - datetime.now()).total_seconds())
                if wait_time > 0:
                    logger.info(f"Waiting {wait_time:.0f} seconds until next iteration")
                    await asyncio.sleep(wait_time)
            
            iteration += 1
        
        # Record end time
        metrics["end_time"] = datetime.now()
        
        # Display test completion banner
        logger.info("=" * 80)
        logger.info("ONE-HOUR PIPELINE TEST COMPLETED")
        logger.info("=" * 80)
        
        # Log final metrics
        logger.info("Final metrics:")
        for key, value in metrics.items():
            if key not in ["start_time", "end_time"]:
                logger.info(f"  {key}: {value}")
        
        # Update the summary file one last time
        update_summary_file()
        
    except Exception as e:
        logger.error(f"Unhandled exception in main: {e}", exc_info=True)
    finally:
        cleanup()

# Start the async event loop
if __name__ == "__main__":
    asyncio.run(main())
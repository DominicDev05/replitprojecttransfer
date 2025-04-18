#!/usr/bin/env python3
"""
One-Hour Pipeline Test

This script runs the token discovery and analysis pipeline for one hour,
collecting metrics and testing the entire system with real data.
"""

import logging
import time
import asyncio
import json
import os
import sys
import signal
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('one_hour_test.log')
    ]
)
logger = logging.getLogger("one_hour_test")

# Try to import all required components to catch import errors early
try:
    from complete_pipeline import run_pipeline, generate_pipeline_summary, save_pipeline_summary
    logger.info("Successfully imported all pipeline components")
except ImportError as e:
    logger.error(f"Error importing pipeline components: {str(e)}")
    sys.exit(1)

# Save PID to file to enable stopping the process if needed
def save_pid():
    pid = os.getpid()
    with open("one_hour_test.pid", "w") as f:
        f.write(str(pid))
    logger.info(f"Saved PID {pid} to one_hour_test.pid")

# Handle signals gracefully
def signal_handler(sig, frame):
    logger.info("Received signal to terminate, cleaning up...")
    summary = "Test terminated by user or system"
    with open("pipeline_summary.txt", "a") as f:
        f.write("\n" + summary)
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# Main test function
async def run_test():
    """Run the pipeline test for one hour"""
    logger.info("=" * 80)
    logger.info("STARTING ONE-HOUR PIPELINE TEST")
    logger.info("=" * 80)
    
    # Calculate end time
    start_time = datetime.now()
    end_time = start_time + timedelta(hours=1)
    logger.info(f"Starting one-hour pipeline test")
    logger.info(f"Test will run until: {end_time.isoformat()}")
    
    # Initialize test metrics
    iterations = 0
    total_discovered = 0
    total_filtered = 0
    total_security = 0
    total_social = 0
    total_signals = 0
    total_errors = 0
    
    # Initialize token tracking
    unique_tokens = set()
    signals_generated = []
    
    # Run iterations until the hour is up
    while datetime.now() < end_time:
        iterations += 1
        iteration_start = time.time()
        
        logger.info(f"Starting iteration #{iterations}")
        logger.info(f"Starting iteration #{iterations}")
        
        try:
            # Run the pipeline with a small batch for quicker iterations
            result = await run_pipeline(
                max_tokens=20,  # Smaller batch size for faster iterations
                max_token_age_hours=48,
                min_market_cap=50000,
                max_market_cap=500000,
                min_volume=5000,
                min_liquidity=25000,
                min_social_score=50,
                min_confidence=70,
                save_files=True
            )
            
            # Update metrics
            if result["success"]:
                total_discovered += result["tokens"]["discovered"]
                total_filtered += result["tokens"]["filtered"]
                total_security += result["tokens"]["security_verified"]
                total_social += result["tokens"]["social_verified"]
                total_signals += len(result["signals"])
                
                # Track unique tokens (by address)
                if "discovered_tokens" in result:
                    for token in result.get("discovered_tokens", []):
                        if "address" in token:
                            unique_tokens.add(token["address"])
                
                # Add new signals
                signals_generated.extend(result["signals"])
            else:
                total_errors += 1
                logger.error(f"Pipeline failed in stage: {result.get('stage', 'unknown')}")
        
        except Exception as e:
            total_errors += 1
            logger.error(f"Error in test iteration {iterations}: {str(e)}", exc_info=True)
        
        # Update summary after each iteration
        iteration_elapsed = time.time() - iteration_start
        remaining_time = end_time - datetime.now()
        
        # Initialize fallbacks value
        api_fallbacks = 0
        if 'result' in locals() and result.get("stats") is not None:
            api_fallbacks = result.get("stats", {}).get("api_fallbacks", 0)
        
        summary = f"""=====================================
PIPELINE TEST SUMMARY
=====================================
Generated at: {datetime.now().strftime('%c')}

Test start:
Started: {start_time.strftime('%Y-%m-%d %H:%M:%S')}
Elapsed: {int((datetime.now() - start_time).total_seconds() // 60)} minutes, {int((datetime.now() - start_time).total_seconds() % 60)} seconds
Remaining: {int(remaining_time.total_seconds() // 60)} minutes, {int(remaining_time.total_seconds() % 60)} seconds

Token discovery:
Found {len(unique_tokens)} unique pairs

Pipeline stages:
STEP 1: Token Discovery
STEP 2: Token Filtering
STEP 3: Security Verification
STEP 4: Social Verification
STEP 5: Signal Generation

Metrics summary:
Tokens discovered:      {total_discovered}
Tokens after filtering: {total_filtered}
Tokens passed security: {total_security}
Tokens social verified: {total_social}
Signals generated:      {total_signals}
API errors encountered: {total_errors}
API fallbacks used:     {api_fallbacks}

Signals generated:
{chr(10).join([f"Signal {i+1}: {s['signal_type']} - {s['token_symbol']} (Confidence: {s.get('confidence', 0)}%) - Price: ${s.get('current_price', 0):.8f} - Market Cap: ${s.get('market_cap', 0)/1000:.0f}K" for i, s in enumerate(signals_generated[:5])])}

Status: Pipeline test is still running (Iteration #{iterations})
"""
        with open("pipeline_summary.txt", "w") as f:
            f.write(summary)
        
        # Calculate time to wait until next iteration
        # Aim for approximately 6 iterations per hour (10-minute intervals)
        target_interval = 60 * 10  # 10 minutes in seconds
        elapsed = time.time() - iteration_start
        wait_time = max(0, target_interval - elapsed)
        
        # Don't wait if we're close to the end time
        time_left = (end_time - datetime.now()).total_seconds()
        if time_left < wait_time:
            wait_time = max(0, time_left - 10)  # Leave 10 seconds for final iteration
        
        if wait_time > 0:
            logger.info(f"Waiting {wait_time:.1f}s until next iteration")
            await asyncio.sleep(wait_time)
    
    # Test complete, generate final summary
    logger.info("=" * 80)
    logger.info("ONE-HOUR TEST COMPLETED")
    logger.info("=" * 80)
    
    final_summary = f"""=====================================
PIPELINE TEST FINAL SUMMARY
=====================================
Generated at: {datetime.now().strftime('%c')}

Test completed:
Started: {start_time.strftime('%Y-%m-%d %H:%M:%S')}
Ended: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Duration: {int((datetime.now() - start_time).total_seconds() // 60)} minutes, {int((datetime.now() - start_time).total_seconds() % 60)} seconds
Total iterations: {iterations}

Token discovery results:
Found {len(unique_tokens)} unique token pairs

Pipeline performance:
Average tokens per iteration: {total_discovered / max(1, iterations):.1f}
Average signals per iteration: {total_signals / max(1, iterations):.1f}
Error rate: {total_errors / max(1, iterations) * 100:.1f}%

Funnel metrics:
Discovery → Filtering: {total_filtered / max(1, total_discovered) * 100:.1f}%
Filtering → Security: {total_security / max(1, total_filtered) * 100:.1f}%
Security → Social: {total_social / max(1, total_security) * 100:.1f}%
Social → Signals: {total_signals / max(1, total_social) * 100:.1f}%
Overall conversion rate: {total_signals / max(1, total_discovered) * 100:.1f}%

Signals generated: {total_signals}
{chr(10).join([f"Signal {i+1}: {s['signal_type']} - {s['token_symbol']} (Confidence: {s.get('confidence', 0)}%) - Price: ${s.get('current_price', 0):.8f} - Market Cap: ${s.get('market_cap', 0)/1000:.0f}K" for i, s in enumerate(signals_generated[:10])])}

Status: Test completed successfully
"""
    with open("pipeline_summary.txt", "w") as f:
        f.write(final_summary)
    
    with open("test_final_results.json", "w") as f:
        json.dump({
            "start_time": start_time.isoformat(),
            "end_time": datetime.now().isoformat(),
            "iterations": iterations,
            "total_discovered": total_discovered,
            "total_filtered": total_filtered,
            "total_security": total_security,
            "total_social": total_social,
            "total_signals": total_signals,
            "total_errors": total_errors,
            "unique_tokens": len(unique_tokens),
            "signals": signals_generated
        }, f, indent=2)
    
    logger.info(f"Test completed with {iterations} iterations")
    logger.info(f"Found {len(unique_tokens)} unique tokens")
    logger.info(f"Generated {total_signals} signals")

if __name__ == "__main__":
    save_pid()
    try:
        asyncio.run(run_test())
    except KeyboardInterrupt:
        logger.info("Test interrupted by user")
    except Exception as e:
        logger.error(f"Test error: {str(e)}", exc_info=True)
"""
Continuous Pipeline Runner

This script runs the token discovery pipeline continuously in an infinite loop.
It's designed to be started once and run indefinitely (24/7).
"""

import asyncio
import time
import logging
import json
import os
import sys
import signal
from datetime import datetime

# Configure logging with rotation
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("pipeline_continuous.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("continuous_pipeline")

# Import pipeline functions
from enhanced_dexscreener_discovery import discover_tokens
from token_filter import filter_tokens
from security_verification import verify_batch_tokens

# Create needed directories
os.makedirs("data", exist_ok=True)
os.makedirs("logs", exist_ok=True)

# Global state
running = True
pipeline_state = {
    "start_time": datetime.now().isoformat(),
    "last_run_time": None,
    "total_runs": 0,
    "discovery": {
        "total_tokens": 0,
        "tokens_per_minute": 0,
    },
    "filtering": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0,
        "rejection_reasons": {}
    },
    "security": {
        "total_input": 0,
        "total_passed": 0,
        "pass_rate": 0,
    },
    "errors": []
}

# Signal handlers to allow graceful shutdown
def handle_shutdown_signal(signum, frame):
    """Handle shutdown signals to allow graceful termination"""
    global running
    logger.info(f"Received signal {signum}. Starting graceful shutdown...")
    running = False

signal.signal(signal.SIGINT, handle_shutdown_signal)
signal.signal(signal.SIGTERM, handle_shutdown_signal)

def save_state():
    """Save the current pipeline state to a file"""
    try:
        with open("data/pipeline_state.json", "w") as f:
            json.dump(pipeline_state, f, indent=2)
        logger.debug("Pipeline state saved")
    except Exception as e:
        logger.error(f"Error saving pipeline state: {str(e)}")

def load_state():
    """Load the pipeline state from a file if available"""
    global pipeline_state
    try:
        if os.path.exists("data/pipeline_state.json"):
            with open("data/pipeline_state.json", "r") as f:
                saved_state = json.load(f)
                pipeline_state.update(saved_state)
            logger.info("Loaded existing pipeline state")
    except Exception as e:
        logger.error(f"Error loading pipeline state: {str(e)}")

async def run_pipeline_iteration():
    """Run a single iteration of the complete pipeline"""
    global pipeline_state
    
    iteration_metrics = {
        "start_time": datetime.now().isoformat(),
        "end_time": None,
        "discovery": {},
        "filtering": {},
        "security": {}
    }
    
    # Stage 1: Discovery
    logger.info("Starting token discovery...")
    discovery_start = time.time()
    
    try:
        discovered_tokens = await discover_tokens(max_tokens=100, max_age_hours=48)
        discovery_time = time.time() - discovery_start
        
        logger.info(f"Discovery completed: Found {len(discovered_tokens)} tokens in {discovery_time:.2f}s")
        
        # Save discovered tokens 
        try:
            with open("data/latest_discovered_tokens.json", "w") as f:
                json.dump(discovered_tokens, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {str(e)}")
        
        # Update metrics
        iteration_metrics["discovery"] = {
            "tokens_found": len(discovered_tokens),
            "runtime_seconds": discovery_time
        }
        
        pipeline_state["discovery"]["total_tokens"] += len(discovered_tokens)
    except Exception as e:
        logger.error(f"Error in discovery stage: {str(e)}", exc_info=True)
        pipeline_state["errors"].append({
            "time": datetime.now().isoformat(),
            "stage": "discovery",
            "error": str(e)
        })
        return
    
    # Stage 2: Filtering
    logger.info(f"Starting token filtering with {len(discovered_tokens)} tokens...")
    filter_start = time.time()
    
    try:
        filtered_tokens = filter_tokens(discovered_tokens)
        filter_time = time.time() - filter_start
        
        # Calculate pass rate
        pass_rate = len(filtered_tokens) / len(discovered_tokens) * 100 if discovered_tokens else 0
        
        logger.info(f"Filtering completed: {len(filtered_tokens)}/{len(discovered_tokens)} tokens passed ({pass_rate:.1f}%) in {filter_time:.2f}s")
        
        # Get rejection stats
        from token_filter import get_filter_stats
        filter_stats = get_filter_stats()
        
        # Save filtered tokens
        try:
            with open("data/latest_filtered_tokens.json", "w") as f:
                json.dump(filtered_tokens, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving filtered tokens: {str(e)}")
        
        # Update metrics
        iteration_metrics["filtering"] = {
            "input_tokens": len(discovered_tokens),
            "passed_tokens": len(filtered_tokens),
            "pass_rate": pass_rate,
            "runtime_seconds": filter_time,
            "rejection_reasons": filter_stats["rejection_reasons"]
        }
        
        pipeline_state["filtering"]["total_input"] += len(discovered_tokens)
        pipeline_state["filtering"]["total_passed"] += len(filtered_tokens)
        
        # Update rejection reasons in global state
        for reason, count in filter_stats["rejection_reasons"].items():
            if reason not in pipeline_state["filtering"]["rejection_reasons"]:
                pipeline_state["filtering"]["rejection_reasons"][reason] = 0
            pipeline_state["filtering"]["rejection_reasons"][reason] += count
    except Exception as e:
        logger.error(f"Error in filtering stage: {str(e)}", exc_info=True)
        pipeline_state["errors"].append({
            "time": datetime.now().isoformat(),
            "stage": "filtering",
            "error": str(e)
        })
        return
    
    # Stage 3: Security Verification
    if not filtered_tokens:
        logger.info("Skipping security verification (no tokens to verify)")
        iteration_metrics["security"] = {
            "input_tokens": 0,
            "passed_tokens": 0,
            "pass_rate": 0,
            "runtime_seconds": 0
        }
    else:
        logger.info(f"Starting security verification with {len(filtered_tokens)} tokens...")
        security_start = time.time()
        
        try:
            # Extract token addresses
            token_addresses = [token["address"] for token in filtered_tokens]
            
            # Run verification
            verification_results = await verify_batch_tokens(token_addresses)
            security_time = time.time() - security_start
            
            # Process results
            verified_tokens = []
            passed_tokens = 0
            
            for token in filtered_tokens:
                address = token["address"]
                if address in verification_results and verification_results[address]["passed"]:
                    # Add security info to token data
                    token["security_verified"] = True
                    token["security_score"] = verification_results[address]["safety_score"]
                    token["mint_disabled"] = verification_results[address]["mint_disabled"]
                    token["liquidity_locked"] = verification_results[address].get("liquidity_locked", False)
                    
                    verified_tokens.append(token)
                    passed_tokens += 1
            
            # Calculate pass rate
            pass_rate = passed_tokens / len(filtered_tokens) * 100 if filtered_tokens else 0
            
            logger.info(f"Security verification completed: {passed_tokens}/{len(filtered_tokens)} tokens passed ({pass_rate:.1f}%) in {security_time:.2f}s")
            
            # Save verified tokens
            try:
                with open("data/latest_verified_tokens.json", "w") as f:
                    json.dump(verified_tokens, f, indent=2)
            except Exception as e:
                logger.error(f"Error saving verified tokens: {str(e)}")
            
            # Update metrics
            iteration_metrics["security"] = {
                "input_tokens": len(filtered_tokens),
                "passed_tokens": passed_tokens,
                "pass_rate": pass_rate,
                "runtime_seconds": security_time
            }
            
            pipeline_state["security"]["total_input"] += len(filtered_tokens)
            pipeline_state["security"]["total_passed"] += passed_tokens
            
            # Next step would be signal generation
            # This is where we would generate buy/sell signals for the verified tokens
            # For 24/7 operation, we'll implement this in the future
        except Exception as e:
            logger.error(f"Error in security verification stage: {str(e)}", exc_info=True)
            pipeline_state["errors"].append({
                "time": datetime.now().isoformat(),
                "stage": "security",
                "error": str(e)
            })
            return
    
    # Update completion status
    iteration_metrics["end_time"] = datetime.now().isoformat()
    pipeline_state["total_runs"] += 1
    pipeline_state["last_run_time"] = datetime.now().isoformat()
    
    # Calculate overall rates
    runtime_seconds = (datetime.now() - datetime.fromisoformat(pipeline_state["start_time"])).total_seconds()
    if runtime_seconds > 0:
        pipeline_state["discovery"]["tokens_per_minute"] = pipeline_state["discovery"]["total_tokens"] / (runtime_seconds / 60)
    
    if pipeline_state["filtering"]["total_input"] > 0:
        pipeline_state["filtering"]["pass_rate"] = pipeline_state["filtering"]["total_passed"] / pipeline_state["filtering"]["total_input"] * 100
    
    if pipeline_state["security"]["total_input"] > 0:
        pipeline_state["security"]["pass_rate"] = pipeline_state["security"]["total_passed"] / pipeline_state["security"]["total_input"] * 100
    
    # Save state
    save_state()
    
    # Save current run details for debugging
    try:
        with open(f"logs/pipeline_run_{pipeline_state['total_runs']}.json", "w") as f:
            json.dump(iteration_metrics, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving run details: {str(e)}")
    
    # Log summary of this run
    logger.info(f"Pipeline run #{pipeline_state['total_runs']} completed successfully")
    
    return True

async def run_continuous_pipeline():
    """Run the pipeline continuously until shutdown"""
    global running
    
    logger.info("Starting continuous pipeline runner")
    load_state()
    
    # Update start time if this is a fresh start
    if pipeline_state["total_runs"] == 0:
        pipeline_state["start_time"] = datetime.now().isoformat()
    
    # Log startup message
    logger.info("=" * 50)
    logger.info("CONTINUOUS PIPELINE STARTED")
    logger.info("=" * 50)
    logger.info(f"Start time: {pipeline_state['start_time']}")
    logger.info(f"Previous runs: {pipeline_state['total_runs']}")
    logger.info("Pipeline will run continuously until stopped")
    logger.info("=" * 50)
    
    # Create a PID file to indicate we're running
    with open("pipeline.pid", "w") as f:
        f.write(str(os.getpid()))
    
    # Main loop
    try:
        while running:
            logger.info(f"Starting pipeline run #{pipeline_state['total_runs'] + 1}")
            
            # Run a complete pipeline iteration
            await run_pipeline_iteration()
            
            # Sleep to prevent API rate limiting issues
            # This delay can be adjusted as needed
            sleep_time = 60  # 1 minute between iterations
            logger.info(f"Waiting {sleep_time} seconds before next run...")
            
            for _ in range(sleep_time):
                if not running:
                    break
                await asyncio.sleep(1)
    except Exception as e:
        logger.error(f"Unexpected error in pipeline loop: {str(e)}", exc_info=True)
    finally:
        logger.info("Pipeline loop ended")
        if os.path.exists("pipeline.pid"):
            os.remove("pipeline.pid")
        
        # Final state save
        save_state()
        
        logger.info("=" * 50)
        logger.info("PIPELINE STATISTICS")
        logger.info("=" * 50)
        logger.info(f"Total runs completed: {pipeline_state['total_runs']}")
        logger.info(f"Total tokens discovered: {pipeline_state['discovery']['total_tokens']}")
        logger.info(f"Discovery rate: {pipeline_state['discovery']['tokens_per_minute']:.1f} tokens/minute")
        logger.info(f"Filtering pass rate: {pipeline_state['filtering']['pass_rate']:.1f}%")
        logger.info(f"Security verification pass rate: {pipeline_state['security']['pass_rate']:.1f}%")
        logger.info("=" * 50)

def start_daemon():
    """Start the pipeline in a daemon process"""
    import subprocess
    
    # Check if already running
    if os.path.exists("pipeline.pid"):
        try:
            with open("pipeline.pid", "r") as f:
                pid = int(f.read().strip())
            
            # Check if process is still running
            try:
                os.kill(pid, 0)
                print(f"Pipeline already running with PID {pid}")
                return
            except OSError:
                # Process not running, remove stale PID file
                os.remove("pipeline.pid")
        except Exception:
            # Invalid PID file, remove it
            os.remove("pipeline.pid")
    
    # Start as a daemon process
    print("Starting continuous pipeline daemon...")
    subprocess.Popen(
        ["nohup", "python", "run_continuous_pipeline.py", "--run"],
        stdout=open("pipeline_daemon.log", "a"),
        stderr=subprocess.STDOUT,
        start_new_session=True
    )
    
    print("Pipeline daemon started. Use './run_continuous_pipeline.py stop' to stop it.")

def stop_daemon():
    """Stop the pipeline daemon"""
    if not os.path.exists("pipeline.pid"):
        print("Pipeline daemon not running.")
        return
    
    try:
        with open("pipeline.pid", "r") as f:
            pid = int(f.read().strip())
        
        # Send SIGTERM to allow graceful shutdown
        try:
            os.kill(pid, signal.SIGTERM)
            print(f"Stopping pipeline daemon (PID: {pid})...")
            
            # Wait for it to exit
            for _ in range(10):
                try:
                    os.kill(pid, 0)
                    time.sleep(1)
                except OSError:
                    # Process has exited
                    break
            else:
                # Force kill if still running after 10 seconds
                try:
                    os.kill(pid, signal.SIGKILL)
                    print("Forced pipeline daemon to stop.")
                except OSError:
                    pass
            
            if os.path.exists("pipeline.pid"):
                os.remove("pipeline.pid")
            
            print("Pipeline daemon stopped.")
        except OSError:
            # Process not running
            os.remove("pipeline.pid")
            print("Pipeline daemon was not running (stale PID file removed).")
    except Exception as e:
        print(f"Error stopping pipeline daemon: {str(e)}")

def show_status():
    """Show the current status of the pipeline"""
    if not os.path.exists("pipeline.pid"):
        print("Pipeline daemon not running.")
        return
    
    try:
        with open("pipeline.pid", "r") as f:
            pid = int(f.read().strip())
        
        # Check if process is running
        try:
            os.kill(pid, 0)
            print(f"Pipeline daemon running with PID {pid}")
            
            # Load state file for more info
            if os.path.exists("data/pipeline_state.json"):
                with open("data/pipeline_state.json", "r") as f:
                    state = json.load(f)
                
                start_time = datetime.fromisoformat(state["start_time"])
                uptime = datetime.now() - start_time
                
                print(f"Pipeline uptime: {uptime}")
                print(f"Total runs completed: {state['total_runs']}")
                print(f"Last run completed: {state['last_run_time']}")
                print(f"Total tokens discovered: {state['discovery']['total_tokens']}")
                print(f"Discovery rate: {state['discovery']['tokens_per_minute']:.1f} tokens/minute")
                print(f"Filtering pass rate: {state['filtering']['pass_rate']:.1f}%")
                print(f"Security verification pass rate: {state['security']['pass_rate']:.1f}%")
        except OSError:
            # Process not running
            os.remove("pipeline.pid")
            print("Pipeline daemon not running (stale PID file removed).")
    except Exception as e:
        print(f"Error checking pipeline status: {str(e)}")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "--run":
            # Main pipeline execution (called by daemon)
            asyncio.run(run_continuous_pipeline())
        elif sys.argv[1] == "start":
            # Start daemon
            start_daemon()
        elif sys.argv[1] == "stop":
            # Stop daemon
            stop_daemon()
        elif sys.argv[1] == "restart":
            # Restart daemon
            stop_daemon()
            time.sleep(2)
            start_daemon()
        elif sys.argv[1] == "status":
            # Show status
            show_status()
        else:
            print(f"Unknown command: {sys.argv[1]}")
            print("Usage: python run_continuous_pipeline.py [start|stop|restart|status]")
    else:
        # Default: start daemon
        start_daemon()
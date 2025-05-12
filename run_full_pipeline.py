"""
Full Pipeline Runner

This script runs the complete token processing pipeline:
1. Token Discovery
2. Initial Filtering
3. Security Verification
4. Signal Generation

It handles error recovery and provides status updates.
"""

import asyncio
import json
import logging
import os
import time
from datetime import datetime
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("pipeline_runner")

# Create data directory
os.makedirs("data", exist_ok=True)

# Import pipeline modules
try:
    from enhanced_dexscreener_discovery import discover_tokens
    has_discovery = True
except ImportError:
    logger.warning("Token discovery module not available")
    has_discovery = False

try:
    from token_filter import filter_tokens, get_filter_stats
    has_filter = True
except ImportError:
    logger.warning("Token filter module not available")
    has_filter = False

try:
    # Use the dedicated adapter instead of importing directly from security_verification
    from security_adapter import verify_batch_tokens
    has_security = True
    logger.info("Security verification module loaded successfully from adapter")
except ImportError:
    logger.warning("Security verification module not available")
    has_security = False

# Pipeline stage statuses
STAGE_PENDING = "pending"
STAGE_RUNNING = "running"
STAGE_COMPLETED = "completed"
STAGE_ERROR = "error"
STAGE_SKIPPED = "skipped"

# Global pipeline state
pipeline_state = {
    "start_time": None,
    "end_time": None,
    "status": "idle",  # idle, running, completed, error
    "current_stage": None,
    "stages": {
        "discovery": {
            "status": STAGE_PENDING,
            "start_time": None,
            "end_time": None,
            "tokens_count": 0,
            "elapsed_seconds": 0
        },
        "filtering": {
            "status": STAGE_PENDING,
            "start_time": None,
            "end_time": None,
            "input_count": 0,
            "output_count": 0,
            "rejection_reasons": {},
            "elapsed_seconds": 0
        },
        "security": {
            "status": STAGE_PENDING,
            "start_time": None,
            "end_time": None,
            "input_count": 0,
            "passed_count": 0,
            "failed_count": 0,
            "elapsed_seconds": 0
        },
        "signal": {
            "status": STAGE_PENDING,
            "start_time": None,
            "end_time": None,
            "input_count": 0,
            "signals_generated": 0,
            "elapsed_seconds": 0
        }
    }
}

def update_stage_status(stage: str, status: str, **kwargs):
    """
    Update the status of a pipeline stage
    
    Args:
        stage: Stage name
        status: New status
        **kwargs: Additional data to update
    """
    global pipeline_state
    
    if stage not in pipeline_state["stages"]:
        logger.error(f"Invalid pipeline stage: {stage}")
        return
    
    pipeline_state["stages"][stage]["status"] = status
    for key, value in kwargs.items():
        pipeline_state["stages"][stage][key] = value
    
    if status == STAGE_RUNNING:
        pipeline_state["stages"][stage]["start_time"] = datetime.utcnow().isoformat()
    elif status in [STAGE_COMPLETED, STAGE_ERROR, STAGE_SKIPPED]:
        pipeline_state["stages"][stage]["end_time"] = datetime.utcnow().isoformat()
    
    # Save pipeline state
    save_pipeline_state()

def save_pipeline_state():
    """Save the pipeline state to a file"""
    try:
        with open("data/pipeline_state.json", "w") as f:
            json.dump(pipeline_state, f, indent=2)
    except Exception as e:
        logger.error(f"Error saving pipeline state: {str(e)}")

def load_pipeline_state():
    """Load the pipeline state from a file"""
    global pipeline_state
    try:
        if os.path.exists("data/pipeline_state.json"):
            with open("data/pipeline_state.json", "r") as f:
                saved_state = json.load(f)
                pipeline_state.update(saved_state)
                logger.info("Loaded pipeline state from file")
    except Exception as e:
        logger.error(f"Error loading pipeline state: {str(e)}")

async def run_discovery_stage() -> List[Dict[str, Any]]:
    """
    Run the token discovery stage
    
    Returns:
        List of discovered tokens
    """
    if not has_discovery:
        logger.error("Token discovery module not available")
        update_stage_status("discovery", STAGE_ERROR, elapsed_seconds=0)
        return []
    
    logger.info("Starting token discovery stage")
    update_stage_status("discovery", STAGE_RUNNING)
    
    start_time = time.time()
    try:
        discovered_tokens = await discover_tokens()
        elapsed_time = time.time() - start_time
        
        update_stage_status(
            "discovery", 
            STAGE_COMPLETED, 
            tokens_count=len(discovered_tokens),
            elapsed_seconds=elapsed_time
        )
        
        logger.info(f"Discovered {len(discovered_tokens)} tokens in {elapsed_time:.2f} seconds")
        
        # Save discovered tokens
        try:
            with open("data/discovered_tokens.json", "w") as f:
                json.dump(discovered_tokens, f, indent=2)
            logger.info(f"Saved {len(discovered_tokens)} discovered tokens to data/discovered_tokens.json")
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {str(e)}")
        
        return discovered_tokens
    
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"Error in discovery stage: {str(e)}", exc_info=True)
        update_stage_status("discovery", STAGE_ERROR, elapsed_seconds=elapsed_time)
        
        # Try to load saved tokens if discovery fails
        try:
            if os.path.exists("data/discovered_tokens.json"):
                with open("data/discovered_tokens.json", "r") as f:
                    saved_tokens = json.load(f)
                    logger.info(f"Loaded {len(saved_tokens)} tokens from previous discovery")
                    return saved_tokens
        except Exception as load_error:
            logger.error(f"Could not load saved tokens: {str(load_error)}")
        
        return []

def run_filtering_stage(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Run the token filtering stage
    
    Args:
        tokens: List of tokens to filter
        
    Returns:
        List of tokens that passed filtering
    """
    if not has_filter:
        logger.error("Token filter module not available")
        update_stage_status("filtering", STAGE_ERROR, elapsed_seconds=0)
        return tokens  # Pass through if no filter
    
    if not tokens:
        logger.warning("No tokens to filter")
        update_stage_status("filtering", STAGE_SKIPPED, elapsed_seconds=0)
        return []
    
    logger.info(f"Starting filtering stage with {len(tokens)} tokens")
    update_stage_status("filtering", STAGE_RUNNING, input_count=len(tokens))
    
    start_time = time.time()
    try:
        filtered_tokens = filter_tokens(tokens)
        elapsed_time = time.time() - start_time
        
        # Get filter stats
        stats = get_filter_stats()
        
        update_stage_status(
            "filtering", 
            STAGE_COMPLETED, 
            output_count=len(filtered_tokens),
            rejection_reasons=stats["rejection_reasons"],
            elapsed_seconds=elapsed_time
        )
        
        logger.info(f"Filtered {len(tokens)} tokens in {elapsed_time:.2f} seconds: "
                   f"{len(filtered_tokens)} passed, {len(tokens) - len(filtered_tokens)} rejected")
        
        # Save filtered tokens
        try:
            with open("data/filtered_tokens.json", "w") as f:
                json.dump(filtered_tokens, f, indent=2)
            logger.info(f"Saved {len(filtered_tokens)} filtered tokens to data/filtered_tokens.json")
        except Exception as e:
            logger.error(f"Error saving filtered tokens: {str(e)}")
        
        return filtered_tokens
    
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"Error in filtering stage: {str(e)}", exc_info=True)
        update_stage_status("filtering", STAGE_ERROR, elapsed_seconds=elapsed_time)
        
        # Try to load saved tokens if filtering fails
        try:
            if os.path.exists("data/filtered_tokens.json"):
                with open("data/filtered_tokens.json", "r") as f:
                    saved_tokens = json.load(f)
                    logger.info(f"Loaded {len(saved_tokens)} tokens from previous filtering")
                    return saved_tokens
        except Exception as load_error:
            logger.error(f"Could not load saved tokens: {str(load_error)}")
        
        return []

async def run_security_stage(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Run the security verification stage
    
    Args:
        tokens: List of tokens to verify
        
    Returns:
        List of tokens that passed security verification
    """
    if not has_security:
        logger.error("Security verification module not available")
        update_stage_status("security", STAGE_ERROR, elapsed_seconds=0)
        return tokens  # Pass through if no security check
    
    if not tokens:
        logger.warning("No tokens to verify")
        update_stage_status("security", STAGE_SKIPPED, elapsed_seconds=0)
        return []
    
    logger.info(f"Starting security verification stage with {len(tokens)} tokens")
    update_stage_status("security", STAGE_RUNNING, input_count=len(tokens))
    
    start_time = time.time()
    try:
        # Extract token addresses
        token_addresses = [token["address"] for token in tokens]
        
        # Run security verification
        verification_results = await verify_batch_tokens(token_addresses)
        elapsed_time = time.time() - start_time
        
        # Process verification results
        passed_tokens = []
        passed_count = 0
        failed_count = 0
        
        for token in tokens:
            address = token["address"]
            if address in verification_results and verification_results[address]["passed"]:
                # Add security details to token
                token["security_verified"] = True
                token["security_score"] = verification_results[address]["safety_score"]
                token["mint_disabled"] = verification_results[address]["mint_disabled"]
                token["liquidity_locked"] = verification_results[address]["liquidity_locked"]
                
                passed_tokens.append(token)
                passed_count += 1
            else:
                failed_count += 1
                if address in verification_results:
                    logger.info(f"Token {token.get('symbol', 'unknown')} failed security check: "
                              f"{', '.join(verification_results[address]['issues'])}")
        
        update_stage_status(
            "security", 
            STAGE_COMPLETED, 
            passed_count=passed_count,
            failed_count=failed_count,
            elapsed_seconds=elapsed_time
        )
        
        logger.info(f"Security verification completed in {elapsed_time:.2f} seconds: "
                   f"{passed_count} passed, {failed_count} failed")
        
        # Save verified tokens
        try:
            with open("data/security_verified_tokens.json", "w") as f:
                json.dump(passed_tokens, f, indent=2)
            logger.info(f"Saved {len(passed_tokens)} verified tokens to data/security_verified_tokens.json")
        except Exception as e:
            logger.error(f"Error saving verified tokens: {str(e)}")
        
        # Save full verification results
        try:
            with open("data/security_verification_results.json", "w") as f:
                json.dump(verification_results, f, indent=2)
            logger.info(f"Saved verification results to data/security_verification_results.json")
        except Exception as e:
            logger.error(f"Error saving verification results: {str(e)}")
        
        return passed_tokens
    
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"Error in security verification stage: {str(e)}", exc_info=True)
        update_stage_status("security", STAGE_ERROR, elapsed_seconds=elapsed_time)
        
        # Try to load saved tokens if verification fails
        try:
            if os.path.exists("data/security_verified_tokens.json"):
                with open("data/security_verified_tokens.json", "r") as f:
                    saved_tokens = json.load(f)
                    logger.info(f"Loaded {len(saved_tokens)} tokens from previous verification")
                    return saved_tokens
        except Exception as load_error:
            logger.error(f"Could not load saved tokens: {str(load_error)}")
        
        return []

async def run_signal_stage(tokens: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Run the signal generation stage
    
    Args:
        tokens: List of verified tokens
        
    Returns:
        Signal generation results
    """
    # Note: The actual signal generation logic would be in a separate module
    # For now, we'll simulate signal generation
    
    if not tokens:
        logger.warning("No tokens for signal generation")
        update_stage_status("signal", STAGE_SKIPPED, elapsed_seconds=0)
        return {"signals": []}
    
    logger.info(f"Starting signal generation stage with {len(tokens)} tokens")
    update_stage_status("signal", STAGE_RUNNING, input_count=len(tokens))
    
    start_time = time.time()
    try:
        # Simulate signal generation
        await asyncio.sleep(1.5)  # Simulate processing time
        
        # For demonstration, generate a buy signal for 20% of tokens
        signals = []
        signals_count = max(1, len(tokens) // 5)  # At least 1 signal if we have tokens
        
        for i in range(min(signals_count, len(tokens))):
            token = tokens[i]
            signals.append({
                "token_address": token["address"],
                "token_name": token.get("name", "Unknown"),
                "token_symbol": token.get("symbol", "???"),
                "signal_type": "buy",
                "confidence_score": 85,
                "price_usd": token.get("price_usd", 0),
                "timestamp": datetime.utcnow().isoformat(),
                "justification": "Passed all verification stages with strong metrics"
            })
        
        elapsed_time = time.time() - start_time
        
        update_stage_status(
            "signal", 
            STAGE_COMPLETED, 
            signals_generated=len(signals),
            elapsed_seconds=elapsed_time
        )
        
        logger.info(f"Generated {len(signals)} signals in {elapsed_time:.2f} seconds")
        
        # Save generated signals
        try:
            with open("data/generated_signals.json", "w") as f:
                json.dump(signals, f, indent=2)
            logger.info(f"Saved {len(signals)} signals to data/generated_signals.json")
        except Exception as e:
            logger.error(f"Error saving signals: {str(e)}")
        
        return {"signals": signals, "elapsed_seconds": elapsed_time}
    
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"Error in signal generation stage: {str(e)}", exc_info=True)
        update_stage_status("signal", STAGE_ERROR, elapsed_seconds=elapsed_time)
        return {"signals": [], "elapsed_seconds": elapsed_time}

async def run_pipeline() -> Dict[str, Any]:
    """
    Run the complete pipeline
    
    Returns:
        Dictionary with pipeline results
    """
    global pipeline_state
    
    pipeline_state["start_time"] = datetime.utcnow().isoformat()
    pipeline_state["status"] = "running"
    pipeline_state["current_stage"] = "discovery"
    save_pipeline_state()
    
    logger.info("Starting full pipeline execution")
    
    start_time = time.time()
    
    # Stage 1: Token Discovery
    discovered_tokens = await run_discovery_stage()
    
    # Stage 2: Token Filtering
    pipeline_state["current_stage"] = "filtering"
    save_pipeline_state()
    filtered_tokens = run_filtering_stage(discovered_tokens)
    
    # Stage 3: Security Verification
    pipeline_state["current_stage"] = "security"
    save_pipeline_state()
    verified_tokens = await run_security_stage(filtered_tokens)
    
    # Stage 4: Signal Generation
    pipeline_state["current_stage"] = "signal"
    save_pipeline_state()
    signal_results = await run_signal_stage(verified_tokens)
    
    # Pipeline completed
    elapsed_time = time.time() - start_time
    
    pipeline_state["end_time"] = datetime.utcnow().isoformat()
    pipeline_state["status"] = "completed"
    pipeline_state["current_stage"] = None
    save_pipeline_state()
    
    # Prepare results
    results = {
        "discovered_tokens": len(discovered_tokens),
        "filtered_tokens": len(filtered_tokens),
        "verified_tokens": len(verified_tokens),
        "signals_generated": len(signal_results["signals"]),
        "elapsed_seconds": elapsed_time,
        "stage_results": pipeline_state["stages"]
    }
    
    logger.info(f"Full pipeline execution completed in {elapsed_time:.2f} seconds")
    logger.info(f"Results: {len(discovered_tokens)} discovered, {len(filtered_tokens)} filtered, "
               f"{len(verified_tokens)} verified, {len(signal_results['signals'])} signals")
    
    return results

def print_pipeline_summary():
    """Print a summary of the pipeline state"""
    if pipeline_state["status"] == "idle":
        print("Pipeline has not been executed yet")
        return
    
    print("\n==========================================")
    print("PIPELINE EXECUTION SUMMARY")
    print("==========================================")
    
    # Overall status
    status_str = pipeline_state["status"].upper()
    print(f"Status: {status_str}")
    
    if pipeline_state["start_time"]:
        print(f"Started: {pipeline_state['start_time']}")
    
    if pipeline_state["end_time"]:
        print(f"Completed: {pipeline_state['end_time']}")
    
    print("\nStage Results:")
    
    # Discovery stage
    discovery = pipeline_state["stages"]["discovery"]
    print(f"  Discovery: {discovery['status'].upper()}")
    if discovery['status'] in [STAGE_COMPLETED, STAGE_ERROR]:
        print(f"    Found {discovery.get('tokens_count', 0)} tokens")
        print(f"    Time: {discovery.get('elapsed_seconds', 0):.2f} seconds")
    
    # Filtering stage
    filtering = pipeline_state["stages"]["filtering"]
    print(f"  Filtering: {filtering['status'].upper()}")
    if filtering['status'] in [STAGE_COMPLETED, STAGE_ERROR]:
        print(f"    Input: {filtering.get('input_count', 0)} tokens")
        print(f"    Output: {filtering.get('output_count', 0)} tokens")
        print(f"    Pass rate: {filtering.get('output_count', 0)/max(1, filtering.get('input_count', 1)):.1%}")
        print(f"    Time: {filtering.get('elapsed_seconds', 0):.2f} seconds")
    
    # Security stage
    security = pipeline_state["stages"]["security"]
    print(f"  Security Verification: {security['status'].upper()}")
    if security['status'] in [STAGE_COMPLETED, STAGE_ERROR]:
        print(f"    Input: {security.get('input_count', 0)} tokens")
        print(f"    Passed: {security.get('passed_count', 0)} tokens")
        print(f"    Failed: {security.get('failed_count', 0)} tokens")
        print(f"    Pass rate: {security.get('passed_count', 0)/max(1, security.get('input_count', 1)):.1%}")
        print(f"    Time: {security.get('elapsed_seconds', 0):.2f} seconds")
    
    # Signal stage
    signal = pipeline_state["stages"]["signal"]
    print(f"  Signal Generation: {signal['status'].upper()}")
    if signal['status'] in [STAGE_COMPLETED, STAGE_ERROR]:
        print(f"    Input: {signal.get('input_count', 0)} tokens")
        print(f"    Signals generated: {signal.get('signals_generated', 0)}")
        print(f"    Time: {signal.get('elapsed_seconds', 0):.2f} seconds")
    
    print("\n==========================================")

if __name__ == "__main__":
    # Load previous state if available
    load_pipeline_state()
    
    # Run the pipeline
    print("Running full pipeline...")
    results = asyncio.run(run_pipeline())
    
    # Print summary
    print_pipeline_summary()
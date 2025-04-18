#!/usr/bin/env python3
"""
Complete Token Discovery and Signal Generation Pipeline

This module integrates all stages of the token discovery pipeline:
1. Token Discovery - Find new Solana tokens
2. Token Filtering - Filter tokens based on market cap, volume, etc.
3. Security Verification - Verify token security
4. Social Verification - Check social media presence
5. Signal Generation - Generate buy/sell/take profit signals
"""

import logging
import time
import asyncio
import json
import os
import sys
from typing import Dict, List, Any, Optional
from datetime import datetime

# Import pipeline components
from enhanced_dexscreener_discovery import discover_tokens as dexscreener_discover
from token_filter import filter_tokens, get_filter_stats
from security_verification import verify_tokens_security, get_security_stats
from social_verification import verify_tokens_social, get_social_stats
from signal_generator import generate_signals, get_signal_stats

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('pipeline.log')
    ]
)
logger = logging.getLogger("complete_pipeline")

# Global stats for tracking pipeline metrics
pipeline_stats = {
    "start_time": None,
    "end_time": None,
    "elapsed_seconds": 0,
    "iterations": 0,
    "discovered_tokens": 0,
    "filtered_tokens": 0,
    "security_verified_tokens": 0,
    "social_verified_tokens": 0,
    "generated_signals": 0,
    "api_errors": 0,
    "api_fallbacks": 0,
    "stages": {
        "discovery": {"time": 0, "success": True},
        "filtering": {"time": 0, "success": True},
        "security": {"time": 0, "success": True},
        "social": {"time": 0, "success": True},
        "signal": {"time": 0, "success": True}
    }
}

def reset_pipeline_stats():
    """Reset the pipeline statistics"""
    global pipeline_stats
    pipeline_stats = {
        "start_time": datetime.now().isoformat(),
        "end_time": None,
        "elapsed_seconds": 0,
        "iterations": 0,
        "discovered_tokens": 0,
        "filtered_tokens": 0,
        "security_verified_tokens": 0,
        "social_verified_tokens": 0,
        "generated_signals": 0,
        "api_errors": 0,
        "api_fallbacks": 0,
        "stages": {
            "discovery": {"time": 0, "success": True},
            "filtering": {"time": 0, "success": True},
            "security": {"time": 0, "success": True},
            "social": {"time": 0, "success": True},
            "signal": {"time": 0, "success": True}
        }
    }

def get_pipeline_stats():
    """Get the current pipeline statistics"""
    return pipeline_stats

def save_pipeline_stats(filename="pipeline_stats.json"):
    """Save pipeline statistics to file"""
    try:
        with open(filename, 'w') as f:
            json.dump(pipeline_stats, f, indent=2)
        logger.info(f"Pipeline stats saved to {filename}")
    except Exception as e:
        logger.error(f"Error saving pipeline stats: {str(e)}")

def save_signals(signals, filename="generated_signals.json"):
    """Save generated signals to file"""
    try:
        with open(filename, 'w') as f:
            json.dump(signals, f, indent=2)
        logger.info(f"Signals saved to {filename}")
    except Exception as e:
        logger.error(f"Error saving signals: {str(e)}")

def save_tokens(tokens, stage, filename=None):
    """Save tokens from a specific stage to file"""
    if filename is None:
        timestamp = int(time.time())
        filename = f"tokens_{stage}_{timestamp}.json"
    
    try:
        with open(filename, 'w') as f:
            json.dump(tokens, f, indent=2)
        logger.info(f"Tokens from {stage} stage saved to {filename}")
    except Exception as e:
        logger.error(f"Error saving tokens: {str(e)}")

def generate_pipeline_summary(signals=None):
    """Generate a human-readable summary of the pipeline run"""
    if pipeline_stats["start_time"]:
        start_time = pipeline_stats["start_time"]
    else:
        start_time = datetime.now().isoformat()
    
    if pipeline_stats["end_time"]:
        end_time = pipeline_stats["end_time"]
        elapsed = pipeline_stats["elapsed_seconds"]
    else:
        end_time = datetime.now().isoformat()
        elapsed = (datetime.now() - datetime.fromisoformat(start_time)).total_seconds()
    
    summary = "=====================================\n"
    summary += "PIPELINE RUN SUMMARY\n"
    summary += "=====================================\n"
    summary += f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    
    summary += "Timing:\n"
    summary += f"Started: {start_time}\n"
    summary += f"Completed: {end_time}\n"
    summary += f"Elapsed: {elapsed:.2f} seconds\n\n"
    
    summary += "Tokens processed:\n"
    summary += f"Discovered: {pipeline_stats['discovered_tokens']}\n"
    summary += f"After filtering: {pipeline_stats['filtered_tokens']}\n"
    summary += f"Security verified: {pipeline_stats['security_verified_tokens']}\n"
    summary += f"Social verified: {pipeline_stats['social_verified_tokens']}\n"
    summary += f"Signals generated: {pipeline_stats['generated_signals']}\n\n"
    
    summary += "Stage timing:\n"
    for stage, data in pipeline_stats["stages"].items():
        status = "✓" if data["success"] else "✗"
        summary += f"{status} {stage.capitalize()}: {data['time']:.2f}s\n"
    
    summary += "\nAPI health:\n"
    summary += f"API errors: {pipeline_stats['api_errors']}\n"
    summary += f"API fallbacks used: {pipeline_stats['api_fallbacks']}\n\n"
    
    if signals:
        summary += "Signals generated:\n"
        for signal in signals:
            summary += f"- {signal['signal_type']}: {signal['token_symbol']} "
            if signal['signal_type'] == 'BUY':
                summary += f"(Confidence: {signal['confidence']}%)"
            elif signal['signal_type'] == 'SELL':
                summary += f"(Price change: {signal.get('price_change_1m', 0):.1f}%)"
            elif signal['signal_type'] == 'TAKE_PROFIT':
                summary += f"(Gain: {signal.get('price_change_pc', 0):.1f}%)"
            summary += "\n"
    
    return summary

def save_pipeline_summary(summary, filename="pipeline_summary.txt"):
    """Save pipeline summary to file"""
    try:
        with open(filename, 'w') as f:
            f.write(summary)
        logger.info(f"Pipeline summary saved to {filename}")
    except Exception as e:
        logger.error(f"Error saving pipeline summary: {str(e)}")

async def run_pipeline(
    max_tokens: int = 100,
    max_token_age_hours: int = 48,
    min_market_cap: int = 50000,
    max_market_cap: int = 500000,
    min_volume: int = 5000,
    min_liquidity: int = 25000,
    min_security_score: int = 60,
    min_social_score: int = 50,
    min_confidence: int = 70,
    save_files: bool = True
) -> Dict[str, Any]:
    """
    Run the complete token discovery and signal generation pipeline
    
    Parameters:
    - max_tokens: Maximum tokens to process
    - max_token_age_hours: Maximum age of tokens to include (hours)
    - min_market_cap: Minimum market cap for filtering
    - max_market_cap: Maximum market cap for filtering
    - min_volume: Minimum 24h volume for filtering
    - min_liquidity: Minimum liquidity for filtering
    - min_security_score: Minimum security score for tokens
    - min_social_score: Minimum social score for tokens
    - min_confidence: Minimum confidence for buy signals
    - save_files: Whether to save tokens and signals to files
    
    Returns:
    - Dictionary with pipeline results
    """
    # Reset pipeline stats
    reset_pipeline_stats()
    pipeline_stats["iterations"] += 1
    
    logger.info("Starting token discovery and signal pipeline")
    pipeline_start = time.time()
    
    # Stage 1: Token Discovery
    logger.info("STEP 1: Token Discovery")
    discovery_start = time.time()
    try:
        discovered_tokens = await dexscreener_discover(max_tokens=max_tokens, max_age_hours=max_token_age_hours)
        pipeline_stats["discovered_tokens"] = len(discovered_tokens)
        pipeline_stats["stages"]["discovery"]["time"] = time.time() - discovery_start
        pipeline_stats["stages"]["discovery"]["success"] = True
        logger.info(f"Discovered {len(discovered_tokens)} tokens")
        
        if save_files:
            save_tokens(discovered_tokens, "discovery")
    except Exception as e:
        logger.error(f"Error in token discovery stage: {str(e)}")
        pipeline_stats["stages"]["discovery"]["success"] = False
        pipeline_stats["api_errors"] += 1
        return {"success": False, "stage": "discovery", "error": str(e)}
    
    # Stage 2: Token Filtering
    logger.info("STEP 2: Token Filtering")
    filtering_start = time.time()
    try:
        filtered_tokens = filter_tokens(
            discovered_tokens,
            min_market_cap=min_market_cap,
            max_market_cap=max_market_cap,
            min_volume=min_volume,
            min_liquidity=min_liquidity,
            max_age_hours=max_token_age_hours
        )
        pipeline_stats["filtered_tokens"] = len(filtered_tokens)
        pipeline_stats["stages"]["filtering"]["time"] = time.time() - filtering_start
        pipeline_stats["stages"]["filtering"]["success"] = True
        logger.info(f"Filtered down to {len(filtered_tokens)} tokens")
        
        if save_files:
            save_tokens(filtered_tokens, "filtering")
    except Exception as e:
        logger.error(f"Error in token filtering stage: {str(e)}")
        pipeline_stats["stages"]["filtering"]["success"] = False
        return {"success": False, "stage": "filtering", "error": str(e)}
    
    # Exit early if no tokens passed filtering
    if len(filtered_tokens) == 0:
        logger.warning("No tokens passed filtering, ending pipeline early")
        pipeline_stats["end_time"] = datetime.now().isoformat()
        pipeline_stats["elapsed_seconds"] = time.time() - pipeline_start
        
        if save_files:
            save_pipeline_stats()
            save_pipeline_summary(generate_pipeline_summary())
        
        return {
            "success": True,
            "tokens": {
                "discovered": pipeline_stats["discovered_tokens"],
                "filtered": 0,
                "security_verified": 0,
                "social_verified": 0
            },
            "signals": [],
            "stats": pipeline_stats
        }
    
    # Stage 3: Security Verification
    logger.info("STEP 3: Security Verification")
    security_start = time.time()
    try:
        security_verified_tokens = await verify_tokens_security(filtered_tokens)
        pipeline_stats["security_verified_tokens"] = len(security_verified_tokens)
        pipeline_stats["stages"]["security"]["time"] = time.time() - security_start
        pipeline_stats["stages"]["security"]["success"] = True
        logger.info(f"Security verified {len(security_verified_tokens)} tokens")
        
        if save_files:
            save_tokens(security_verified_tokens, "security")
    except Exception as e:
        logger.error(f"Error in security verification stage: {str(e)}")
        pipeline_stats["stages"]["security"]["success"] = False
        return {"success": False, "stage": "security", "error": str(e)}
    
    # Exit early if no tokens passed security verification
    if len(security_verified_tokens) == 0:
        logger.warning("No tokens passed security verification, ending pipeline early")
        pipeline_stats["end_time"] = datetime.now().isoformat()
        pipeline_stats["elapsed_seconds"] = time.time() - pipeline_start
        
        if save_files:
            save_pipeline_stats()
            save_pipeline_summary(generate_pipeline_summary())
        
        return {
            "success": True,
            "tokens": {
                "discovered": pipeline_stats["discovered_tokens"],
                "filtered": pipeline_stats["filtered_tokens"],
                "security_verified": 0,
                "social_verified": 0
            },
            "signals": [],
            "stats": pipeline_stats
        }
    
    # Stage 4: Social Verification
    logger.info("STEP 4: Social Verification")
    social_start = time.time()
    try:
        social_verified_tokens = await verify_tokens_social(security_verified_tokens, min_social_score=min_social_score)
        pipeline_stats["social_verified_tokens"] = len(social_verified_tokens)
        pipeline_stats["stages"]["social"]["time"] = time.time() - social_start
        pipeline_stats["stages"]["social"]["success"] = True
        logger.info(f"Social verified {len(social_verified_tokens)} tokens")
        
        if save_files:
            save_tokens(social_verified_tokens, "social")
    except Exception as e:
        logger.error(f"Error in social verification stage: {str(e)}")
        pipeline_stats["stages"]["social"]["success"] = False
        return {"success": False, "stage": "social", "error": str(e)}
    
    # Exit early if no tokens passed social verification
    if len(social_verified_tokens) == 0:
        logger.warning("No tokens passed social verification, ending pipeline early")
        pipeline_stats["end_time"] = datetime.now().isoformat()
        pipeline_stats["elapsed_seconds"] = time.time() - pipeline_start
        
        if save_files:
            save_pipeline_stats()
            save_pipeline_summary(generate_pipeline_summary())
        
        return {
            "success": True,
            "tokens": {
                "discovered": pipeline_stats["discovered_tokens"],
                "filtered": pipeline_stats["filtered_tokens"],
                "security_verified": pipeline_stats["security_verified_tokens"],
                "social_verified": 0
            },
            "signals": [],
            "stats": pipeline_stats
        }
    
    # Stage 5: Signal Generation
    logger.info("STEP 5: Signal Generation")
    signal_start = time.time()
    try:
        signals = generate_signals(social_verified_tokens, min_confidence=min_confidence)
        pipeline_stats["generated_signals"] = len(signals)
        pipeline_stats["stages"]["signal"]["time"] = time.time() - signal_start
        pipeline_stats["stages"]["signal"]["success"] = True
        logger.info(f"Generated {len(signals)} signals")
        
        if save_files:
            save_signals(signals)
    except Exception as e:
        logger.error(f"Error in signal generation stage: {str(e)}")
        pipeline_stats["stages"]["signal"]["success"] = False
        return {"success": False, "stage": "signal", "error": str(e)}
    
    # Calculate final stats
    pipeline_stats["end_time"] = datetime.now().isoformat()
    pipeline_stats["elapsed_seconds"] = time.time() - pipeline_start
    
    logger.info(f"Pipeline completed in {pipeline_stats['elapsed_seconds']:.2f}s")
    
    # Save summary and stats
    if save_files:
        summary = generate_pipeline_summary(signals)
        save_pipeline_summary(summary)
        save_pipeline_stats()
    
    return {
        "success": True,
        "tokens": {
            "discovered": pipeline_stats["discovered_tokens"],
            "filtered": pipeline_stats["filtered_tokens"],
            "security_verified": pipeline_stats["security_verified_tokens"],
            "social_verified": pipeline_stats["social_verified_tokens"]
        },
        "signals": signals,
        "stats": pipeline_stats
    }

async def run_single_batch(batch_size=20, max_age_hours=48):
    """Run a single batch of the pipeline for testing/debugging"""
    start_time = time.time()
    logger.info(f"Starting single batch run (batch_size={batch_size}, max_age={max_age_hours}h)")
    
    result = await run_pipeline(
        max_tokens=batch_size,
        max_token_age_hours=max_age_hours,
        save_files=True
    )
    
    elapsed = time.time() - start_time
    logger.info(f"Batch completed in {elapsed:.2f}s")
    logger.info(f"Discovered {result['tokens']['discovered']} tokens")
    logger.info(f"Filtered to {result['tokens']['filtered']} tokens")
    logger.info(f"Security verified {result['tokens']['security_verified']} tokens")
    logger.info(f"Social verified {result['tokens']['social_verified']} tokens")
    logger.info(f"Generated {len(result['signals'])} signals")
    
    if result["signals"]:
        logger.info("Signals generated:")
        for signal in result["signals"]:
            logger.info(f"  {signal['signal_type']}: {signal['token_symbol']} ({signal.get('confidence', 0)}% confidence)")
    
    return result

async def run_continuous(batch_size=20, max_age_hours=48, interval_minutes=10):
    """Run the pipeline continuously with specified interval"""
    logger.info(f"Starting continuous pipeline (interval={interval_minutes}m)")
    
    iteration = 1
    while True:
        logger.info(f"Starting iteration #{iteration}")
        
        # Run the pipeline
        start_time = time.time()
        result = await run_pipeline(
            max_tokens=batch_size,
            max_token_age_hours=max_age_hours,
            save_files=True
        )
        elapsed = time.time() - start_time
        
        # Log results
        logger.info(f"Iteration #{iteration} completed in {elapsed:.2f}s")
        logger.info(f"Discovered {result['tokens']['discovered']} tokens")
        logger.info(f"Generated {len(result['signals'])} signals")
        
        # Wait for the next interval
        iteration += 1
        next_run = max(0, interval_minutes * 60 - elapsed)
        logger.info(f"Waiting {next_run:.1f}s for next run")
        await asyncio.sleep(next_run)

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Token Discovery and Signal Pipeline")
    parser.add_argument("--batch", type=int, default=20, help="Batch size for token discovery")
    parser.add_argument("--age", type=int, default=48, help="Maximum token age in hours")
    parser.add_argument("--continuous", action="store_true", help="Run continuously")
    parser.add_argument("--interval", type=int, default=10, help="Interval in minutes for continuous mode")
    
    args = parser.parse_args()
    
    try:
        if args.continuous:
            logger.info("Running in continuous mode")
            asyncio.run(run_continuous(args.batch, args.age, args.interval))
        else:
            logger.info("Running single batch")
            asyncio.run(run_single_batch(args.batch, args.age))
    except KeyboardInterrupt:
        logger.info("Pipeline interrupted by user")
    except Exception as e:
        logger.error(f"Pipeline error: {str(e)}", exc_info=True)
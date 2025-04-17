"""
Continuous Token Discovery Pipeline

This script continuously runs the discovery -> filtering -> verification -> signal generation
pipeline at regular intervals and sends signals to the Telegram bot.
"""

import os
import json
import time
import logging
import asyncio
import argparse
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

# Import pipeline components
from run_full_pipeline import run_pipeline
from bot_control import send_signal_to_telegram

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("continuous_pipeline.log")
    ]
)
logger = logging.getLogger(__name__)

# Default settings
DEFAULT_INTERVAL_MINUTES = 30
DEFAULT_DISCOVERY_SOURCE = "dexscreener_enhanced"
DEFAULT_BATCH_SIZE = 20
DEFAULT_MAX_SIGNALS_PER_RUN = 3

async def process_and_send_signals(signals: List[Dict[str, Any]], max_signals: int) -> int:
    """
    Process signals and send to Telegram
    
    Parameters:
    - signals: List of signals to send
    - max_signals: Maximum signals to send per run
    
    Returns:
    - Number of signals sent
    """
    if not signals:
        logger.info("No signals to send")
        return 0
    
    sent_count = 0
    
    # Sort signals by confidence (highest first)
    sorted_signals = sorted(signals, key=lambda s: s.get('confidence', 0), reverse=True)
    
    # Only send top N signals
    signals_to_send = sorted_signals[:max_signals]
    
    logger.info(f"Sending {len(signals_to_send)} signals to Telegram (out of {len(sorted_signals)} generated)")
    
    for signal in signals_to_send:
        # Create telegram message
        symbol = signal.get('symbol', 'Unknown')
        name = signal.get('name', 'Unknown')
        confidence = signal.get('confidence', 0)
        address = signal.get('address', '')
        price = signal.get('price_usd', 0)
        market_cap = signal.get('market_cap', 0)
        volume_24h = signal.get('volume_24h', 0)
        reasoning = signal.get('reasoning', '')
        
        # Format profit targets
        profit_targets = signal.get('profit_targets', [])
        profit_targets_text = "\n".join([
            f"🎯 Target {i+1}: +{t.get('percent', 0):.1f}% (${t.get('price', 0):.10f})"
            for i, t in enumerate(profit_targets)
        ])
        
        # Format stop loss
        stop_loss = signal.get('stop_loss', {})
        stop_loss_text = f"🛑 Stop Loss: {stop_loss.get('percent', 0):.1f}% (${stop_loss.get('price', 0):.10f})"
        
        # Create message
        message = f"""🚨 NEW BUY SIGNAL 🚨

Token: {symbol} ({name})
Confidence: {confidence:.1f}%
Price: ${price:.10f}
Market Cap: ${market_cap:,.0f}
24h Volume: ${volume_24h:,.0f}

{reasoning}

--- Targets ---
{profit_targets_text}
{stop_loss_text}

Contract: {address}
"""
        
        # Send to Telegram
        try:
            await send_signal_to_telegram(message)
            sent_count += 1
            logger.info(f"Sent signal for {symbol} to Telegram")
            
            # Wait a few seconds between messages to avoid rate limits
            await asyncio.sleep(2)
        except Exception as e:
            logger.error(f"Error sending signal to Telegram: {e}")
    
    return sent_count

async def run_continuous_pipeline(
    interval_minutes: int,
    discovery_source: str,
    batch_size: int,
    max_signals_per_run: int,
    max_runtime_hours: Optional[int] = None
):
    """
    Run the pipeline continuously at regular intervals
    
    Parameters:
    - interval_minutes: Interval between pipeline runs (minutes)
    - discovery_source: Discovery source to use
    - batch_size: Batch size for discovery
    - max_signals_per_run: Maximum signals to send per run
    - max_runtime_hours: Maximum runtime in hours (None for indefinite)
    """
    logger.info(f"Starting continuous pipeline with {interval_minutes} minute interval")
    logger.info(f"Discovery source: {discovery_source}, batch size: {batch_size}")
    logger.info(f"Maximum signals per run: {max_signals_per_run}")
    
    if max_runtime_hours:
        end_time = datetime.now() + timedelta(hours=max_runtime_hours)
        logger.info(f"Pipeline will run until {end_time}")
    else:
        end_time = None
        logger.info("Pipeline will run indefinitely")
    
    run_count = 0
    total_signals_sent = 0
    
    while True:
        # Check if we should exit based on max runtime
        if end_time and datetime.now() >= end_time:
            logger.info(f"Maximum runtime reached. Pipeline stopping after {run_count} runs.")
            break
        
        run_count += 1
        start_time = datetime.now()
        
        logger.info(f"Starting pipeline run #{run_count} at {start_time}")
        
        try:
            # Run the pipeline
            verified_tokens = await run_pipeline(discovery_source, batch_size)
            
            # Generate and send signals
            if verified_tokens:
                from signal_generator import generate_signals, save_signals
                
                # Generate signals
                signals = await generate_signals(verified_tokens)
                
                # Save signals
                if signals:
                    save_signals(signals)
                
                # Send signals to Telegram
                signals_sent = await process_and_send_signals(signals, max_signals_per_run)
                total_signals_sent += signals_sent
                
                logger.info(f"Run #{run_count} sent {signals_sent} signals. Total signals sent: {total_signals_sent}")
            else:
                logger.info(f"Run #{run_count} found no verified tokens")
        
        except Exception as e:
            logger.error(f"Error during pipeline run #{run_count}: {e}")
        
        end_time_run = datetime.now()
        duration = (end_time_run - start_time).total_seconds()
        
        logger.info(f"Pipeline run #{run_count} completed in {duration:.2f} seconds")
        
        # Calculate time to wait until next run
        next_run_time = start_time + timedelta(minutes=interval_minutes)
        wait_seconds = max(0, (next_run_time - datetime.now()).total_seconds())
        
        if wait_seconds > 0:
            logger.info(f"Waiting {wait_seconds:.2f} seconds until next run at {next_run_time}")
            await asyncio.sleep(wait_seconds)

async def send_signal_to_telegram(message: str) -> bool:
    """
    Send a signal to Telegram
    
    Parameters:
    - message: Message to send
    
    Returns:
    - Success status
    """
    # This is a placeholder until we integrate with the actual bot_control.py
    # which should implement this function
    try:
        # Assuming bot_control.py has a send_message function
        from bot_control import send_message
        await send_message(message)
        return True
    except ImportError:
        # If bot_control.py doesn't have the function, log message as fallback
        logger.info(f"[TELEGRAM MESSAGE] {message}")
        return True
    except Exception as e:
        logger.error(f"Error sending Telegram message: {e}")
        return False

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the continuous token discovery pipeline")
    parser.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_INTERVAL_MINUTES,
        help=f"Interval between pipeline runs in minutes (default: {DEFAULT_INTERVAL_MINUTES})"
    )
    parser.add_argument(
        "--discovery_source",
        choices=["birdeye", "dexscreener_enhanced", "auto"],
        default=DEFAULT_DISCOVERY_SOURCE,
        help=f"Token discovery source (default: {DEFAULT_DISCOVERY_SOURCE})"
    )
    parser.add_argument(
        "--batch_size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help=f"Batch size for enhanced DexScreener discovery (default: {DEFAULT_BATCH_SIZE})"
    )
    parser.add_argument(
        "--max_signals",
        type=int,
        default=DEFAULT_MAX_SIGNALS_PER_RUN,
        help=f"Maximum signals to send per run (default: {DEFAULT_MAX_SIGNALS_PER_RUN})"
    )
    parser.add_argument(
        "--runtime",
        type=int,
        default=None,
        help="Maximum runtime in hours (default: indefinite)"
    )
    
    args = parser.parse_args()
    
    # Run the continuous pipeline
    asyncio.run(run_continuous_pipeline(
        interval_minutes=args.interval,
        discovery_source=args.discovery_source,
        batch_size=args.batch_size,
        max_signals_per_run=args.max_signals,
        max_runtime_hours=args.runtime
    ))
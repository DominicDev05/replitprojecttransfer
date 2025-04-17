"""
Complete Token Discovery Pipeline

This script runs the full discovery -> filtering -> verification pipeline
to identify promising memecoin investment opportunities.
"""

import os
import json
import logging
import asyncio
import argparse
from datetime import datetime
from typing import List, Dict, Any, Optional

# Import pipeline components
from enhanced_dexscreener_discovery import EnhancedDexScreenerDiscovery
from birdeye_discovery import TokenDiscovery as BirdEyeDiscovery
from resilient_discovery import ResilientDiscovery
from token_filter import filter_tokens, get_filter_stats
from token_verification import verify_tokens, save_verified_tokens

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline.log")
    ]
)
logger = logging.getLogger(__name__)

# Global stats
pipeline_stats = {
    "start_time": None,
    "end_time": None,
    "discovery": {
        "tokens_found": 0,
        "discovery_source": None,
        "duration_seconds": 0
    },
    "filtering": {
        "tokens_before_filtering": 0,
        "tokens_after_filtering": 0,
        "duration_seconds": 0
    },
    "verification": {
        "tokens_before_verification": 0,
        "tokens_after_verification": 0,
        "duration_seconds": 0
    }
}

def save_pipeline_results(tokens: List[Dict[str, Any]], directory: str = "data") -> str:
    """
    Save pipeline results to a file
    
    Parameters:
    - tokens: List of verified tokens
    - directory: Directory to save file in
    
    Returns:
    - Filename where tokens were saved
    """
    # Create directory if it doesn't exist
    os.makedirs(directory, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"{directory}/pipeline_results_{timestamp}.json"
    
    # Save to file
    with open(filename, "w") as f:
        json.dump({
            "timestamp": datetime.utcnow().isoformat(),
            "count": len(tokens),
            "tokens": tokens,
            "pipeline_stats": pipeline_stats
        }, f, indent=2)
    
    logger.info(f"Saved {len(tokens)} pipeline results to {filename}")
    return filename

async def run_discovery(discovery_source: str, batch_size: int = 10) -> List[Dict[str, Any]]:
    """
    Run token discovery using specified source
    
    Parameters:
    - discovery_source: Discovery source ('birdeye', 'dexscreener_enhanced', or 'auto')
    - batch_size: Batch size for enhanced DexScreener discovery
    
    Returns:
    - List of discovered tokens
    """
    logger.info(f"Starting token discovery using source: {discovery_source}")
    start_time = datetime.utcnow()
    discovered_tokens = []
    
    try:
        if discovery_source == "birdeye":
            logger.info("Using BirdEye discovery")
            birdeye = BirdEyeDiscovery()
            discovered_tokens = await birdeye.discover_tokens()
            await birdeye.close()
        elif discovery_source == "dexscreener_enhanced":
            logger.info(f"Using enhanced DexScreener discovery with batch size {batch_size}")
            dexscreener = EnhancedDexScreenerDiscovery(batch_size=batch_size)
            discovered_tokens = await dexscreener.discover_tokens()
            await dexscreener.close()
        elif discovery_source == "auto":
            logger.info("Using resilient discovery with fallback")
            resilient = ResilientDiscovery()
            discovered_tokens = await resilient.discover_tokens()
            await resilient.close()
        else:
            logger.error(f"Unknown discovery source: {discovery_source}")
            return []
    except Exception as e:
        logger.error(f"Error during token discovery: {e}")
        return []
    
    end_time = datetime.utcnow()
    duration_seconds = (end_time - start_time).total_seconds()
    
    pipeline_stats["discovery"] = {
        "tokens_found": len(discovered_tokens),
        "discovery_source": discovery_source,
        "duration_seconds": duration_seconds
    }
    
    logger.info(f"Discovery found {len(discovered_tokens)} tokens in {duration_seconds:.2f} seconds")
    return discovered_tokens

async def run_filtering(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Run token filtering
    
    Parameters:
    - tokens: List of tokens to filter
    
    Returns:
    - List of filtered tokens
    """
    if not tokens:
        logger.warning("No tokens to filter")
        return []
    
    logger.info(f"Starting token filtering for {len(tokens)} tokens")
    start_time = datetime.utcnow()
    
    pipeline_stats["filtering"]["tokens_before_filtering"] = len(tokens)
    
    filtered_tokens = filter_tokens(tokens)
    filter_stats = get_filter_stats()
    
    end_time = datetime.utcnow()
    duration_seconds = (end_time - start_time).total_seconds()
    
    pipeline_stats["filtering"]["tokens_after_filtering"] = len(filtered_tokens)
    pipeline_stats["filtering"]["duration_seconds"] = duration_seconds
    pipeline_stats["filtering"]["stats"] = filter_stats
    
    logger.info(f"Filtering completed: {len(filtered_tokens)} tokens passed in {duration_seconds:.2f} seconds")
    
    return filtered_tokens

async def run_verification(tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Run token verification
    
    Parameters:
    - tokens: List of tokens to verify
    
    Returns:
    - List of verified tokens
    """
    if not tokens:
        logger.warning("No tokens to verify")
        return []
    
    logger.info(f"Starting token verification for {len(tokens)} tokens")
    start_time = datetime.utcnow()
    
    pipeline_stats["verification"]["tokens_before_verification"] = len(tokens)
    
    verified_tokens = await verify_tokens(tokens)
    
    end_time = datetime.utcnow()
    duration_seconds = (end_time - start_time).total_seconds()
    
    pipeline_stats["verification"]["tokens_after_verification"] = len(verified_tokens)
    pipeline_stats["verification"]["duration_seconds"] = duration_seconds
    
    logger.info(f"Verification completed: {len(verified_tokens)} tokens passed in {duration_seconds:.2f} seconds")
    
    return verified_tokens

async def run_pipeline(discovery_source: str, batch_size: int) -> List[Dict[str, Any]]:
    """
    Run the complete pipeline
    
    Parameters:
    - discovery_source: Discovery source
    - batch_size: Batch size for enhanced DexScreener discovery
    
    Returns:
    - List of verified tokens
    """
    global pipeline_stats
    pipeline_stats["start_time"] = datetime.utcnow().isoformat()
    
    # Stage 1: Discovery
    discovered_tokens = await run_discovery(discovery_source, batch_size)
    
    # Stage 2: Filtering
    filtered_tokens = await run_filtering(discovered_tokens)
    
    # Stage 3: Verification
    verified_tokens = await run_verification(filtered_tokens)
    
    pipeline_stats["end_time"] = datetime.utcnow().isoformat()
    
    # Save results
    output_file = save_pipeline_results(verified_tokens)
    
    # Print summary
    duration = datetime.fromisoformat(pipeline_stats["end_time"]) - datetime.fromisoformat(pipeline_stats["start_time"])
    print(f"\nPipeline Summary:")
    print(f"Discovery: {pipeline_stats['discovery']['tokens_found']} tokens found ({pipeline_stats['discovery']['duration_seconds']:.2f}s)")
    print(f"Filtering: {pipeline_stats['filtering']['tokens_after_filtering']}/{pipeline_stats['filtering']['tokens_before_filtering']} tokens passed ({pipeline_stats['filtering']['duration_seconds']:.2f}s)")
    print(f"Verification: {pipeline_stats['verification']['tokens_after_verification']}/{pipeline_stats['verification']['tokens_before_verification']} tokens passed ({pipeline_stats['verification']['duration_seconds']:.2f}s)")
    print(f"Total duration: {duration.total_seconds():.2f} seconds")
    print(f"Results saved to: {output_file}")
    
    return verified_tokens

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the complete token discovery pipeline")
    parser.add_argument(
        "--discovery_source",
        choices=["birdeye", "dexscreener_enhanced", "auto"],
        default="dexscreener_enhanced",
        help="Token discovery source"
    )
    parser.add_argument(
        "--batch_size",
        type=int,
        default=20,
        help="Batch size for enhanced DexScreener discovery"
    )
    
    args = parser.parse_args()
    
    # Run the pipeline
    asyncio.run(run_pipeline(args.discovery_source, args.batch_size))
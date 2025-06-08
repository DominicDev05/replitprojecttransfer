"""
Run Discovery With Filtering

This script runs the entire discovery and filtering pipeline.
It first discovers tokens from various sources, then applies filtering criteria
to identify only the most promising candidates.

Usage:
    python run_discovery_with_filtering.py [--batch_size BATCH_SIZE] [--discovery_source SOURCE]
"""

import os
import sys
import json
import asyncio
import argparse
import logging
from datetime import datetime
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Import token discovery
try:
    from enhanced_dexscreener_discovery import discover_tokens as discover_dexscreener
except ImportError:
    logger.error("Cannot import enhanced_dexscreener_discovery module")
    discover_dexscreener = None

try:
    from improved_token_discovery import ImprovedTokenDiscovery
    has_improved_discovery = True
except ImportError:
    logger.warning("Cannot import improved_token_discovery module. Will use DexScreener only.")
    has_improved_discovery = False

# Import token filter
try:
    from token_filter import filter_tokens, save_filtered_tokens, get_filter_stats
except ImportError:
    logger.error("Cannot import token_filter module")
    sys.exit(1)

async def discover_and_filter(discovery_source="auto", batch_size=3):
    """
    Run the token discovery and filtering pipeline
    
    Parameters:
    - discovery_source: Source for token discovery ('auto', 'birdeye', 'dexscreener', 
                        'jupiter', 'dexscreener_enhanced')
    - batch_size: Batch size for discovery
    
    Returns:
    - Dictionary with discovery and filter results
    """
    pipeline_result = {
        "timestamp": datetime.utcnow().isoformat(),
        "discovery": {
            "source": discovery_source,
            "batch_size": batch_size,
            "tokens_found": 0,
            "elapsed_seconds": 0
        },
        "filter": {
            "tokens_passed": 0,
            "tokens_rejected": 0,
            "elapsed_seconds": 0
        },
        "tokens": [],
        "filtered_tokens": []
    }
    
    # Stage 1: Token Discovery
    logger.info(f"Starting token discovery using source: {discovery_source}")
    discovery_start = datetime.utcnow()
    discovered_tokens = []
    
    try:
        if discovery_source == "dexscreener_enhanced" and discover_dexscreener:
            # Use enhanced DexScreener discovery
            logger.info(f"Using enhanced DexScreener discovery with batch size {batch_size}")
            discovered_tokens = await discover_dexscreener(batch_size=batch_size)
        elif has_improved_discovery:
            # Use improved discovery with fallback
            logger.info(f"Using improved discovery with fallback")
            discovery = ImprovedTokenDiscovery()
            try:
                if discovery_source == "auto":
                    # Auto-select best source
                    discovered_tokens = await discovery.discover_tokens()
                else:
                    # Use specified source
                    if discovery_source == "birdeye" and discovery.birdeye:
                        discovered_tokens = await discovery._discover_with_birdeye()
                    elif discovery_source == "dexscreener":
                        discovered_tokens = await discovery._discover_with_dexscreener()
                    elif discovery_source == "jupiter":
                        discovered_tokens = await discovery._discover_with_jupiter()
                    else:
                        logger.warning(f"Unknown discovery source: {discovery_source}, falling back to auto")
                        discovered_tokens = await discovery.discover_tokens()
            finally:
                await discovery.close()
        else:
            # Fallback to basic DexScreener discovery (should never happen)
            logger.error("No suitable discovery method available")
            return pipeline_result
    except Exception as e:
        logger.error(f"Error in discovery stage: {str(e)}")
        return pipeline_result
        
    discovery_end = datetime.utcnow()
    discovery_elapsed = (discovery_end - discovery_start).total_seconds()
    
    # Update pipeline result
    pipeline_result["discovery"]["tokens_found"] = len(discovered_tokens)
    pipeline_result["discovery"]["elapsed_seconds"] = discovery_elapsed
    pipeline_result["tokens"] = discovered_tokens
    
    # Stage 2: Token Filtering
    logger.info(f"Starting token filtering for {len(discovered_tokens)} tokens")
    filter_start = datetime.utcnow()
    
    filtered_tokens = filter_tokens(discovered_tokens)
    
    filter_end = datetime.utcnow()
    filter_elapsed = (filter_end - filter_start).total_seconds()
    
    # Update pipeline result
    filter_stats = get_filter_stats()
    pipeline_result["filter"]["tokens_passed"] = filter_stats["passed_tokens"]
    pipeline_result["filter"]["tokens_rejected"] = filter_stats["rejected_tokens"]
    pipeline_result["filter"]["elapsed_seconds"] = filter_elapsed
    pipeline_result["filter"]["rejection_reasons"] = filter_stats["rejection_reasons"]
    pipeline_result["filtered_tokens"] = filtered_tokens
    
    # Complete pipeline
    logger.info(f"Pipeline complete: {len(discovered_tokens)} discovered, {len(filtered_tokens)} passed filtering")
    
    # Save results
    save_pipeline_results(pipeline_result)
    
    return pipeline_result

def save_pipeline_results(results: Dict[str, Any], directory: str = "data"):
    """
    Save pipeline results to a file
    
    Parameters:
    - results: Pipeline results dictionary
    - directory: Directory to save file in
    
    Returns:
    - Filename where results were saved
    """
    # Create directory if it doesn't exist
    os.makedirs(directory, exist_ok=True)
    
    # Generate filename
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"{directory}/pipeline_results_{timestamp}.json"
    
    # Save to file
    with open(filename, "w") as f:
        json.dump(results, f, indent=2)
    
    logger.info(f"Saved pipeline results to {filename}")
    
    # Also save filtered tokens separately
    if results["filtered_tokens"]:
        save_filtered_tokens(results["filtered_tokens"])
    
    return filename

def print_pipeline_summary(result):
    """Print a summary of the pipeline results"""
    print("\n" + "="*60)
    print(f"Pipeline Summary:")
    print("="*60)
    
    # Discovery summary
    print(f"\nDiscovery Stage:")
    print(f"  Source: {result['discovery']['source']}")
    print(f"  Batch Size: {result['discovery']['batch_size']}")
    print(f"  Tokens Found: {result['discovery']['tokens_found']}")
    print(f"  Time: {result['discovery']['elapsed_seconds']:.2f} seconds")
    
    # Filtering summary
    print(f"\nFiltering Stage:")
    print(f"  Tokens Passed: {result['filter']['tokens_passed']} ({result['filter']['tokens_passed']/result['discovery']['tokens_found']*100:.1f}% pass rate)")
    print(f"  Tokens Rejected: {result['filter']['tokens_rejected']}")
    print(f"  Time: {result['filter']['elapsed_seconds']:.2f} seconds")
    
    # Rejection reasons
    if "rejection_reasons" in result["filter"] and result["filter"]["rejection_reasons"]:
        print(f"\nRejection Reasons:")
        for reason, count in result["filter"]["rejection_reasons"].items():
            if count > 0:
                print(f"  {reason}: {count} tokens")
    
    # Filtered tokens preview
    if result["filtered_tokens"]:
        print(f"\nTop Filtered Tokens:")
        for i, token in enumerate(result["filtered_tokens"][:5]):
            print(f"  {i+1}. {token.get('symbol', 'Unknown')} ({token.get('name', 'Unknown')})")
            print(f"     Address: {token.get('address', 'Unknown')}")
            market_cap = token.get('market_cap', 0)
            if market_cap:
                print(f"     Market Cap: ${market_cap:,.2f}")
    else:
        print(f"\nNo tokens passed filtering criteria")
    
    print("\n" + "="*60)

if __name__ == "__main__":
    # Parse command line arguments
    parser = argparse.ArgumentParser(description="Run token discovery and filtering pipeline")
    parser.add_argument("--batch_size", type=int, default=5, help="Batch size for discovery")
    parser.add_argument("--discovery_source", type=str, default="dexscreener_enhanced", 
                      choices=["auto", "birdeye", "dexscreener", "jupiter", "dexscreener_enhanced"],
                      help="Source for token discovery")
    
    args = parser.parse_args()
    
    try:
        # Run pipeline
        result = asyncio.run(discover_and_filter(
            discovery_source=args.discovery_source,
            batch_size=args.batch_size
        ))
        
        # Print summary
        print_pipeline_summary(result)
        
        # Exit with success if tokens were found
        sys.exit(0 if result["filter"]["tokens_passed"] > 0 else 1)
        
    except KeyboardInterrupt:
        print("\nPipeline interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unhandled error: {str(e)}", exc_info=True)
        sys.exit(1)
"""
Run Enhanced DexScreener Discovery

This script runs the enhanced DexScreener token discovery process and displays the results.
It's optimized to find the newest and most promising memecoin tokens.

Usage:
    python run_enhanced_dexscreener.py [batch_size]
"""

import os
import sys
import json
import asyncio
import logging
from datetime import datetime
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Import the enhanced discovery module
try:
    from enhanced_dexscreener_discovery import discover_tokens, get_discovery_stats
except ImportError:
    logger.error("Cannot import enhanced_dexscreener_discovery module. Make sure it exists in the current directory.")
    sys.exit(1)

def save_discovery_results(tokens: List[Dict[str, Any]]):
    """Save discovery results to a file"""
    # Create data directory if it doesn't exist
    os.makedirs("data", exist_ok=True)
    
    # Generate filename with timestamp
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"data/dexscreener_tokens_{timestamp}.json"
    
    # Save tokens to file
    with open(filename, "w") as f:
        json.dump({
            "timestamp": datetime.utcnow().isoformat(),
            "count": len(tokens),
            "tokens": tokens,
            "stats": get_discovery_stats()
        }, f, indent=2)
    
    logger.info(f"Saved {len(tokens)} tokens to {filename}")
    return filename

def print_token_details(token: Dict[str, Any]):
    """Print detailed information about a token"""
    price_str = f"${token['price_usd']:.10f}" if token['price_usd'] < 0.01 else f"${token['price_usd']:.6f}"
    
    print(f"Token: {token['symbol']} ({token['name']})")
    print(f"Address: {token['address']}")
    print(f"Price: {price_str}")
    
    if 'market_cap' in token and token['market_cap'] > 0:
        print(f"Market Cap: ${token['market_cap']:,.2f}")
    
    if 'volume_24h' in token and token['volume_24h'] > 0:
        print(f"24h Volume: ${token['volume_24h']:,.2f}")
    
    if 'liquidity_usd' in token and token['liquidity_usd'] > 0:
        print(f"Liquidity: ${token['liquidity_usd']:,.2f}")
    
    if 'price_change_24h' in token:
        price_change = token['price_change_24h']
        change_str = f"{price_change:+.2f}%" if price_change != 0 else "0.00%"
        change_color = "\033[92m" if price_change > 0 else "\033[91m" if price_change < 0 else ""
        reset_color = "\033[0m"
        print(f"24h Change: {change_color}{change_str}{reset_color}")
    
    if 'created_at' in token and token['created_at']:
        print(f"Created: {token['created_at']}")
    
    print(f"Discovered: {token['discovered_at']}")
    print(f"Source: {token['source']}")
    print()

async def run_discovery(batch_size: int = 3):
    """Run the token discovery process"""
    try:
        logger.info(f"Starting enhanced DexScreener discovery with batch size {batch_size}")
        start_time = datetime.utcnow()
        
        # Run discovery
        tokens = await discover_tokens(batch_size=batch_size)
        
        # Calculate elapsed time
        elapsed_seconds = (datetime.utcnow() - start_time).total_seconds()
        tokens_per_minute = len(tokens) / (elapsed_seconds / 60) if elapsed_seconds > 0 else 0
        
        # Print summary
        print("\n" + "="*50)
        print(f"Discovery Summary:")
        print(f"Total tokens discovered: {len(tokens)}")
        print(f"Discovery time: {elapsed_seconds:.2f} seconds")
        print(f"Discovery rate: {tokens_per_minute:.2f} tokens per minute")
        
        # Print token details
        if tokens:
            print("\nTop 5 Discovered Tokens:")
            for i, token in enumerate(tokens[:5]):
                print(f"\n--- Token {i+1} of {len(tokens)} ---")
                print_token_details(token)
        
        # Save results
        if tokens:
            filename = save_discovery_results(tokens)
            print(f"\nResults saved to: {filename}")
        
        return tokens
        
    except Exception as e:
        logger.error(f"Error running discovery: {str(e)}")
        return []

if __name__ == "__main__":
    # Get batch size from command line arguments if provided
    batch_size = 3  # Default value
    if len(sys.argv) > 1:
        try:
            batch_size = int(sys.argv[1])
            # Ensure reasonable range
            batch_size = max(1, min(batch_size, 10))
        except ValueError:
            logger.warning(f"Invalid batch size: {sys.argv[1]}. Using default value of 3.")
    
    try:
        # Run discovery
        tokens = asyncio.run(run_discovery(batch_size))
        
        # Exit with success code if tokens were found
        sys.exit(0 if tokens else 1)
        
    except KeyboardInterrupt:
        print("\nDiscovery process interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unhandled error: {str(e)}", exc_info=True)
        sys.exit(1)
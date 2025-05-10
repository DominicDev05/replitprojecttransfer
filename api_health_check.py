"""
API Health Check

This script checks the health of both Jupiter and DexScreener APIs
with the updated endpoints and enhanced logging.
"""

import asyncio
import json
import time
import logging
import sys
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("api_health_check")

try:
    from jupiter_discovery import JupiterTokenDiscovery
    HAVE_JUPITER = True
except ImportError:
    logger.warning("Jupiter discovery module not available")
    HAVE_JUPITER = False

try:
    from dexscreener_discovery import DexScreenerDiscovery
    HAVE_DEXSCREENER = True
except ImportError:
    logger.warning("DexScreener discovery module not available")
    HAVE_DEXSCREENER = False


async def check_jupiter_health():
    """Check Jupiter API health"""
    if not HAVE_JUPITER:
        logger.error("Jupiter module not available")
        return False, "Module not available", None
    
    logger.info("Checking Jupiter API health...")
    start_time = time.time()
    token_count = 0
    
    try:
        # Initialize discovery
        discovery = JupiterTokenDiscovery()
        
        try:
            # Get all tokens
            tokens = await discovery.get_all_jupiter_tokens()
            elapsed_time = time.time() - start_time
            
            if tokens:
                token_count = len(tokens)
                logger.info(f"✓ Jupiter API healthy: Retrieved {token_count} tokens in {elapsed_time:.2f}s")
                
                # Show sample tokens
                if len(tokens) > 0:
                    sample = tokens[:3]
                    for token in sample:
                        logger.info(f"  - {token.get('symbol', 'N/A')} ({token.get('name', 'N/A')})")
                
                return True, f"Retrieved {token_count} tokens", tokens[:5]
            else:
                logger.error(f"✗ Jupiter API unhealthy: No tokens retrieved ({elapsed_time:.2f}s)")
                return False, "No tokens retrieved", None
                
        finally:
            await discovery.close()
            
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"✗ Jupiter API error: {str(e)} ({elapsed_time:.2f}s)")
        return False, str(e), None


async def check_dexscreener_health():
    """Check DexScreener API health"""
    if not HAVE_DEXSCREENER:
        logger.error("DexScreener module not available")
        return False, "Module not available", None
    
    logger.info("Checking DexScreener API health...")
    start_time = time.time()
    
    try:
        # Initialize discovery
        discovery = DexScreenerDiscovery()
        
        try:
            # Try multiple search terms in case one doesn't work
            search_terms = ["sol", "bonk", "wen", "pepe", "doge"]
            success = False
            
            for search_term in search_terms:
                logger.info(f"Searching DexScreener for '{search_term}'...")
                pairs = await discovery.search_tokens(search_term)
                
                if pairs:
                    success = True
                    logger.info(f"Found {len(pairs)} pairs for '{search_term}'")
                    break
                else:
                    logger.warning(f"No results found for '{search_term}', trying next term...")
                    # Add a short delay between searches to avoid rate limiting
                    await asyncio.sleep(2)
            elapsed_time = time.time() - start_time
            
            if pairs:
                pair_count = len(pairs)
                logger.info(f"✓ DexScreener API healthy: Found {pair_count} pairs for '{search_term}' in {elapsed_time:.2f}s")
                
                # Show sample pairs
                if len(pairs) > 0:
                    sample = pairs[:3]
                    for pair in sample:
                        base_token = pair.get('baseToken', {})
                        name = base_token.get('name', 'N/A')
                        symbol = base_token.get('symbol', 'N/A')
                        logger.info(f"  - {symbol} ({name})")
                
                return True, f"Found {pair_count} pairs", pairs[:5]
            else:
                logger.error(f"✗ DexScreener API unhealthy: No pairs found for '{search_term}' ({elapsed_time:.2f}s)")
                return False, f"No pairs found for '{search_term}'", None
                
        finally:
            await discovery.close()
            
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"✗ DexScreener API error: {str(e)} ({elapsed_time:.2f}s)")
        return False, str(e), None


async def main():
    """Run health checks and generate report"""
    start_time = datetime.now()
    logger.info(f"Starting API health checks at {start_time}")
    
    # Run checks concurrently
    jupiter_task = asyncio.create_task(check_jupiter_health())
    dexscreener_task = asyncio.create_task(check_dexscreener_health())
    
    # Wait for both tasks to complete
    jupiter_health, jupiter_message, jupiter_data = await jupiter_task
    dexscreener_health, dexscreener_message, dexscreener_data = await dexscreener_task
    
    # Generate health report
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()
    
    logger.info("\n===== API Health Report =====")
    logger.info(f"Timestamp: {end_time}")
    logger.info(f"Duration: {duration:.2f}s")
    logger.info(f"Jupiter API: {'✓ HEALTHY' if jupiter_health else '✗ UNHEALTHY'}")
    logger.info(f"  - {jupiter_message}")
    logger.info(f"DexScreener API: {'✓ HEALTHY' if dexscreener_health else '✗ UNHEALTHY'}")
    logger.info(f"  - {dexscreener_message}")
    
    # Save report to file
    report = {
        "timestamp": end_time.isoformat(),
        "duration": duration,
        "apis": {
            "jupiter": {
                "status": "healthy" if jupiter_health else "unhealthy",
                "message": jupiter_message,
                "sample_data": jupiter_data
            },
            "dexscreener": {
                "status": "healthy" if dexscreener_health else "unhealthy",
                "message": dexscreener_message,
                "sample_data": dexscreener_data
            }
        }
    }
    
    with open("api_health_status.json", "w") as f:
        json.dump(report, f, indent=2, default=str)
    
    logger.info(f"Health report saved to api_health_status.json")
    
    # Return exit code based on health
    return 0 if jupiter_health and dexscreener_health else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
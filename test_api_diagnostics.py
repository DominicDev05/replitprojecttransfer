"""
Test API Diagnostics

This script tests our enhanced API diagnostics logging for both Jupiter and DexScreener.
"""

import asyncio
import logging
import sys
import time
from datetime import datetime

from api_diagnostics import ApiDiagnostics, log_api_metrics

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_api_diagnostics")

# Import our enhanced token discovery modules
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


async def test_jupiter_diagnostics():
    """Test Jupiter API diagnostics"""
    if not HAVE_JUPITER:
        logger.warning("Jupiter discovery module not available, skipping test")
        return False
    
    logger.info("Testing Jupiter API diagnostics")
    
    # Initialize discovery module
    discovery = JupiterTokenDiscovery()
    
    try:
        # Get tokens from Jupiter
        start_time = time.time()
        tokens = await discovery.get_all_jupiter_tokens()
        elapsed_time = time.time() - start_time
        
        if tokens:
            logger.info(f"✓ Successfully retrieved {len(tokens)} tokens from Jupiter in {elapsed_time:.2f}s")
            # Print first token as example
            logger.info(f"Example token: {tokens[0].get('symbol', 'N/A')} ({tokens[0].get('name', 'N/A')})")
            return True
        else:
            logger.error(f"✗ Failed to retrieve tokens from Jupiter after {elapsed_time:.2f}s")
            return False
    except Exception as e:
        logger.error(f"✗ Error testing Jupiter diagnostics: {e}")
        return False
    finally:
        await discovery.close()


async def test_dexscreener_diagnostics():
    """Test DexScreener API diagnostics"""
    if not HAVE_DEXSCREENER:
        logger.warning("DexScreener discovery module not available, skipping test")
        return False
    
    logger.info("Testing DexScreener API diagnostics")
    
    # Initialize discovery module
    discovery = DexScreenerDiscovery()
    
    try:
        # Try a simple search
        search_term = "sol"  # Simple search term that should yield results
        start_time = time.time()
        results = await discovery.search_tokens(search_term)
        elapsed_time = time.time() - start_time
        
        if results:
            logger.info(f"✓ Successfully searched DexScreener for '{search_term}' in {elapsed_time:.2f}s")
            logger.info(f"Found {len(results)} results")
            # Print first result as example
            if results and len(results) > 0:
                first_result = results[0]
                logger.info(f"Example result: {first_result.get('baseToken', {}).get('symbol', 'N/A')}")
            return True
        else:
            logger.error(f"✗ No results found for search term '{search_term}' after {elapsed_time:.2f}s")
            return False
    except Exception as e:
        logger.error(f"✗ Error testing DexScreener diagnostics: {e}")
        return False
    finally:
        await discovery.close()


async def check_log_files():
    """Check if diagnostic log files were created"""
    import os
    
    log_files = [
        "logs/jupiter_api_detailed.log",
        "logs/dexscreener_api_detailed.log",
        "logs/api_diagnostics.log"
    ]
    
    log_status = []
    for log_file in log_files:
        if os.path.exists(log_file):
            size = os.path.getsize(log_file)
            log_status.append(f"✓ {log_file} exists ({size} bytes)")
        else:
            log_status.append(f"✗ {log_file} does not exist")
    
    return log_status


async def main():
    """Main test function"""
    start_time = datetime.now()
    logger.info(f"Starting API diagnostics tests at {start_time}")
    
    # Test in parallel for efficiency
    jupiter_task = asyncio.create_task(test_jupiter_diagnostics())
    dexscreener_task = asyncio.create_task(test_dexscreener_diagnostics())
    
    # Wait for both tests to complete
    jupiter_result = await jupiter_task
    dexscreener_result = await dexscreener_task
    
    # Check log files after tests
    log_status = await check_log_files()
    for status in log_status:
        logger.info(status)
    
    # Report overall results
    end_time = datetime.now()
    duration = (end_time - start_time).total_seconds()
    logger.info(f"API diagnostics tests completed in {duration:.2f}s")
    
    if jupiter_result and dexscreener_result:
        logger.info("✓ All API diagnostics tests passed")
        return 0
    else:
        tests = []
        if jupiter_result:
            tests.append("✓ Jupiter API")
        else:
            tests.append("✗ Jupiter API")
            
        if dexscreener_result:
            tests.append("✓ DexScreener API")
        else:
            tests.append("✗ DexScreener API")
            
        logger.info(f"API diagnostics tests results: {', '.join(tests)}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
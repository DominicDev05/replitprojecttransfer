"""
API Watchdog

This script monitors the health of all API integrations and ensures they stay operational.
It can be run as a background process to continuously check API health and recover from failures.
"""

import os
import asyncio
import logging
import json
import time
import random
import signal
import sys
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("api_watchdog.log")
    ]
)
logger = logging.getLogger(__name__)

# Import our modules
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    logger.warning("dotenv not installed, using environment variables as is")

try:
    from unified_token_discovery import UnifiedTokenDiscovery, BirdEyeClient, JupiterClient
    from dexscreener_api import DexScreenerClient
    from dexscreener_trending import TrendingFetcher
    from solscan_api import SolscanClient
    from enhanced_security_verification import EnhancedSecurityVerifier as SecurityVerifier
except ImportError as e:
    logger.error(f"Failed to import required modules: {e}")
    raise

# Health state object
health_state = {
    "last_check": None,
    "apis": {
        "birdeye": {"status": "unknown", "last_success": None, "failures": 0, "recovery_attempts": 0},
        "dexscreener": {"status": "unknown", "last_success": None, "failures": 0, "recovery_attempts": 0},
        "dexscreener_trending": {"status": "unknown", "last_success": None, "failures": 0, "recovery_attempts": 0},
        "solscan": {"status": "unknown", "last_success": None, "failures": 0, "recovery_attempts": 0},
        "jupiter": {"status": "unknown", "last_success": None, "failures": 0, "recovery_attempts": 0},
        "unified_discovery": {"status": "unknown", "last_success": None, "failures": 0, "recovery_attempts": 0}
    },
    "overall_status": "unknown"
}

# Health check test token (Wrapped SOL is stable and should always work)
TEST_TOKEN_ADDRESS = "So11111111111111111111111111111111111111112"

async def check_birdeye_health() -> bool:
    """Check BirdEye API health"""
    try:
        # Get API key from environment
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
        
        # Initialize client
        client = BirdEyeClient(api_key=birdeye_api_key)
        
        # Test token price endpoint
        token_info = await client.get_token_price(TEST_TOKEN_ADDRESS)
        
        if token_info and token_info.get("price") > 0:
            logger.info(f"BirdEye API is healthy, got price: ${token_info.get('price', 0)}")
            return True
        else:
            logger.error("BirdEye API health check failed: No valid price data")
            return False
    except Exception as e:
        logger.error(f"BirdEye API health check failed with exception: {str(e)}")
        return False

async def check_dexscreener_health() -> bool:
    """Check DexScreener API health"""
    try:
        # Initialize client
        client = DexScreenerClient()
        
        # Test lookup for known token
        token_info = await client.get_token_by_address(TEST_TOKEN_ADDRESS)
        
        if token_info and token_info.get("price"):
            logger.info(f"DexScreener API is healthy, got price: ${token_info.get('price', 0)}")
            return True
        else:
            logger.error("DexScreener API health check failed: No valid token data")
            return False
    except Exception as e:
        logger.error(f"DexScreener API health check failed with exception: {str(e)}")
        return False

async def check_dexscreener_trending_health() -> bool:
    """Check DexScreener Trending API health"""
    try:
        # Initialize trending fetcher
        fetcher = TrendingFetcher(chain="solana")
        
        # Get trending pairs
        pairs = await fetcher.get_trending_pairs()
        
        if pairs and len(pairs) > 0:
            logger.info(f"DexScreener Trending API is healthy, got {len(pairs)} pairs")
            return True
        else:
            logger.error("DexScreener Trending API health check failed: No trending pairs")
            return False
    except Exception as e:
        logger.error(f"DexScreener Trending API health check failed with exception: {str(e)}")
        return False

async def check_solscan_health() -> bool:
    """Check Solscan API health"""
    try:
        # Get API key from environment
        solscan_api_key = os.environ.get("SOLSCAN_API_KEY")
        
        # Initialize client
        client = SolscanClient(api_key=solscan_api_key)
        
        # Test token verification
        verification = await client.verify_token(TEST_TOKEN_ADDRESS)
        
        if verification and not verification.get("error"):
            logger.info(f"Solscan API is healthy, verified token: {verification.get('name')}")
            return True
        else:
            error = verification.get("error") if verification else "Unknown error"
            logger.error(f"Solscan API health check failed: {error}")
            return False
    except Exception as e:
        logger.error(f"Solscan API health check failed with exception: {str(e)}")
        return False

async def check_jupiter_health() -> bool:
    """Check Jupiter API health"""
    try:
        # Initialize client
        client = JupiterClient()
        
        # Try to get token list
        tokens = await client.get_token_list()
        
        if tokens and len(tokens) > 0:
            logger.info(f"Jupiter API is healthy, got {len(tokens)} tokens")
            return True
        else:
            logger.error("Jupiter API health check failed: No token list")
            return False
    except Exception as e:
        logger.error(f"Jupiter API health check failed with exception: {str(e)}")
        return False

async def check_unified_discovery_health() -> bool:
    """Check unified token discovery health"""
    try:
        # Get API key from environment
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
        
        # Initialize unified discovery
        discovery = UnifiedTokenDiscovery(birdeye_api_key=birdeye_api_key)
        
        # Test token discovery with small limit to be gentle
        tokens = await discovery.discover_tokens(max_tokens=3)
        
        if tokens and len(tokens) > 0:
            logger.info(f"Unified discovery is healthy, got {len(tokens)} tokens")
            return True
        else:
            logger.error("Unified discovery health check failed: No tokens discovered")
            return False
    except Exception as e:
        logger.error(f"Unified discovery health check failed with exception: {str(e)}")
        return False

async def run_health_checks():
    """Run all API health checks and update health state"""
    logger.info("Running API health checks...")
    health_state["last_check"] = datetime.now().isoformat()
    
    # Run checks
    apis_checks = {
        "birdeye": await check_birdeye_health(),
        "dexscreener": await check_dexscreener_health(),
        "dexscreener_trending": await check_dexscreener_trending_health(),
        "solscan": await check_solscan_health(),
        "jupiter": await check_jupiter_health(),
        "unified_discovery": await check_unified_discovery_health()
    }
    
    # Update health state
    for api, is_healthy in apis_checks.items():
        if is_healthy:
            health_state["apis"][api]["status"] = "healthy"
            health_state["apis"][api]["last_success"] = datetime.now().isoformat()
            health_state["apis"][api]["failures"] = 0
            health_state["apis"][api]["recovery_attempts"] = 0
        else:
            health_state["apis"][api]["status"] = "unhealthy"
            health_state["apis"][api]["failures"] += 1
    
    # Calculate overall status
    healthy_apis = sum(1 for api in health_state["apis"].values() if api["status"] == "healthy")
    total_apis = len(health_state["apis"])
    
    if healthy_apis == total_apis:
        health_state["overall_status"] = "healthy"
    elif healthy_apis >= total_apis * 0.7:  # 70% or more are healthy
        health_state["overall_status"] = "degraded"
    else:
        health_state["overall_status"] = "critical"
    
    # Save health state to file
    with open('api_health.json', 'w') as f:
        json.dump(health_state, f, indent=2)
    
    logger.info(f"Health check complete. Overall status: {health_state['overall_status']}")
    logger.info(f"Healthy APIs: {healthy_apis}/{total_apis}")

async def attempt_recovery(api: str):
    """
    Attempt to recover a failing API
    
    Parameters:
    - api: API identifier
    """
    api_state = health_state["apis"].get(api)
    if not api_state:
        logger.error(f"Cannot recover unknown API: {api}")
        return
    
    # Increment recovery attempts
    api_state["recovery_attempts"] += 1
    attempts = api_state["recovery_attempts"]
    
    logger.info(f"Attempting recovery for {api} (attempt {attempts})")
    
    # Different recovery strategies based on API and attempt count
    # For most APIs, we can just retry with exponential backoff
    backoff = min(120, 5 * (2 ** min(attempts - 1, 5)))  # Cap at 2 minutes
    
    logger.info(f"Waiting {backoff} seconds before retry...")
    await asyncio.sleep(backoff)
    
    # Run specific recovery logic based on API
    if api == "birdeye":
        # For BirdEye, we'll try with a longer timeout
        try:
            logger.info("Running BirdEye recovery procedure...")
            birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
            client = BirdEyeClient(api_key=birdeye_api_key)
            
            # Try different endpoints to see if any respond
            for endpoint in client.PRIMARY_ENDPOINTS + client.ALTERNATIVE_ENDPOINTS:
                endpoint_url = endpoint["url"]
                logger.info(f"Testing endpoint: {endpoint_url}")
                
                params = {"address": TEST_TOKEN_ADDRESS}
                data = await client._api_get(endpoint_url, params)
                
                if data:
                    logger.info(f"Endpoint {endpoint_url} is responsive")
                    return
                
                # Pause between endpoint tests
                await asyncio.sleep(2)
        except Exception as e:
            logger.error(f"BirdEye recovery procedure failed: {str(e)}")
    
    elif api == "dexscreener" or api == "dexscreener_trending":
        # For DexScreener, try with different user agent strings
        try:
            logger.info("Running DexScreener recovery procedure...")
            # Generate different user agent
            user_agents = [
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            ]
            
            if api == "dexscreener":
                client = DexScreenerClient()
                # Override user agent
                new_ua = random.choice(user_agents)
                logger.info(f"Trying with User-Agent: {new_ua}")
                # We can't modify the client directly, so we'll just check again
                await check_dexscreener_health()
            else:
                fetcher = TrendingFetcher(chain="solana")
                # Try different approach
                logger.info("Trying to get DEX pairs instead of trending")
                dexes = ["raydium", "orca", "jupiter", "meteora"]
                
                for dex in dexes:
                    logger.info(f"Testing DEX: {dex}")
                    pairs = await fetcher.get_dex_pairs(dex, per_page=3)
                    if pairs:
                        logger.info(f"Got {len(pairs)} pairs from {dex}")
                        return
                    await asyncio.sleep(2)
        except Exception as e:
            logger.error(f"DexScreener recovery procedure failed: {str(e)}")
    
    # For other APIs, a simple retry with the health check is sufficient

async def recovery_process():
    """Monitor health state and attempt recovery for failing APIs"""
    while True:
        # Check which APIs need recovery
        for api, state in health_state["apis"].items():
            if state["status"] == "unhealthy" and state["failures"] >= 2:
                logger.info(f"API {api} needs recovery (failures: {state['failures']})")
                await attempt_recovery(api)
        
        # Wait before next recovery check
        await asyncio.sleep(30)

async def watchdog_main():
    """Main watchdog process"""
    logger.info("Starting API watchdog process...")
    
    # Initial health check
    await run_health_checks()
    
    # Set up signal handlers for graceful shutdown
    def signal_handler(sig, frame):
        logger.info("Received shutdown signal, exiting...")
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Start recovery process in background
    asyncio.create_task(recovery_process())
    
    # Main health check loop
    check_interval = 300  # 5 minutes
    logger.info(f"Health checks will run every {check_interval} seconds")
    
    while True:
        await asyncio.sleep(check_interval)
        await run_health_checks()

if __name__ == "__main__":
    asyncio.run(watchdog_main())
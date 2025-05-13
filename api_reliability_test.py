"""
API Reliability Test

This script tests the reliability of API integration with the new error handling and fallback mechanisms.
"""

import os
import asyncio
import logging
import json
import time
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("api_reliability_test.log")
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

async def test_birdeye_api():
    """Test BirdEye API with enhanced error handling and fallbacks"""
    logger.info("=== Testing BirdEye API ===")
    
    # Get API key from environment
    birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
    if not birdeye_api_key:
        logger.warning("BIRDEYE_API_KEY not found in environment variables")
    
    # Initialize client
    client = BirdEyeClient(api_key=birdeye_api_key)
    
    # Test with a known token (Wrapped SOL)
    token_address = "So11111111111111111111111111111111111111112"
    
    # Test token price endpoint
    logger.info(f"Getting price data for {token_address}")
    token_info = await client.get_token_price(token_address)
    
    if token_info:
        logger.info(f"Successfully got token price: ${token_info.get('price', 0)}")
        logger.info(f"Token info: {json.dumps(token_info, indent=2)}")
        return True
    else:
        logger.error("Failed to get token price from BirdEye API")
        return False

async def test_dexscreener_api():
    """Test DexScreener API with enhanced error handling"""
    logger.info("=== Testing DexScreener API ===")
    
    # Initialize client
    client = DexScreenerClient()
    
    # Test token discovery
    logger.info("Testing token discovery...")
    tokens = await client.discover_new_tokens(max_tokens=5)
    
    if tokens and len(tokens) > 0:
        logger.info(f"Successfully discovered {len(tokens)} tokens")
        for i, token in enumerate(tokens[:3]):  # Show top 3
            logger.info(f"Token {i+1}: {token.get('symbol')} (${token.get('price', 0)})")
        
        # Test token lookup by address
        address = tokens[0]['address']
        logger.info(f"Looking up token by address: {address}")
        token_info = await client.get_token_by_address(address)
        
        if token_info:
            logger.info(f"Successfully looked up token: {token_info.get('symbol')}")
            logger.info(f"Token info: {json.dumps(token_info, indent=2)}")
            return True
        else:
            logger.error("Failed to look up token by address")
            return False
    else:
        logger.error("Failed to discover tokens from DexScreener API")
        return False

async def test_dexscreener_trending():
    """Test DexScreener trending endpoint with browser-like headers"""
    logger.info("=== Testing DexScreener Trending API ===")
    
    # Initialize trending fetcher
    fetcher = TrendingFetcher(chain="solana")
    
    # Get trending pairs
    logger.info("Getting trending pairs...")
    pairs = await fetcher.get_trending_pairs()
    
    if pairs and len(pairs) > 0:
        logger.info(f"Successfully got {len(pairs)} trending pairs")
        for i, pair in enumerate(pairs[:3]):  # Show top 3
            base_token = pair.get("baseToken", {})
            quote_token = pair.get("quoteToken", {})
            logger.info(f"Pair {i+1}: {base_token.get('symbol')}/{quote_token.get('symbol')}")
            logger.info(f"  Price: ${pair.get('priceUsd', 'N/A')}")
            logger.info(f"  Volume: ${pair.get('volume', {}).get('h24', 'N/A')}")
        
        # Try to get DEX pairs too
        logger.info("Getting pairs from specific DEX...")
        dex_pairs = await fetcher.get_dex_pairs("raydium", per_page=5)
        
        if dex_pairs and len(dex_pairs) > 0:
            logger.info(f"Successfully got {len(dex_pairs)} DEX pairs")
            return True
        else:
            logger.warning("Failed to get DEX pairs, but trending pairs successful")
            return True
    else:
        logger.error("Failed to get trending pairs")
        return False

async def test_solscan_api():
    """Test Solscan API with multiple endpoints and fallbacks"""
    logger.info("=== Testing Solscan API ===")
    
    # Get API key from environment
    solscan_api_key = os.environ.get("SOLSCAN_API_KEY")
    if not solscan_api_key:
        logger.warning("SOLSCAN_API_KEY not found in environment variables")
    
    # Initialize client
    client = SolscanClient(api_key=solscan_api_key)
    
    # Test with a known token (Wrapped SOL)
    token_address = "So11111111111111111111111111111111111111112"
    
    # Test token verification
    logger.info(f"Verifying token {token_address}")
    verification = await client.verify_token(token_address)
    
    if verification and not verification.get("error"):
        logger.info(f"Successfully verified token: {verification.get('name')} ({verification.get('symbol')})")
        logger.info(f"Verification status: {verification.get('verified', False)}")
        logger.info(f"Verification info: {json.dumps(verification, indent=2)}")
        return True
    else:
        error = verification.get("error") if verification else "Unknown error"
        logger.error(f"Failed to verify token: {error}")
        return False

async def test_security_verification():
    """Test security verification with Solscan integration"""
    logger.info("=== Testing Security Verification ===")
    
    # Initialize verifier
    verifier = SecurityVerifier()
    
    # Test with a known token (Wrapped SOL)
    token_address = "So11111111111111111111111111111111111111112"
    
    # Test token verification
    logger.info(f"Verifying security for token {token_address}")
    result = await verifier.verify_token(token_address)
    
    if result:
        logger.info(f"Security score: {result['security_score']}/100")
        logger.info(f"Risk level: {result['risk_level']}/5")
        logger.info(f"Is verified: {result['is_verified']}")
        logger.info(f"Warnings: {', '.join(result['warnings']) if result['warnings'] else 'None'}")
        logger.info(f"Data sources: {', '.join(result['data_sources'])}")
        return True
    else:
        logger.error("Failed to perform security verification")
        return False

async def test_unified_discovery():
    """Test unified token discovery with all integrated sources"""
    logger.info("=== Testing Unified Token Discovery ===")
    
    # Get API key from environment
    birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
    if not birdeye_api_key:
        logger.warning("BIRDEYE_API_KEY not found in environment variables")
    
    # Initialize unified discovery
    discovery = UnifiedTokenDiscovery(birdeye_api_key=birdeye_api_key)
    
    # Test token discovery
    logger.info("Discovering tokens...")
    tokens = await discovery.discover_tokens(max_age_hours=48, max_tokens=10)
    
    if tokens and len(tokens) > 0:
        logger.info(f"Successfully discovered {len(tokens)} tokens")
        for i, token in enumerate(tokens[:5]):  # Show top 5
            name = token.get("name", "Unknown")
            symbol = token.get("symbol", "???")
            price = token.get("price", 0)
            logger.info(f"Token {i+1}: {symbol} ({name}) - ${price}")
        return True
    else:
        logger.error("Failed to discover tokens")
        return False

async def run_all_tests():
    """Run all API reliability tests and report results"""
    start_time = time.time()
    logger.info("Starting API reliability tests...")
    
    # Store results
    results = {}
    
    # Test BirdEye API
    try:
        results["birdeye"] = await test_birdeye_api()
    except Exception as e:
        logger.error(f"Exception in BirdEye API test: {str(e)}")
        results["birdeye"] = False
    
    # Test DexScreener API
    try:
        results["dexscreener"] = await test_dexscreener_api()
    except Exception as e:
        logger.error(f"Exception in DexScreener API test: {str(e)}")
        results["dexscreener"] = False
    
    # Test DexScreener Trending
    try:
        results["dexscreener_trending"] = await test_dexscreener_trending()
    except Exception as e:
        logger.error(f"Exception in DexScreener Trending test: {str(e)}")
        results["dexscreener_trending"] = False
    
    # Test Solscan API
    try:
        results["solscan"] = await test_solscan_api()
    except Exception as e:
        logger.error(f"Exception in Solscan API test: {str(e)}")
        results["solscan"] = False
    
    # Test Security Verification
    try:
        results["security_verification"] = await test_security_verification()
    except Exception as e:
        logger.error(f"Exception in Security Verification test: {str(e)}")
        results["security_verification"] = False
    
    # Test Unified Discovery
    try:
        results["unified_discovery"] = await test_unified_discovery()
    except Exception as e:
        logger.error(f"Exception in Unified Discovery test: {str(e)}")
        results["unified_discovery"] = False
    
    # Calculate overall success rate
    success_count = sum(1 for result in results.values() if result)
    total_count = len(results)
    success_rate = (success_count / total_count) * 100 if total_count > 0 else 0
    
    # Print summary
    elapsed_time = time.time() - start_time
    logger.info("\n=== API Reliability Test Results ===")
    logger.info(f"Tests completed in {elapsed_time:.2f} seconds")
    logger.info(f"Overall success rate: {success_rate:.1f}% ({success_count}/{total_count})")
    
    for api, result in results.items():
        status = "✓ PASS" if result else "✗ FAIL"
        logger.info(f"{status}: {api}")
    
    logger.info("=== End of Test Results ===")
    
    return results

if __name__ == "__main__":
    asyncio.run(run_all_tests())
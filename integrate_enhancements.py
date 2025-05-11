"""
Integrate Enhanced Components

This script integrates the enhanced components we've developed:
1. API health monitoring
2. Enhanced DexScreener client
3. Improved memecoin detection
4. Optimized caching strategy

Running this script will update the necessary parts of the system to use these enhancements.
"""

import os
import sys
import asyncio
import logging
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("integration")

# Function to test API health monitoring
async def test_api_health_monitoring():
    """Test the API health monitoring system"""
    try:
        from api_health_monitor import get_api_health_monitor
        
        logger.info("Testing API health monitoring...")
        
        # Get the monitor instance
        monitor = get_api_health_monitor()
        
        # Start monitoring
        monitor.start_monitoring()
        
        # Wait for initial health check
        logger.info("Waiting for initial health check...")
        await asyncio.sleep(5)
        
        # Get and display health status
        health = monitor.get_all_health()
        
        logger.info("\nAPI Health Status:")
        logger.info("-" * 50)
        for api_name, api_state in health.items():
            status = api_state.get("status", "unknown")
            logger.info(f"{api_name}: {status}")
        
        logger.info("\nPreferred API order:")
        preferred = monitor.get_preferred_api_order(["dexscreener", "birdeye", "jupiter", "helius"])
        logger.info(", ".join(preferred))
        
        return True
    
    except Exception as e:
        logger.error(f"Error testing API health monitoring: {e}")
        return False

# Function to test enhanced DexScreener client
async def test_enhanced_dexscreener():
    """Test the enhanced DexScreener client"""
    try:
        from enhanced_dexscreener_api import EnhancedDexScreenerClient
        
        logger.info("Testing enhanced DexScreener client...")
        
        # Create client
        client = EnhancedDexScreenerClient()
        
        # Get health status
        logger.info("DexScreener client health status:")
        logger.info(client.get_health_status())
        
        # Test search
        logger.info("Searching for 'sol'...")
        tokens = await client.search_tokens("sol")
        if tokens:
            logger.info(f"Found {len(tokens)} tokens")
            for i, token in enumerate(tokens[:3]):
                logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')}")
        
        # Test recent pairs
        logger.info("Getting recent pairs...")
        pairs = await client.get_recent_pairs(limit=3)
        if pairs:
            logger.info(f"Found {len(pairs)} recent pairs")
        
        return True
    
    except Exception as e:
        logger.error(f"Error testing enhanced DexScreener client: {e}")
        return False

# Function to test memecoin analyzer
def test_memecoin_analyzer():
    """Test the memecoin analyzer"""
    try:
        from memecoin_analyzer import get_memecoin_analyzer
        
        logger.info("Testing memecoin analyzer...")
        
        # Get analyzer instance
        analyzer = get_memecoin_analyzer()
        
        # Test cases
        test_tokens = [
            {"name": "Solana", "symbol": "SOL", "expected": "low"},
            {"name": "BonkCoin", "symbol": "BONK", "expected": "high"},
            {"name": "Super Doge Moon", "symbol": "DOGE", "expected": "high"},
            {"name": "Decentralized Finance", "symbol": "DEFI", "expected": "low"}
        ]
        
        logger.info("Memecoin analysis results:")
        
        success = True
        for token in test_tokens:
            analysis = analyzer.estimate_memecoin_probability(
                "dummy_address",
                name=token["name"],
                symbol=token["symbol"]
            )
            
            result = analysis['classification']
            expected = token["expected"]
            
            logger.info(f"{token['symbol']} ({token['name']}): {result} (expected: {expected})")
            
            if result != expected:
                logger.warning(f"Unexpected result for {token['symbol']}")
                success = False
        
        return success
    
    except Exception as e:
        logger.error(f"Error testing memecoin analyzer: {e}")
        return False

# Function to update HeliusDiscovery to use memecoin analyzer
def update_helius_discovery():
    """Verify that HeliusDiscovery is using the memecoin analyzer"""
    try:
        import helius_discovery
        
        # Check if the necessary changes are already made
        with open("helius_discovery.py", "r") as f:
            content = f.read()
            
            if "from memecoin_analyzer import get_memecoin_analyzer" in content:
                logger.info("HeliusDiscovery already updated to use memecoin analyzer")
                return True
            else:
                logger.warning("HeliusDiscovery not updated to use memecoin analyzer")
                return False
    
    except Exception as e:
        logger.error(f"Error checking HeliusDiscovery: {e}")
        return False

# Main integration function
async def integrate_enhancements():
    """Integrate all enhanced components"""
    integration_results = {}
    
    # Step 1: Test API health monitoring
    logger.info("Step 1: Testing API health monitoring...")
    integration_results["api_health_monitoring"] = await test_api_health_monitoring()
    
    # Step 2: Test enhanced DexScreener client
    logger.info("\nStep 2: Testing enhanced DexScreener client...")
    integration_results["enhanced_dexscreener"] = await test_enhanced_dexscreener()
    
    # Step 3: Test memecoin analyzer
    logger.info("\nStep 3: Testing memecoin analyzer...")
    integration_results["memecoin_analyzer"] = test_memecoin_analyzer()
    
    # Step 4: Verify HeliusDiscovery update
    logger.info("\nStep 4: Verifying HeliusDiscovery update...")
    integration_results["helius_discovery_update"] = update_helius_discovery()
    
    # Display integration results
    logger.info("\nIntegration Results:")
    logger.info("-" * 50)
    all_successful = True
    for component, success in integration_results.items():
        status = "✅ SUCCESS" if success else "❌ FAILED"
        logger.info(f"{component}: {status}")
        all_successful = all_successful and success
    
    if all_successful:
        logger.info("\n🎉 All enhancements successfully integrated!")
    else:
        logger.warning("\n⚠️ Some enhancements failed to integrate properly")
    
    return all_successful

# Run the integration if the script is executed directly
if __name__ == "__main__":
    asyncio.run(integrate_enhancements())
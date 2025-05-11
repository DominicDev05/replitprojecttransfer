"""
Verify Optimized Helius Integration

This script verifies that the hybrid token pipeline is correctly using the optimized Helius discovery.
"""

import inspect
import logging
from hybrid_token_pipeline import HybridPipeline

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def verify_integration():
    """Verify that the hybrid pipeline is using the optimized Helius discovery"""
    pipeline = HybridPipeline()
    
    # Get the helius_discovery instance
    helius_discovery = pipeline.helius_discovery
    
    # Check its class name
    class_name = helius_discovery.__class__.__name__
    
    logger.info(f"Helius discovery class: {class_name}")
    
    # Check if it has the optimized methods
    has_adaptive_sleep = hasattr(helius_discovery, '_adaptive_sleep')
    has_discovery_stats = hasattr(helius_discovery, 'discovery_stats')
    
    logger.info(f"Has adaptive sleep: {has_adaptive_sleep}")
    logger.info(f"Has discovery stats: {has_discovery_stats}")
    
    # Verify source code
    source = inspect.getsource(helius_discovery.__class__)
    is_optimized = "Optimized" in source and "memecoin_probability" in source
    
    logger.info(f"Contains optimization markers: {is_optimized}")
    
    # Overall assessment
    if class_name == "OptimizedHeliusDiscovery" and has_adaptive_sleep and has_discovery_stats and is_optimized:
        logger.info("✅ SUCCESS: Hybrid pipeline is using the optimized Helius discovery")
        return True
    else:
        logger.warning("⚠️ WARNING: Hybrid pipeline may not be using the fully optimized Helius discovery")
        return False

if __name__ == "__main__":
    verify_integration()

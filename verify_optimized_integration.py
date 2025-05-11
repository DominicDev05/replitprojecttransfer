"""
Verify Optimized Helius Integration

This script verifies that the hybrid token pipeline is correctly using the optimized Helius discovery.
"""

import inspect
import logging
import importlib
import sys

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def verify_integration():
    """Verify that the hybrid pipeline is using the optimized Helius discovery"""
    # Check the imports in hybrid_token_pipeline.py
    logger.info("Checking imports in hybrid_token_pipeline.py...")
    
    # First check if helius_discovery module has the optimized implementation
    helius_module = importlib.import_module("helius_discovery")
    
    if not hasattr(helius_module, "HeliusDiscovery"):
        logger.error("❌ HeliusDiscovery class not found in helius_discovery module")
        return False
    
    # Get the HeliusDiscovery class
    helius_discovery_class = helius_module.HeliusDiscovery
    
    # Check if this is the optimized implementation
    has_adaptive_sleep = hasattr(helius_discovery_class, '_adaptive_sleep')
    has_discovery_stats = "discovery_stats" in inspect.getsource(helius_discovery_class.__init__)
    
    logger.info(f"HeliusDiscovery has _adaptive_sleep method: {has_adaptive_sleep}")
    logger.info(f"HeliusDiscovery has discovery_stats: {has_discovery_stats}")
    
    # Check for memecoin_probability in the implementation
    source_code = inspect.getsource(helius_discovery_class)
    has_memecoin_probability = "memecoin_probability" in source_code
    has_extract_tokens = "_extract_tokens_from_transaction" in source_code
    
    logger.info(f"Contains memecoin_probability: {has_memecoin_probability}")
    logger.info(f"Contains _extract_tokens_from_transaction: {has_extract_tokens}")
    
    # Check if it has backwards compatibility alias
    has_compatibility = hasattr(helius_module, "OptimizedHeliusDiscovery")
    logger.info(f"Has backwards compatibility alias (OptimizedHeliusDiscovery): {has_compatibility}")
    
    # Also check if hybrid_token_pipeline is importing the optimized version
    with open("hybrid_token_pipeline.py", "r") as f:
        hybrid_code = f.read()
        
    has_import = "from helius_discovery import OptimizedHeliusDiscovery as HeliusDiscovery" in hybrid_code
    logger.info(f"Hybrid pipeline imports optimized implementation: {has_import}")
    
    # Overall assessment
    is_optimized = (has_adaptive_sleep and has_discovery_stats and has_memecoin_probability 
                   and has_extract_tokens and has_compatibility and has_import)
    
    if is_optimized:
        logger.info("✅ SUCCESS: The optimized Helius discovery implementation is properly integrated")
        return True
    else:
        logger.warning("⚠️ WARNING: The Helius discovery implementation may not be fully optimized or properly integrated")
        return False

if __name__ == "__main__":
    verify_integration()

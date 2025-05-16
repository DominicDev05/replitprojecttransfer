"""
Run Self-Healing Script

This script manually triggers the self-healing pipeline to diagnose and fix API issues.
Use this when you want to force an immediate self-healing check outside the normal cycle.
"""

import asyncio
import logging
import sys
import time
import traceback

from api_self_diagnostics import ApiDiagnostics
from token_discovery_diagnostics import TokenDiscoveryDiagnostics
from api_self_healing_pipeline import SelfHealingPipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("manual_healing.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("run_self_healing")

async def run_self_healing():
    """Run the self-healing pipeline manually"""
    start_time = time.time()
    logger.info("Starting manual self-healing run...")
    
    # Create pipeline components
    healing_pipeline = SelfHealingPipeline()
    
    try:
        # Run monitor_and_heal
        await healing_pipeline.monitor_and_heal()
        
        # Calculate runtime
        runtime = time.time() - start_time
        logger.info(f"Self-healing process completed in {runtime:.2f} seconds")
        
    except Exception as e:
        logger.error(f"Error running self-healing: {e}")
        logger.error(traceback.format_exc())
    
if __name__ == "__main__":
    asyncio.run(run_self_healing())
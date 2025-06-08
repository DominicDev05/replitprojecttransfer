#!/usr/bin/env python3
"""
Integrate Autonomous API Discovery

This script integrates the autonomous API discovery system with the existing
token discovery pipeline for enhanced reliability and self-healing capabilities.
"""

import asyncio
import logging
import sys

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/integration.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("integration")

# Import the autonomous API discovery system
from autonomous_api_discovery import initialize as init_api_discovery
from autonomous_api_discovery import get_best_endpoint, get_endpoint_status

# Import the API fallback manager
from api_fallback_manager import ApiFallbackManager

async def integrate_autonomous_discovery():
    """Integrate the autonomous API discovery system with the existing pipeline"""
    logger.info("Starting integration of autonomous API discovery")
    
    # Initialize the autonomous API discovery system
    await init_api_discovery()
    
    # Initialize the API fallback manager
    fallback_manager = ApiFallbackManager()
    
    # Wait for initial discovery to complete
    logger.info("Waiting for initial API endpoint discovery...")
    await asyncio.sleep(5)
    
    # Get the status of discovered endpoints
    endpoint_status = get_endpoint_status()
    logger.info(f"Discovered {sum(s['working_count'] for s in endpoint_status.values())} working endpoints across {len(endpoint_status)} services")
    
    # Log details of discovered endpoints
    for service, status in endpoint_status.items():
        logger.info(f"{service}: {status['working_count']} working endpoints")
        for endpoint in status['endpoints']:
            logger.info(f"  - {endpoint['url']} (reliability: {endpoint['reliability']})")
    
    # Integration complete
    logger.info("Autonomous API discovery integration complete")
    
    # Return success
    return True

# Function to update service endpoint in runtime
async def update_service_endpoint(service_name):
    """
    Update the endpoint for a service in runtime when needed.
    
    Args:
        service_name: Name of the service to update
    
    Returns:
        The new endpoint URL or None if no working endpoint was found
    """
    try:
        # Get the best working endpoint for the service
        best_endpoint = await get_best_endpoint(service_name)
        
        if best_endpoint:
            logger.info(f"Updated {service_name} endpoint to: {best_endpoint}")
            
            # Configure service with new endpoint
            if service_name == "birdeye":
                # Import and update BirdEye API
                import birdeye_api_v2
                if hasattr(birdeye_api_v2, 'UPDATE_BASE_URL'):
                    birdeye_api_v2.UPDATE_BASE_URL(best_endpoint)
                    logger.info(f"Updated BirdEye base URL to {best_endpoint}")
            
            elif service_name == "dexscreener":
                # Update DexScreener endpoint
                import optimized_dex_discovery
                if hasattr(optimized_dex_discovery, 'DEXSCREENER_API_URL'):
                    optimized_dex_discovery.DEXSCREENER_API_URL = best_endpoint
                    logger.info(f"Updated DexScreener base URL to {best_endpoint}")
            
            elif service_name == "jupiter":
                # Update Jupiter endpoint
                import fixed_jupiter_processor
                if hasattr(fixed_jupiter_processor, 'set_base_url'):
                    fixed_jupiter_processor.set_base_url(best_endpoint)
                    logger.info(f"Updated Jupiter base URL to {best_endpoint}")
            
            elif service_name == "solscan":
                # Update SolScan endpoint
                import adaptive_solscan_client
                if hasattr(adaptive_solscan_client, 'update_base_url'):
                    adaptive_solscan_client.update_base_url(best_endpoint)
                    logger.info(f"Updated SolScan base URL to {best_endpoint}")
            
            return best_endpoint
        else:
            logger.warning(f"No working endpoint found for {service_name}")
            return None
    
    except Exception as e:
        logger.error(f"Error updating {service_name} endpoint: {e}")
        return None

if __name__ == "__main__":
    asyncio.run(integrate_autonomous_discovery())
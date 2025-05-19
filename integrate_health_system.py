"""
API Health System Integration

This module integrates the enhanced API health monitoring and self-healing system
with the existing token discovery pipeline. It provides hooks for the pipeline
to check API health and trigger self-healing when needed.
"""

import os
import asyncio
import logging
import time
import json
from typing import Dict, List, Any, Optional, Tuple

# Import health monitoring components
from enhanced_api_health_monitor import health_monitor
from enhanced_api_endpoint_discovery import endpoint_discovery
from enhanced_api_self_healing import healing_system

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_health_integration.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_health_integration")

class APIHealthIntegration:
    """
    Integrates the enhanced API health monitoring and self-healing system
    with the existing token discovery pipeline.
    """
    
    def __init__(self):
        """Initialize the API health integration"""
        logger.info("Initializing API Health Integration")
        
        # Components
        self.health_monitor = health_monitor
        self.endpoint_discovery = endpoint_discovery
        self.healing_system = healing_system
        
        # Status file
        self.status_file = os.path.join("data", "api_health_status.json")
        
        # Create data directories
        os.makedirs("data", exist_ok=True)
        
        # Initialize components
        self._initialize()
        
    def _initialize(self):
        """Initialize components"""
        # Make sure status file exists
        if not os.path.exists(self.status_file):
            self._save_status({
                "timestamp": time.time(),
                "services": {
                    "birdeye": {"status": "unknown"},
                    "dexscreener": {"status": "unknown"},
                    "goplus": {"status": "unknown"},
                    "jupiter": {"status": "unknown"},
                    "solscan": {"status": "unknown"},
                    "helius": {"status": "unknown"},
                    "tweetscout": {"status": "unknown"}
                }
            })
    
    def _save_status(self, status: Dict[str, Any]):
        """Save status to file"""
        try:
            with open(self.status_file, "w") as f:
                json.dump(status, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving status: {e}")
    
    def _load_status(self) -> Dict[str, Any]:
        """Load status from file"""
        try:
            if os.path.exists(self.status_file):
                with open(self.status_file, "r") as f:
                    return json.load(f)
            return {
                "timestamp": time.time(),
                "services": {}
            }
        except Exception as e:
            logger.error(f"Error loading status: {e}")
            return {
                "timestamp": time.time(),
                "services": {}
            }
    
    async def check_api_health(self, service: str) -> Dict[str, Any]:
        """
        Check API health for a service.
        
        Args:
            service: Service name
            
        Returns:
            Health status for the service
        """
        try:
            # Check if recent status exists
            status = self._load_status()
            service_status = status.get("services", {}).get(service, {})
            status_time = status.get("timestamp", 0)
            
            # If status is recent (within 5 minutes) and not unknown, return it
            if time.time() - status_time < 300 and service_status.get("status") != "unknown":
                return service_status
            
            # Otherwise, check health
            logger.info(f"Checking API health for {service}")
            
            # Diagnose service
            diagnosis = await health_monitor.diagnose_service(service)
            
            # Process diagnosis results
            health_monitor._process_diagnosis_results(service, diagnosis)
            
            # Check if healing is needed
            if diagnosis.get("status") in ["critical", "degraded"]:
                # Only proceed with healing if it's allowed
                if healing_system.can_attempt_healing(service):
                    # Attempt healing
                    healing_result = await healing_system.heal_service(service, diagnosis)
                    
                    if healing_result.is_success:
                        logger.info(f"Successfully healed {service} API service")
                        
                        # Re-diagnose service after healing
                        diagnosis = await health_monitor.diagnose_service(service)
                        health_monitor._process_diagnosis_results(service, diagnosis)
                    elif healing_result.is_partial:
                        logger.info(f"Partially healed {service} API service")
                    else:
                        logger.warning(f"Failed to heal {service} API service")
                        
                        # If healing failed, try to discover new endpoints
                        await endpoint_discovery.discover_service_endpoints(service)
            
            # Save updated status
            health_monitor.save_health_status()
            
            # Return service status
            return health_monitor.health_status.get(service, {})
            
        except Exception as e:
            logger.error(f"Error checking API health for {service}: {e}")
            return {"status": "unknown", "error": str(e)}
    
    async def get_best_endpoint(self, service: str) -> Optional[str]:
        """
        Get the best endpoint for a service.
        
        Args:
            service: Service name
            
        Returns:
            Best endpoint for the service or None if no endpoints available
        """
        try:
            # Ensure endpoint discovery has a session
            await endpoint_discovery.ensure_session()
            
            # Get best endpoint
            return endpoint_discovery.get_best_endpoint_for_service(service)
            
        except Exception as e:
            logger.error(f"Error getting best endpoint for {service}: {e}")
            return None
    
    async def handle_api_error(self, service: str, error: Exception, endpoint: str = None) -> Dict[str, Any]:
        """
        Handle an API error for a service.
        
        Args:
            service: Service name
            error: Error that occurred
            endpoint: Endpoint that caused the error (optional)
            
        Returns:
            Result of error handling
        """
        try:
            logger.warning(f"Handling API error for {service}: {error}")
            
            # Create error diagnosis
            diagnosis = {
                "status": "critical",
                "message": str(error),
                "endpoints": []
            }
            
            if endpoint:
                diagnosis["endpoints"].append({
                    "url": endpoint,
                    "base_url": endpoint.split("/")[0] + "//" + endpoint.split("/")[2],
                    "status": "unhealthy",
                    "error": str(error)
                })
            
            # Check if healing is allowed
            if healing_system.can_attempt_healing(service):
                # Attempt healing
                healing_result = await healing_system.heal_service(service, diagnosis)
                
                if healing_result.is_success:
                    logger.info(f"Successfully healed {service} API service after error")
                    return {
                        "success": True,
                        "message": f"Successfully healed {service} API service"
                    }
                elif healing_result.is_partial:
                    logger.info(f"Partially healed {service} API service after error")
                    return {
                        "success": True,
                        "message": f"Partially healed {service} API service"
                    }
                else:
                    logger.warning(f"Failed to heal {service} API service after error")
                    
                    # If healing failed, try to discover new endpoints
                    new_endpoints = await endpoint_discovery.discover_service_endpoints(service)
                    
                    if new_endpoints:
                        logger.info(f"Discovered {len(new_endpoints)} new endpoints for {service}")
                        return {
                            "success": True,
                            "message": f"Discovered new endpoints for {service}",
                            "endpoints": new_endpoints
                        }
                    else:
                        logger.warning(f"No new endpoints discovered for {service}")
                        return {
                            "success": False,
                            "message": f"No working endpoints found for {service}"
                        }
            else:
                logger.warning(f"Healing not allowed for {service} at this time")
                return {
                    "success": False,
                    "message": f"Healing not allowed for {service} at this time"
                }
            
        except Exception as e:
            logger.error(f"Error handling API error for {service}: {e}")
            return {
                "success": False,
                "message": f"Error handling API error: {e}"
            }
    
    async def check_all_services(self) -> Dict[str, Dict[str, Any]]:
        """
        Check health of all services.
        
        Returns:
            Health status for all services
        """
        services = [
            "birdeye",
            "dexscreener",
            "goplus",
            "jupiter",
            "solscan",
            "helius",
            "tweetscout"
        ]
        
        results = {}
        
        for service in services:
            results[service] = await self.check_api_health(service)
            
        return results
    
    def get_service_status(self, service: str) -> str:
        """
        Get status for a service.
        
        Args:
            service: Service name
            
        Returns:
            Status of the service (healthy, degraded, critical, unknown)
        """
        status = self._load_status()
        return status.get("services", {}).get(service, {}).get("status", "unknown")
    
    def is_service_healthy(self, service: str) -> bool:
        """
        Check if a service is healthy.
        
        Args:
            service: Service name
            
        Returns:
            True if the service is healthy
        """
        return self.get_service_status(service) == "healthy"
    
    def get_working_services(self) -> List[str]:
        """
        Get list of working services.
        
        Returns:
            List of working service names
        """
        status = self._load_status()
        return [
            service for service, data in status.get("services", {}).items()
            if data.get("status") == "healthy"
        ]

# Global instance
api_health = APIHealthIntegration()

async def check_and_heal_service(service: str) -> Dict[str, Any]:
    """
    Check and heal a service.
    
    Args:
        service: Service name
        
    Returns:
        Health status for the service
    """
    return await api_health.check_api_health(service)

async def check_all_services() -> Dict[str, Dict[str, Any]]:
    """
    Check health of all services.
    
    Returns:
        Health status for all services
    """
    return await api_health.check_all_services()

async def get_best_endpoint(service: str) -> Optional[str]:
    """
    Get the best endpoint for a service.
    
    Args:
        service: Service name
        
    Returns:
        Best endpoint for the service or None if no endpoints available
    """
    return await api_health.get_best_endpoint(service)

async def handle_api_error(service: str, error: Exception, endpoint: str = None) -> Dict[str, Any]:
    """
    Handle an API error for a service.
    
    Args:
        service: Service name
        error: Error that occurred
        endpoint: Endpoint that caused the error (optional)
        
    Returns:
        Result of error handling
    """
    return await api_health.handle_api_error(service, error, endpoint)

def is_service_healthy(service: str) -> bool:
    """
    Check if a service is healthy.
    
    Args:
        service: Service name
        
    Returns:
        True if the service is healthy
    """
    return api_health.is_service_healthy(service)

async def test_integration():
    """Test the integration"""
    try:
        # Check all services
        results = await check_all_services()
        
        print("Service Health Status:")
        for service, status in results.items():
            print(f"  {service}: {status.get('status', 'unknown')}")
            
        # Get best endpoint for BirdEye
        best_endpoint = await get_best_endpoint("birdeye")
        print(f"Best BirdEye endpoint: {best_endpoint}")
        
    except Exception as e:
        logger.error(f"Error testing integration: {e}")

if __name__ == "__main__":
    try:
        asyncio.run(test_integration())
    except KeyboardInterrupt:
        logger.info("Integration test interrupted")
    except Exception as e:
        logger.error(f"Error in integration test: {e}")
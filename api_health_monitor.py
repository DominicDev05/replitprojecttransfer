"""
API Health Monitor

This module monitors the health of various API services and triggers
self-healing processes when issues are detected.
"""

import os
import json
import time
import asyncio
import logging
import traceback
from typing import Dict, List, Any, Optional, Tuple

from api_self_diagnostics import ApiDiagnostics
from api_self_healing_pipeline import SelfHealingPipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_health_monitor.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_health_monitor")

class APIHealthMonitor:
    """
    Monitors the health of API services and triggers self-healing processes.
    """
    
    def __init__(self):
        """Initialize the API health monitor"""
        logger.info("Initializing API Health Monitor")
        
        # Services to monitor
        self.services = [
            "birdeye",
            "dexscreener",
            "goplus",
            "jupiter",
            "solscan",
            "helius"
        ]
        
        # Health status for each service
        self.health_status = {}
        
        # Last healing attempt timestamp for each service
        self.last_healing_attempt = {}
        
        # Healing interval in seconds
        self.healing_interval = 3600  # 1 hour
        
        # Health check interval in seconds
        self.health_check_interval = 300  # 5 minutes
        
        # Maximum consecutive failures before triggering healing
        self.max_failures = 3
        
        # Consecutive failures for each service
        self.consecutive_failures = {}
        
        # Diagnostics and healing components
        self.diagnostics = ApiDiagnostics()
        self.healing_pipeline = SelfHealingPipeline()
        
        # Initialize health status
        for service in self.services:
            self.health_status[service] = {
                "status": "unknown",
                "last_check": 0,
                "details": {}
            }
            self.last_healing_attempt[service] = 0
            self.consecutive_failures[service] = 0
        
        # Ensure directories exist
        os.makedirs("data", exist_ok=True)
        os.makedirs("data/diagnostics", exist_ok=True)
        
    async def start_monitoring(self):
        """Start monitoring API health"""
        logger.info("Starting API health monitoring")
        
        while True:
            try:
                # Check health of all services
                await self.check_all_services()
                
                # Save health status to file
                self.save_health_status()
                
                # Wait before next check
                await asyncio.sleep(self.health_check_interval)
                
            except asyncio.CancelledError:
                logger.info("API health monitoring cancelled")
                break
                
            except Exception as e:
                logger.error(f"Error in API health monitoring: {e}")
                logger.error(traceback.format_exc())
                await asyncio.sleep(60)  # Wait a bit before retrying
                
    async def check_all_services(self):
        """Check health of all services"""
        logger.info("Checking health of all API services...")
        
        # Run diagnostics on all services
        diagnostic_results = await self.diagnostics.diagnose_all_services()
        
        # Process diagnostic results
        if "services" in diagnostic_results:
            for service, result in diagnostic_results["services"].items():
                self.process_service_diagnostics(service, result)
                
        # Log summary
        healthy_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "healthy")
        degraded_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "degraded")
        critical_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "critical")
        unknown_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "unknown")
        
        logger.info(f"API Health Status: {healthy_count} healthy, {degraded_count} degraded, {critical_count} critical, {unknown_count} unknown")
                
    def process_service_diagnostics(self, service: str, diagnosis: Dict[str, Any]):
        """
        Process diagnostic results for a service.
        
        Args:
            service: Service name
            diagnosis: Diagnostic results for the service
        """
        status = diagnosis.get("status", "unknown")
        
        # Update health status
        self.health_status[service] = {
            "status": status,
            "last_check": time.time(),
            "details": diagnosis
        }
        
        # Check if healing is needed
        if status in ["critical", "degraded"]:
            # Increment consecutive failures
            self.consecutive_failures[service] += 1
            
            # Log failures
            logger.warning(f"{service} API service is {status} (failure {self.consecutive_failures[service]}/{self.max_failures})")
            
            # Check if healing should be triggered
            if self.consecutive_failures[service] >= self.max_failures:
                # Check healing interval
                if time.time() - self.last_healing_attempt.get(service, 0) >= self.healing_interval:
                    # Trigger healing process
                    asyncio.create_task(self.heal_service(service, diagnosis))
                    
                    # Reset consecutive failures
                    self.consecutive_failures[service] = 0
                else:
                    # Log that healing is on cooldown
                    cooldown_remaining = int(self.healing_interval - (time.time() - self.last_healing_attempt.get(service, 0)))
                    logger.info(f"Healing for {service} API is on cooldown ({cooldown_remaining} seconds remaining)")
        else:
            # Reset consecutive failures for healthy services
            self.consecutive_failures[service] = 0
            
    async def heal_service(self, service: str, diagnosis: Dict[str, Any]):
        """
        Heal a service.
        
        Args:
            service: Service name
            diagnosis: Diagnostic results for the service
        """
        logger.info(f"Attempting to heal {service} API service...")
        
        # Update last healing attempt timestamp
        self.last_healing_attempt[service] = time.time()
        
        try:
            # Call appropriate healing method based on service
            result = None
            if service == "birdeye":
                result, _ = await self.healing_pipeline.heal_birdeye_api(diagnosis)
            elif service == "dexscreener":
                result, _ = await self.healing_pipeline.heal_dexscreener_api(diagnosis)
            elif service == "jupiter":
                result, _ = await self.healing_pipeline.heal_jupiter_api(diagnosis)
            elif service == "solscan":
                result, _ = await self.healing_pipeline.heal_solscan_api(diagnosis)
            elif service == "helius":
                result, _ = await self.healing_pipeline.heal_helius_api(diagnosis)
            elif service == "goplus":
                result, _ = await self.healing_pipeline.heal_goplus_api(diagnosis)
                
            # Log healing result
            if result == "success":
                logger.info(f"Successfully healed {service} API service")
            elif result == "partial":
                logger.info(f"Partially healed {service} API service")
            else:
                logger.warning(f"Failed to heal {service} API service")
                
            # Save individual service health file
            self.save_service_health_file(service)
            
        except Exception as e:
            logger.error(f"Error healing {service} API service: {e}")
            logger.error(traceback.format_exc())
    
    def save_health_status(self):
        """Save health status to file"""
        try:
            health_status_file = os.path.join("data", "api_health_status.json")
            
            with open(health_status_file, "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "services": self.health_status
                }, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving health status: {e}")
            
    def save_service_health_file(self, service: str):
        """
        Save individual service health file.
        
        Args:
            service: Service name
        """
        try:
            service_health_file = os.path.join("data", f"{service}_health.json")
            
            # Extract relevant information from health status
            service_status = self.health_status.get(service, {})
            
            # Extract working and failed endpoints
            working_endpoints = []
            failed_endpoints = []
            degraded_endpoints = []
            endpoints = service_status.get("details", {}).get("endpoints", [])
            
            for endpoint in endpoints:
                url = endpoint.get("url", "")
                status = endpoint.get("status", "unknown")
                
                if status == "healthy":
                    working_endpoints.append(url)
                elif status == "degraded":
                    degraded_endpoints.append(url)
                else:
                    failed_endpoints.append(url)
            
            # Create health data
            health_data = {
                "last_updated": time.time(),
                "status": service_status.get("status", "unknown"),
                "working_endpoints": working_endpoints,
                "degraded_endpoints": degraded_endpoints,
                "failed_endpoints": failed_endpoints
            }
            
            # Write to file
            with open(service_health_file, "w") as f:
                json.dump(health_data, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving {service} health file: {e}")
            
    async def close(self):
        """Close the API health monitor"""
        logger.info("Closing API Health Monitor")
        
        try:
            # Close diagnostics
            await self.diagnostics.close()
        except Exception as e:
            logger.error(f"Error closing diagnostics: {e}")

# Global instance
health_monitor = APIHealthMonitor()

async def start_monitoring():
    """Start monitoring API health"""
    try:
        await health_monitor.start_monitoring()
    except Exception as e:
        logger.error(f"Error starting API health monitoring: {e}")
        logger.error(traceback.format_exc())
    finally:
        await health_monitor.close()

if __name__ == "__main__":
    try:
        asyncio.run(start_monitoring())
    except KeyboardInterrupt:
        logger.info("API health monitoring interrupted")
    except Exception as e:
        logger.error(f"Error in API health monitoring: {e}")
        logger.error(traceback.format_exc())
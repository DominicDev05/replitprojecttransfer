"""
API Health System Launcher

This module launches the enhanced API health monitoring and self-healing system
as a background daemon process. It coordinates all components to ensure continuous
monitoring and automatic recovery from API issues.
"""

import os
import time
import asyncio
import signal
import logging
import argparse
import traceback
from datetime import datetime
from typing import Dict, List, Any, Optional, Set

# Import health monitoring components
from enhanced_api_health_monitor import health_monitor
from enhanced_api_endpoint_discovery import endpoint_discovery
from enhanced_api_self_healing import healing_system

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_health_system.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_health_system")

# Global flag for clean shutdown
shutdown_requested = False

class APIHealthSystemLauncher:
    """
    Launches and coordinates all components of the API health system.
    """
    
    def __init__(self):
        """Initialize the API health system launcher"""
        logger.info("Initializing API Health System Launcher")
        
        # Components
        self.health_monitor = health_monitor
        self.endpoint_discovery = endpoint_discovery
        self.healing_system = healing_system
        
        # Active tasks
        self.tasks = set()
        
        # Configuration
        self.config = {
            "health_check_interval": 180,     # Check health every 3 minutes
            "discovery_interval": 3600,       # Discover endpoints every hour
            "status_update_interval": 300,    # Update status every 5 minutes
        }
        
        # Status tracking
        self.last_discovery = 0
        self.last_health_check = 0
        self.last_status_update = 0
        
        # Services to monitor
        self.services = [
            "birdeye",
            "dexscreener",
            "goplus",
            "jupiter",
            "solscan",
            "helius",
            "tweetscout"
        ]
        
        # Create data directories
        os.makedirs("data", exist_ok=True)
        os.makedirs("data/api_health", exist_ok=True)
        os.makedirs("data/endpoints", exist_ok=True)
        os.makedirs("data/healing", exist_ok=True)
        os.makedirs("data/metrics", exist_ok=True)
        
    async def start(self):
        """Start the API health system"""
        logger.info("Starting API Health System")
        
        global shutdown_requested
        shutdown_requested = False
        
        try:
            # Initial discovery
            discovery_task = asyncio.create_task(self.discover_endpoints())
            self.tasks.add(discovery_task)
            await discovery_task
            
            # Initial health check
            health_task = asyncio.create_task(self.check_health())
            self.tasks.add(health_task)
            await health_task
            
            # Start monitoring loop
            await self.monitoring_loop()
            
        except asyncio.CancelledError:
            logger.info("API Health System monitoring cancelled")
        except Exception as e:
            logger.error(f"Error in API Health System: {e}")
            logger.error(traceback.format_exc())
        finally:
            await self.shutdown()
            
    async def monitoring_loop(self):
        """Main monitoring loop"""
        logger.info("Starting API Health System monitoring loop")
        
        while not shutdown_requested:
            try:
                now = time.time()
                
                # Check if discovery should run
                if now - self.last_discovery >= self.config["discovery_interval"]:
                    discovery_task = asyncio.create_task(self.discover_endpoints())
                    self.tasks.add(discovery_task)
                    
                # Check if health check should run
                if now - self.last_health_check >= self.config["health_check_interval"]:
                    health_task = asyncio.create_task(self.check_health())
                    self.tasks.add(health_task)
                    
                # Check if status update should run
                if now - self.last_status_update >= self.config["status_update_interval"]:
                    status_task = asyncio.create_task(self.update_status())
                    self.tasks.add(status_task)
                    
                # Clean up completed tasks
                self.tasks = {t for t in self.tasks if not t.done()}
                
                # Wait a bit before next check
                await asyncio.sleep(10)
                
            except asyncio.CancelledError:
                logger.info("API Health System monitoring loop cancelled")
                break
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                logger.error(traceback.format_exc())
                await asyncio.sleep(30)  # Wait a bit longer on error
                
    async def discover_endpoints(self):
        """Discover API endpoints"""
        try:
            logger.info("Discovering API endpoints")
            
            # Ensure session is ready
            await self.endpoint_discovery.ensure_session()
            
            # Discover new endpoints
            await self.endpoint_discovery.discover_new_endpoints()
            
            # Validate existing endpoints
            await self.endpoint_discovery.validate_existing_endpoints()
            
            # Check all endpoints
            await self.endpoint_discovery.check_all_endpoints()
            
            # Update timestamp
            self.last_discovery = time.time()
            
            logger.info("API endpoint discovery completed")
            
        except Exception as e:
            logger.error(f"Error discovering API endpoints: {e}")
            logger.error(traceback.format_exc())
        finally:
            # Clean up completed task
            self.tasks = {t for t in self.tasks if not t.done() and t != asyncio.current_task()}
            
    async def check_health(self):
        """Check API health"""
        try:
            logger.info("Checking API health")
            
            # Get diagnoses for all services
            diagnoses = {}
            
            for service in self.services:
                # Diagnose service
                diagnosis = await self.health_monitor.diagnose_service(service)
                diagnoses[service] = diagnosis
                
                # Update service state
                self.health_monitor._process_diagnosis_results(service, diagnosis)
                
                # Check if healing is needed
                if diagnosis.get("status") in ["critical", "degraded"]:
                    # Only proceed with healing if it's allowed
                    if self.healing_system.can_attempt_healing(service):
                        # Launch healing task
                        healing_task = asyncio.create_task(self.heal_service(service, diagnosis))
                        self.tasks.add(healing_task)
                        
            # Save health status
            self.health_monitor.save_health_status()
            
            # Update timestamp
            self.last_health_check = time.time()
            
            logger.info("API health check completed")
            
        except Exception as e:
            logger.error(f"Error checking API health: {e}")
            logger.error(traceback.format_exc())
        finally:
            # Clean up completed task
            self.tasks = {t for t in self.tasks if not t.done() and t != asyncio.current_task()}
            
    async def heal_service(self, service: str, diagnosis: Dict[str, Any]):
        """Heal an API service"""
        try:
            logger.info(f"Healing {service} API service")
            
            # Attempt healing
            result = await self.healing_system.heal_service(service, diagnosis)
            
            if result.is_success:
                logger.info(f"Successfully healed {service} API service")
            elif result.is_partial:
                logger.info(f"Partially healed {service} API service")
            else:
                logger.warning(f"Failed to heal {service} API service")
                
            # If healing failed, perform additional checks
            if not result.is_success:
                # Discover new endpoints as a last resort
                logger.info(f"Discovering new endpoints for {service} as fallback")
                await self.endpoint_discovery.discover_service_endpoints(service)
                
        except Exception as e:
            logger.error(f"Error healing {service} API service: {e}")
            logger.error(traceback.format_exc())
        finally:
            # Clean up completed task
            self.tasks = {t for t in self.tasks if not t.done() and t != asyncio.current_task()}
            
    async def update_status(self):
        """Update system status"""
        try:
            logger.info("Updating API Health System status")
            
            # Get health summary
            health_summary = self.health_monitor.get_service_health_summary()
            
            # Create status report
            status_report = {
                "timestamp": time.time(),
                "health": health_summary,
                "discovery": {
                    "last_discovery": self.last_discovery,
                    "services": {}
                },
                "healing": {
                    "services": {}
                }
            }
            
            # Add discovery status for each service
            for service in self.services:
                service_endpoints = self.endpoint_discovery.get_endpoints_for_service(service)
                status_report["discovery"]["services"][service] = {
                    "endpoints_count": len(service_endpoints),
                    "endpoints": service_endpoints[:3]  # Show first 3 endpoints
                }
                
                # Add healing status
                status_report["healing"]["services"][service] = self.healing_system.get_service_healing_summary(service)
                
            # Save status report
            status_file = os.path.join("data", "api_health_status_report.json")
            
            try:
                import json
                with open(status_file, "w") as f:
                    json.dump(status_report, f, indent=2)
            except Exception as e:
                logger.error(f"Error saving status report: {e}")
                
            # Update timestamp
            self.last_status_update = time.time()
            
            logger.info("API Health System status updated")
            
        except Exception as e:
            logger.error(f"Error updating status: {e}")
            logger.error(traceback.format_exc())
        finally:
            # Clean up completed task
            self.tasks = {t for t in self.tasks if not t.done() and t != asyncio.current_task()}
            
    async def shutdown(self):
        """Shutdown the API health system"""
        logger.info("Shutting down API Health System")
        
        # Cancel all tasks
        for task in self.tasks:
            if not task.done():
                task.cancel()
                
        # Wait for tasks to complete
        if self.tasks:
            await asyncio.gather(*self.tasks, return_exceptions=True)
            
        # Close sessions
        try:
            await self.health_monitor.close()
        except Exception as e:
            logger.error(f"Error closing health monitor: {e}")
            
        try:
            await self.endpoint_discovery.close()
        except Exception as e:
            logger.error(f"Error closing endpoint discovery: {e}")
            
        logger.info("API Health System shutdown complete")


def handle_signal(sig, frame):
    """Handle shutdown signals"""
    global shutdown_requested
    
    if not shutdown_requested:
        logger.info(f"Received signal {sig}, initiating shutdown")
        shutdown_requested = True
    else:
        logger.warning(f"Received signal {sig} again, forcing exit")
        exit(1)


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="API Health System Launcher")
    parser.add_argument("--daemon", action="store_true", help="Run as daemon")
    parser.add_argument("--interval", type=int, default=180, help="Health check interval in seconds")
    args = parser.parse_args()
    
    # Register signal handlers
    signal.signal(signal.SIGINT, handle_signal)
    signal.signal(signal.SIGTERM, handle_signal)
    
    # Create and start the launcher
    launcher = APIHealthSystemLauncher()
    
    # Update configuration if specified
    if args.interval:
        launcher.config["health_check_interval"] = args.interval
        
    # Start the system
    await launcher.start()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("API Health System interrupted")
    except Exception as e:
        logger.error(f"Error in API Health System: {e}")
        logger.error(traceback.format_exc())
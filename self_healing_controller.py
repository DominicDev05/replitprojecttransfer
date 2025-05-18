#!/usr/bin/env python3
"""
Self-Healing Controller

This module provides a central controller for the self-healing system,
integrating API diagnostics, health monitoring, and healing pipelines.
It runs as a background service to continuously monitor and heal API services.
"""

import os
import json
import time
import asyncio
import logging
import signal
import traceback
from typing import Dict, List, Any, Optional, Set

from api_self_diagnostics import ApiDiagnostics
from api_self_healing_pipeline import SelfHealingPipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("self_healing.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("self_healing")

class SelfHealingController:
    """
    Central controller for the self-healing system.
    
    This class integrates API diagnostics, health monitoring, and healing
    pipelines to provide a comprehensive self-healing system.
    """
    
    def __init__(self):
        """Initialize the self-healing controller"""
        logger.info("Initializing Self-Healing Controller")
        
        # Diagnostics and healing components
        self.diagnostics = ApiDiagnostics()
        self.healing_pipeline = SelfHealingPipeline()
        
        # Health status
        self.health_status = {}
        
        # Services to monitor
        self.services = [
            "birdeye",
            "dexscreener",
            "goplus",
            "jupiter",
            "solscan",
            "helius"
        ]
        
        # Last check time for each service
        self.last_check = {}
        
        # Last healing time for each service
        self.last_healing = {}
        
        # Check intervals in seconds
        self.check_interval = 300  # 5 minutes
        self.healing_interval = 1800  # 30 minutes
        
        # Consecutive failures for each service
        self.consecutive_failures = {}
        
        # Maximum failures before healing
        self.max_failures = 3
        
        # Initialize
        for service in self.services:
            self.health_status[service] = {"status": "unknown"}
            self.last_check[service] = 0
            self.last_healing[service] = 0
            self.consecutive_failures[service] = 0
        
        # Ensure directories exist
        os.makedirs("data", exist_ok=True)
        os.makedirs("data/diagnostics", exist_ok=True)
        
        # Load API endpoints
        self.api_endpoints = self._load_api_endpoints()
        
        # Running flag
        self.running = False
        
        # Shutdown event
        self.shutdown_event = asyncio.Event()
        
    def _load_api_endpoints(self) -> Dict[str, Any]:
        """
        Load API endpoints from file.
        
        Returns:
            API endpoints configuration
        """
        try:
            endpoints_file = os.path.join("data", "api_endpoints.json")
            
            if os.path.exists(endpoints_file):
                with open(endpoints_file, "r") as f:
                    return json.load(f)
            else:
                # Create a default endpoints file
                default_endpoints = {}
                
                for service in self.services:
                    default_endpoints[service] = {
                        "base_urls": self._get_default_base_urls(service)
                    }
                    
                # Create the file
                with open(endpoints_file, "w") as f:
                    json.dump(default_endpoints, f, indent=2)
                    
                return default_endpoints
        except Exception as e:
            logger.error(f"Error loading API endpoints: {e}")
            return {}
            
    def _get_default_base_urls(self, service: str) -> List[str]:
        """
        Get default base URLs for a service.
        
        Args:
            service: Service name
            
        Returns:
            List of default base URLs
        """
        defaults = {
            "birdeye": [
                "https://public-api.birdeye.so/defi",
                "https://public-api.birdeye.so/public"
            ],
            "dexscreener": [
                "https://api.dexscreener.com/latest/dex",
                "https://api.dexscreener.io/latest/dex"
            ],
            "goplus": [
                "https://api.gopluslabs.io/api/v1",
                "https://api.gopluslabs.io"
            ],
            "jupiter": [
                "https://token.jup.ag",
                "https://price.jup.ag"
            ],
            "solscan": [
                "https://api.solscan.io",
                "https://public-api.solscan.io"
            ],
            "helius": [
                "https://api.helius.xyz/v0",
                "https://api.helius.xyz/v1"
            ]
        }
        
        return defaults.get(service, [])
        
    def _update_api_endpoints(self, service: str, working_urls: List[str]) -> None:
        """
        Update API endpoints with working URLs.
        
        Args:
            service: Service name
            working_urls: List of working URLs
        """
        if not working_urls:
            return
            
        try:
            # Load current endpoints
            endpoints_file = os.path.join("data", "api_endpoints.json")
            
            if os.path.exists(endpoints_file):
                with open(endpoints_file, "r") as f:
                    endpoints = json.load(f)
            else:
                endpoints = {}
                
            # Make sure service exists
            if service not in endpoints:
                endpoints[service] = {}
                
            # Make sure base_urls exists
            if "base_urls" not in endpoints[service]:
                endpoints[service]["base_urls"] = []
                
            # Get current base URLs
            current_urls = endpoints[service]["base_urls"]
            
            # Extract base URLs from working URLs
            base_urls = set()
            for url in working_urls:
                parts = url.split("/")
                if len(parts) >= 3:
                    base_url = parts[0] + "//" + parts[2]
                    if base_url:
                        base_urls.add(base_url)
                        
            # Update base URLs, putting working ones first
            new_urls = list(base_urls)
            
            # Add any existing URLs that weren't in working URLs
            for url in current_urls:
                if url not in new_urls:
                    new_urls.append(url)
                    
            # Update the endpoints
            endpoints[service]["base_urls"] = new_urls
            
            # Save the updated endpoints
            with open(endpoints_file, "w") as f:
                json.dump(endpoints, f, indent=2)
                
            logger.info(f"Updated {service} API endpoints with {len(base_urls)} working URLs")
            
        except Exception as e:
            logger.error(f"Error updating API endpoints for {service}: {e}")
            
    def _save_health_status(self) -> None:
        """Save health status to file"""
        try:
            status_file = os.path.join("data", "api_health_status.json")
            
            with open(status_file, "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "services": self.health_status
                }, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving health status: {e}")
            
    def _save_service_health(self, service: str, diagnosis: Dict[str, Any]) -> None:
        """
        Save health data for a service.
        
        Args:
            service: Service name
            diagnosis: Diagnostic results
        """
        try:
            health_file = os.path.join("data", f"{service}_health.json")
            
            # Extract working/degraded/failed endpoints
            working_endpoints = []
            degraded_endpoints = []
            failed_endpoints = []
            
            for endpoint in diagnosis.get("endpoints", []):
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
                "status": diagnosis.get("status", "unknown"),
                "working_endpoints": working_endpoints,
                "degraded_endpoints": degraded_endpoints,
                "failed_endpoints": failed_endpoints
            }
            
            # Save to file
            with open(health_file, "w") as f:
                json.dump(health_data, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving health data for {service}: {e}")
            
    async def check_service(self, service: str) -> str:
        """
        Check health of a service.
        
        Args:
            service: Service name
            
        Returns:
            Service status
        """
        try:
            logger.info(f"Checking health of {service} API...")
            
            # Run diagnostics
            diagnosis = await self.diagnostics.diagnose_service(service)
            
            # Update health status
            status = diagnosis.get("status", "unknown")
            self.health_status[service] = {
                "status": status,
                "last_check": time.time(),
                "details": diagnosis
            }
            
            # Save service health data
            self._save_service_health(service, diagnosis)
            
            # Update consecutive failures
            if status in ["critical", "degraded"]:
                self.consecutive_failures[service] += 1
                logger.warning(f"{service} API is {status} (failure {self.consecutive_failures[service]}/{self.max_failures})")
            else:
                self.consecutive_failures[service] = 0
                
            # Update API endpoints with working URLs
            working_endpoints = []
            for endpoint in diagnosis.get("endpoints", []):
                if endpoint.get("status") == "healthy":
                    working_endpoints.append(endpoint.get("url", ""))
                    
            if working_endpoints:
                self._update_api_endpoints(service, working_endpoints)
                
            # Update last check time
            self.last_check[service] = time.time()
            
            return status
            
        except Exception as e:
            logger.error(f"Error checking {service} API: {e}")
            logger.error(traceback.format_exc())
            return "unknown"
            
    async def heal_service(self, service: str) -> bool:
        """
        Heal a service.
        
        Args:
            service: Service name
            
        Returns:
            True if healing was successful
        """
        try:
            logger.info(f"Healing {service} API...")
            
            # Get diagnosis
            diagnosis = self.health_status.get(service, {}).get("details", {})
            
            if not diagnosis:
                logger.warning(f"No diagnosis available for {service} API")
                return False
                
            # Update last healing time
            self.last_healing[service] = time.time()
            
            # Call appropriate healing method
            result = None
            actions = []
            
            if service == "birdeye":
                result, actions = await self.healing_pipeline.heal_birdeye_api(diagnosis)
            elif service == "dexscreener":
                result, actions = await self.healing_pipeline.heal_dexscreener_api(diagnosis)
            elif service == "jupiter":
                result, actions = await self.healing_pipeline.heal_jupiter_api(diagnosis)
            elif service == "solscan":
                result, actions = await self.healing_pipeline.heal_solscan_api(diagnosis)
            elif service == "helius":
                result, actions = await self.healing_pipeline.heal_helius_api(diagnosis)
            elif service == "goplus":
                result, actions = await self.healing_pipeline.heal_goplus_api(diagnosis)
            else:
                logger.warning(f"No healing method for {service} API")
                return False
                
            success = result == "success"
            
            # Log result
            if success:
                logger.info(f"Successfully healed {service} API")
            elif result == "partial":
                logger.info(f"Partially healed {service} API")
            else:
                logger.warning(f"Failed to heal {service} API")
                
            # Reset consecutive failures on success
            if success:
                self.consecutive_failures[service] = 0
                
            # Save healing report
            self._save_healing_report(service, result, actions)
            
            return success
            
        except Exception as e:
            logger.error(f"Error healing {service} API: {e}")
            logger.error(traceback.format_exc())
            return False
            
    def _save_healing_report(self, service: str, result: str, actions: List[Dict[str, Any]]) -> None:
        """
        Save healing report to file.
        
        Args:
            service: Service name
            result: Healing result
            actions: Actions taken
        """
        try:
            # Create report directory
            reports_dir = os.path.join("data", "healing_reports")
            os.makedirs(reports_dir, exist_ok=True)
            
            # Create report file
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            report_file = os.path.join(reports_dir, f"{service}_{timestamp}.json")
            
            # Create report
            report = {
                "service": service,
                "timestamp": time.time(),
                "result": result,
                "actions": actions
            }
            
            # Save report
            with open(report_file, "w") as f:
                json.dump(report, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving healing report: {e}")
            
    async def run_health_check(self) -> None:
        """Run health check for all services"""
        logger.info("Running health check for all services...")
        
        # Check each service
        healthy_count = 0
        degraded_count = 0
        critical_count = 0
        unknown_count = 0
        
        for service in self.services:
            status = await self.check_service(service)
            
            if status == "healthy":
                healthy_count += 1
            elif status == "degraded":
                degraded_count += 1
            elif status == "critical":
                critical_count += 1
            else:
                unknown_count += 1
                
        # Log summary
        logger.info(f"Health check complete: {healthy_count} healthy, {degraded_count} degraded, {critical_count} critical, {unknown_count} unknown")
        
        # Save health status
        self._save_health_status()
        
    async def heal_unhealthy_services(self) -> None:
        """Heal unhealthy services"""
        services_to_heal = []
        
        # Find services that need healing
        for service in self.services:
            status = self.health_status.get(service, {}).get("status", "unknown")
            
            if status in ["critical", "degraded"] and self.consecutive_failures.get(service, 0) >= self.max_failures:
                # Check if we can heal (not on cooldown)
                last_healing = self.last_healing.get(service, 0)
                
                if time.time() - last_healing >= self.healing_interval:
                    services_to_heal.append(service)
                else:
                    cooldown = int(self.healing_interval - (time.time() - last_healing))
                    logger.info(f"{service} API healing on cooldown for {cooldown} seconds")
        
        # Heal services
        healed_count = 0
        for service in services_to_heal:
            logger.info(f"Attempting to heal {service} API...")
            success = await self.heal_service(service)
            
            if success:
                healed_count += 1
                
        if services_to_heal:
            logger.info(f"Healed {healed_count}/{len(services_to_heal)} services")
            
    async def start(self) -> None:
        """Start the self-healing controller"""
        self.running = True
        
        logger.info("Starting Self-Healing Controller")
        
        try:
            # Run initial health check
            await self.run_health_check()
            
            # Main loop
            while self.running and not self.shutdown_event.is_set():
                try:
                    # Run health check
                    await self.run_health_check()
                    
                    # Heal unhealthy services
                    await self.heal_unhealthy_services()
                    
                    # Wait before next check
                    await asyncio.sleep(self.check_interval)
                    
                except asyncio.CancelledError:
                    logger.info("Self-healing controller cancelled")
                    break
                    
                except Exception as e:
                    logger.error(f"Error in self-healing controller: {e}")
                    logger.error(traceback.format_exc())
                    await asyncio.sleep(60)  # Wait a bit before retrying
                    
        except asyncio.CancelledError:
            logger.info("Self-healing controller cancelled")
            
        except Exception as e:
            logger.error(f"Error starting self-healing controller: {e}")
            logger.error(traceback.format_exc())
            
        finally:
            self.running = False
            
    async def stop(self) -> None:
        """Stop the self-healing controller"""
        logger.info("Stopping Self-Healing Controller")
        
        self.running = False
        self.shutdown_event.set()
        
    async def close(self) -> None:
        """Close the self-healing controller"""
        logger.info("Closing Self-Healing Controller")
        
        try:
            # Close diagnostics
            await self.diagnostics.close()
        except Exception as e:
            logger.error(f"Error closing diagnostics: {e}")

# Global instance
controller = SelfHealingController()

async def start_controller():
    """Start the self-healing controller"""
    await controller.start()
    
async def stop_controller():
    """Stop the self-healing controller"""
    await controller.stop()
    await controller.close()

if __name__ == "__main__":
    # Handle signals
    loop = asyncio.get_event_loop()
    
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(
            sig,
            lambda: asyncio.create_task(stop_controller())
        )
    
    try:
        loop.run_until_complete(start_controller())
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt received")
    finally:
        loop.run_until_complete(stop_controller())
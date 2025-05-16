"""
Run Self-Healing System

This script executes a manual run of the self-healing system.
It diagnoses APIs and heals issues it detects.
"""

import asyncio
import logging
import os
import sys
import time
import traceback

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("run_self_healing.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("run_self_healing")

# Import healers
try:
    from api_self_healing_pipeline import SelfHealingPipeline
    from api_self_diagnostics import ApiDiagnostics
    from token_discovery_diagnostics import TokenDiscoveryDiagnostics
except ImportError:
    logger.error("Failed to import healing modules. Make sure they exist.")
    sys.exit(1)

class ApiSelfHealing:
    """Runs the API self-healing process with analytics"""
    
    def __init__(self):
        """Initialize the API self-healing"""
        self.api_diagnostics = ApiDiagnostics()
        self.token_diagnostics = TokenDiscoveryDiagnostics()
        self.healing_pipeline = SelfHealingPipeline()
        self.logger = logging.getLogger("api_self_healing")
        
    async def monitor_and_heal(self) -> None:
        """Monitor API services and heal issues"""
        self.logger.info("Starting API service monitoring and healing")
        
        # Run API diagnostics
        self.logger.info("Running diagnostics on all API services...")
        api_results = await self.api_diagnostics.diagnose_all_services()
        
        healthy_count = 0
        degraded_count = 0
        critical_count = 0
        
        for service, status in api_results.get("services", {}).items():
            service_status = status.get("status", "unknown")
            self.logger.info(f"Checking {service} API: {service_status}")
            
            if service_status == "healthy":
                healthy_count += 1
            elif service_status == "degraded":
                degraded_count += 1
            elif service_status == "critical":
                critical_count += 1
                
        self.logger.info(f"API diagnostics complete: {healthy_count} healthy, {degraded_count} degraded, {critical_count} critical")
        
        # Run token discovery diagnostics
        self.logger.info("Running token discovery diagnostics...")
        discovery_results = await self.token_diagnostics.diagnose_discovery_process()
        
        discovery_status = discovery_results.get("status", "unknown")
        affected_services = discovery_results.get("affected_services", [])
        
        self.logger.info(f"Token discovery diagnostics complete: {discovery_status}")
        
        # Heal based on results
        if discovery_status != "healthy":
            self.logger.warning(f"Token discovery issues detected: {discovery_status}")
            
            # Heal each affected service
            for service_name in affected_services:
                self.logger.info(f"Attempting to heal {service_name} for token discovery issues")
                await self.heal_service(service_name, api_results.get("services", {}).get(service_name, {}))
                
        # Return if everything is healthy
        if healthy_count == len(api_results.get("services", {})) and discovery_status == "healthy":
            self.logger.info("All services are healthy, no healing needed")
            return
            
        # Otherwise, attempt to heal each non-healthy service
        for service_name, service_data in api_results.get("services", {}).items():
            service_status = service_data.get("status", "unknown")
            
            if service_status != "healthy":
                self.logger.info(f"Healing service: {service_name}")
                await self.heal_service(service_name, service_data)
                
        self.logger.info("API service monitoring and healing complete")
        
    async def heal_service(self, service_name: str, diagnosis_result: dict) -> bool:
        """
        Heal a specific service based on diagnosis results
        
        Args:
            service_name: Name of the service to heal
            diagnosis_result: Diagnostic results for the service
            
        Returns:
            True if healing was successful
        """
        method_name = f"heal_{service_name}_api"
        
        if hasattr(self.healing_pipeline, method_name):
            self.logger.info(f"Attempting to heal {service_name.title()} API issues: {diagnosis_result.get('status', 'unknown')}")
            
            try:
                method = getattr(self.healing_pipeline, method_name)
                result, actions = await method(diagnosis_result)
                
                if result == "success":
                    self.logger.info(f"Successfully healed {service_name}: {len(actions)} actions taken")
                    return True
                elif result == "partial":
                    self.logger.warning(f"Partially healed {service_name}: {len(actions)} actions taken")
                    return True
                else:
                    self.logger.warning(f"Failed to heal {service_name}")
                    # Open circuit breaker
                    self.healing_pipeline._open_circuit_breaker(service_name)
                    self.logger.warning(f"Opened circuit breaker for {service_name} until {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.healing_pipeline.service_state.get(service_name, {}).get('circuit_breaker_until', time.time() + 86400)))}")
                    return False
                    
            except Exception as e:
                self.logger.error(f"Error while healing {service_name}: {e}")
                self.logger.error(traceback.format_exc())
                return False
        else:
            self.logger.warning(f"No healing method found for {service_name}")
            return False
    
async def main():
    """Main async function"""
    start_time = time.time()
    logger.info("Starting manual self-healing run...")
    
    # Ensure directories exist
    os.makedirs("data", exist_ok=True)
    os.makedirs("data/diagnostics", exist_ok=True)
    
    # Run self-healing
    try:
        healer = ApiSelfHealing()
        await healer.monitor_and_heal()
    except Exception as e:
        logger.error(f"Error during self-healing: {e}")
        logger.error(traceback.format_exc())
        
    elapsed = time.time() - start_time
    logger.info(f"Self-healing process completed in {elapsed:.2f} seconds")
    
if __name__ == "__main__":
    asyncio.run(main())
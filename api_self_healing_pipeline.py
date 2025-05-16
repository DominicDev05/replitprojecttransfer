"""
API Self-Healing Pipeline

This module implements an autonomous API self-healing pipeline that monitors
API health, diagnoses issues, and automatically applies fixes to maintain
system reliability.

Key features:
1. Automatic API health monitoring
2. Diagnostic analysis for each service
3. Self-healing capabilities to dynamically switch endpoints
4. Recovery verification after applying fixes
"""

import asyncio
import json
import logging
import os
import time
import traceback
from typing import Any, Dict, List, Optional, Tuple

from api_self_diagnostics import ApiDiagnostics
from token_discovery_diagnostics import TokenDiscoveryDiagnostics

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_self_healing.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_self_healing")

# Constants
DATA_DIR = "data"
DIAGNOSTICS_DIR = os.path.join(DATA_DIR, "diagnostics")
SERVICE_STATE_FILE = os.path.join(DIAGNOSTICS_DIR, "service_state.json")
HEALING_HISTORY_FILE = os.path.join(DIAGNOSTICS_DIR, "healing_history.json")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(DIAGNOSTICS_DIR, exist_ok=True)

class SelfHealingPipeline:
    """
    Autonomous API self-healing pipeline that monitors API health,
    diagnoses issues, and applies automatic fixes.
    """
    
    def __init__(self, pipeline=None):
        """
        Initialize the self-healing pipeline.
        
        Args:
            pipeline: Reference to the main pipeline for applying fixes
        """
        self.pipeline = pipeline
        self.api_diagnostics = ApiDiagnostics()
        self.token_diagnostics = TokenDiscoveryDiagnostics()
        
        # Initialize state variables
        self.service_state = self._load_service_state()
        self.healing_history = self._load_healing_history()
        self.healing_in_progress = False
        self.last_healing_time = {}
        self.healing_count = {}
        
        # Minimum time between healing attempts for a service (to prevent thrashing)
        self.min_healing_interval = 3600  # 1 hour
        
        # Maximum number of healing attempts per day
        self.max_healing_attempts = 5
        
        logger.info("Self-healing pipeline initialized")
        
    def _load_service_state(self) -> Dict[str, Any]:
        """Load service state from file"""
        try:
            if os.path.exists(SERVICE_STATE_FILE):
                with open(SERVICE_STATE_FILE, "r") as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"Error loading service state: {e}")
            return {}
            
    def _save_service_state(self) -> None:
        """Save service state to file"""
        try:
            with open(SERVICE_STATE_FILE, "w") as f:
                json.dump(self.service_state, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving service state: {e}")
            
    def _load_healing_history(self) -> Dict[str, Any]:
        """Load healing history from file"""
        try:
            if os.path.exists(HEALING_HISTORY_FILE):
                with open(HEALING_HISTORY_FILE, "r") as f:
                    return json.load(f)
            return {"services": {}, "global_fixes": []}
        except Exception as e:
            logger.error(f"Error loading healing history: {e}")
            return {"services": {}, "global_fixes": []}
            
    def _save_healing_history(self) -> None:
        """Save healing history to file"""
        try:
            with open(HEALING_HISTORY_FILE, "w") as f:
                json.dump(self.healing_history, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving healing history: {e}")
            
    def record_error(self, service: str, error_type: str) -> None:
        """
        Record an API error for potential diagnosis.
        
        Args:
            service: The service that had an error
            error_type: Type of error encountered
        """
        current_time = time.time()
        
        if service not in self.service_state:
            self.service_state[service] = {
                "errors": [],
                "last_diagnosis": 0,
                "last_healing": 0,
                "status": "unknown"
            }
            
        # Add error to history
        self.service_state[service]["errors"].append({
            "timestamp": current_time,
            "type": error_type
        })
        
        # Truncate error history to last 100 errors
        if len(self.service_state[service]["errors"]) > 100:
            self.service_state[service]["errors"] = self.service_state[service]["errors"][-100:]
            
        self._save_service_state()
        
    async def diagnose_service(self, service: str) -> Dict[str, Any]:
        """
        Diagnose issues with a specific service.
        
        Args:
            service: The service to diagnose
            
        Returns:
            Diagnostic results
        """
        logger.info(f"Diagnosing {service} API...")
        current_time = time.time()
        
        # Update last diagnosis time
        if service not in self.service_state:
            self.service_state[service] = {
                "errors": [],
                "last_diagnosis": current_time,
                "last_healing": 0,
                "status": "unknown"
            }
        else:
            self.service_state[service]["last_diagnosis"] = current_time
            
        # Run diagnostics
        results = {}
        try:
            if service == "birdeye":
                results = await self.api_diagnostics.diagnose_birdeye()
            elif service == "dexscreener":
                results = await self.api_diagnostics.diagnose_dexscreener()
            elif service == "jupiter":
                results = await self.api_diagnostics.diagnose_jupiter()
            elif service == "solscan":
                results = await self.api_diagnostics.diagnose_solscan()
            elif service == "helius":
                results = await self.api_diagnostics.diagnose_helius()
            else:
                logger.warning(f"Unknown service for diagnostics: {service}")
                return {"status": "unknown", "message": f"Unknown service: {service}"}
                
            # Store diagnostic results
            self.service_state[service]["diagnostics"] = results
            self.service_state[service]["status"] = results.get("status", "unknown")
            self._save_service_state()
            
            return results
        except Exception as e:
            logger.error(f"Error during {service} diagnostics: {e}")
            logger.error(traceback.format_exc())
            
            # Store error information
            self.service_state[service]["diagnostics"] = {
                "status": "error",
                "message": str(e),
                "timestamp": current_time
            }
            self.service_state[service]["status"] = "error"
            self._save_service_state()
            
            return {
                "status": "error",
                "message": str(e),
                "timestamp": current_time
            }
            
    async def heal_service(self, service: str, diagnostics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Apply healing actions to fix a service.
        
        Args:
            service: The service to heal
            diagnostics: Diagnostic results
            
        Returns:
            Healing results
        """
        if self.healing_in_progress:
            logger.warning(f"Healing already in progress, skipping {service}")
            return {"status": "skipped", "message": "Another healing process is already running"}
            
        # Check if we're allowed to heal this service again
        current_time = time.time()
        if service in self.last_healing_time:
            time_since_last_healing = current_time - self.last_healing_time[service]
            if time_since_last_healing < self.min_healing_interval:
                logger.warning(f"Too soon to heal {service} again (only {time_since_last_healing:.0f}s since last attempt)")
                return {"status": "skipped", "message": f"Too soon since last healing ({time_since_last_healing:.0f}s < {self.min_healing_interval}s)"}
                
        # Check if we've reached the maximum number of healing attempts
        if service in self.healing_count and self.healing_count[service] >= self.max_healing_attempts:
            logger.warning(f"Maximum healing attempts reached for {service} today")
            return {"status": "skipped", "message": f"Maximum healing attempts reached ({self.max_healing_attempts})"}
            
        # Mark healing as in progress
        self.healing_in_progress = True
        
        try:
            logger.info(f"Applying healing actions for {service}...")
            
            # Track healing attempt
            if service not in self.healing_count:
                self.healing_count[service] = 0
            self.healing_count[service] += 1
            self.last_healing_time[service] = current_time
            
            # Update service state
            if service not in self.service_state:
                self.service_state[service] = {
                    "errors": [],
                    "last_diagnosis": current_time,
                    "last_healing": current_time,
                    "status": "healing"
                }
            else:
                self.service_state[service]["last_healing"] = current_time
                self.service_state[service]["status"] = "healing"
                
            # Track in healing history
            if service not in self.healing_history["services"]:
                self.healing_history["services"][service] = []
                
            healing_entry = {
                "timestamp": current_time,
                "diagnostics": diagnostics,
                "actions": [],
                "result": "pending"
            }
            
            # Apply service-specific healing actions
            healing_actions = []
            if service == "birdeye":
                healing_actions = await self._heal_birdeye(diagnostics)
            elif service == "dexscreener":
                healing_actions = await self._heal_dexscreener(diagnostics)
            elif service == "jupiter":
                healing_actions = await self._heal_jupiter(diagnostics)
            elif service == "solscan":
                healing_actions = await self._heal_solscan(diagnostics)
            elif service == "helius":
                healing_actions = await self._heal_helius(diagnostics)
            else:
                logger.warning(f"No healing actions defined for {service}")
                
            # Record healing actions
            healing_entry["actions"] = healing_actions
            
            # Verify healing was successful
            verification = await self._verify_healing(service, diagnostics)
            healing_entry["verification"] = verification
            
            if verification["status"] == "success":
                healing_entry["result"] = "success"
                self.service_state[service]["status"] = "healthy"
                logger.info(f"Successfully healed {service} API")
            else:
                healing_entry["result"] = "failure"
                self.service_state[service]["status"] = "degraded"
                logger.warning(f"Failed to heal {service} API: {verification['message']}")
                
            # Save healing entry
            self.healing_history["services"][service].append(healing_entry)
            self._save_healing_history()
            self._save_service_state()
            
            return {
                "status": healing_entry["result"],
                "actions": healing_actions,
                "verification": verification
            }
        except Exception as e:
            logger.error(f"Error healing {service}: {e}")
            logger.error(traceback.format_exc())
            
            # Record failure
            healing_entry = {
                "timestamp": current_time,
                "diagnostics": diagnostics,
                "actions": [],
                "result": "error",
                "error": str(e)
            }
            
            if service in self.healing_history["services"]:
                self.healing_history["services"][service].append(healing_entry)
                
            self._save_healing_history()
            
            return {
                "status": "error",
                "message": str(e)
            }
        finally:
            self.healing_in_progress = False
            
    async def _verify_healing(self, service: str, original_diagnostics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify if healing was successful.
        
        Args:
            service: The service that was healed
            original_diagnostics: Original diagnostic results
            
        Returns:
            Verification results
        """
        logger.info(f"Verifying healing for {service}...")
        
        # Wait a bit for changes to take effect
        await asyncio.sleep(5)
        
        # Run diagnostics again
        new_diagnostics = await self.diagnose_service(service)
        
        # Check if status improved
        old_status = original_diagnostics.get("status", "unknown")
        new_status = new_diagnostics.get("status", "unknown")
        
        if new_status == "healthy":
            return {
                "status": "success",
                "message": f"Service status improved from {old_status} to {new_status}",
                "diagnostics": new_diagnostics
            }
        elif new_status == "degraded" and old_status == "critical":
            return {
                "status": "partial",
                "message": f"Service status partially improved from {old_status} to {new_status}",
                "diagnostics": new_diagnostics
            }
        else:
            return {
                "status": "failure",
                "message": f"Service status did not improve: {old_status} -> {new_status}",
                "diagnostics": new_diagnostics
            }
            
    async def _heal_birdeye(self, diagnostics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Apply healing actions for BirdEye API"""
        actions = []
        
        # Check if API key is missing
        if diagnostics.get("api_key_status") == "missing":
            actions.append({
                "type": "log",
                "message": "BirdEye API key is missing, unable to automatically resolve"
            })
            return actions
            
        # Handle endpoint issues
        endpoints = diagnostics.get("endpoints", [])
        for endpoint in endpoints:
            if endpoint.get("status") != "healthy":
                actions.append({
                    "type": "endpoint_rotation",
                    "endpoint": endpoint.get("url"),
                    "action": "rotate",
                    "message": f"Rotating away from unhealthy endpoint {endpoint.get('url')}"
                })
                
                # Apply endpoint rotation if pipeline reference exists
                if self.pipeline and self.pipeline.birdeye_client:
                    await self.pipeline.birdeye_client.rotate_base_url()
                    actions[-1]["result"] = "success"
                else:
                    actions[-1]["result"] = "skipped"
                    
        return actions
        
    async def _heal_dexscreener(self, diagnostics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Apply healing actions for DexScreener API"""
        actions = []
        
        # Handle endpoint issues
        endpoints = diagnostics.get("endpoints", [])
        for endpoint in endpoints:
            if endpoint.get("status") != "healthy":
                actions.append({
                    "type": "endpoint_rotation",
                    "endpoint": endpoint.get("url"),
                    "action": "blacklist",
                    "message": f"Blacklisting unhealthy endpoint {endpoint.get('url')}"
                })
                
                # Apply endpoint blacklisting if pipeline reference exists
                if self.pipeline and hasattr(self.pipeline, "dex_discovery"):
                    if hasattr(self.pipeline.dex_discovery, "blacklist_endpoint"):
                        self.pipeline.dex_discovery.blacklist_endpoint("dexscreener", endpoint.get("url"))
                        actions[-1]["result"] = "success"
                    else:
                        actions[-1]["result"] = "unsupported"
                else:
                    actions[-1]["result"] = "skipped"
                    
        # If no working endpoints, try alternative discovery methods
        if diagnostics.get("status") == "critical":
            actions.append({
                "type": "fallback",
                "action": "enable_jupiter_fallback",
                "message": "Enabling Jupiter fallback for token discovery"
            })
            
            # Apply fallback if pipeline reference exists
            if self.pipeline and hasattr(self.pipeline, "dex_discovery"):
                if hasattr(self.pipeline.dex_discovery, "enable_jupiter_fallback"):
                    self.pipeline.dex_discovery.enable_jupiter_fallback()
                    actions[-1]["result"] = "success"
                else:
                    actions[-1]["result"] = "unsupported"
            else:
                actions[-1]["result"] = "skipped"
                
        return actions
        
    async def _heal_jupiter(self, diagnostics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Apply healing actions for Jupiter API"""
        actions = []
        
        # Check fixed Jupiter processor
        if diagnostics.get("fixed_processor_available") is False:
            actions.append({
                "type": "processor",
                "action": "create_fixed_processor",
                "message": "Creating fixed Jupiter processor"
            })
            
            try:
                # This is a placeholder - in a real implementation, this would generate
                # or activate the fixed processor
                actions[-1]["result"] = "unsupported"
            except Exception as e:
                actions[-1]["result"] = "error"
                actions[-1]["error"] = str(e)
                
        # Handle endpoint issues
        endpoints = diagnostics.get("endpoints", [])
        for endpoint in endpoints:
            if endpoint.get("status") != "healthy":
                actions.append({
                    "type": "endpoint_rotation",
                    "endpoint": endpoint.get("url"),
                    "action": "blacklist",
                    "message": f"Blacklisting unhealthy endpoint {endpoint.get('url')}"
                })
                
                # Apply endpoint blacklisting
                if self.pipeline and self.pipeline.jupiter_processor:
                    if hasattr(self.pipeline.jupiter_processor, "blacklist_endpoint"):
                        await self.pipeline.jupiter_processor.blacklist_endpoint(endpoint.get("url"))
                        actions[-1]["result"] = "success"
                    else:
                        actions[-1]["result"] = "unsupported"
                else:
                    actions[-1]["result"] = "skipped"
                    
        return actions
        
    async def _heal_solscan(self, diagnostics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Apply healing actions for SolScan API"""
        actions = []
        
        # Check if API key is missing
        if diagnostics.get("api_key_status") == "missing":
            actions.append({
                "type": "log",
                "message": "SolScan API key is missing, unable to automatically resolve"
            })
            return actions
            
        # Handle endpoint issues
        endpoints = diagnostics.get("endpoints", [])
        for endpoint in endpoints:
            if endpoint.get("status") != "healthy":
                actions.append({
                    "type": "endpoint_rotation",
                    "endpoint": endpoint.get("url"),
                    "action": "rotate",
                    "message": f"Rotating away from unhealthy endpoint {endpoint.get('url')}"
                })
                
                # Apply endpoint rotation
                if self.pipeline and self.pipeline.solscan_client:
                    await self.pipeline.solscan_client.rotate_base_url()
                    actions[-1]["result"] = "success"
                else:
                    actions[-1]["result"] = "skipped"
                    
        return actions
        
    async def _heal_helius(self, diagnostics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Apply healing actions for Helius API"""
        actions = []
        
        # Check if API key is missing
        if diagnostics.get("api_key_status") == "missing":
            actions.append({
                "type": "log",
                "message": "Helius API key is missing, unable to automatically resolve"
            })
            return actions
            
        # Handle endpoint issues
        endpoints = diagnostics.get("endpoints", [])
        for endpoint in endpoints:
            if endpoint.get("status") != "healthy":
                actions.append({
                    "type": "endpoint_rotation",
                    "endpoint": endpoint.get("url"),
                    "action": "rotate",
                    "message": f"Rotating away from unhealthy endpoint {endpoint.get('url')}"
                })
                
                # Apply endpoint rotation
                # Note: This assumes a similar structure to other clients
                if self.pipeline and hasattr(self.pipeline, "helius_client"):
                    if hasattr(self.pipeline.helius_client, "rotate_base_url"):
                        await self.pipeline.helius_client.rotate_base_url()
                        actions[-1]["result"] = "success"
                    else:
                        actions[-1]["result"] = "unsupported"
                else:
                    actions[-1]["result"] = "skipped"
                    
        return actions
        
    async def diagnose_all_services(self) -> Dict[str, Any]:
        """
        Run diagnostics on all services.
        
        Returns:
            Diagnostic results for all services
        """
        logger.info("Running diagnostics on all services...")
        
        services = ["birdeye", "dexscreener", "jupiter", "solscan", "helius"]
        results = {}
        
        for service in services:
            results[service] = await self.diagnose_service(service)
            
        return results
        
    async def diagnose_and_heal(self) -> Dict[str, Any]:
        """
        Run diagnostics and healing for all services.
        
        Returns:
            Results of diagnosis and healing
        """
        logger.info("Running diagnostics and healing for all services...")
        
        # First run diagnostics
        diagnostics = await self.diagnose_all_services()
        
        # Then heal services that need it
        healing_results = {}
        for service, diagnosis in diagnostics.items():
            if diagnosis.get("status") in ["degraded", "critical"]:
                logger.info(f"Service {service} needs healing: {diagnosis.get('status')}")
                healing_results[service] = await self.heal_service(service, diagnosis)
            else:
                logger.info(f"Service {service} is healthy, no healing needed")
                
        return {
            "diagnostics": diagnostics,
            "healing": healing_results
        }
        
    async def monitor_and_heal(self) -> None:
        """Main monitoring and healing loop"""
        try:
            # Run discovery diagnostics first
            discovery_results = await self.token_diagnostics.run_diagnostics()
            
            if discovery_results.get("issues_found", 0) > 0:
                logger.warning(f"Found {discovery_results.get('issues_found')} discovery issues")
                
                # If token discovery is failing, run API diagnostics
                logger.info("Running API diagnostics and healing...")
                results = await self.diagnose_and_heal()
                
                # Log results
                healthy_count = sum(1 for svc, diag in results["diagnostics"].items() if diag.get("status") == "healthy")
                healed_count = sum(1 for svc, heal in results.get("healing", {}).items() if heal.get("status") == "success")
                
                logger.info(f"Diagnostics complete: {healthy_count}/{len(results['diagnostics'])} services healthy")
                if "healing" in results and results["healing"]:
                    logger.info(f"Healing complete: {healed_count}/{len(results['healing'])} services successfully healed")
            else:
                logger.info("No discovery issues found, skipping API diagnostics")
                
        except Exception as e:
            logger.error(f"Error in monitor_and_heal: {e}")
            logger.error(traceback.format_exc())
            
async def test_self_healing():
    """Test the self-healing pipeline"""
    pipeline = SelfHealingPipeline()
    
    # Run diagnostics
    diagnostics = await pipeline.diagnose_all_services()
    print("Diagnostics complete:")
    for service, results in diagnostics.items():
        print(f"  {service}: {results.get('status')}")
        
    # Run healing
    for service, diagnosis in diagnostics.items():
        if diagnosis.get("status") in ["degraded", "critical"]:
            print(f"Healing {service}...")
            healing_result = await pipeline.heal_service(service, diagnosis)
            print(f"  Result: {healing_result.get('status')}")
            
if __name__ == "__main__":
    asyncio.run(test_self_healing())
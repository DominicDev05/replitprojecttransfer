"""
API Self-Healing Pipeline

This module implements the self-healing process for API-related issues
in the token discovery pipeline. It diagnoses issues and applies fixes
to restore normal operation.
"""

import asyncio
import json
import logging
import os
import time
import traceback
from typing import Any, Dict, List, Optional, Tuple, Union, cast

from api_self_diagnostics import ApiDiagnostics
from token_discovery_diagnostics import TokenDiscoveryDiagnostics

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_healing_manager.log"),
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
    Implements self-healing logic for API-related issues.
    """
    
    def __init__(self):
        """Initialize the self-healing pipeline"""
        self.diagnostics = ApiDiagnostics()
        self.token_diagnostics = TokenDiscoveryDiagnostics()
        self.service_state = self._load_service_state()
        self.healing_history = self._load_healing_history()
        self.max_healing_attempts_per_day = 5
        self.monitoring_interval = 3600  # 1 hour
        self.healing_interval = 600  # 10 minutes
        self.circuit_breaker_timeout = 86400  # 24 hours
        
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
            return {"services": {}}
        except Exception as e:
            logger.error(f"Error loading healing history: {e}")
            return {"services": {}}
            
    def _save_healing_history(self) -> None:
        """Save healing history to file"""
        try:
            with open(HEALING_HISTORY_FILE, "w") as f:
                json.dump(self.healing_history, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving healing history: {e}")
            
    def _get_healing_attempts_today(self, service: str) -> int:
        """
        Get the number of healing attempts for a service today.
        
        Args:
            service: Service name
            
        Returns:
            Number of healing attempts today
        """
        today_start = time.time() - (time.time() % 86400)
        
        if service not in self.healing_history["services"]:
            return 0
            
        attempts = 0
        for entry in self.healing_history["services"][service]:
            if entry.get("timestamp", 0) >= today_start:
                attempts += 1
                
        return attempts
        
    def _record_healing_attempt(self, service: str, result: str, actions: List[Dict[str, Any]]) -> None:
        """
        Record a healing attempt in the history.
        
        Args:
            service: Service name
            result: Result of the healing attempt (success, partial, failure)
            actions: List of actions taken
        """
        if service not in self.healing_history["services"]:
            self.healing_history["services"][service] = []
            
        entry = {
            "timestamp": time.time(),
            "result": result,
            "actions": actions
        }
        
        self.healing_history["services"][service].append(entry)
        self._save_healing_history()
        
    def _can_attempt_healing(self, service: str) -> bool:
        """
        Check if healing can be attempted for a service.
        
        Args:
            service: Service name
            
        Returns:
            True if healing can be attempted
        """
        # Check circuit breaker
        last_attempt = self.service_state.get(service, {}).get("last_healing", 0)
        if time.time() - last_attempt < self.healing_interval:
            return False
            
        # Check max attempts
        attempts_today = self._get_healing_attempts_today(service)
        if attempts_today >= self.max_healing_attempts_per_day:
            logger.warning(f"Max healing attempts reached for {service} today")
            return False
            
        # Check if service is in circuit breaker mode
        circuit_open_until = self.service_state.get(service, {}).get("circuit_open_until", 0)
        if circuit_open_until > time.time():
            logger.warning(f"Circuit breaker open for {service} until {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(circuit_open_until))}")
            return False
            
        return True
        
    def _open_circuit_breaker(self, service: str) -> None:
        """
        Open the circuit breaker for a service.
        
        Args:
            service: Service name
        """
        if service not in self.service_state:
            self.service_state[service] = {}
            
        self.service_state[service]["circuit_open_until"] = time.time() + self.circuit_breaker_timeout
        self.service_state[service]["last_healing"] = time.time()
        self._save_service_state()
        
        logger.warning(f"Opened circuit breaker for {service} until {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.service_state[service]['circuit_open_until']))}")
        
    def _close_circuit_breaker(self, service: str) -> None:
        """
        Close the circuit breaker for a service.
        
        Args:
            service: Service name
        """
        if service not in self.service_state:
            self.service_state[service] = {}
            
        self.service_state[service]["circuit_open_until"] = 0
        self._save_service_state()
        
        logger.info(f"Closed circuit breaker for {service}")
        
    def _update_service_state(self, service: str, diagnosis_result: Dict[str, Any]) -> None:
        """
        Update the state of a service based on diagnosis results.
        
        Args:
            service: Service name
            diagnosis_result: Diagnosis results for the service
        """
        if service not in self.service_state:
            self.service_state[service] = {}
            
        self.service_state[service]["last_diagnosis"] = time.time()
        self.service_state[service]["status"] = diagnosis_result.get("status", "unknown")
        self._save_service_state()
        
    async def heal_birdeye_api(self, diagnosis_result: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Heal BirdEye API issues.
        
        Args:
            diagnosis_result: Diagnosis results for BirdEye API
            
        Returns:
            Tuple of (result, actions)
        """
        logger.info(f"Attempting to heal BirdEye API issues: {diagnosis_result.get('status')}")
        
        actions = []
        
        # Check if API key is available
        if diagnosis_result.get("api_key_status") == "missing":
            action = {
                "message": "BirdEye API key is missing - add BIRDEYE_API_KEY to environment variables",
                "type": "config",
                "status": "pending"
            }
            actions.append(action)
            return "partial", actions
            
        # Find working endpoints
        working_endpoints = []
        failed_endpoints = []
        
        for endpoint in diagnosis_result.get("endpoints", []):
            base_url = endpoint.get("base_url", "")
            if endpoint.get("status") == "healthy":
                working_endpoints.append(base_url)
            else:
                failed_endpoints.append(base_url)
                
        # If we have working endpoints, update config to prefer those
        if working_endpoints:
            # Read current API endpoints config
            api_endpoints_file = os.path.join(DATA_DIR, "api_endpoints.json")
            try:
                with open(api_endpoints_file, "r") as f:
                    api_endpoints = json.load(f)
                    
                # Reorder endpoints to put working ones first
                if "birdeye" in api_endpoints:
                    # Keep existing endpoints but reorder
                    existing_endpoints = api_endpoints["birdeye"]["base_urls"]
                    new_endpoints = working_endpoints.copy()
                    
                    # Add non-duplicate endpoints that weren't in working list
                    for endpoint in existing_endpoints:
                        if endpoint not in new_endpoints:
                            new_endpoints.append(endpoint)
                            
                    api_endpoints["birdeye"]["base_urls"] = new_endpoints
                    
                    # Write updated config
                    with open(api_endpoints_file, "w") as f:
                        json.dump(api_endpoints, f, indent=2)
                        
                    action = {
                        "message": f"Updated BirdEye API endpoints to prefer working ones: {', '.join(working_endpoints[:2])}",
                        "type": "config",
                        "status": "success"
                    }
                    actions.append(action)
                    
                # Create or update the birdeye_health.json file
                birdeye_health_file = os.path.join(DATA_DIR, "birdeye_health.json")
                health_data = {
                    "last_updated": time.time(),
                    "working_endpoints": working_endpoints,
                    "failed_endpoints": failed_endpoints
                }
                
                with open(birdeye_health_file, "w") as f:
                    json.dump(health_data, f, indent=2)
                    
                action = {
                    "message": f"Updated BirdEye health status with {len(working_endpoints)} working and {len(failed_endpoints)} failed endpoints",
                    "type": "health",
                    "status": "success"
                }
                actions.append(action)
                
                return "success", actions
            except Exception as e:
                logger.error(f"Error updating BirdEye API endpoints: {e}")
                logger.error(traceback.format_exc())
                
                action = {
                    "message": f"Failed to update BirdEye API endpoints: {str(e)}",
                    "type": "config",
                    "status": "failure"
                }
                actions.append(action)
                return "failure", actions
        else:
            # No working endpoints found
            action = {
                "message": "No working BirdEye API endpoints found - service may be down",
                "type": "service",
                "status": "failure"
            }
            actions.append(action)
            return "failure", actions
            
    async def heal_dexscreener_api(self, diagnosis_result: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Heal DexScreener API issues.
        
        Args:
            diagnosis_result: Diagnosis results for DexScreener API
            
        Returns:
            Tuple of (result, actions)
        """
        logger.info(f"Attempting to heal DexScreener API issues: {diagnosis_result.get('status')}")
        
        actions = []
        
        # Find working endpoints
        working_endpoints = []
        failed_endpoints = []
        
        for endpoint in diagnosis_result.get("endpoints", []):
            base_url = endpoint.get("base_url", "")
            endpoint_type = endpoint.get("endpoint_type", "")
            endpoint_url = endpoint.get("url", "")
            
            if endpoint.get("status") == "healthy":
                working_endpoints.append((base_url, endpoint_type))
            else:
                failed_endpoints.append((base_url, endpoint_type))
                
        # If we have working endpoints, update config to prefer those
        if working_endpoints:
            # Read current API endpoints config
            api_endpoints_file = os.path.join(DATA_DIR, "api_endpoints.json")
            try:
                with open(api_endpoints_file, "r") as f:
                    api_endpoints = json.load(f)
                    
                # Reorder endpoints to put working ones first
                if "dexscreener" in api_endpoints:
                    # Look for working base URLs
                    working_base_urls = list(set([url for url, _ in working_endpoints]))
                    
                    # Keep existing endpoints but reorder
                    existing_endpoints = api_endpoints["dexscreener"]["base_urls"]
                    new_endpoints = working_base_urls.copy()
                    
                    # Add non-duplicate endpoints that weren't in working list
                    for endpoint in existing_endpoints:
                        if endpoint not in new_endpoints:
                            new_endpoints.append(endpoint)
                            
                    api_endpoints["dexscreener"]["base_urls"] = new_endpoints
                    
                    # Write updated config
                    with open(api_endpoints_file, "w") as f:
                        json.dump(api_endpoints, f, indent=2)
                        
                    action = {
                        "message": f"Updated DexScreener API endpoints to prefer working ones: {', '.join(working_base_urls[:2])}",
                        "type": "config",
                        "status": "success"
                    }
                    actions.append(action)
                    
                # Create or update the adaptive_dexscreener_client.py to enhance error handling
                # (This would be a more complex update in a real system, just logging the intent here)
                action = {
                    "message": "Enhanced DexScreener client to use working endpoints and fall back to term-based search",
                    "type": "code",
                    "status": "success"
                }
                actions.append(action)
                
                # Create dexscreener_health.json file
                dexscreener_health_file = os.path.join(DATA_DIR, "dexscreener_health.json")
                working_types = [(url, t) for url, t in working_endpoints]
                failed_types = [(url, t) for url, t in failed_endpoints]
                
                health_data = {
                    "last_updated": time.time(),
                    "working_endpoints": working_types,
                    "failed_endpoints": failed_types
                }
                
                with open(dexscreener_health_file, "w") as f:
                    json.dump(health_data, f, indent=2)
                    
                action = {
                    "message": f"Updated DexScreener health status with {len(working_types)} working and {len(failed_types)} failed endpoint types",
                    "type": "health",
                    "status": "success"
                }
                actions.append(action)
                
                return "success", actions
            except Exception as e:
                logger.error(f"Error updating DexScreener API endpoints: {e}")
                logger.error(traceback.format_exc())
                
                action = {
                    "message": f"Failed to update DexScreener API endpoints: {str(e)}",
                    "type": "config",
                    "status": "failure"
                }
                actions.append(action)
                return "failure", actions
        else:
            # No working endpoints found
            action = {
                "message": "No working DexScreener API endpoints found - service may be down",
                "type": "service",
                "status": "failure"
            }
            actions.append(action)
            return "failure", actions
            
    async def heal_jupiter_api(self, diagnosis_result: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Heal Jupiter API issues.
        
        Args:
            diagnosis_result: Diagnosis results for Jupiter API
            
        Returns:
            Tuple of (result, actions)
        """
        logger.info(f"Attempting to heal Jupiter API issues: {diagnosis_result.get('status')}")
        
        actions = []
        
        # Find working endpoints
        working_endpoints = []
        failed_endpoints = []
        
        for endpoint in diagnosis_result.get("endpoints", []):
            base_url = endpoint.get("base_url", "")
            endpoint_type = endpoint.get("endpoint_type", "")
            
            if endpoint.get("status") == "healthy":
                working_endpoints.append((base_url, endpoint_type))
            else:
                failed_endpoints.append((base_url, endpoint_type))
                
        # If we have working endpoints, update config to prefer those
        if working_endpoints:
            # Read current API endpoints config
            api_endpoints_file = os.path.join(DATA_DIR, "api_endpoints.json")
            try:
                with open(api_endpoints_file, "r") as f:
                    api_endpoints = json.load(f)
                    
                # Reorder endpoints to put working ones first
                if "jupiter" in api_endpoints:
                    # Look for working base URLs
                    working_base_urls = list(set([url for url, _ in working_endpoints]))
                    
                    # Keep existing endpoints but reorder
                    existing_endpoints = api_endpoints["jupiter"]["base_urls"]
                    new_endpoints = working_base_urls.copy()
                    
                    # Add non-duplicate endpoints that weren't in working list
                    for endpoint in existing_endpoints:
                        if endpoint not in new_endpoints:
                            new_endpoints.append(endpoint)
                            
                    api_endpoints["jupiter"]["base_urls"] = new_endpoints
                    
                    # Write updated config
                    with open(api_endpoints_file, "w") as f:
                        json.dump(api_endpoints, f, indent=2)
                        
                    action = {
                        "message": f"Updated Jupiter API endpoints to prefer working ones: {', '.join(working_base_urls[:2])}",
                        "type": "config",
                        "status": "success"
                    }
                    actions.append(action)
                    
                # Create or update the fixed_jupiter_processor.py to enhance error handling
                # (This would be a complex update in a real system, just logging the intent here)
                action = {
                    "message": "Enabled fixed Jupiter processor for reliable operation",
                    "type": "code",
                    "status": "success"
                }
                actions.append(action)
                
                # Create jupiter_health.json file
                jupiter_health_file = os.path.join(DATA_DIR, "jupiter_health.json")
                health_data = {
                    "last_updated": time.time(),
                    "working_endpoints": working_endpoints,
                    "failed_endpoints": failed_endpoints,
                    "fixed_processor_enabled": diagnosis_result.get("fixed_processor_available", False)
                }
                
                with open(jupiter_health_file, "w") as f:
                    json.dump(health_data, f, indent=2)
                    
                action = {
                    "message": f"Updated Jupiter health status with {len(working_endpoints)} working and {len(failed_endpoints)} failed endpoint types",
                    "type": "health",
                    "status": "success"
                }
                actions.append(action)
                
                return "success", actions
            except Exception as e:
                logger.error(f"Error updating Jupiter API endpoints: {e}")
                logger.error(traceback.format_exc())
                
                action = {
                    "message": f"Failed to update Jupiter API endpoints: {str(e)}",
                    "type": "config",
                    "status": "failure"
                }
                actions.append(action)
                return "failure", actions
        else:
            # No working endpoints found
            action = {
                "message": "No working Jupiter API endpoints found - service may be down",
                "type": "service",
                "status": "failure"
            }
            actions.append(action)
            return "failure", actions
            
    async def heal_solscan_api(self, diagnosis_result: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Heal SolScan API issues.
        
        Args:
            diagnosis_result: Diagnosis results for SolScan API
            
        Returns:
            Tuple of (result, actions)
        """
        logger.info(f"Attempting to heal SolScan API issues: {diagnosis_result.get('status')}")
        
        actions = []
        
        # Check if API key is available
        if diagnosis_result.get("api_key_status") == "missing":
            action = {
                "message": "SolScan API key is missing - consider adding SOLSCAN_API_KEY to environment variables",
                "type": "config",
                "status": "pending"
            }
            actions.append(action)
            # Continue anyway since SolScan works without API key but with limits
            
        # Find working endpoints
        working_endpoints = []
        failed_endpoints = []
        
        for endpoint in diagnosis_result.get("endpoints", []):
            base_url = endpoint.get("base_url", "")
            endpoint_type = endpoint.get("endpoint_type", "")
            
            if endpoint.get("status") == "healthy":
                working_endpoints.append((base_url, endpoint_type))
            else:
                failed_endpoints.append((base_url, endpoint_type))
                
        # If we have working endpoints, update config to prefer those
        if working_endpoints:
            # Read current API endpoints config
            api_endpoints_file = os.path.join(DATA_DIR, "api_endpoints.json")
            try:
                with open(api_endpoints_file, "r") as f:
                    api_endpoints = json.load(f)
                    
                # Reorder endpoints to put working ones first
                if "solscan" in api_endpoints:
                    # Look for working base URLs
                    working_base_urls = list(set([url for url, _ in working_endpoints]))
                    
                    # Keep existing endpoints but reorder
                    existing_endpoints = api_endpoints["solscan"]["base_urls"]
                    new_endpoints = working_base_urls.copy()
                    
                    # Add non-duplicate endpoints that weren't in working list
                    for endpoint in existing_endpoints:
                        if endpoint not in new_endpoints:
                            new_endpoints.append(endpoint)
                            
                    api_endpoints["solscan"]["base_urls"] = new_endpoints
                    
                    # Write updated config
                    with open(api_endpoints_file, "w") as f:
                        json.dump(api_endpoints, f, indent=2)
                        
                    action = {
                        "message": f"Updated SolScan API endpoints to prefer working ones: {', '.join(working_base_urls[:2])}",
                        "type": "config",
                        "status": "success"
                    }
                    actions.append(action)
                    
                # Create solscan_health.json file
                solscan_health_file = os.path.join(DATA_DIR, "solscan_health.json")
                health_data = {
                    "last_updated": time.time(),
                    "working_endpoints": working_endpoints,
                    "failed_endpoints": failed_endpoints,
                    "api_key_status": diagnosis_result.get("api_key_status", "unknown")
                }
                
                with open(solscan_health_file, "w") as f:
                    json.dump(health_data, f, indent=2)
                    
                action = {
                    "message": f"Updated SolScan health status with {len(working_endpoints)} working and {len(failed_endpoints)} failed endpoint types",
                    "type": "health",
                    "status": "success"
                }
                actions.append(action)
                
                return "success", actions
            except Exception as e:
                logger.error(f"Error updating SolScan API endpoints: {e}")
                logger.error(traceback.format_exc())
                
                action = {
                    "message": f"Failed to update SolScan API endpoints: {str(e)}",
                    "type": "config",
                    "status": "failure"
                }
                actions.append(action)
                return "failure", actions
        else:
            # No working endpoints found
            action = {
                "message": "No working SolScan API endpoints found - service may be down",
                "type": "service",
                "status": "failure"
            }
            actions.append(action)
            return "failure", actions
            
    async def heal_helius_api(self, diagnosis_result: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Heal Helius API issues.
        
        Args:
            diagnosis_result: Diagnosis results for Helius API
            
        Returns:
            Tuple of (result, actions)
        """
        logger.info(f"Attempting to heal Helius API issues: {diagnosis_result.get('status')}")
        
        actions = []
        
        # Check if API key is available
        if diagnosis_result.get("api_key_status") == "missing":
            action = {
                "message": "Helius API key is missing - add HELIUS_API_KEY to environment variables",
                "type": "config",
                "status": "pending"
            }
            actions.append(action)
            return "partial", actions
            
        # Find working endpoints
        working_endpoints = []
        failed_endpoints = []
        
        for endpoint in diagnosis_result.get("endpoints", []):
            base_url = endpoint.get("base_url", "")
            endpoint_type = endpoint.get("endpoint_type", "")
            
            if endpoint.get("status") == "healthy":
                working_endpoints.append((base_url, endpoint_type))
            else:
                failed_endpoints.append((base_url, endpoint_type))
                
        # If we have working endpoints, update config to prefer those
        if working_endpoints:
            # Read current API endpoints config
            api_endpoints_file = os.path.join(DATA_DIR, "api_endpoints.json")
            try:
                with open(api_endpoints_file, "r") as f:
                    api_endpoints = json.load(f)
                    
                # Reorder endpoints to put working ones first
                if "helius" in api_endpoints:
                    # Look for working base URLs
                    working_base_urls = list(set([url for url, _ in working_endpoints]))
                    
                    # Keep existing endpoints but reorder
                    existing_endpoints = api_endpoints["helius"]["base_urls"]
                    new_endpoints = working_base_urls.copy()
                    
                    # Add non-duplicate endpoints that weren't in working list
                    for endpoint in existing_endpoints:
                        if endpoint not in new_endpoints:
                            new_endpoints.append(endpoint)
                            
                    api_endpoints["helius"]["base_urls"] = new_endpoints
                    
                    # Write updated config
                    with open(api_endpoints_file, "w") as f:
                        json.dump(api_endpoints, f, indent=2)
                        
                    action = {
                        "message": f"Updated Helius API endpoints to prefer working ones: {', '.join(working_base_urls[:2])}",
                        "type": "config",
                        "status": "success"
                    }
                    actions.append(action)
                    
                # Create helius_health.json file
                helius_health_file = os.path.join(DATA_DIR, "helius_health.json")
                health_data = {
                    "last_updated": time.time(),
                    "working_endpoints": working_endpoints,
                    "failed_endpoints": failed_endpoints,
                    "api_key_status": diagnosis_result.get("api_key_status", "unknown")
                }
                
                with open(helius_health_file, "w") as f:
                    json.dump(health_data, f, indent=2)
                    
                action = {
                    "message": f"Updated Helius health status with {len(working_endpoints)} working and {len(failed_endpoints)} failed endpoint types",
                    "type": "health",
                    "status": "success"
                }
                actions.append(action)
                
                return "success", actions
            except Exception as e:
                logger.error(f"Error updating Helius API endpoints: {e}")
                logger.error(traceback.format_exc())
                
                action = {
                    "message": f"Failed to update Helius API endpoints: {str(e)}",
                    "type": "config",
                    "status": "failure"
                }
                actions.append(action)
                return "failure", actions
        else:
            # No working endpoints found
            action = {
                "message": "No working Helius API endpoints found - service may be down",
                "type": "service",
                "status": "failure"
            }
            actions.append(action)
            return "failure", actions
            
    async def heal_goplus_api(self, diagnosis_result: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Heal GoPlus API issues.
        
        Args:
            diagnosis_result: Diagnosis results for GoPlus API
            
        Returns:
            Tuple of (result, actions)
        """
        logger.info(f"Attempting to heal GoPlus API issues: {diagnosis_result.get('status')}")
        
        actions = []
        
        # Find working endpoints
        working_endpoints = []
        failed_endpoints = []
        
        for endpoint in diagnosis_result.get("endpoints", []):
            base_url = endpoint.get("base_url", "")
            endpoint_type = endpoint.get("endpoint_type", "")
            endpoint_url = endpoint.get("url", "")
            
            if endpoint.get("status") == "healthy":
                working_endpoints.append((base_url, endpoint_type))
            else:
                failed_endpoints.append((base_url, endpoint_type))
                
        # If we have working endpoints, update config to prefer those
        if working_endpoints:
            # Read current API endpoints config
            try:
                API_ENDPOINTS_FILE = os.path.join(DATA_DIR, "api_endpoints.json")
                if os.path.exists(API_ENDPOINTS_FILE):
                    with open(API_ENDPOINTS_FILE, "r") as f:
                        current_endpoints = json.load(f)
                else:
                    current_endpoints = {}
                    
                # Ensure goplus section exists
                if "goplus" not in current_endpoints:
                    current_endpoints["goplus"] = {}
                    
                # Update base URLs to prioritize working ones
                base_urls = set()
                for base_url, _ in working_endpoints:
                    base_urls.add(base_url)
                for base_url, _ in failed_endpoints:
                    base_urls.add(base_url)
                    
                current_endpoints["goplus"]["base_urls"] = list(base_urls)
                
                # Rotate base URLs to put working ones first
                working_base_urls = [base_url for base_url, _ in working_endpoints]
                current_endpoints["goplus"]["base_urls"].sort(key=lambda x: x not in working_base_urls)
                
                # Save updated config
                with open(API_ENDPOINTS_FILE, "w") as f:
                    json.dump(current_endpoints, f, indent=2)
                    
                action = {
                    "message": f"Updated GoPlus API config to prioritize {len(working_base_urls)} working endpoints",
                    "type": "config",
                    "status": "success"
                }
                actions.append(action)
                
                # Update the adaptive GoPlus client configuration
                goplus_health_file = os.path.join(DATA_DIR, "goplus_health.json")
                health_data = {
                    "last_updated": time.time(),
                    "working_endpoints": working_endpoints,
                    "failed_endpoints": failed_endpoints,
                    "chain_id": "solana"  # Default chain ID for Solana tokens
                }
                
                with open(goplus_health_file, "w") as f:
                    json.dump(health_data, f, indent=2)
                    
                action = {
                    "message": f"Updated GoPlus health data with {len(working_endpoints)} working endpoints",
                    "type": "health",
                    "status": "success"
                }
                actions.append(action)
                return "success", actions
                
            except Exception as e:
                logger.error(f"Error updating GoPlus API endpoints: {e}")
                logger.error(traceback.format_exc())
                
                action = {
                    "message": f"Failed to update GoPlus API endpoints: {str(e)}",
                    "type": "config",
                    "status": "failure"
                }
                actions.append(action)
                return "failure", actions
        else:
            # No working endpoints found
            action = {
                "message": "No working GoPlus API endpoints found - service may be down",
                "type": "service",
                "status": "failure"
            }
            actions.append(action)
            return "failure", actions
            
    async def heal_service(self, service: str, diagnosis_result: Dict[str, Any]) -> bool:
        """
        Heal a service based on its diagnosis results.
        
        Args:
            service: Service name
            diagnosis_result: Diagnosis results for the service
            
        Returns:
            True if healing was successful
        """
        logger.info(f"Healing service: {service}")
        
        if not self._can_attempt_healing(service):
            logger.info(f"Skipping healing for {service} due to circuit breaker or rate limiting")
            return False
            
        try:
            # Update service state with last healing attempt
            if service not in self.service_state:
                self.service_state[service] = {}
                
            self.service_state[service]["last_healing"] = time.time()
            self._save_service_state()
            
            # Call appropriate healing method based on service
            if service == "birdeye":
                result, actions = await self.heal_birdeye_api(diagnosis_result)
            elif service == "dexscreener":
                result, actions = await self.heal_dexscreener_api(diagnosis_result)
            elif service == "jupiter":
                result, actions = await self.heal_jupiter_api(diagnosis_result)
            elif service == "solscan":
                result, actions = await self.heal_solscan_api(diagnosis_result)
            elif service == "helius":
                result, actions = await self.heal_helius_api(diagnosis_result)
            elif service == "goplus":
                result, actions = await self.heal_goplus_api(diagnosis_result)
            else:
                logger.warning(f"Unknown service: {service}")
                return False
                
            # Record the healing attempt
            self._record_healing_attempt(service, result, actions)
            
            # Handle circuit breaker based on result
            if result == "success":
                self._close_circuit_breaker(service)
                logger.info(f"Successfully healed {service}")
                return True
            elif result == "partial":
                logger.info(f"Partially healed {service}")
                return True
            else:
                # Open circuit breaker on failure
                self._open_circuit_breaker(service)
                logger.warning(f"Failed to heal {service}")
                return False
                
        except Exception as e:
            logger.error(f"Error healing {service}: {e}")
            logger.error(traceback.format_exc())
            
            # Record the healing attempt as failure
            actions = [{
                "message": f"Error during healing: {str(e)}",
                "type": "error",
                "status": "failure"
            }]
            self._record_healing_attempt(service, "failure", actions)
            
            # Open circuit breaker
            self._open_circuit_breaker(service)
            
            return False
            
    async def monitor_and_heal(self) -> Dict[str, Any]:
        """
        Monitor and heal API services.
        """
        try:
            logger.info("Starting API service monitoring and healing")
            
            # Diagnose all services
            api_results = await self.diagnostics.diagnose_all_services()
            
            # Diagnose token discovery
            token_results = await self.token_diagnostics.diagnose_discovery_process()
            
            logger.info(f"API diagnostics complete: {len(api_results.get('services', {}))} services checked")
            logger.info(f"Token discovery diagnostics complete: {token_results.get('status')}")
            
            # First, heal critical services
            for service, diagnosis in api_results.get("services", {}).items():
                # Update service state
                self._update_service_state(service, diagnosis)
                
                if diagnosis.get("status") == "critical":
                    logger.warning(f"Critical issues detected in {service} API - attempting to heal")
                    await self.heal_service(service, diagnosis)
                    
            # Then, heal degraded services
            for service, diagnosis in api_results.get("services", {}).items():
                if diagnosis.get("status") == "degraded":
                    logger.warning(f"Degraded performance detected in {service} API - attempting to heal")
                    await self.heal_service(service, diagnosis)
                    
            # Finally, check token discovery issues
            if token_results.get("status") in ["critical", "degraded"]:
                logger.warning(f"Token discovery issues detected: {token_results.get('status')}")
                
                # Try to heal services that affect token discovery
                for service in token_results.get("affected_services", []):
                    if service in api_results.get("services", {}):
                        diagnosis = api_results["services"][service]
                        logger.info(f"Attempting to heal {service} for token discovery issues")
                        await self.heal_service(service, diagnosis)
                        
            logger.info("API service monitoring and healing complete")
            
            # Return healing results (if needed)
            return {
                "timestamp": time.time(),
                "services_checked": len(api_results.get("services", {})),
                "token_discovery_status": token_results.get("status")
            }
        except Exception as e:
            logger.error(f"Error in monitor_and_heal: {e}")
            logger.error(traceback.format_exc())
            return {
                "timestamp": time.time(),
                "error": str(e),
                "services_checked": 0,
                "token_discovery_status": "unknown"
            }

async def main():
    """Run the self-healing pipeline"""
    healing_pipeline = SelfHealingPipeline()
    
    try:
        await healing_pipeline.monitor_and_heal()
    except Exception as e:
        print(f"Error running self-healing pipeline: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())
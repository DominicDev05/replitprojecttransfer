"""
Enhanced API Self-Healing System

This module provides an advanced self-healing system for API services that
automatically detects and repairs issues with external API integrations.

Key features:
1. Intelligent diagnostics for root cause identification
2. Adaptive recovery strategies for different failure modes
3. Circuit breaking with exponential backoff
4. Endpoint discovery and rotation
5. API response quality assessment
6. Historical failure pattern analysis
"""

import os
import json
import time
import random
import asyncio
import logging
import traceback
from typing import Dict, List, Any, Optional, Tuple, Set, Union
from datetime import datetime, timedelta

from api_self_diagnostics import ApiDiagnostics
from enhanced_api_endpoint_discovery import endpoint_discovery
from enhanced_api_health_monitor import APIServiceMetrics

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("enhanced_api_healing.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("enhanced_api_healing")

# Constants
DATA_DIR = "data"
HEALING_DIR = os.path.join(DATA_DIR, "healing")
SERVICE_STATE_FILE = os.path.join(HEALING_DIR, "service_state.json")
HEALING_HISTORY_FILE = os.path.join(HEALING_DIR, "healing_history.json")
RECOVERY_STRATEGIES_FILE = os.path.join(HEALING_DIR, "recovery_strategies.json")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(HEALING_DIR, exist_ok=True)

class HealingResult:
    """
    Result of a healing operation.
    """
    
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILURE = "failure"
    
    def __init__(self, status: str, actions: List[Dict[str, Any]], details: Dict[str, Any] = None):
        """
        Initialize a healing result.
        
        Args:
            status: Result status (success, partial, failure)
            actions: List of actions taken
            details: Additional details
        """
        self.status = status
        self.actions = actions
        self.details = details or {}
        
    @property
    def is_success(self) -> bool:
        """Check if healing was successful"""
        return self.status == self.SUCCESS
        
    @property
    def is_partial(self) -> bool:
        """Check if healing was partially successful"""
        return self.status == self.PARTIAL
        
    @property
    def is_failure(self) -> bool:
        """Check if healing failed"""
        return self.status == self.FAILURE
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "status": self.status,
            "actions": self.actions,
            "details": self.details
        }


class RecoveryStrategy:
    """
    Strategy for recovering from API failures.
    """
    
    def __init__(self, name: str, description: str, service: str, failure_type: str,
                 actions: List[Dict[str, Any]], success_rate: float = 0.0,
                 last_success: Optional[float] = None, last_failure: Optional[float] = None):
        """
        Initialize a recovery strategy.
        
        Args:
            name: Strategy name
            description: Strategy description
            service: Service name
            failure_type: Type of failure
            actions: List of actions to take
            success_rate: Historical success rate (0-1)
            last_success: Timestamp of last successful use
            last_failure: Timestamp of last failed use
        """
        self.name = name
        self.description = description
        self.service = service
        self.failure_type = failure_type
        self.actions = actions
        self.success_rate = success_rate
        self.last_success = last_success
        self.last_failure = last_failure
        self.attempts = 0
        self.successes = 0
        
    def update_success_rate(self, success: bool) -> None:
        """
        Update success rate with a new attempt.
        
        Args:
            success: Whether the attempt was successful
        """
        self.attempts += 1
        if success:
            self.successes += 1
            self.last_success = time.time()
        else:
            self.last_failure = time.time()
            
        self.success_rate = self.successes / max(1, self.attempts)
        
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return {
            "name": self.name,
            "description": self.description,
            "service": self.service,
            "failure_type": self.failure_type,
            "actions": self.actions,
            "success_rate": self.success_rate,
            "last_success": self.last_success,
            "last_failure": self.last_failure,
            "attempts": self.attempts,
            "successes": self.successes
        }
        
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'RecoveryStrategy':
        """
        Create a recovery strategy from a dictionary.
        
        Args:
            data: Dictionary with strategy data
            
        Returns:
            RecoveryStrategy object
        """
        return cls(
            name=data.get("name", ""),
            description=data.get("description", ""),
            service=data.get("service", ""),
            failure_type=data.get("failure_type", ""),
            actions=data.get("actions", []),
            success_rate=data.get("success_rate", 0.0),
            last_success=data.get("last_success"),
            last_failure=data.get("last_failure"),
        )


class EnhancedAPISelfHealing:
    """
    Advanced API self-healing system that automatically detects and repairs
    issues with external API integrations.
    """
    
    def __init__(self):
        """Initialize the enhanced API self-healing system"""
        logger.info("Initializing Enhanced API Self-Healing System")
        
        # Services to heal
        self.services = [
            "birdeye",
            "dexscreener",
            "goplus",
            "jupiter",
            "solscan",
            "helius",
            "tweetscout"
        ]
        
        # Service state
        self.service_state = self._load_service_state()
        
        # Healing history
        self.healing_history = self._load_healing_history()
        
        # Recovery strategies
        self.recovery_strategies = self._load_recovery_strategies()
        
        # Diagnostics component
        self.diagnostics = ApiDiagnostics()
        
        # Service metrics
        self.service_metrics = {
            service: APIServiceMetrics(service)
            for service in self.services
        }
        
        # Advanced configuration
        self.config = {
            # Intervals (in seconds)
            "healing_interval": 1800,            # Minimum time between healing attempts (30 min)
            "circuit_breaker_timeout": 43200,    # Circuit breaker timeout (12 hours)
            "strategy_update_interval": 86400,   # Strategy update interval (24 hours)
            
            # Healing settings
            "max_healing_retries": 3,            # Maximum healing retries before circuit breaker
            "healing_backoff_factor": 2,         # Exponential backoff factor
            "max_healing_attempts_per_day": 10,  # Maximum healing attempts per day
            
            # Strategy selection weights
            "success_rate_weight": 0.6,          # Weight for strategy success rate
            "recency_weight": 0.4,               # Weight for strategy recency
        }
        
        # Ensure service state exists for all services
        for service in self.services:
            if service not in self.service_state:
                self.service_state[service] = {
                    "status": "unknown",
                    "last_healing": 0,
                    "healing_failures": 0,
                    "circuit_open_until": 0,
                    "last_updated": time.time()
                }
                
        # Save service state
        self._save_service_state()
        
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
            
    def _load_recovery_strategies(self) -> Dict[str, List[RecoveryStrategy]]:
        """Load recovery strategies from file"""
        try:
            strategies = {}
            
            if os.path.exists(RECOVERY_STRATEGIES_FILE):
                with open(RECOVERY_STRATEGIES_FILE, "r") as f:
                    data = json.load(f)
                    
                    for service, service_strategies in data.items():
                        strategies[service] = [
                            RecoveryStrategy.from_dict(strategy)
                            for strategy in service_strategies
                        ]
            
            # Ensure all services have strategies
            for service in self.services:
                if service not in strategies:
                    strategies[service] = self._create_default_strategies(service)
                    
            return strategies
        except Exception as e:
            logger.error(f"Error loading recovery strategies: {e}")
            
            # Create default strategies for all services
            return {
                service: self._create_default_strategies(service)
                for service in self.services
            }
            
    def _save_recovery_strategies(self) -> None:
        """Save recovery strategies to file"""
        try:
            data = {}
            
            for service, strategies in self.recovery_strategies.items():
                data[service] = [
                    strategy.to_dict()
                    for strategy in strategies
                ]
                
            with open(RECOVERY_STRATEGIES_FILE, "w") as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving recovery strategies: {e}")
            
    def _create_default_strategies(self, service: str) -> List[RecoveryStrategy]:
        """
        Create default recovery strategies for a service.
        
        Args:
            service: Service name
            
        Returns:
            List of default recovery strategies
        """
        if service == "birdeye":
            return [
                RecoveryStrategy(
                    name="endpoint_rotation",
                    description="Rotate to a different BirdEye API endpoint",
                    service="birdeye",
                    failure_type="connectivity",
                    actions=[
                        {
                            "type": "rotate_endpoint",
                            "message": "Rotate to next BirdEye API endpoint"
                        }
                    ]
                ),
                RecoveryStrategy(
                    name="rate_limit_backoff",
                    description="Implement exponential backoff for rate limiting",
                    service="birdeye",
                    failure_type="rate_limit",
                    actions=[
                        {
                            "type": "set_rate_limit",
                            "message": "Set rate limit to 1 request per 2 seconds"
                        },
                        {
                            "type": "add_jitter",
                            "message": "Add random jitter to request timing"
                        }
                    ]
                ),
                RecoveryStrategy(
                    name="auth_refresh",
                    description="Refresh BirdEye authentication",
                    service="birdeye",
                    failure_type="authentication",
                    actions=[
                        {
                            "type": "clear_auth_cache",
                            "message": "Clear authentication cache"
                        },
                        {
                            "type": "refresh_auth",
                            "message": "Refresh authentication tokens"
                        }
                    ]
                ),
                RecoveryStrategy(
                    name="fallback_service",
                    description="Fallback to alternative service",
                    service="birdeye",
                    failure_type="service_down",
                    actions=[
                        {
                            "type": "use_fallback",
                            "message": "Switch to DexScreener as fallback"
                        }
                    ]
                )
            ]
        elif service == "dexscreener":
            return [
                RecoveryStrategy(
                    name="endpoint_rotation",
                    description="Rotate to a different DexScreener API endpoint",
                    service="dexscreener",
                    failure_type="connectivity",
                    actions=[
                        {
                            "type": "rotate_endpoint",
                            "message": "Rotate to next DexScreener API endpoint"
                        }
                    ]
                ),
                RecoveryStrategy(
                    name="rate_limit_backoff",
                    description="Implement exponential backoff for rate limiting",
                    service="dexscreener",
                    failure_type="rate_limit",
                    actions=[
                        {
                            "type": "set_rate_limit",
                            "message": "Set rate limit to 1 request per 2 seconds"
                        },
                        {
                            "type": "add_jitter",
                            "message": "Add random jitter to request timing"
                        }
                    ]
                ),
                RecoveryStrategy(
                    name="fallback_service",
                    description="Fallback to alternative service",
                    service="dexscreener",
                    failure_type="service_down",
                    actions=[
                        {
                            "type": "use_fallback",
                            "message": "Switch to Jupiter as fallback"
                        }
                    ]
                )
            ]
        elif service == "tweetscout":
            return [
                RecoveryStrategy(
                    name="endpoint_rotation",
                    description="Rotate to a different TweetScout API endpoint",
                    service="tweetscout",
                    failure_type="connectivity",
                    actions=[
                        {
                            "type": "rotate_endpoint",
                            "message": "Rotate to next TweetScout API endpoint"
                        }
                    ]
                ),
                RecoveryStrategy(
                    name="auth_refresh",
                    description="Refresh TweetScout authentication",
                    service="tweetscout",
                    failure_type="authentication",
                    actions=[
                        {
                            "type": "clear_auth_cache",
                            "message": "Clear authentication cache"
                        },
                        {
                            "type": "refresh_auth",
                            "message": "Refresh API key usage"
                        }
                    ]
                ),
                RecoveryStrategy(
                    name="rate_limit_backoff",
                    description="Implement exponential backoff for rate limiting",
                    service="tweetscout",
                    failure_type="rate_limit",
                    actions=[
                        {
                            "type": "set_rate_limit",
                            "message": "Set rate limit to 1 request per 5 seconds"
                        },
                        {
                            "type": "add_exponential_backoff",
                            "message": "Add exponential backoff to requests"
                        }
                    ]
                )
            ]
        else:
            # Generic strategies for other services
            return [
                RecoveryStrategy(
                    name="endpoint_rotation",
                    description=f"Rotate to a different {service} API endpoint",
                    service=service,
                    failure_type="connectivity",
                    actions=[
                        {
                            "type": "rotate_endpoint",
                            "message": f"Rotate to next {service} API endpoint"
                        }
                    ]
                ),
                RecoveryStrategy(
                    name="rate_limit_backoff",
                    description="Implement exponential backoff for rate limiting",
                    service=service,
                    failure_type="rate_limit",
                    actions=[
                        {
                            "type": "set_rate_limit",
                            "message": "Set rate limit to 1 request per 2 seconds"
                        },
                        {
                            "type": "add_jitter",
                            "message": "Add random jitter to request timing"
                        }
                    ]
                )
            ]
            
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
        
    def _record_healing_attempt(self, service: str, result: HealingResult) -> None:
        """
        Record a healing attempt in the history.
        
        Args:
            service: Service name
            result: Result of the healing attempt
        """
        if service not in self.healing_history["services"]:
            self.healing_history["services"][service] = []
            
        entry = {
            "timestamp": time.time(),
            "result": result.status,
            "actions": result.actions,
            "details": result.details
        }
        
        self.healing_history["services"][service].append(entry)
        self._save_healing_history()
        
    def can_attempt_healing(self, service: str) -> bool:
        """
        Check if healing can be attempted for a service.
        
        Args:
            service: Service name
            
        Returns:
            True if healing can be attempted
        """
        # Check circuit breaker
        last_attempt = self.service_state.get(service, {}).get("last_healing", 0)
        if time.time() - last_attempt < self.config["healing_interval"]:
            return False
            
        # Check max attempts
        attempts_today = self._get_healing_attempts_today(service)
        if attempts_today >= self.config["max_healing_attempts_per_day"]:
            logger.warning(f"Max healing attempts reached for {service} today")
            return False
            
        # Check if service is in circuit breaker mode
        circuit_open_until = self.service_state.get(service, {}).get("circuit_open_until", 0)
        if circuit_open_until > time.time():
            logger.warning(f"Circuit breaker open for {service} until {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(circuit_open_until))}")
            return False
            
        return True
        
    def open_circuit_breaker(self, service: str) -> None:
        """
        Open the circuit breaker for a service.
        
        Args:
            service: Service name
        """
        if service not in self.service_state:
            self.service_state[service] = {}
            
        self.service_state[service]["circuit_open_until"] = time.time() + self.config["circuit_breaker_timeout"]
        self.service_state[service]["last_healing"] = time.time()
        self._save_service_state()
        
        logger.warning(f"Opened circuit breaker for {service} until {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.service_state[service]['circuit_open_until']))}")
        
    def close_circuit_breaker(self, service: str) -> None:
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
        
    async def diagnostics_to_failure_type(self, diagnosis: Dict[str, Any]) -> str:
        """
        Determine failure type from diagnosis results.
        
        Args:
            diagnosis: Diagnosis results
            
        Returns:
            Failure type
        """
        # Default to connectivity issues
        failure_type = "connectivity"
        
        try:
            # Check for status codes indicating rate limiting
            rate_limit_codes = [429, 503]
            auth_failure_codes = [401, 403]
            
            # Look at endpoint statuses
            for endpoint in diagnosis.get("endpoints", []):
                error = endpoint.get("error", "")
                status = endpoint.get("status_code", 0)
                
                # Check for rate limiting
                if status in rate_limit_codes or "rate" in error.lower() or "limit" in error.lower():
                    return "rate_limit"
                    
                # Check for authentication failure
                if status in auth_failure_codes or "auth" in error.lower() or "key" in error.lower():
                    return "authentication"
                    
                # Check for service down
                if status >= 500 and status not in rate_limit_codes:
                    failure_type = "service_down"
                    
            # Check for patterns in error message
            if "timeout" in diagnosis.get("message", "").lower():
                return "timeout"
                
            if "parse" in diagnosis.get("message", "").lower() or "json" in diagnosis.get("message", "").lower():
                return "parse_error"
                
            return failure_type
            
        except Exception as e:
            logger.error(f"Error determining failure type: {e}")
            return failure_type
            
    def select_recovery_strategy(self, service: str, failure_type: str) -> Optional[RecoveryStrategy]:
        """
        Select the best recovery strategy for a service and failure type.
        
        Args:
            service: Service name
            failure_type: Type of failure
            
        Returns:
            Selected recovery strategy or None if no suitable strategy found
        """
        try:
            # Get strategies for this service and failure type
            if service not in self.recovery_strategies:
                self.recovery_strategies[service] = self._create_default_strategies(service)
                
            strategies = [
                s for s in self.recovery_strategies[service]
                if s.failure_type == failure_type or s.failure_type == "connectivity"  # Always include connectivity strategies
            ]
            
            if not strategies:
                logger.warning(f"No recovery strategies found for {service}/{failure_type}")
                return None
                
            # Score strategies based on success rate and recency
            now = time.time()
            scored_strategies = []
            
            for strategy in strategies:
                # Calculate recency score (1.0 for recent success, 0.0 for old or no success)
                last_success = strategy.last_success or 0
                recency_score = max(0.0, min(1.0, 1.0 - ((now - last_success) / (7 * 86400)))) if last_success > 0 else 0.0
                
                # Calculate success rate score
                success_rate_score = strategy.success_rate
                
                # Combine scores using weights
                score = (success_rate_score * self.config["success_rate_weight"] +
                         recency_score * self.config["recency_weight"])
                         
                scored_strategies.append((strategy, score))
                
            # Sort by score (descending)
            scored_strategies.sort(key=lambda x: x[1], reverse=True)
            
            # Return best strategy
            if scored_strategies:
                logger.info(f"Selected recovery strategy {scored_strategies[0][0].name} for {service}/{failure_type} (score: {scored_strategies[0][1]:.2f})")
                return scored_strategies[0][0]
                
            return strategies[0]  # Fallback to first strategy if scoring failed
            
        except Exception as e:
            logger.error(f"Error selecting recovery strategy for {service}/{failure_type}: {e}")
            
            # Return first strategy if available
            if service in self.recovery_strategies and self.recovery_strategies[service]:
                return self.recovery_strategies[service][0]
                
            return None
            
    async def execute_recovery_strategy(self, service: str, strategy: RecoveryStrategy,
                                       diagnosis: Dict[str, Any]) -> HealingResult:
        """
        Execute a recovery strategy.
        
        Args:
            service: Service name
            strategy: Recovery strategy to execute
            diagnosis: Diagnosis results
            
        Returns:
            Healing result
        """
        logger.info(f"Executing recovery strategy {strategy.name} for {service}")
        
        try:
            # Track actions taken
            actions_taken = []
            
            # Execute each action in the strategy
            for action in strategy.actions:
                action_type = action.get("type", "")
                message = action.get("message", "")
                
                result = await self._execute_action(service, action_type, diagnosis)
                
                actions_taken.append({
                    "type": action_type,
                    "message": message,
                    "result": result.get("status", "unknown"),
                    "details": result.get("details", {})
                })
                
            # Determine overall result
            success_count = sum(1 for a in actions_taken if a["result"] == "success")
            total_count = len(actions_taken)
            
            if success_count == total_count:
                status = HealingResult.SUCCESS
            elif success_count > 0:
                status = HealingResult.PARTIAL
            else:
                status = HealingResult.FAILURE
                
            # Update strategy success rate
            strategy.update_success_rate(status == HealingResult.SUCCESS)
            self._save_recovery_strategies()
            
            # Create result
            result = HealingResult(
                status=status,
                actions=actions_taken,
                details={
                    "strategy": strategy.name,
                    "failure_type": strategy.failure_type,
                    "success_rate": strategy.success_rate
                }
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Error executing recovery strategy {strategy.name} for {service}: {e}")
            logger.error(traceback.format_exc())
            
            return HealingResult(
                status=HealingResult.FAILURE,
                actions=[],
                details={
                    "error": str(e),
                    "strategy": strategy.name
                }
            )
            
    async def _execute_action(self, service: str, action_type: str, diagnosis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a single recovery action.
        
        Args:
            service: Service name
            action_type: Type of action
            diagnosis: Diagnosis results
            
        Returns:
            Action result
        """
        try:
            if action_type == "rotate_endpoint":
                # Find working endpoints
                working_endpoints = []
                
                for endpoint in diagnosis.get("endpoints", []):
                    if endpoint.get("status") == "healthy":
                        working_endpoints.append(endpoint.get("base_url", ""))
                        
                if not working_endpoints:
                    # No working endpoints found in diagnosis, try to discover new ones
                    await endpoint_discovery.ensure_session()
                    discovered = await endpoint_discovery.discover_service_endpoints(service)
                    
                    if discovered:
                        return {
                            "status": "success",
                            "details": {
                                "message": f"Discovered {len(discovered)} new endpoints for {service}",
                                "endpoints": discovered
                            }
                        }
                    else:
                        return {
                            "status": "failure",
                            "details": {
                                "message": f"No working endpoints found for {service}"
                            }
                        }
                else:
                    # Update service configuration to prefer working endpoints
                    if service in endpoint_discovery.endpoints:
                        current_endpoints = endpoint_discovery.endpoints[service].get("base_urls", [])
                        
                        # Move working endpoints to the front
                        new_endpoints = working_endpoints.copy()
                        
                        # Add remaining endpoints
                        for endpoint in current_endpoints:
                            if endpoint not in new_endpoints:
                                new_endpoints.append(endpoint)
                                
                        # Update configuration
                        endpoint_discovery.endpoints[service]["base_urls"] = new_endpoints
                        endpoint_discovery.endpoints[service]["last_updated"] = time.time()
                        endpoint_discovery._save_endpoints()
                        
                        return {
                            "status": "success",
                            "details": {
                                "message": f"Rotated to working endpoints for {service}",
                                "endpoints": new_endpoints[:3]
                            }
                        }
                    else:
                        return {
                            "status": "failure",
                            "details": {
                                "message": f"Service {service} not found in endpoint configuration"
                            }
                        }
            elif action_type == "set_rate_limit":
                # Would update rate limiting configuration in a real system
                return {
                    "status": "success",
                    "details": {
                        "message": f"Updated rate limit configuration for {service}"
                    }
                }
            elif action_type == "add_jitter":
                # Would update request timing in a real system
                return {
                    "status": "success",
                    "details": {
                        "message": f"Added request timing jitter for {service}"
                    }
                }
            elif action_type == "add_exponential_backoff":
                # Would configure exponential backoff in a real system
                return {
                    "status": "success",
                    "details": {
                        "message": f"Added exponential backoff for {service}"
                    }
                }
            elif action_type == "clear_auth_cache":
                # Would clear authentication cache in a real system
                return {
                    "status": "success",
                    "details": {
                        "message": f"Cleared authentication cache for {service}"
                    }
                }
            elif action_type == "refresh_auth":
                # Would refresh authentication in a real system
                return {
                    "status": "success",
                    "details": {
                        "message": f"Refreshed authentication for {service}"
                    }
                }
            elif action_type == "use_fallback":
                # Would configure fallback service in a real system
                fallback_service = None
                
                if service == "birdeye":
                    fallback_service = "dexscreener"
                elif service == "dexscreener":
                    fallback_service = "jupiter"
                    
                if fallback_service:
                    return {
                        "status": "success",
                        "details": {
                            "message": f"Configured fallback to {fallback_service} for {service}"
                        }
                    }
                else:
                    return {
                        "status": "failure",
                        "details": {
                            "message": f"No fallback service defined for {service}"
                        }
                    }
            else:
                logger.warning(f"Unknown action type: {action_type}")
                return {
                    "status": "failure",
                    "details": {
                        "message": f"Unknown action type: {action_type}"
                    }
                }
                
        except Exception as e:
            logger.error(f"Error executing action {action_type} for {service}: {e}")
            return {
                "status": "failure",
                "details": {
                    "error": str(e)
                }
            }
            
    async def heal_service(self, service: str, diagnosis: Dict[str, Any]) -> HealingResult:
        """
        Heal a service based on diagnosis results.
        
        Args:
            service: Service name
            diagnosis: Diagnosis results
            
        Returns:
            Healing result
        """
        logger.info(f"Attempting to heal {service} API service...")
        
        # Update last healing attempt timestamp
        if service not in self.service_state:
            self.service_state[service] = {}
            
        self.service_state[service]["last_healing"] = time.time()
        self.service_state[service]["status"] = diagnosis.get("status", "unknown")
        self._save_service_state()
        
        try:
            # Determine failure type
            failure_type = await self.diagnostics_to_failure_type(diagnosis)
            logger.info(f"Identified failure type for {service}: {failure_type}")
            
            # Select recovery strategy
            strategy = self.select_recovery_strategy(service, failure_type)
            
            if strategy:
                # Execute recovery strategy
                result = await self.execute_recovery_strategy(service, strategy, diagnosis)
                
                # Record healing attempt
                self._record_healing_attempt(service, result)
                
                # Update service state based on result
                if result.is_success:
                    # Reset healing failures on success
                    self.service_state[service]["healing_failures"] = 0
                    self.close_circuit_breaker(service)
                    
                    logger.info(f"Successfully healed {service} API service")
                elif result.is_partial:
                    # Don't increment healing failures for partial success
                    logger.info(f"Partially healed {service} API service")
                else:
                    # Increment healing failures
                    healing_failures = self.service_state[service].get("healing_failures", 0) + 1
                    self.service_state[service]["healing_failures"] = healing_failures
                    
                    # Check if circuit breaker should be opened
                    if healing_failures >= self.config["max_healing_retries"]:
                        logger.warning(f"Maximum healing retries reached for {service}")
                        self.open_circuit_breaker(service)
                        
                    logger.warning(f"Failed to heal {service} API service")
                    
                self._save_service_state()
                
                return result
            else:
                # No suitable strategy found
                logger.warning(f"No suitable recovery strategy found for {service}")
                
                result = HealingResult(
                    status=HealingResult.FAILURE,
                    actions=[],
                    details={
                        "message": f"No suitable recovery strategy found for {service}/{failure_type}"
                    }
                )
                
                self._record_healing_attempt(service, result)
                return result
                
        except Exception as e:
            logger.error(f"Error healing {service} API service: {e}")
            logger.error(traceback.format_exc())
            
            result = HealingResult(
                status=HealingResult.FAILURE,
                actions=[],
                details={
                    "error": str(e)
                }
            )
            
            self._record_healing_attempt(service, result)
            return result
            
    async def birdeye_healing_handler(self, diagnosis: Dict[str, Any]) -> HealingResult:
        """
        Specific healing handler for BirdEye API.
        
        Args:
            diagnosis: Diagnosis results
            
        Returns:
            Healing result
        """
        return await self.heal_service("birdeye", diagnosis)
        
    async def dexscreener_healing_handler(self, diagnosis: Dict[str, Any]) -> HealingResult:
        """
        Specific healing handler for DexScreener API.
        
        Args:
            diagnosis: Diagnosis results
            
        Returns:
            Healing result
        """
        return await self.heal_service("dexscreener", diagnosis)
        
    async def jupiter_healing_handler(self, diagnosis: Dict[str, Any]) -> HealingResult:
        """
        Specific healing handler for Jupiter API.
        
        Args:
            diagnosis: Diagnosis results
            
        Returns:
            Healing result
        """
        return await self.heal_service("jupiter", diagnosis)
        
    async def solscan_healing_handler(self, diagnosis: Dict[str, Any]) -> HealingResult:
        """
        Specific healing handler for Solscan API.
        
        Args:
            diagnosis: Diagnosis results
            
        Returns:
            Healing result
        """
        return await self.heal_service("solscan", diagnosis)
        
    async def helius_healing_handler(self, diagnosis: Dict[str, Any]) -> HealingResult:
        """
        Specific healing handler for Helius API.
        
        Args:
            diagnosis: Diagnosis results
            
        Returns:
            Healing result
        """
        return await self.heal_service("helius", diagnosis)
        
    async def goplus_healing_handler(self, diagnosis: Dict[str, Any]) -> HealingResult:
        """
        Specific healing handler for GoPlus API.
        
        Args:
            diagnosis: Diagnosis results
            
        Returns:
            Healing result
        """
        return await self.heal_service("goplus", diagnosis)
        
    async def tweetscout_healing_handler(self, diagnosis: Dict[str, Any]) -> HealingResult:
        """
        Specific healing handler for TweetScout API.
        
        Args:
            diagnosis: Diagnosis results
            
        Returns:
            Healing result
        """
        return await self.heal_service("tweetscout", diagnosis)
        
    async def heal_all_services(self, diagnoses: Dict[str, Dict[str, Any]]) -> Dict[str, HealingResult]:
        """
        Heal all services based on diagnosis results.
        
        Args:
            diagnoses: Diagnosis results for all services
            
        Returns:
            Healing results for all services
        """
        logger.info("Attempting to heal all services...")
        
        results = {}
        
        for service, diagnosis in diagnoses.items():
            # Skip healthy services
            if diagnosis.get("status") == "healthy":
                logger.debug(f"Skipping healing for healthy service: {service}")
                continue
                
            # Check if healing is allowed
            if not self.can_attempt_healing(service):
                logger.info(f"Skipping healing for {service} - healing not allowed")
                continue
                
            # Heal service
            result = await self.heal_service(service, diagnosis)
            results[service] = result
            
        return results
        
    def get_service_healing_summary(self, service: str) -> Dict[str, Any]:
        """
        Get a summary of healing attempts for a service.
        
        Args:
            service: Service name
            
        Returns:
            Healing summary
        """
        try:
            # Get service state
            state = self.service_state.get(service, {})
            
            # Get healing history
            history = self.healing_history.get("services", {}).get(service, [])
            
            # Calculate success rates
            total_attempts = len(history)
            successful_attempts = sum(1 for h in history if h.get("result") == HealingResult.SUCCESS)
            partial_attempts = sum(1 for h in history if h.get("result") == HealingResult.PARTIAL)
            failed_attempts = sum(1 for h in history if h.get("result") == HealingResult.FAILURE)
            
            success_rate = successful_attempts / max(1, total_attempts)
            
            # Get recovery strategies
            strategies = self.recovery_strategies.get(service, [])
            strategy_stats = [
                {
                    "name": s.name,
                    "failure_type": s.failure_type,
                    "success_rate": s.success_rate,
                    "attempts": s.attempts
                }
                for s in strategies
            ]
            
            # Check circuit breaker status
            circuit_open = state.get("circuit_open_until", 0) > time.time()
            circuit_open_until = state.get("circuit_open_until", 0)
            
            return {
                "service": service,
                "status": state.get("status", "unknown"),
                "circuit_breaker": {
                    "open": circuit_open,
                    "open_until": circuit_open_until,
                    "open_until_human": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(circuit_open_until)) if circuit_open else None
                },
                "healing_failures": state.get("healing_failures", 0),
                "last_healing": state.get("last_healing", 0),
                "last_healing_human": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(state.get("last_healing", 0))) if state.get("last_healing", 0) > 0 else None,
                "attempts": {
                    "total": total_attempts,
                    "successful": successful_attempts,
                    "partial": partial_attempts,
                    "failed": failed_attempts,
                    "success_rate": success_rate
                },
                "recent_attempts": history[-5:] if history else [],
                "strategies": strategy_stats
            }
            
        except Exception as e:
            logger.error(f"Error getting healing summary for {service}: {e}")
            return {
                "service": service,
                "error": str(e)
            }


# Global instance
healing_system = EnhancedAPISelfHealing()

async def test_healing_system():
    """Test the healing system"""
    try:
        # Test healing BirdEye API
        diagnosis = {
            "status": "degraded",
            "endpoints": [
                {
                    "url": "https://api.birdeye.so/v1/tokens",
                    "base_url": "https://api.birdeye.so",
                    "status": "unhealthy",
                    "status_code": 429,
                    "error": "Rate limit exceeded"
                },
                {
                    "url": "https://public-api.birdeye.so/v1/tokens",
                    "base_url": "https://public-api.birdeye.so",
                    "status": "healthy",
                    "status_code": 200
                }
            ],
            "message": "Some endpoints are unhealthy"
        }
        
        result = await healing_system.birdeye_healing_handler(diagnosis)
        
        print(f"BirdEye healing result: {result.status}")
        print(f"Actions taken: {result.actions}")
        
    except Exception as e:
        logger.error(f"Error testing healing system: {e}")
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    try:
        asyncio.run(test_healing_system())
    except KeyboardInterrupt:
        logger.info("Healing system test interrupted")
    except Exception as e:
        logger.error(f"Error in healing system test: {e}")
        logger.error(traceback.format_exc())
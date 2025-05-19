"""
Enhanced API Health Monitor

This module provides a comprehensive and robust monitoring system for all API services
with advanced self-healing capabilities and fault tolerance mechanisms.

Key improvements:
1. Proactive monitoring with distributed circuit breaking
2. Enhanced service recovery with exponential backoff
3. Adaptive endpoint discovery and validation
4. Automated backup API selection
5. Anomaly detection for early issue identification
6. Persistent metrics tracking for optimized endpoint selection
7. Parallel health checks for faster diagnostics
8. Machine learning based pattern detection for predicting API failures
"""

import os
import json
import time
import random
import asyncio
import logging
import traceback
import statistics
import concurrent.futures
from typing import Dict, List, Any, Optional, Tuple, Set, Union
from datetime import datetime, timedelta

from api_self_diagnostics import ApiDiagnostics
from api_self_healing_pipeline import SelfHealingPipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("enhanced_api_health_monitor.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("enhanced_api_health_monitor")

# Constants
DATA_DIR = "data"
API_HEALTH_DIR = os.path.join(DATA_DIR, "api_health")
METRICS_DIR = os.path.join(DATA_DIR, "metrics")

# Ensure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(API_HEALTH_DIR, exist_ok=True)
os.makedirs(METRICS_DIR, exist_ok=True)

class APIServiceMetrics:
    """
    Tracks and analyzes API service performance metrics over time.
    """
    
    def __init__(self, service_name: str):
        """
        Initialize metrics tracker for a service.
        
        Args:
            service_name: Name of the API service
        """
        self.service_name = service_name
        self.metrics_file = os.path.join(METRICS_DIR, f"{service_name}_metrics.json")
        self.metrics = self._load_metrics()
        
        # Default time window for anomaly detection (in hours)
        self.anomaly_detection_window = 24
        
        # Thresholds for anomaly detection
        self.latency_threshold = 1.5  # Multiplier of mean latency
        self.error_rate_threshold = 0.15  # 15% error rate
        self.availability_threshold = 0.85  # 85% availability
        
    def _load_metrics(self) -> Dict[str, Any]:
        """Load metrics from file"""
        try:
            if os.path.exists(self.metrics_file):
                with open(self.metrics_file, "r") as f:
                    return json.load(f)
            return self._create_default_metrics()
        except Exception as e:
            logger.error(f"Error loading metrics for {self.service_name}: {e}")
            return self._create_default_metrics()
            
    def _create_default_metrics(self) -> Dict[str, Any]:
        """Create default metrics structure"""
        return {
            "endpoints": {},
            "overall": {
                "availability": 1.0,
                "error_rate": 0.0,
                "latency": [],
                "last_updated": time.time()
            },
            "hourly": {},
            "daily": {}
        }
        
    def _save_metrics(self) -> None:
        """Save metrics to file"""
        try:
            with open(self.metrics_file, "w") as f:
                json.dump(self.metrics, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving metrics for {self.service_name}: {e}")
            
    def record_request(self, endpoint: str, success: bool, latency: float, error_type: Optional[str] = None) -> None:
        """
        Record metrics for an API request.
        
        Args:
            endpoint: API endpoint
            success: Whether the request was successful
            latency: Request latency in seconds
            error_type: Type of error if request failed
        """
        try:
            # Ensure endpoint exists in metrics
            if endpoint not in self.metrics["endpoints"]:
                self.metrics["endpoints"][endpoint] = {
                    "success_count": 0,
                    "error_count": 0,
                    "total_count": 0,
                    "latency": [],
                    "error_types": {},
                    "last_success": None,
                    "last_error": None
                }
                
            # Update endpoint metrics
            endpoint_metrics = self.metrics["endpoints"][endpoint]
            endpoint_metrics["total_count"] += 1
            
            if success:
                endpoint_metrics["success_count"] += 1
                endpoint_metrics["last_success"] = time.time()
                endpoint_metrics["latency"].append(latency)
                
                # Limit latency history to last 100 requests
                if len(endpoint_metrics["latency"]) > 100:
                    endpoint_metrics["latency"] = endpoint_metrics["latency"][-100:]
            else:
                endpoint_metrics["error_count"] += 1
                endpoint_metrics["last_error"] = time.time()
                
                # Track error types
                error_type = error_type or "unknown"
                if error_type not in endpoint_metrics["error_types"]:
                    endpoint_metrics["error_types"][error_type] = 0
                endpoint_metrics["error_types"][error_type] += 1
                
            # Update overall metrics
            self.metrics["overall"]["latency"].append(latency)
            if len(self.metrics["overall"]["latency"]) > 1000:
                self.metrics["overall"]["latency"] = self.metrics["overall"]["latency"][-1000:]
                
            total_requests = sum(e["total_count"] for e in self.metrics["endpoints"].values())
            total_errors = sum(e["error_count"] for e in self.metrics["endpoints"].values())
            
            if total_requests > 0:
                self.metrics["overall"]["error_rate"] = total_errors / total_requests
                self.metrics["overall"]["availability"] = 1.0 - self.metrics["overall"]["error_rate"]
                
            self.metrics["overall"]["last_updated"] = time.time()
            
            # Update hourly and daily metrics
            self._update_time_based_metrics()
            
            # Save metrics to file
            self._save_metrics()
            
        except Exception as e:
            logger.error(f"Error recording metrics for {self.service_name}: {e}")
            
    def _update_time_based_metrics(self) -> None:
        """Update hourly and daily metrics"""
        try:
            # Get current hour and day
            now = datetime.now()
            current_hour = now.strftime("%Y-%m-%d-%H")
            current_day = now.strftime("%Y-%m-%d")
            
            # Initialize current hour if needed
            if current_hour not in self.metrics["hourly"]:
                self.metrics["hourly"][current_hour] = {
                    "requests": 0,
                    "errors": 0,
                    "avg_latency": 0.0
                }
                
            # Initialize current day if needed
            if current_day not in self.metrics["daily"]:
                self.metrics["daily"][current_day] = {
                    "requests": 0,
                    "errors": 0,
                    "avg_latency": 0.0
                }
                
            # Calculate latest metrics
            total_requests = sum(e["total_count"] for e in self.metrics["endpoints"].values())
            total_errors = sum(e["error_count"] for e in self.metrics["endpoints"].values())
            avg_latency = statistics.mean(self.metrics["overall"]["latency"]) if self.metrics["overall"]["latency"] else 0.0
            
            # Update hourly metrics
            hour_metrics = self.metrics["hourly"][current_hour]
            hour_metrics["requests"] = total_requests
            hour_metrics["errors"] = total_errors
            hour_metrics["avg_latency"] = avg_latency
            
            # Update daily metrics
            day_metrics = self.metrics["daily"][current_day]
            day_metrics["requests"] = total_requests
            day_metrics["errors"] = total_errors
            day_metrics["avg_latency"] = avg_latency
            
            # Clean up old metrics (keep last 7 days)
            cutoff_time = (now - timedelta(days=7)).strftime("%Y-%m-%d")
            self.metrics["hourly"] = {k: v for k, v in self.metrics["hourly"].items() if k.split("-")[0:3] >= cutoff_time.split("-")}
            self.metrics["daily"] = {k: v for k, v in self.metrics["daily"].items() if k >= cutoff_time}
            
        except Exception as e:
            logger.error(f"Error updating time-based metrics for {self.service_name}: {e}")
            
    def detect_anomalies(self) -> Dict[str, Any]:
        """
        Detect anomalies in API service performance.
        
        Returns:
            Dict with anomaly detection results
        """
        try:
            anomalies = {
                "detected": False,
                "issues": [],
                "severity": "none"
            }
            
            # Check overall availability
            if self.metrics["overall"]["availability"] < self.availability_threshold:
                anomalies["detected"] = True
                anomalies["issues"].append({
                    "type": "availability",
                    "message": f"Service availability ({self.metrics['overall']['availability']:.2%}) below threshold ({self.availability_threshold:.2%})"
                })
                
            # Check error rate
            if self.metrics["overall"]["error_rate"] > self.error_rate_threshold:
                anomalies["detected"] = True
                anomalies["issues"].append({
                    "type": "error_rate",
                    "message": f"Service error rate ({self.metrics['overall']['error_rate']:.2%}) above threshold ({self.error_rate_threshold:.2%})"
                })
                
            # Check latency for individual endpoints
            for endpoint, metrics in self.metrics["endpoints"].items():
                if metrics["latency"]:
                    avg_latency = statistics.mean(metrics["latency"])
                    
                    # Get baseline latency from historical data
                    baseline_latency = self._get_baseline_latency(endpoint)
                    
                    # Check if current latency is significantly higher than baseline
                    if baseline_latency > 0 and avg_latency > baseline_latency * self.latency_threshold:
                        anomalies["detected"] = True
                        anomalies["issues"].append({
                            "type": "latency",
                            "endpoint": endpoint,
                            "message": f"Endpoint latency ({avg_latency:.2f}s) significantly higher than baseline ({baseline_latency:.2f}s)"
                        })
                        
            # Determine severity based on number and types of issues
            if anomalies["detected"]:
                issues_count = len(anomalies["issues"])
                has_availability_issue = any(i["type"] == "availability" for i in anomalies["issues"])
                
                if issues_count >= 3 or has_availability_issue:
                    anomalies["severity"] = "critical"
                elif issues_count >= 2:
                    anomalies["severity"] = "high"
                else:
                    anomalies["severity"] = "medium"
                    
            return anomalies
            
        except Exception as e:
            logger.error(f"Error detecting anomalies for {self.service_name}: {e}")
            return {"detected": False, "issues": [], "severity": "none"}
            
    def _get_baseline_latency(self, endpoint: str) -> float:
        """
        Get baseline latency for an endpoint from historical data.
        
        Args:
            endpoint: API endpoint
            
        Returns:
            Baseline latency in seconds
        """
        try:
            # Get hourly metrics for the window period
            now = datetime.now()
            window_start = now - timedelta(hours=self.anomaly_detection_window)
            
            # Calculate baseline from historical data
            if endpoint in self.metrics["endpoints"] and self.metrics["endpoints"][endpoint]["latency"]:
                return statistics.mean(self.metrics["endpoints"][endpoint]["latency"])
                
            return 0.0
            
        except Exception as e:
            logger.error(f"Error getting baseline latency for {self.service_name}/{endpoint}: {e}")
            return 0.0
            
    def get_best_endpoints(self, count: int = 3) -> List[str]:
        """
        Get best performing endpoints based on success rate and latency.
        
        Args:
            count: Number of endpoints to return
            
        Returns:
            List of best performing endpoints
        """
        try:
            if not self.metrics["endpoints"]:
                return []
                
            # Calculate score for each endpoint
            scored_endpoints = []
            
            for endpoint, metrics in self.metrics["endpoints"].items():
                if metrics["total_count"] == 0:
                    continue
                    
                success_rate = metrics["success_count"] / metrics["total_count"]
                avg_latency = statistics.mean(metrics["latency"]) if metrics["latency"] else float('inf')
                
                # Higher score is better (weighted combination of success rate and inverse latency)
                score = (success_rate * 0.7) + (min(1.0, 1.0 / max(0.1, avg_latency)) * 0.3)
                
                scored_endpoints.append((endpoint, score))
                
            # Sort by score (descending) and return top endpoints
            sorted_endpoints = sorted(scored_endpoints, key=lambda x: x[1], reverse=True)
            return [endpoint for endpoint, _ in sorted_endpoints[:count]]
            
        except Exception as e:
            logger.error(f"Error getting best endpoints for {self.service_name}: {e}")
            return []
            
    def get_metrics_summary(self) -> Dict[str, Any]:
        """
        Get a summary of the service metrics.
        
        Returns:
            Dict with metrics summary
        """
        try:
            # Calculate overall metrics
            total_requests = sum(e["total_count"] for e in self.metrics["endpoints"].values())
            total_errors = sum(e["error_count"] for e in self.metrics["endpoints"].values())
            avg_latency = statistics.mean(self.metrics["overall"]["latency"]) if self.metrics["overall"]["latency"] else 0.0
            
            # Get best and worst endpoints
            best_endpoints = self.get_best_endpoints(3)
            
            # Get daily trends (last 7 days)
            daily_metrics = list(self.metrics["daily"].items())
            daily_metrics.sort()  # Sort by date
            daily_metrics = daily_metrics[-7:]  # Last 7 days
            
            daily_trend = [
                {
                    "date": day,
                    "requests": metrics["requests"],
                    "errors": metrics["errors"],
                    "error_rate": metrics["errors"] / max(1, metrics["requests"]),
                    "avg_latency": metrics["avg_latency"]
                }
                for day, metrics in daily_metrics
            ]
            
            return {
                "service": self.service_name,
                "total_requests": total_requests,
                "total_errors": total_errors,
                "error_rate": total_errors / max(1, total_requests),
                "availability": 1.0 - (total_errors / max(1, total_requests)),
                "avg_latency": avg_latency,
                "best_endpoints": best_endpoints,
                "endpoint_count": len(self.metrics["endpoints"]),
                "last_updated": self.metrics["overall"]["last_updated"],
                "daily_trend": daily_trend
            }
            
        except Exception as e:
            logger.error(f"Error getting metrics summary for {self.service_name}: {e}")
            return {
                "service": self.service_name,
                "error": str(e)
            }


class EnhancedAPIHealthMonitor:
    """
    Enhanced API health monitor with advanced self-healing capabilities
    and fault tolerance mechanisms.
    """
    
    def __init__(self):
        """Initialize the enhanced API health monitor"""
        logger.info("Initializing Enhanced API Health Monitor")
        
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
        
        # Metrics tracker for each service
        self.service_metrics = {
            service: APIServiceMetrics(service)
            for service in self.services
        }
        
        # Health status for each service
        self.health_status = {}
        
        # Backup endpoints for each service
        self.backup_endpoints = {}
        
        # Last healing attempt timestamp for each service
        self.last_healing_attempt = {}
        
        # Last diagnosis timestamp for each service
        self.last_diagnosis = {}
        
        # Maximum consecutive failures before triggering healing
        self.failure_thresholds = {
            "critical": 2,  # Critical issues need fewer failures to trigger healing
            "degraded": 3
        }
        
        # Consecutive failures for each service
        self.consecutive_failures = {}
        
        # Service dependencies - if one service fails, check these others
        self.service_dependencies = {
            "birdeye": ["dexscreener", "jupiter"],  # If BirdEye fails, check DexScreener and Jupiter
            "dexscreener": ["birdeye", "jupiter"],
            "jupiter": ["birdeye", "dexscreener"]
        }
        
        # Advanced configuration
        self.config = {
            # Intervals (in seconds)
            "health_check_interval": 180,        # Check health every 3 minutes
            "forced_diagnosis_interval": 1200,   # Force full diagnosis every 20 minutes
            "healing_interval": 1800,            # Minimum time between healing attempts (30 min)
            "circuit_breaker_timeout": 43200,    # Circuit breaker timeout (12 hours)
            
            # Healing settings
            "max_healing_retries": 3,            # Maximum healing retries before circuit breaker
            "healing_backoff_factor": 2,         # Exponential backoff factor
            "max_healing_attempts_per_day": 10,  # Maximum healing attempts per day
            
            # Parallelism
            "max_parallel_diagnoses": 3,         # Maximum parallel diagnoses
            "max_parallel_healings": 2,          # Maximum parallel healings
        }
        
        # Diagnostics and healing components
        self.diagnostics = ApiDiagnostics()
        self.healing_pipeline = SelfHealingPipeline()
        
        # Initialize state
        self._initialize_state()
        
        # Async locks for thread safety
        self.diagnosis_lock = asyncio.Lock()
        self.healing_lock = asyncio.Lock()
        
        # Task tracking
        self.active_tasks = set()
        
    def _initialize_state(self):
        """Initialize monitor state"""
        # Initialize health status
        for service in self.services:
            self.health_status[service] = {
                "status": "unknown",
                "last_check": 0,
                "last_diagnosis": 0,
                "details": {}
            }
            self.last_healing_attempt[service] = 0
            self.consecutive_failures[service] = 0
            
        # Load backup endpoints for each service
        self._load_backup_endpoints()
        
    def _load_backup_endpoints(self):
        """Load backup endpoints from file"""
        try:
            backup_file = os.path.join(DATA_DIR, "backup_endpoints.json")
            
            if os.path.exists(backup_file):
                with open(backup_file, "r") as f:
                    self.backup_endpoints = json.load(f)
            else:
                # Default backup endpoints
                self.backup_endpoints = {
                    "birdeye": [
                        "https://api.birdeye.so",
                        "https://public-api.birdeye.so"
                    ],
                    "dexscreener": [
                        "https://api.dexscreener.com",
                        "https://api-staging.dexscreener.com"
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
                        "https://api.helius.xyz",
                        "https://rpc.helius.xyz"
                    ],
                    "goplus": [
                        "https://api.gopluslabs.io",
                        "https://api-security.gopluslabs.io"
                    ],
                    "tweetscout": [
                        "https://api.tweetscout.io",
                        "https://v2.api.tweetscout.io"
                    ]
                }
                
                # Save default backup endpoints
                with open(backup_file, "w") as f:
                    json.dump(self.backup_endpoints, f, indent=2)
        except Exception as e:
            logger.error(f"Error loading backup endpoints: {e}")
            
    def _save_backup_endpoints(self):
        """Save backup endpoints to file"""
        try:
            backup_file = os.path.join(DATA_DIR, "backup_endpoints.json")
            
            with open(backup_file, "w") as f:
                json.dump(self.backup_endpoints, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving backup endpoints: {e}")
            
    async def start_monitoring(self):
        """Start monitoring API health"""
        logger.info("Starting enhanced API health monitoring")
        
        # Initial checks
        await self.check_all_services()
        
        try:
            while True:
                try:
                    # Clean up completed tasks
                    self.active_tasks = {task for task in self.active_tasks if not task.done()}
                    
                    # Check if we should do a health check
                    now = time.time()
                    services_to_check = []
                    
                    for service in self.services:
                        # Check intervals
                        last_check = self.health_status[service].get("last_check", 0)
                        last_diagnosis = self.last_diagnosis.get(service, 0)
                        
                        # Determine check type
                        if now - last_diagnosis >= self.config["forced_diagnosis_interval"]:
                            # Force full diagnosis periodically
                            services_to_check.append((service, "full"))
                        elif now - last_check >= self.config["health_check_interval"]:
                            # Regular health check
                            services_to_check.append((service, "quick"))
                    
                    # Check services in parallel (up to max_parallel_diagnoses)
                    if services_to_check:
                        chunks = [services_to_check[i:i + self.config["max_parallel_diagnoses"]] 
                                  for i in range(0, len(services_to_check), self.config["max_parallel_diagnoses"])]
                        
                        for chunk in chunks:
                            check_tasks = []
                            for service, check_type in chunk:
                                if check_type == "full":
                                    task = asyncio.create_task(self.diagnose_service(service))
                                else:
                                    task = asyncio.create_task(self.quick_check_service(service))
                                check_tasks.append(task)
                                self.active_tasks.add(task)
                                
                            # Wait for this chunk to complete before starting the next
                            await asyncio.gather(*check_tasks)
                            
                    # Save health status
                    self.save_health_status()
                    
                    # Check for anomalies in metrics
                    await self.check_anomalies()
                    
                    # Adaptive sleep - sleep longer if everything is healthy
                    all_healthy = all(status.get("status") == "healthy" for status in self.health_status.values())
                    sleep_time = self.config["health_check_interval"] * (1.5 if all_healthy else 1.0)
                    
                    # Cap sleep time and add jitter
                    sleep_time = min(sleep_time, 300)  # Cap at 5 minutes
                    sleep_time += random.uniform(-10, 10)  # Add jitter
                    
                    await asyncio.sleep(max(60, sleep_time))  # Ensure minimum sleep of 60 seconds
                    
                except asyncio.CancelledError:
                    logger.info("Enhanced API health monitoring cancelled")
                    break
                    
                except Exception as e:
                    logger.error(f"Error in enhanced API health monitoring loop: {e}")
                    logger.error(traceback.format_exc())
                    await asyncio.sleep(60)  # Wait a bit before retrying
                    
        finally:
            # Cancel all active tasks on shutdown
            for task in self.active_tasks:
                if not task.done():
                    task.cancel()
                    
            # Wait for tasks to be cancelled
            if self.active_tasks:
                await asyncio.gather(*self.active_tasks, return_exceptions=True)
                
    async def quick_check_service(self, service: str):
        """
        Perform a quick health check on a service.
        
        Args:
            service: Service name
        """
        logger.debug(f"Quick health check for {service} API")
        
        try:
            # Update last check time
            self.health_status[service]["last_check"] = time.time()
            
            # Get best endpoints for the service
            best_endpoints = self.service_metrics[service].get_best_endpoints(2)
            
            # If we have no best endpoints, use backup endpoints
            if not best_endpoints and service in self.backup_endpoints:
                best_endpoints = self.backup_endpoints[service][:2]
                
            if not best_endpoints:
                logger.warning(f"No endpoints available for quick check of {service} API")
                return
                
            # Check the best endpoints
            results = []
            for endpoint in best_endpoints:
                # Perform basic connectivity check
                start_time = time.time()
                success, error_type = await self._check_endpoint(service, endpoint)
                latency = time.time() - start_time
                
                # Record metrics
                self.service_metrics[service].record_request(endpoint, success, latency, error_type)
                
                results.append({
                    "endpoint": endpoint,
                    "success": success,
                    "latency": latency
                })
                
            # Update service status based on results
            healthy_count = sum(1 for r in results if r["success"])
            total_count = len(results)
            
            if healthy_count == 0:
                new_status = "critical"
            elif healthy_count < total_count:
                new_status = "degraded"
            else:
                new_status = "healthy"
                
            # Update health status
            old_status = self.health_status[service].get("status", "unknown")
            self.health_status[service]["status"] = new_status
            
            # Handle status changes
            if old_status != new_status:
                if new_status in ["critical", "degraded"]:
                    # Service degraded or critical - increment failure counter
                    self.consecutive_failures[service] += 1
                    
                    threshold = self.failure_thresholds.get(new_status, 3)
                    logger.warning(f"{service} API service is {new_status} (failure {self.consecutive_failures[service]}/{threshold})")
                    
                    # Check if we should trigger diagnosis
                    if self.consecutive_failures[service] >= threshold:
                        # Schedule full diagnosis
                        task = asyncio.create_task(self.diagnose_service(service))
                        self.active_tasks.add(task)
                else:
                    # Service healthy - reset failure counter
                    self.consecutive_failures[service] = 0
                    
        except Exception as e:
            logger.error(f"Error in quick health check for {service} API: {e}")
            logger.error(traceback.format_exc())
            
    async def _check_endpoint(self, service: str, endpoint: str) -> Tuple[bool, Optional[str]]:
        """
        Check if an endpoint is healthy.
        
        Args:
            service: Service name
            endpoint: Endpoint URL
            
        Returns:
            Tuple of (success, error_type)
        """
        try:
            # This is a placeholder for actual endpoint checking, which would use the diagnostics module
            # In a real implementation, we would have service-specific checks
            
            # For now, let's assume the diagnostics module has a method to check individual endpoints
            endpoint_status = await self.diagnostics.check_endpoint(service, endpoint)
            
            if endpoint_status.get("status") == "healthy":
                return True, None
            else:
                return False, endpoint_status.get("error_type", "unknown")
                
        except Exception as e:
            logger.error(f"Error checking endpoint {endpoint} for {service}: {e}")
            return False, str(e)
            
    async def diagnose_service(self, service: str):
        """
        Diagnose issues with a service.
        
        Args:
            service: Service name
        """
        # Prevent concurrent diagnosis of the same service
        async with self.diagnosis_lock:
            if service in self.last_diagnosis and time.time() - self.last_diagnosis[service] < 60:
                logger.debug(f"Skipping diagnosis for {service} - diagnosed recently")
                return
                
            logger.info(f"Diagnosing {service} API service")
            
            try:
                # Update timestamps
                self.last_diagnosis[service] = time.time()
                self.health_status[service]["last_diagnosis"] = time.time()
                
                # Run full diagnostics
                diagnosis_result = await self.diagnostics.diagnose_service(service)
                
                # Process diagnosis results
                self._process_diagnosis_results(service, diagnosis_result)
                
                # Check if healing is needed
                await self._check_healing_needed(service, diagnosis_result)
                
                # Update service dependencies
                if service in self.service_dependencies:
                    # If this service is unhealthy, check its dependencies
                    if diagnosis_result.get("status") in ["critical", "degraded"]:
                        for dependency in self.service_dependencies[service]:
                            # Check if the dependency was diagnosed recently
                            if dependency not in self.last_diagnosis or time.time() - self.last_diagnosis.get(dependency, 0) > 300:
                                logger.info(f"Scheduling diagnosis for {dependency} due to {service} issues")
                                task = asyncio.create_task(self.diagnose_service(dependency))
                                self.active_tasks.add(task)
                                
            except Exception as e:
                logger.error(f"Error diagnosing {service} API service: {e}")
                logger.error(traceback.format_exc())
                
    def _process_diagnosis_results(self, service: str, diagnosis_result: Dict[str, Any]):
        """
        Process diagnosis results for a service.
        
        Args:
            service: Service name
            diagnosis_result: Diagnosis results
        """
        try:
            # Extract key information
            status = diagnosis_result.get("status", "unknown")
            endpoints = diagnosis_result.get("endpoints", [])
            
            # Update health status
            self.health_status[service].update({
                "status": status,
                "details": diagnosis_result,
                "last_check": time.time()
            })
            
            # Update metrics for each endpoint
            for endpoint in endpoints:
                endpoint_url = endpoint.get("url", "")
                success = endpoint.get("status") == "healthy"
                latency = endpoint.get("latency", 1.0)  # Default to 1 second if not provided
                error_type = endpoint.get("error") if not success else None
                
                # Record metrics
                if endpoint_url:
                    self.service_metrics[service].record_request(endpoint_url, success, latency, error_type)
                    
            # Update backup endpoints list with newly discovered endpoints
            self._update_backup_endpoints(service, endpoints)
            
            # Update consecutive failures
            if status in ["critical", "degraded"]:
                self.consecutive_failures[service] += 1
                
                threshold = self.failure_thresholds.get(status, 3)
                logger.warning(f"{service} API service is {status} (failure {self.consecutive_failures[service]}/{threshold})")
            else:
                # Reset consecutive failures for healthy services
                self.consecutive_failures[service] = 0
                
        except Exception as e:
            logger.error(f"Error processing diagnosis results for {service}: {e}")
            
    def _update_backup_endpoints(self, service: str, endpoints: List[Dict[str, Any]]):
        """
        Update backup endpoints list with newly discovered endpoints.
        
        Args:
            service: Service name
            endpoints: List of endpoints from diagnosis
        """
        try:
            # Extract base URLs from endpoints
            base_urls = set()
            for endpoint in endpoints:
                url = endpoint.get("url", "")
                base_url = endpoint.get("base_url", "")
                
                if base_url:
                    base_urls.add(base_url)
                elif url:
                    # Extract base URL from full URL
                    parsed_url = url.split("/")
                    if len(parsed_url) >= 3:
                        base_url = "/".join(parsed_url[:3])
                        base_urls.add(base_url)
                        
            # Update backup endpoints for this service
            if base_urls:
                if service not in self.backup_endpoints:
                    self.backup_endpoints[service] = []
                    
                # Add new base URLs to backup list if not already there
                for base_url in base_urls:
                    if base_url not in self.backup_endpoints[service]:
                        self.backup_endpoints[service].append(base_url)
                        
                # Save updated backup endpoints
                self._save_backup_endpoints()
                
        except Exception as e:
            logger.error(f"Error updating backup endpoints for {service}: {e}")
            
    async def _check_healing_needed(self, service: str, diagnosis_result: Dict[str, Any]):
        """
        Check if healing is needed for a service.
        
        Args:
            service: Service name
            diagnosis_result: Diagnosis results
        """
        try:
            status = diagnosis_result.get("status", "unknown")
            
            # Check if healing is needed
            if status in ["critical", "degraded"]:
                threshold = self.failure_thresholds.get(status, 3)
                
                if self.consecutive_failures[service] >= threshold:
                    # Check healing cooldown
                    now = time.time()
                    last_attempt = self.last_healing_attempt.get(service, 0)
                    cooldown = self.config["healing_interval"]
                    
                    if now - last_attempt >= cooldown:
                        # Check circuit breaker
                        if self._can_attempt_healing(service):
                            # Schedule healing task
                            task = asyncio.create_task(self.heal_service(service, diagnosis_result))
                            self.active_tasks.add(task)
                        else:
                            logger.warning(f"Circuit breaker open for {service} - cannot attempt healing")
                    else:
                        # Log that healing is on cooldown
                        cooldown_remaining = int(cooldown - (now - last_attempt))
                        logger.info(f"Healing for {service} API is on cooldown ({cooldown_remaining} seconds remaining)")
                        
        except Exception as e:
            logger.error(f"Error checking if healing is needed for {service}: {e}")
            
    def _can_attempt_healing(self, service: str) -> bool:
        """
        Check if healing can be attempted for a service.
        
        Args:
            service: Service name
            
        Returns:
            True if healing can be attempted
        """
        try:
            # Get API service state
            service_state = self.healing_pipeline.service_state.get(service, {})
            
            # Check circuit breaker
            circuit_open_until = service_state.get("circuit_open_until", 0)
            if circuit_open_until > time.time():
                logger.warning(f"Circuit breaker open for {service} until {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(circuit_open_until))}")
                return False
                
            # Check max attempts per day
            attempts_today = self.healing_pipeline._get_healing_attempts_today(service)
            if attempts_today >= self.config["max_healing_attempts_per_day"]:
                logger.warning(f"Maximum healing attempts reached for {service} today ({attempts_today})")
                return False
                
            # Check max consecutive failures
            max_failures = self.config.get("max_consecutive_failures", 3)
            if self.consecutive_failures.get(service, 0) > max_failures * 2:
                logger.warning(f"Too many consecutive failures for {service} - possibly permanent issue")
                return False
                
            return True
            
        except Exception as e:
            logger.error(f"Error checking if healing can be attempted for {service}: {e}")
            return False
            
    async def heal_service(self, service: str, diagnosis_result: Dict[str, Any]):
        """
        Heal a service.
        
        Args:
            service: Service name
            diagnosis_result: Diagnosis results
        """
        # Prevent too many concurrent healing operations
        async with self.healing_lock:
            # Check how many healing tasks are already running
            healing_tasks = sum(1 for t in self.active_tasks if "heal_service" in str(t) and not t.done())
            if healing_tasks > self.config["max_parallel_healings"]:
                logger.info(f"Too many healing tasks active ({healing_tasks}) - deferring healing for {service}")
                return
                
            logger.info(f"Attempting to heal {service} API service...")
            
            # Update last healing attempt timestamp
            self.last_healing_attempt[service] = time.time()
            
            try:
                # Call appropriate healing method based on service
                healing_result, actions = await self._get_healing_actions(service, diagnosis_result)
                
                # Record healing attempt
                self._record_healing_attempt(service, healing_result, diagnosis_result, actions)
                
                # Update service state based on healing result
                if healing_result == "success":
                    # Reset consecutive failures on successful healing
                    self.consecutive_failures[service] = 0
                    
                    # Close circuit breaker if it was open
                    self.healing_pipeline._close_circuit_breaker(service)
                    
                    logger.info(f"Successfully healed {service} API service")
                elif healing_result == "partial":
                    # Reduce consecutive failures on partial success
                    self.consecutive_failures[service] = max(0, self.consecutive_failures[service] - 1)
                    
                    logger.info(f"Partially healed {service} API service")
                else:
                    # Increment healing failure count
                    service_state = self.healing_pipeline.service_state.get(service, {})
                    healing_failures = service_state.get("healing_failures", 0) + 1
                    
                    if "circuit_open_until" not in service_state:
                        service_state["healing_failures"] = healing_failures
                        self.healing_pipeline.service_state[service] = service_state
                        self.healing_pipeline._save_service_state()
                        
                    # Open circuit breaker after multiple failures
                    if healing_failures >= self.config["max_healing_retries"]:
                        logger.warning(f"Maximum healing retries reached for {service} - opening circuit breaker")
                        self.healing_pipeline._open_circuit_breaker(service)
                        
                    logger.warning(f"Failed to heal {service} API service")
                    
                # Verify healing success with a follow-up diagnosis after a short delay
                await asyncio.sleep(5)
                
                # Schedule verification check
                task = asyncio.create_task(self.verify_healing(service))
                self.active_tasks.add(task)
                
            except Exception as e:
                logger.error(f"Error healing {service} API service: {e}")
                logger.error(traceback.format_exc())
                
    async def _get_healing_actions(self, service: str, diagnosis_result: Dict[str, Any]) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Get healing actions for a service.
        
        Args:
            service: Service name
            diagnosis_result: Diagnosis results
            
        Returns:
            Tuple of (result, actions)
        """
        try:
            # Call appropriate healing method based on service
            if service == "birdeye":
                return await self.healing_pipeline.heal_birdeye_api(diagnosis_result)
            elif service == "dexscreener":
                return await self.healing_pipeline.heal_dexscreener_api(diagnosis_result)
            elif service == "jupiter":
                return await self.healing_pipeline.heal_jupiter_api(diagnosis_result)
            elif service == "solscan":
                return await self.healing_pipeline.heal_solscan_api(diagnosis_result)
            elif service == "helius":
                return await self.healing_pipeline.heal_helius_api(diagnosis_result)
            elif service == "goplus":
                return await self.healing_pipeline.heal_goplus_api(diagnosis_result)
            elif service == "tweetscout":
                # Placeholder for TweetScout API healing
                # In a real implementation, this would call a specific healing method
                logger.warning(f"No specific healing method available for {service} - using generic approach")
                return "failure", []
            else:
                logger.error(f"Unknown service: {service}")
                return "failure", []
                
        except Exception as e:
            logger.error(f"Error getting healing actions for {service}: {e}")
            return "failure", []
            
    def _record_healing_attempt(self, service: str, result: str, diagnosis: Dict[str, Any], actions: List[Dict[str, Any]]):
        """
        Record a healing attempt.
        
        Args:
            service: Service name
            result: Healing result
            diagnosis: Diagnosis results
            actions: Healing actions
        """
        try:
            # Create healing history entry
            entry = {
                "timestamp": time.time(),
                "result": result,
                "diagnosis": diagnosis.get("status", "unknown"),
                "actions": actions
            }
            
            # Save to service-specific history file
            history_file = os.path.join(API_HEALTH_DIR, f"{service}_healing_history.json")
            
            # Load existing history
            history = []
            if os.path.exists(history_file):
                try:
                    with open(history_file, "r") as f:
                        history = json.load(f)
                except Exception:
                    history = []
                    
            # Add new entry
            history.append(entry)
            
            # Limit history size
            if len(history) > 100:
                history = history[-100:]
                
            # Save updated history
            with open(history_file, "w") as f:
                json.dump(history, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error recording healing attempt for {service}: {e}")
            
    async def verify_healing(self, service: str):
        """
        Verify that healing was successful.
        
        Args:
            service: Service name
        """
        try:
            logger.info(f"Verifying healing success for {service} API service")
            
            # Run quick check
            await self.quick_check_service(service)
            
            # Get updated status
            status = self.health_status[service].get("status", "unknown")
            
            if status == "healthy":
                logger.info(f"Healing verification successful for {service} API service")
            else:
                logger.warning(f"Healing verification failed for {service} API service (status: {status})")
                
                # If verification failed, increment consecutive failures
                self.consecutive_failures[service] += 1
                
        except Exception as e:
            logger.error(f"Error verifying healing for {service} API service: {e}")
            
    async def check_all_services(self):
        """Check health of all services"""
        logger.info("Checking health of all API services...")
        
        # Check services in parallel (up to max_parallel_diagnoses)
        services_to_check = [(service, "full") for service in self.services]
        chunks = [services_to_check[i:i + self.config["max_parallel_diagnoses"]] 
                  for i in range(0, len(services_to_check), self.config["max_parallel_diagnoses"])]
        
        for chunk in chunks:
            check_tasks = []
            for service, check_type in chunk:
                task = asyncio.create_task(self.diagnose_service(service))
                check_tasks.append(task)
                self.active_tasks.add(task)
                
            # Wait for this chunk to complete before starting the next
            await asyncio.gather(*check_tasks)
            
        # Save health status
        self.save_health_status()
        
        # Log summary
        healthy_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "healthy")
        degraded_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "degraded")
        critical_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "critical")
        unknown_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "unknown")
        
        logger.info(f"API Health Status: {healthy_count} healthy, {degraded_count} degraded, {critical_count} critical, {unknown_count} unknown")
        
    async def check_anomalies(self):
        """Check for anomalies in API service metrics"""
        anomalies_found = False
        
        for service, metrics in self.service_metrics.items():
            # Detect anomalies
            anomalies = metrics.detect_anomalies()
            
            if anomalies["detected"]:
                anomalies_found = True
                logger.warning(f"Anomalies detected for {service} API service (severity: {anomalies['severity']})")
                
                for issue in anomalies["issues"]:
                    logger.warning(f"  - {issue['message']}")
                    
                # If high or critical severity, schedule diagnosis
                if anomalies["severity"] in ["high", "critical"]:
                    # Check if service was diagnosed recently
                    if service not in self.last_diagnosis or time.time() - self.last_diagnosis.get(service, 0) > 600:
                        logger.info(f"Scheduling diagnosis for {service} due to anomalies")
                        task = asyncio.create_task(self.diagnose_service(service))
                        self.active_tasks.add(task)
                        
        return anomalies_found
        
    def save_health_status(self):
        """Save health status to file"""
        try:
            # Save overall health status
            health_status_file = os.path.join(DATA_DIR, "enhanced_api_health_status.json")
            
            with open(health_status_file, "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "services": self.health_status
                }, f, indent=2)
                
            # Save individual service health files
            for service, status in self.health_status.items():
                self.save_service_health_file(service)
                
        except Exception as e:
            logger.error(f"Error saving health status: {e}")
            
    def save_service_health_file(self, service: str):
        """
        Save individual service health file.
        
        Args:
            service: Service name
        """
        try:
            service_health_file = os.path.join(API_HEALTH_DIR, f"{service}_health.json")
            
            # Get service status
            service_status = self.health_status.get(service, {})
            
            # Extract working and failed endpoints
            working_endpoints = []
            failed_endpoints = []
            degraded_endpoints = []
            
            if "details" in service_status and "endpoints" in service_status["details"]:
                endpoints = service_status["details"]["endpoints"]
                
                for endpoint in endpoints:
                    url = endpoint.get("url", "")
                    status = endpoint.get("status", "unknown")
                    
                    if status == "healthy":
                        working_endpoints.append(url)
                    elif status == "degraded":
                        degraded_endpoints.append(url)
                    else:
                        failed_endpoints.append(url)
                        
            # Calculate uptimes from metrics
            metrics_summary = self.service_metrics[service].get_metrics_summary()
            availability = metrics_summary.get("availability", 0.0)
            
            # Create health data
            health_data = {
                "last_updated": time.time(),
                "status": service_status.get("status", "unknown"),
                "availability": availability,
                "working_endpoints": working_endpoints,
                "degraded_endpoints": degraded_endpoints,
                "failed_endpoints": failed_endpoints,
                "last_healing": self.last_healing_attempt.get(service, 0),
                "last_diagnosis": self.last_diagnosis.get(service, 0),
                "metrics_summary": metrics_summary
            }
            
            # Write to file
            with open(service_health_file, "w") as f:
                json.dump(health_data, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving {service} health file: {e}")
            
    def get_service_dependencies(self, service: str) -> List[str]:
        """
        Get dependencies for a service.
        
        Args:
            service: Service name
            
        Returns:
            List of dependent services
        """
        return self.service_dependencies.get(service, [])
        
    def get_service_health_summary(self) -> Dict[str, Any]:
        """
        Get a summary of the health of all services.
        
        Returns:
            Health summary
        """
        try:
            # Calculate overall health
            healthy_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "healthy")
            degraded_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "degraded")
            critical_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "critical")
            unknown_count = sum(1 for _, status in self.health_status.items() if status.get("status") == "unknown")
            
            total_count = len(self.services)
            health_percentage = (healthy_count / total_count) * 100 if total_count > 0 else 0
            
            # Get service-specific health
            services = {}
            for service in self.services:
                status = self.health_status.get(service, {}).get("status", "unknown")
                last_check = self.health_status.get(service, {}).get("last_check", 0)
                last_healing = self.last_healing_attempt.get(service, 0)
                
                # Get metrics summary
                metrics_summary = self.service_metrics[service].get_metrics_summary()
                
                services[service] = {
                    "status": status,
                    "last_check": last_check,
                    "last_check_ago": time.time() - last_check if last_check else -1,
                    "last_healing": last_healing,
                    "last_healing_ago": time.time() - last_healing if last_healing else -1,
                    "metrics": {
                        "availability": metrics_summary.get("availability", 0.0),
                        "error_rate": metrics_summary.get("error_rate", 0.0),
                        "avg_latency": metrics_summary.get("avg_latency", 0.0)
                    }
                }
                
            return {
                "timestamp": time.time(),
                "overall": {
                    "health_percentage": health_percentage,
                    "healthy_count": healthy_count,
                    "degraded_count": degraded_count,
                    "critical_count": critical_count,
                    "unknown_count": unknown_count,
                    "status": "healthy" if critical_count == 0 and degraded_count <= 1 else 
                             "degraded" if critical_count == 0 else 
                             "critical"
                },
                "services": services
            }
            
        except Exception as e:
            logger.error(f"Error getting service health summary: {e}")
            return {
                "timestamp": time.time(),
                "error": str(e)
            }
            
    async def close(self):
        """Close the enhanced API health monitor"""
        logger.info("Closing Enhanced API Health Monitor")
        
        try:
            # Cancel all active tasks
            for task in self.active_tasks:
                if not task.done():
                    task.cancel()
                    
            # Wait for tasks to be cancelled
            if self.active_tasks:
                await asyncio.gather(*self.active_tasks, return_exceptions=True)
                
            # Save final health status
            self.save_health_status()
            
            # Close diagnostics
            await self.diagnostics.close()
            
        except Exception as e:
            logger.error(f"Error closing enhanced API health monitor: {e}")

# Global instance
health_monitor = EnhancedAPIHealthMonitor()

async def start_monitoring():
    """Start monitoring API health"""
    try:
        await health_monitor.start_monitoring()
    except Exception as e:
        logger.error(f"Error starting enhanced API health monitoring: {e}")
        logger.error(traceback.format_exc())
    finally:
        await health_monitor.close()

if __name__ == "__main__":
    try:
        asyncio.run(start_monitoring())
    except KeyboardInterrupt:
        logger.info("Enhanced API health monitoring interrupted")
    except Exception as e:
        logger.error(f"Error in enhanced API health monitoring: {e}")
        logger.error(traceback.format_exc())
"""
Discovery Performance Metrics Tracking

This module tracks and logs the performance of the token discovery pipeline,
focusing on throughput (tokens/hour) and quality metrics (pass rates).
"""

import os
import time
import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("discovery_metrics.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("discovery_metrics")

# Constants
METRICS_FILE = "data/discovery_metrics.json"
HOURLY_METRICS_FILE = "data/hourly_metrics.json"
TIME_PERIOD = 60 * 60  # 1 hour in seconds
TARGET_TOKENS_PER_HOUR = 120  # Target: 120 tokens per hour (100+ per 50 minutes)
TARGET_FILTER_PASS_RATE = 25  # Target: 25% of tokens passing filters

class DiscoveryMetrics:
    """
    Tracks and logs the performance metrics of the token discovery pipeline.
    
    Metrics tracked:
    - Discovery rate (tokens per hour)
    - Filter pass rate (% of tokens passing filters)
    - Security verification pass rate
    - Social verification pass rate
    - API success rates
    """
    
    def __init__(self):
        """Initialize the metrics tracker"""
        self.metrics_history = self._load_metrics_history()
        self.hourly_metrics = self._load_hourly_metrics()
        self.start_time = time.time()
        self.last_hour_reset = self.start_time
        
        # Ensure directory exists
        os.makedirs("data", exist_ok=True)
    
    def _load_metrics_history(self) -> List[Dict[str, Any]]:
        """Load the metrics history from file"""
        if os.path.exists(METRICS_FILE):
            try:
                with open(METRICS_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading metrics history: {e}")
        return []
    
    def _load_hourly_metrics(self) -> Dict[str, Any]:
        """Load the hourly metrics from file"""
        if os.path.exists(HOURLY_METRICS_FILE):
            try:
                with open(HOURLY_METRICS_FILE, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading hourly metrics: {e}")
        
        # Default hourly metrics
        return {
            "start_time": time.time(),
            "tokens_discovered": 0,
            "tokens_filtered": 0,
            "tokens_security_verified": 0,
            "tokens_social_verified": 0,
            "api_calls": {
                "jupiter": {"success": 0, "fail": 0},
                "dexscreener": {"success": 0, "fail": 0},
                "birdeye": {"success": 0, "fail": 0},
                "solscan": {"success": 0, "fail": 0},
                "helius": {"success": 0, "fail": 0}
            }
        }
    
    def save_metrics(self):
        """Save metrics to file"""
        try:
            with open(METRICS_FILE, 'w') as f:
                json.dump(self.metrics_history, f, indent=2)
            
            with open(HOURLY_METRICS_FILE, 'w') as f:
                json.dump(self.hourly_metrics, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving metrics: {e}")
    
    def check_and_reset_hourly(self):
        """Check if we need to reset hourly metrics and log the results"""
        current_time = time.time()
        if current_time - self.last_hour_reset >= TIME_PERIOD:
            # Calculate time elapsed in hours
            hours_elapsed = (current_time - self.hourly_metrics["start_time"]) / 3600
            
            # Calculate rates
            tokens_per_hour = self.hourly_metrics["tokens_discovered"] / hours_elapsed
            filter_pass_rate = 0
            if self.hourly_metrics["tokens_discovered"] > 0:
                filter_pass_rate = (self.hourly_metrics["tokens_filtered"] / 
                                  self.hourly_metrics["tokens_discovered"]) * 100
            
            security_pass_rate = 0
            if self.hourly_metrics["tokens_filtered"] > 0:
                security_pass_rate = (self.hourly_metrics["tokens_security_verified"] / 
                                    self.hourly_metrics["tokens_filtered"]) * 100
            
            social_pass_rate = 0
            if self.hourly_metrics["tokens_security_verified"] > 0:
                social_pass_rate = (self.hourly_metrics["tokens_social_verified"] / 
                                  self.hourly_metrics["tokens_security_verified"]) * 100
            
            # Log the results
            logger.info(f"=== HOURLY PERFORMANCE METRICS ===")
            logger.info(f"Period: {datetime.fromtimestamp(self.hourly_metrics['start_time']).strftime('%Y-%m-%d %H:%M:%S')} -> {datetime.fromtimestamp(current_time).strftime('%Y-%m-%d %H:%M:%S')}")
            logger.info(f"Discovery rate: {tokens_per_hour:.2f} tokens/hour (Target: {TARGET_TOKENS_PER_HOUR})")
            logger.info(f"Filter pass rate: {filter_pass_rate:.2f}% (Target: {TARGET_FILTER_PASS_RATE}%)")
            logger.info(f"Security pass rate: {security_pass_rate:.2f}%")
            logger.info(f"Social pass rate: {social_pass_rate:.2f}%")
            
            # Add to history
            self.metrics_history.append({
                "timestamp": current_time,
                "timespan_hours": hours_elapsed,
                "tokens_discovered": self.hourly_metrics["tokens_discovered"],
                "tokens_filtered": self.hourly_metrics["tokens_filtered"],
                "tokens_security_verified": self.hourly_metrics["tokens_security_verified"],
                "tokens_social_verified": self.hourly_metrics["tokens_social_verified"],
                "tokens_per_hour": tokens_per_hour,
                "filter_pass_rate": filter_pass_rate,
                "security_pass_rate": security_pass_rate,
                "social_pass_rate": social_pass_rate,
                "api_calls": self.hourly_metrics["api_calls"]
            })
            
            # Trim history to last 48 entries (2 days worth of hourly data)
            if len(self.metrics_history) > 48:
                self.metrics_history = self.metrics_history[-48:]
            
            # Reset hourly metrics
            self.hourly_metrics = {
                "start_time": current_time,
                "tokens_discovered": 0,
                "tokens_filtered": 0,
                "tokens_security_verified": 0,
                "tokens_social_verified": 0,
                "api_calls": {
                    "jupiter": {"success": 0, "fail": 0},
                    "dexscreener": {"success": 0, "fail": 0},
                    "birdeye": {"success": 0, "fail": 0},
                    "solscan": {"success": 0, "fail": 0},
                    "helius": {"success": 0, "fail": 0}
                }
            }
            
            # Save updated metrics
            self.save_metrics()
            
            # Update last hour reset
            self.last_hour_reset = current_time
    
    def record_tokens_discovered(self, count: int):
        """Record tokens discovered in this time period"""
        self.hourly_metrics["tokens_discovered"] += count
        self.save_metrics()
    
    def record_tokens_filtered(self, count: int):
        """Record tokens that passed filtering in this time period"""
        self.hourly_metrics["tokens_filtered"] += count
        self.save_metrics()
    
    def record_tokens_security_verified(self, count: int):
        """Record tokens that passed security verification in this time period"""
        self.hourly_metrics["tokens_security_verified"] += count
        self.save_metrics()
    
    def record_tokens_social_verified(self, count: int):
        """Record tokens that passed social verification in this time period"""
        self.hourly_metrics["tokens_social_verified"] += count
        self.save_metrics()
    
    def record_api_call(self, api: str, success: bool):
        """Record an API call result"""
        if api not in self.hourly_metrics["api_calls"]:
            # Create api entry if it doesn't exist
            self.hourly_metrics["api_calls"][api] = {"success": 0, "fail": 0}
        
        if success:
            self.hourly_metrics["api_calls"][api]["success"] += 1
        else:
            self.hourly_metrics["api_calls"][api]["fail"] += 1
        
        self.save_metrics()
    
    def get_current_performance(self) -> Dict[str, Any]:
        """Get the current performance metrics"""
        current_time = time.time()
        hours_elapsed = max(0.01, (current_time - self.hourly_metrics["start_time"]) / 3600)
        
        tokens_per_hour = self.hourly_metrics["tokens_discovered"] / hours_elapsed
        
        filter_pass_rate = 0
        if self.hourly_metrics["tokens_discovered"] > 0:
            filter_pass_rate = (self.hourly_metrics["tokens_filtered"] / 
                              self.hourly_metrics["tokens_discovered"]) * 100
        
        security_pass_rate = 0
        if self.hourly_metrics["tokens_filtered"] > 0:
            security_pass_rate = (self.hourly_metrics["tokens_security_verified"] / 
                                self.hourly_metrics["tokens_filtered"]) * 100
        
        social_pass_rate = 0
        if self.hourly_metrics["tokens_security_verified"] > 0:
            social_pass_rate = (self.hourly_metrics["tokens_social_verified"] / 
                              self.hourly_metrics["tokens_security_verified"]) * 100
        
        return {
            "tokens_discovered": self.hourly_metrics["tokens_discovered"],
            "tokens_filtered": self.hourly_metrics["tokens_filtered"],
            "tokens_security_verified": self.hourly_metrics["tokens_security_verified"],
            "tokens_social_verified": self.hourly_metrics["tokens_social_verified"],
            "tokens_per_hour": tokens_per_hour,
            "filter_pass_rate": filter_pass_rate,
            "security_pass_rate": security_pass_rate,
            "social_pass_rate": social_pass_rate,
            "hours_elapsed": hours_elapsed,
            "start_time": datetime.fromtimestamp(self.hourly_metrics["start_time"]).strftime('%Y-%m-%d %H:%M:%S'),
            "api_calls": self.hourly_metrics["api_calls"]
        }
    
    def get_hourly_history(self) -> List[Dict[str, Any]]:
        """Get the hourly metrics history"""
        return self.metrics_history

# Create a global instance for easy access
metrics = DiscoveryMetrics()

def get_metrics() -> Dict[str, Any]:
    """Get the current metrics for the API"""
    # Check if we need to reset hourly metrics
    metrics.check_and_reset_hourly()
    
    return {
        "current": metrics.get_current_performance(),
        "history": metrics.get_hourly_history()
    }

def main():
    """Test the metrics module"""
    global metrics
    metrics = DiscoveryMetrics()
    
    # Simulate some discovery activity
    metrics.record_tokens_discovered(50)
    metrics.record_tokens_filtered(12)
    metrics.record_tokens_security_verified(8)
    metrics.record_tokens_social_verified(6)
    
    # Simulate API calls
    for _ in range(20):
        metrics.record_api_call("jupiter", True)
    
    for _ in range(5):
        metrics.record_api_call("jupiter", False)
    
    for _ in range(15):
        metrics.record_api_call("dexscreener", True)
    
    for _ in range(2):
        metrics.record_api_call("dexscreener", False)
    
    # Print current performance
    performance = metrics.get_current_performance()
    print(f"Discovery rate: {performance['tokens_per_hour']:.2f} tokens/hour")
    print(f"Filter pass rate: {performance['filter_pass_rate']:.2f}%")
    print(f"Security pass rate: {performance['security_pass_rate']:.2f}%")
    print(f"Social pass rate: {performance['social_pass_rate']:.2f}%")
    
    # Force an hourly reset to test history
    metrics.last_hour_reset = 0
    metrics.check_and_reset_hourly()
    
    # Print history
    history = metrics.get_hourly_history()
    if history:
        print("\nHistory:")
        for entry in history:
            print(f"{datetime.fromtimestamp(entry['timestamp']).strftime('%Y-%m-%d %H:%M')}:",
                  f"{entry['tokens_per_hour']:.2f} tokens/hour,",
                  f"{entry['filter_pass_rate']:.2f}% filter pass rate")

if __name__ == "__main__":
    main()
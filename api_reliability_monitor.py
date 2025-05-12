#!/usr/bin/env python3
"""
API Reliability Monitor

This script continuously monitors the reliability of the APIs used in the
Solana token discovery system and logs the results.
"""

import os
import json
import time
import logging
import asyncio
from datetime import datetime
from typing import Dict, Any, List, Optional

from integrated_token_api import IntegratedTokenAPI

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/api_reliability.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# API status constants
class ApiStatus:
    OPERATIONAL = "operational"
    DEGRADED = "degraded"
    DOWN = "down"
    UNKNOWN = "unknown"

# Monitoring configuration
DEFAULT_MONITOR_CONFIG = {
    "monitor_interval_seconds": 600,  # 10 minutes between checks
    "status_decay_hours": 24,  # Status decays to UNKNOWN after 24 hours
    "test_tokens": [
        "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
        "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",  # SAMO
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"   # USDC
    ],
    "monitors": [
        {"name": "token_price", "weight": 1.0},
        {"name": "token_security", "weight": 0.5},
        {"name": "trending_tokens", "weight": 0.5}
    ]
}

class ApiReliabilityMonitor:
    """
    Monitors the reliability of APIs used in the Solana token discovery system
    """
    
    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        Initialize the API reliability monitor
        
        Args:
            config: Monitor configuration (optional)
        """
        self.config = config or DEFAULT_MONITOR_CONFIG
        self.token_api = IntegratedTokenAPI()
        self.status_history = self._load_status_history()
        
    def _load_status_history(self) -> Dict[str, Any]:
        """Load status history from file"""
        history_file = "logs/api_status_history.json"
        if os.path.exists(history_file):
            try:
                with open(history_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.error(f"Error loading status history: {str(e)}")
        
        # Initialize empty history
        return {
            "last_updated": time.time(),
            "birdeye": {"status": ApiStatus.UNKNOWN, "last_check": 0, "success_rate": 0},
            "dexscreener": {"status": ApiStatus.UNKNOWN, "last_check": 0, "success_rate": 0},
            "solscan": {"status": ApiStatus.UNKNOWN, "last_check": 0, "success_rate": 0},
            "jupiter": {"status": ApiStatus.UNKNOWN, "last_check": 0, "success_rate": 0},
            "helius": {"status": ApiStatus.UNKNOWN, "last_check": 0, "success_rate": 0}
        }
    
    def _save_status_history(self):
        """Save status history to file"""
        try:
            with open("logs/api_status_history.json", 'w') as f:
                json.dump(self.status_history, f, indent=2)
        except IOError as e:
            logger.error(f"Error saving status history: {str(e)}")
    
    def update_api_status(self, source: str, status: str, success_rate: float):
        """
        Update the status of an API source
        
        Args:
            source: API source name
            status: API status (OPERATIONAL, DEGRADED, DOWN)
            success_rate: Success rate (0-100)
        """
        if source in self.status_history:
            self.status_history[source] = {
                "status": status,
                "last_check": time.time(),
                "success_rate": success_rate
            }
            self.status_history["last_updated"] = time.time()
            self._save_status_history()
    
    def get_api_status(self, source: str) -> Dict[str, Any]:
        """
        Get the status of an API source
        
        Args:
            source: API source name
            
        Returns:
            API status information
        """
        if source in self.status_history:
            # Check if status has decayed
            status_data = self.status_history[source]
            hours_since_check = (time.time() - status_data["last_check"]) / 3600
            
            if hours_since_check > self.config["status_decay_hours"]:
                return {
                    "status": ApiStatus.UNKNOWN,
                    "last_check": status_data["last_check"],
                    "success_rate": 0
                }
            
            return status_data
        
        return {
            "status": ApiStatus.UNKNOWN,
            "last_check": 0,
            "success_rate": 0
        }
    
    def get_all_api_status(self) -> Dict[str, Dict[str, Any]]:
        """
        Get the status of all API sources
        
        Returns:
            Dictionary of API status information
        """
        results = {}
        for source in ["birdeye", "dexscreener", "solscan", "jupiter", "helius"]:
            results[source] = self.get_api_status(source)
        return results
    
    async def check_token_price_apis(self) -> Dict[str, Dict[str, Any]]:
        """
        Check the reliability of token price APIs
        
        Returns:
            Dictionary of API results by source
        """
        results = {
            "birdeye": {"success": 0, "total": 0},
            "dexscreener": {"success": 0, "total": 0},
            "helius": {"success": 0, "total": 0}
        }
        
        # Check each test token
        for token_address in self.config["test_tokens"]:
            try:
                price_data = await self.token_api.get_token_price(token_address)
                if price_data:
                    source = price_data.get("source", "unknown")
                    if source in results:
                        results[source]["success"] += 1
                    # Count attempts for all sources
                    for src in results:
                        results[src]["total"] += 1
            except Exception as e:
                logger.error(f"Error checking token price for {token_address}: {str(e)}")
                # Count attempts for all sources
                for src in results:
                    results[src]["total"] += 1
        
        # Calculate success rates
        for source in results:
            total = results[source]["total"]
            if total > 0:
                results[source]["success_rate"] = (results[source]["success"] / total) * 100
            else:
                results[source]["success_rate"] = 0
        
        return results
    
    async def check_token_security_apis(self) -> Dict[str, Dict[str, Any]]:
        """
        Check the reliability of token security APIs
        
        Returns:
            Dictionary of API results by source
        """
        results = {
            "solscan": {"success": 0, "total": 0}
        }
        
        # Check each test token
        for token_address in self.config["test_tokens"]:
            try:
                security_data = await self.token_api.get_token_security(token_address)
                if security_data:
                    source = security_data.get("source", "unknown")
                    if source in results:
                        results[source]["success"] += 1
                    # Count attempts for all sources
                    for src in results:
                        results[src]["total"] += 1
            except Exception as e:
                logger.error(f"Error checking token security for {token_address}: {str(e)}")
                # Count attempts for all sources
                for src in results:
                    results[src]["total"] += 1
        
        # Calculate success rates
        for source in results:
            total = results[source]["total"]
            if total > 0:
                results[source]["success_rate"] = (results[source]["success"] / total) * 100
            else:
                results[source]["success_rate"] = 0
        
        return results
    
    async def check_trending_tokens_apis(self) -> Dict[str, Dict[str, Any]]:
        """
        Check the reliability of trending tokens APIs
        
        Returns:
            Dictionary of API results by source
        """
        results = {
            "birdeye": {"success": 0, "total": 0},
            "dexscreener": {"success": 0, "total": 0}
        }
        
        try:
            trending_tokens = await self.token_api.get_trending_tokens(limit=10)
            if trending_tokens:
                # Count successes by source
                sources = set(token.get("source", "unknown") for token in trending_tokens)
                for source in sources:
                    if source in results:
                        results[source]["success"] += 1
                
                # Count attempts for all sources
                for src in results:
                    results[src]["total"] += 1
        except Exception as e:
            logger.error(f"Error checking trending tokens: {str(e)}")
            # Count attempts for all sources
            for src in results:
                results[src]["total"] += 1
        
        # Calculate success rates
        for source in results:
            total = results[source]["total"]
            if total > 0:
                results[source]["success_rate"] = (results[source]["success"] / total) * 100
            else:
                results[source]["success_rate"] = 0
        
        return results
    
    def determine_status(self, success_rate: float) -> str:
        """
        Determine API status based on success rate
        
        Args:
            success_rate: Success rate (0-100)
            
        Returns:
            API status (OPERATIONAL, DEGRADED, DOWN)
        """
        if success_rate >= 70:
            return ApiStatus.OPERATIONAL
        elif success_rate >= 30:
            return ApiStatus.DEGRADED
        else:
            return ApiStatus.DOWN
    
    async def run_monitor_cycle(self):
        """Run a complete monitoring cycle"""
        logger.info("Starting API reliability monitor cycle")
        
        # Track overall results
        overall_results = {
            "birdeye": {"success": 0, "total": 0},
            "dexscreener": {"success": 0, "total": 0},
            "solscan": {"success": 0, "total": 0},
            "jupiter": {"success": 0, "total": 0},
            "helius": {"success": 0, "total": 0}
        }
        
        # Run monitors
        for monitor in self.config["monitors"]:
            monitor_name = monitor["name"]
            weight = monitor["weight"]
            
            logger.info(f"Running {monitor_name} monitor")
            
            if monitor_name == "token_price":
                results = await self.check_token_price_apis()
            elif monitor_name == "token_security":
                results = await self.check_token_security_apis()
            elif monitor_name == "trending_tokens":
                results = await self.check_trending_tokens_apis()
            else:
                logger.warning(f"Unknown monitor: {monitor_name}")
                continue
            
            # Log monitor results
            logger.info(f"{monitor_name} results: {json.dumps(results)}")
            
            # Add to overall results with weight
            for source, data in results.items():
                if source in overall_results:
                    overall_results[source]["success"] += data["success"] * weight
                    overall_results[source]["total"] += data["total"] * weight
        
        # Calculate overall success rates and update statuses
        for source, data in overall_results.items():
            total = data["total"]
            if total > 0:
                success_rate = (data["success"] / total) * 100
                status = self.determine_status(success_rate)
                self.update_api_status(source, status, success_rate)
                logger.info(f"{source} API: {status} ({success_rate:.1f}% success rate)")
        
        # Log overall status
        logger.info(f"API Status: {json.dumps(self.get_all_api_status())}")
    
    async def monitor_loop(self):
        """Run the monitor loop continuously"""
        logger.info("Starting API reliability monitor loop")
        
        while True:
            try:
                await self.run_monitor_cycle()
            except Exception as e:
                logger.error(f"Error in monitor cycle: {str(e)}")
            
            # Sleep until next cycle
            interval = self.config["monitor_interval_seconds"]
            logger.info(f"Monitor cycle complete. Next cycle in {interval} seconds")
            await asyncio.sleep(interval)

async def main():
    """Main function"""
    monitor = ApiReliabilityMonitor()
    await monitor.run_monitor_cycle()

if __name__ == "__main__":
    asyncio.run(main())
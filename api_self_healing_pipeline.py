#!/usr/bin/env python3
"""
API Self-Healing Pipeline

This module integrates the token discovery diagnostics and auto-correction
into the main pipeline to ensure continuous operation and automatic recovery
from API and token discovery issues.

Use this module to detect, diagnose, and fix API and token discovery issues
automatically without manual intervention.
"""

import os
import time
import json
import logging
import asyncio
import traceback
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple

# Import token discovery components
from api_self_diagnostics import api_diagnostics
from token_discovery_diagnostics import token_discovery_diagnostics
from ultimate_pipeline import UltimatePipeline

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

class SelfHealingPipeline:
    """
    Self-healing pipeline that monitors, diagnoses, and auto-corrects
    API and token discovery issues.
    """
    
    def __init__(self, pipeline: Optional[UltimatePipeline] = None):
        """
        Initialize the self-healing pipeline.
        
        Args:
            pipeline: Optional pipeline instance to monitor
        """
        self.pipeline = pipeline or UltimatePipeline()
        self.last_diagnostics_run = 0
        self.diagnostics_interval = 3600  # Run diagnostics every hour
        self.error_counter = {}
        self.error_threshold = 5  # Number of errors before running diagnostics
        self.auto_correction_applied = False
        self.is_recovering = False
    
    async def monitor_and_heal(self) -> None:
        """Monitor API health and apply healing when needed."""
        try:
            # Check if it's time to run diagnostics
            current_time = time.time()
            if (current_time - self.last_diagnostics_run) >= self.diagnostics_interval:
                logger.info("Running scheduled diagnostics...")
                await self._run_diagnostics()
            
            # Check pipeline errors
            error_count = sum(self.error_counter.values())
            if error_count >= self.error_threshold:
                logger.warning(f"Error threshold reached ({error_count} errors). Running diagnostics...")
                await self._run_diagnostics(force=True)
        
        except Exception as e:
            logger.error(f"Error in monitor_and_heal: {e}")
            logger.error(traceback.format_exc())
    
    async def _run_diagnostics(self, force: bool = False) -> Dict[str, Any]:
        """
        Run diagnostics and apply auto-corrections if needed.
        
        Args:
            force: Force running diagnostics even if recently run
            
        Returns:
            Diagnostics results
        """
        if self.is_recovering:
            logger.info("Already recovering, skipping diagnostics")
            return {}
        
        self.is_recovering = True
        try:
            logger.info("Running API diagnostics...")
            api_results = await api_diagnostics.run_diagnostics(force=force)
            api_health = api_diagnostics.get_overall_health()
            
            logger.info(f"API Health: {api_health['status']} - {api_health['message']}")
            
            logger.info("Running token discovery diagnostics...")
            token_results = await token_discovery_diagnostics.run_diagnostics(force=force)
            
            # Check if auto-correction is required
            if token_results["auto_correction"]["required"]:
                logger.warning("Auto-correction required!")
                for action in token_results["auto_correction"]["actions"]:
                    logger.warning(f"  - {action['description']}")
                
                logger.info("Applying auto-corrections...")
                correction_results = await token_discovery_diagnostics.apply_auto_correction()
                logger.info(f"Auto-correction results: {correction_results['message']}")
                
                # Check new diagnostics
                new_results = await token_discovery_diagnostics.run_diagnostics(force=True)
                for service, service_data in new_results["services"].items():
                    old_rate = token_results["services"][service].get("success_rate", 0)
                    new_rate = service_data.get("success_rate", 0)
                    change = new_rate - old_rate
                    logger.info(f"Service: {service} - New Success Rate: {new_rate:.0%} ({'+' if change >= 0 else ''}{change:.0%} change)")
                
                # Reset error counter
                self.error_counter = {}
                self.auto_correction_applied = True
            else:
                logger.info("No auto-correction required!")
            
            # Update last diagnostics run time
            self.last_diagnostics_run = time.time()
            
            # Return combined results
            return {
                "timestamp": datetime.now().isoformat(),
                "api_diagnostics": api_results,
                "token_discovery_diagnostics": token_results,
                "auto_correction_applied": self.auto_correction_applied
            }
        
        finally:
            self.is_recovering = False
    
    def record_error(self, service: str, error_type: str) -> None:
        """
        Record an error for a specific service.
        
        Args:
            service: Service name (dexscreener, jupiter, birdeye)
            error_type: Type of error
        """
        error_key = f"{service}:{error_type}"
        if error_key not in self.error_counter:
            self.error_counter[error_key] = 0
        
        self.error_counter[error_key] += 1
        logger.warning(f"Recorded error: {error_key} (count: {self.error_counter[error_key]})")
        
        # Check if threshold reached
        if self.error_counter[error_key] >= self.error_threshold:
            logger.warning(f"Error threshold reached for {error_key}. Scheduling diagnostics...")
            # Set last diagnostics run to force next check
            self.last_diagnostics_run = 0
    
    def get_recovery_status(self) -> Dict[str, Any]:
        """
        Get the current recovery status.
        
        Returns:
            Recovery status
        """
        return {
            "is_recovering": self.is_recovering,
            "auto_correction_applied": self.auto_correction_applied,
            "error_counts": self.error_counter,
            "last_diagnostics_run": datetime.fromtimestamp(self.last_diagnostics_run).isoformat() if self.last_diagnostics_run else None
        }
    
    async def close(self) -> None:
        """Close all clients."""
        await api_diagnostics.close()
        await token_discovery_diagnostics.close()

# Initialize global instance
self_healing_pipeline = SelfHealingPipeline()

async def test_self_healing():
    """Test the self-healing pipeline."""
    try:
        # Record some test errors
        self_healing_pipeline.record_error("dexscreener", "timeout")
        self_healing_pipeline.record_error("dexscreener", "timeout")
        self_healing_pipeline.record_error("dexscreener", "timeout")
        self_healing_pipeline.record_error("jupiter", "connection_refused")
        self_healing_pipeline.record_error("jupiter", "connection_refused")
        
        # Get recovery status
        status = self_healing_pipeline.get_recovery_status()
        print(f"Recovery Status: {json.dumps(status, indent=2)}")
        
        # Run monitoring
        await self_healing_pipeline.monitor_and_heal()
        
        # Get updated recovery status
        status = self_healing_pipeline.get_recovery_status()
        print(f"Updated Recovery Status: {json.dumps(status, indent=2)}")
    
    finally:
        await self_healing_pipeline.close()

if __name__ == "__main__":
    asyncio.run(test_self_healing())
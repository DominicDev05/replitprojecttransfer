#!/usr/bin/env python3
"""
Run Token Discovery Diagnostics

This script runs the token discovery diagnostics and applies auto-corrections
if needed. It's meant to be run periodically to ensure the token discovery
pipeline is working properly.
"""

import os
import time
import json
import asyncio
import logging
import argparse
from datetime import datetime
from typing import Dict, Any

# Import diagnostics modules
from api_self_diagnostics import api_diagnostics
from token_discovery_diagnostics import token_discovery_diagnostics

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("diagnostics.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("run_diagnostics")

async def run_diagnostics(force: bool = False, auto_correct: bool = True, save_path: str = None):
    """
    Run diagnostics and apply auto-corrections if needed.
    
    Args:
        force: Force running diagnostics even if recently run
        auto_correct: Automatically apply corrections if needed
        save_path: Path to save detailed results
    """
    try:
        logger.info("Running API diagnostics...")
        api_results = await api_diagnostics.run_diagnostics(force=force)
        api_health = api_diagnostics.get_overall_health()
        
        logger.info(f"API Health: {api_health['status']} - {api_health['message']}")
        
        logger.info("Running token discovery diagnostics...")
        token_results = await token_discovery_diagnostics.run_diagnostics(force=force)
        
        # Check success rates for each service
        for service, service_data in token_results["services"].items():
            success_rate = service_data.get("success_rate", 0)
            logger.info(f"Service: {service} - Success Rate: {success_rate:.0%}")
        
        # Check if auto-correction is required and apply if enabled
        if token_results["auto_correction"]["required"]:
            logger.warning("Auto-correction required!")
            for action in token_results["auto_correction"]["actions"]:
                logger.warning(f"  - {action['description']}")
            
            if auto_correct:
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
        else:
            logger.info("No auto-correction required!")
        
        # Save detailed results if requested
        if save_path:
            detailed_results = {
                "timestamp": datetime.now().isoformat(),
                "api_diagnostics": api_results,
                "token_discovery_diagnostics": token_results
            }
            
            with open(save_path, 'w') as f:
                json.dump(detailed_results, f, indent=2)
                logger.info(f"Saved detailed results to {save_path}")
    
    finally:
        # Close clients
        await api_diagnostics.close()
        await token_discovery_diagnostics.close()

def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(description="Run token discovery diagnostics")
    parser.add_argument("--force", action="store_true", help="Force running diagnostics even if recently run")
    parser.add_argument("--no-auto-correct", action="store_true", help="Disable automatic corrections")
    parser.add_argument("--save-path", type=str, default="data/detailed_diagnostics.json", help="Path to save detailed results")
    
    args = parser.parse_args()
    
    # Run diagnostics
    asyncio.run(run_diagnostics(
        force=args.force,
        auto_correct=not args.no_auto_correct,
        save_path=args.save_path
    ))

if __name__ == "__main__":
    main()
"""
API Self-Healing Runner

This script runs the self-healing pipeline to diagnose and fix API-related issues.
"""

import asyncio
import json
import logging
import os
import time
from typing import Any, Dict, List

from api_self_diagnostics import ApiDiagnostics
from api_self_healing_pipeline import SelfHealingPipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_fixes.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("api_fixes")

async def run_healing_process():
    """Run the API self-healing process"""
    logger.info("Starting API self-healing process...")
    
    # First run diagnostics
    diagnostics = ApiDiagnostics()
    healing_pipeline = SelfHealingPipeline()
    
    try:
        # Run diagnostics
        logger.info("Running API diagnostics...")
        diagnostic_results = await diagnostics.diagnose_all_services()
        
        # Log initial status
        healthy_count = sum(1 for svc, res in diagnostic_results["services"].items() if res.get("status") == "healthy")
        degraded_count = sum(1 for svc, res in diagnostic_results["services"].items() if res.get("status") == "degraded")
        critical_count = sum(1 for svc, res in diagnostic_results["services"].items() if res.get("status") == "critical")
        unknown_count = sum(1 for svc, res in diagnostic_results["services"].items() if res.get("status") == "unknown")
        
        logger.info(f"Initial API status: {healthy_count} healthy, {degraded_count} degraded, {critical_count} critical, {unknown_count} unknown")
        
        # Log detailed service status information
        for service, result in diagnostic_results["services"].items():
            status = result.get("status", "unknown")
            endpoints = len(result.get("endpoints", []))
            healthy_endpoints = sum(1 for ep in result.get("endpoints", []) if ep.get("status") == "healthy")
            degraded_endpoints = sum(1 for ep in result.get("endpoints", []) if ep.get("status") == "degraded")
            critical_endpoints = sum(1 for ep in result.get("endpoints", []) if ep.get("status") == "critical")
            logger.info(f"Service {service}: {status} with {healthy_endpoints} healthy, {degraded_endpoints} degraded, {critical_endpoints} critical endpoints out of {endpoints} total")
        
        # Run healing for services that are not healthy
        actions_taken = []
        for service, service_results in diagnostic_results["services"].items():
            status = service_results.get("status")
            
            if status not in ["healthy", "unknown"]:
                logger.info(f"Attempting to heal {service} API ({status})...")
                
                result = "skipped"
                actions = []
                
                if service == "birdeye":
                    result, actions = await healing_pipeline.heal_birdeye_api(service_results)
                elif service == "dexscreener":
                    result, actions = await healing_pipeline.heal_dexscreener_api(service_results)
                elif service == "jupiter":
                    result, actions = await healing_pipeline.heal_jupiter_api(service_results)
                elif service == "solscan":
                    result, actions = await healing_pipeline.heal_solscan_api(service_results)
                elif service == "helius":
                    result, actions = await healing_pipeline.heal_helius_api(service_results)
                elif service == "goplus":
                    result, actions = await healing_pipeline.heal_goplus_api(service_results)
                    
                logger.info(f"Healing {service} API: {result}")
                
                for action in actions:
                    actions_taken.append({
                        "service": service,
                        "action": action
                    })
        
        # Run diagnostics again to verify improvements
        logger.info("Running API diagnostics again to verify improvements...")
        after_diagnostic_results = await diagnostics.diagnose_all_services()
        
        # Log improved status
        healthy_count = sum(1 for svc, res in after_diagnostic_results["services"].items() if res.get("status") == "healthy")
        degraded_count = sum(1 for svc, res in after_diagnostic_results["services"].items() if res.get("status") == "degraded")
        critical_count = sum(1 for svc, res in after_diagnostic_results["services"].items() if res.get("status") == "critical")
        unknown_count = sum(1 for svc, res in after_diagnostic_results["services"].items() if res.get("status") == "unknown")
        
        logger.info(f"After healing API status: {healthy_count} healthy, {degraded_count} degraded, {critical_count} critical, {unknown_count} unknown")
        
        # Save healing report
        healing_report = {
            "timestamp": time.time(),
            "before": {
                "healthy": sum(1 for svc, res in diagnostic_results["services"].items() if res.get("status") == "healthy"),
                "degraded": sum(1 for svc, res in diagnostic_results["services"].items() if res.get("status") == "degraded"),
                "critical": sum(1 for svc, res in diagnostic_results["services"].items() if res.get("status") == "critical"),
                "unknown": sum(1 for svc, res in diagnostic_results["services"].items() if res.get("status") == "unknown")
            },
            "after": {
                "healthy": sum(1 for svc, res in after_diagnostic_results["services"].items() if res.get("status") == "healthy"),
                "degraded": sum(1 for svc, res in after_diagnostic_results["services"].items() if res.get("status") == "degraded"),
                "critical": sum(1 for svc, res in after_diagnostic_results["services"].items() if res.get("status") == "critical"),
                "unknown": sum(1 for svc, res in after_diagnostic_results["services"].items() if res.get("status") == "unknown")
            },
            "actions_taken": actions_taken
        }
        
        with open("healing_report.json", "w") as f:
            json.dump(healing_report, f, indent=2)
            
        logger.info("Healing report saved to healing_report.json")
        
    except Exception as e:
        logger.error(f"Error running API self-healing: {e}")
    finally:
        await diagnostics.close()

if __name__ == "__main__":
    asyncio.run(run_healing_process())
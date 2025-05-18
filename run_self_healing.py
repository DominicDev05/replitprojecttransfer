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
        # Create necessary directories for API health data
        os.makedirs("data", exist_ok=True)
        os.makedirs("data/diagnostics", exist_ok=True)
        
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
        
        # Update the API endpoints file with working base URLs for each service
        logger.info("Updating API endpoints file with working endpoints...")
        api_endpoints_file = os.path.join("data", "api_endpoints.json")
        try:
            with open(api_endpoints_file, "r") as f:
                api_endpoints = json.load(f)
                
            # Update each service with working endpoints
            for service, service_results in diagnostic_results["services"].items():
                # Find working endpoints
                working_base_urls = []
                for endpoint in service_results.get("endpoints", []):
                    if endpoint.get("status") == "healthy":
                        base_url = endpoint.get("base_url", "").split("/")[0] + "//" + endpoint.get("base_url", "").split("/")[2]
                        if base_url and base_url not in working_base_urls:
                            working_base_urls.append(base_url)
                
                # If we found working endpoints, update the service's base_urls
                if working_base_urls and service in api_endpoints:
                    api_endpoints[service]["base_urls"] = working_base_urls + [url for url in api_endpoints[service].get("base_urls", []) 
                                                                             if url not in working_base_urls]
                    logger.info(f"Updated {service} with {len(working_base_urls)} working base URLs")
            
            # Write updated endpoints back to file
            with open(api_endpoints_file, "w") as f:
                json.dump(api_endpoints, f, indent=2)
                
            logger.info("Successfully updated API endpoints file")
        except Exception as e:
            logger.error(f"Error updating API endpoints file: {e}")
        
        # Run healing for services that are not healthy
        actions_taken = []
        for service, service_results in diagnostic_results["services"].items():
            status = service_results.get("status")
            
            if status not in ["healthy", "unknown"]:
                logger.info(f"Attempting to heal {service} API ({status})...")
                
                result = "skipped"
                actions = []
                
                try:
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
                    
                    # Create individual health data files for each service
                    service_health_file = os.path.join("data", f"{service}_health.json")
                    health_data = {
                        "last_updated": time.time(),
                        "status": status,
                        "working_endpoints": [ep.get("url") for ep in service_results.get("endpoints", []) 
                                            if ep.get("status") == "healthy"],
                        "degraded_endpoints": [ep.get("url") for ep in service_results.get("endpoints", []) 
                                             if ep.get("status") == "degraded"],
                        "failed_endpoints": [ep.get("url") for ep in service_results.get("endpoints", []) 
                                           if ep.get("status") == "critical"]
                    }
                    
                    with open(service_health_file, "w") as f:
                        json.dump(health_data, f, indent=2)
                        
                    for action in actions:
                        actions_taken.append({
                            "service": service,
                            "action": action
                        })
                        
                except Exception as e:
                    logger.error(f"Error healing {service} API: {e}")
                    actions_taken.append({
                        "service": service,
                        "action": {
                            "message": f"Failed to heal {service} API: {str(e)}",
                            "type": "error",
                            "status": "failure"
                        }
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
"""
Test script for the API self-healing pipeline.

This script demonstrates the autonomous self-healing capabilities 
of the pipeline by running diagnostics and applying automatic fixes.
"""

import asyncio
import logging
import sys
import traceback
from typing import Dict, Any

from api_self_diagnostics import ApiDiagnostics
from token_discovery_diagnostics import TokenDiscoveryDiagnostics
from api_self_healing_pipeline import SelfHealingPipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("test_self_healing.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("test_self_healing")

async def test_api_diagnostics():
    """Test API diagnostics"""
    logger.info("Running API diagnostics")
    
    diagnostics = ApiDiagnostics()
    
    # Test individual services
    services = ["birdeye", "dexscreener", "jupiter", "solscan", "helius"]
    results = {}
    
    for service in services:
        logger.info(f"Diagnosing {service} API...")
        try:
            if service == "birdeye":
                results[service] = await diagnostics.diagnose_birdeye()
            elif service == "dexscreener":
                results[service] = await diagnostics.diagnose_dexscreener()
            elif service == "jupiter":
                results[service] = await diagnostics.diagnose_jupiter()
            elif service == "solscan":
                results[service] = await diagnostics.diagnose_solscan()
            elif service == "helius":
                results[service] = await diagnostics.diagnose_helius()
                
            logger.info(f"{service} API status: {results[service].get('status', 'unknown')}")
        except Exception as e:
            logger.error(f"Error diagnosing {service} API: {e}")
            logger.error(traceback.format_exc())
            results[service] = {"status": "error", "message": str(e)}
            
    # Print summary
    healthy_count = sum(1 for svc, diag in results.items() if diag.get("status") == "healthy")
    degraded_count = sum(1 for svc, diag in results.items() if diag.get("status") == "degraded")
    critical_count = sum(1 for svc, diag in results.items() if diag.get("status") == "critical")
    error_count = sum(1 for svc, diag in results.items() if diag.get("status") == "error")
    
    logger.info(f"API Diagnostics Summary: {healthy_count} healthy, {degraded_count} degraded, {critical_count} critical, {error_count} error")
    
    return results

async def test_token_discovery_diagnostics():
    """Test token discovery diagnostics"""
    logger.info("Running token discovery diagnostics")
    
    diagnostics = TokenDiscoveryDiagnostics()
    
    try:
        results = await diagnostics.run_diagnostics()
        logger.info(f"Discovery diagnostics complete: {results.get('issues_found', 0)} issues found")
        
        if results.get("issues_found", 0) > 0:
            for issue in results.get("issues", []):
                logger.info(f"Issue: {issue.get('description')}")
                
        return results
    except Exception as e:
        logger.error(f"Error running discovery diagnostics: {e}")
        logger.error(traceback.format_exc())
        return {"status": "error", "message": str(e)}

async def test_self_healing(api_results: Dict[str, Any]):
    """Test self-healing capabilities"""
    logger.info("Testing self-healing capabilities")
    
    healing_pipeline = SelfHealingPipeline()
    
    # Test healing for services that need it
    healing_results = {}
    for service, diagnosis in api_results.items():
        if diagnosis.get("status") in ["degraded", "critical"]:
            logger.info(f"Healing {service} API...")
            try:
                healing_results[service] = await healing_pipeline.heal_service(service, diagnosis)
                
                logger.info(f"{service} healing result: {healing_results[service].get('status', 'unknown')}")
                
                if healing_results[service].get("status") == "success":
                    logger.info(f"Successfully healed {service} API")
                elif healing_results[service].get("status") == "partial":
                    logger.info(f"Partially healed {service} API")
                else:
                    logger.info(f"Failed to heal {service} API: {healing_results[service].get('message', 'Unknown error')}")
                    
            except Exception as e:
                logger.error(f"Error healing {service} API: {e}")
                logger.error(traceback.format_exc())
                healing_results[service] = {"status": "error", "message": str(e)}
                
    # Print summary
    success_count = sum(1 for svc, heal in healing_results.items() if heal.get("status") == "success")
    partial_count = sum(1 for svc, heal in healing_results.items() if heal.get("status") == "partial")
    failure_count = sum(1 for svc, heal in healing_results.items() if heal.get("status") in ["failure", "error"])
    skipped_count = sum(1 for svc, heal in healing_results.items() if heal.get("status") == "skipped")
    
    logger.info(f"Self-Healing Summary: {success_count} success, {partial_count} partial, {failure_count} failure, {skipped_count} skipped")
    
    return healing_results

async def test_full_pipeline():
    """Test the full self-healing pipeline"""
    logger.info("Testing full self-healing pipeline")
    
    healing_pipeline = SelfHealingPipeline()
    
    # Run monitor_and_heal method
    try:
        await healing_pipeline.monitor_and_heal()
        logger.info("Self-healing pipeline monitor_and_heal completed successfully")
    except Exception as e:
        logger.error(f"Error running self-healing pipeline: {e}")
        logger.error(traceback.format_exc())

async def main():
    """Main test function"""
    logger.info("Starting self-healing tests")
    
    try:
        # Test API diagnostics
        api_results = await test_api_diagnostics()
        
        # Test token discovery diagnostics
        discovery_results = await test_token_discovery_diagnostics()
        
        # Test self-healing
        healing_results = await test_self_healing(api_results)
        
        # Test full pipeline
        await test_full_pipeline()
        
        logger.info("Self-healing tests completed successfully")
    except Exception as e:
        logger.error(f"Error running self-healing tests: {e}")
        logger.error(traceback.format_exc())
        
if __name__ == "__main__":
    asyncio.run(main())
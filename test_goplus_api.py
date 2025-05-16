"""
Test GoPlus API Diagnostics and Healing

This script tests the GoPlus API diagnostics and healing functionality.
"""

import asyncio
import json
import logging
import os
import time
from typing import Any, Dict

from api_self_diagnostics import ApiDiagnostics
from api_self_healing_pipeline import SelfHealingPipeline

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("goplus_test.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("goplus_test")

async def test_goplus_diagnostics():
    """Run GoPlus API diagnostics tests"""
    diagnostics = ApiDiagnostics()
    
    try:
        # Test GoPlus API diagnostics
        print("Testing GoPlus API diagnostics...")
        goplus_results = await diagnostics.diagnose_goplus()
        print(f"GoPlus API status: {goplus_results['status']}")
        
        # Print detailed results
        print(f"\nDetails:")
        print(f"- API Key Required: No")
        
        # Count endpoint statuses
        healthy_endpoints = sum(1 for ep in goplus_results.get("endpoints", []) if ep.get("status") == "healthy")
        degraded_endpoints = sum(1 for ep in goplus_results.get("endpoints", []) if ep.get("status") == "degraded")
        critical_endpoints = sum(1 for ep in goplus_results.get("endpoints", []) if ep.get("status") == "critical")
        total_endpoints = len(goplus_results.get("endpoints", []))
        
        print(f"- Endpoints: {healthy_endpoints} healthy, {degraded_endpoints} degraded, {critical_endpoints} critical out of {total_endpoints}")
        
        # Save results to file for reference
        with open("goplus_diagnostic_results.json", "w") as f:
            json.dump(goplus_results, f, indent=2)
            
        print("\nGoPlus diagnostic results saved to goplus_diagnostic_results.json")
        
        return goplus_results
            
    except Exception as e:
        print(f"Error running GoPlus diagnostics: {e}")
        return None
    finally:
        await diagnostics.close()

async def test_goplus_healing(diagnosis_result):
    """Test GoPlus API healing"""
    if not diagnosis_result:
        print("No diagnosis results available, skipping healing test")
        return
        
    healing_pipeline = SelfHealingPipeline()
    
    try:
        print("\nTesting GoPlus API healing...")
        result, actions = await healing_pipeline.heal_goplus_api(diagnosis_result)
        
        print(f"Healing result: {result}")
        print("\nActions taken:")
        for action in actions:
            print(f"- {action['type']}: {action['message']} ({action['status']})")
            
        # Save healing results to file for reference
        healing_results = {
            "result": result,
            "actions": actions
        }
        with open("goplus_healing_results.json", "w") as f:
            json.dump(healing_results, f, indent=2)
            
        print("\nGoPlus healing results saved to goplus_healing_results.json")
        
    except Exception as e:
        print(f"Error running GoPlus healing: {e}")

async def main():
    """Run the GoPlus API tests"""
    print("Starting GoPlus API diagnostics and healing tests...")
    
    # Run diagnostics
    diagnosis_result = await test_goplus_diagnostics()
    
    # Run healing anyway for testing purposes
    if diagnosis_result:
        print("\nRunning healing test even though GoPlus API is healthy (for testing purposes)")
        await test_goplus_healing(diagnosis_result)
    else:
        print("\nNo diagnosis results available, cannot run healing test")
        
    print("\nGoPlus API tests completed")

if __name__ == "__main__":
    asyncio.run(main())
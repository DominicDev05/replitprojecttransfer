"""
Test API Diagnostics

This script tests the API diagnostics module to verify that it correctly
identifies services as healthy, degraded, or critical.
"""

import asyncio
import json
import os
import time
from typing import Any, Dict

from api_self_diagnostics import ApiDiagnostics

async def test_diagnostics():
    """Run API diagnostics tests"""
    diagnostics = ApiDiagnostics()
    
    try:
        # Test each service individually
        print("Testing BirdEye API diagnostics...")
        birdeye_results = await diagnostics.diagnose_birdeye()
        print(f"BirdEye API status: {birdeye_results['status']}")
        
        print("\nTesting DexScreener API diagnostics...")
        dexscreener_results = await diagnostics.diagnose_dexscreener()
        print(f"DexScreener API status: {dexscreener_results['status']}")
        
        print("\nTesting Jupiter API diagnostics...")
        jupiter_results = await diagnostics.diagnose_jupiter()
        print(f"Jupiter API status: {jupiter_results['status']}")
        
        print("\nTesting SolScan API diagnostics...")
        solscan_results = await diagnostics.diagnose_solscan()
        print(f"SolScan API status: {solscan_results['status']}")
        
        print("\nTesting Helius API diagnostics...")
        helius_results = await diagnostics.diagnose_helius()
        print(f"Helius API status: {helius_results['status']}")
        
        # Test all services at once
        print("\nTesting all API services...")
        all_results = await diagnostics.diagnose_all_services()
        
        # Count service status
        healthy_count = sum(1 for svc, res in all_results["services"].items() if res.get("status") == "healthy")
        degraded_count = sum(1 for svc, res in all_results["services"].items() if res.get("status") == "degraded")
        critical_count = sum(1 for svc, res in all_results["services"].items() if res.get("status") == "critical")
        unknown_count = sum(1 for svc, res in all_results["services"].items() if res.get("status") == "unknown")
        
        print(f"\nAPI services summary: {healthy_count} healthy, {degraded_count} degraded, {critical_count} critical, {unknown_count} unknown")
        
        # Save results to file for reference
        with open("api_diagnostic_results.json", "w") as f:
            json.dump(all_results, f, indent=2)
            
        print("\nAPI diagnostic results saved to api_diagnostic_results.json")
            
    except Exception as e:
        print(f"Error running diagnostics: {e}")
    finally:
        await diagnostics.close()

if __name__ == "__main__":
    asyncio.run(test_diagnostics())
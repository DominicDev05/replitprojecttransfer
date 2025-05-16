"""
API Health Dashboard

This script runs diagnostics and provides a health dashboard for all API services.
It uses the ApiDiagnostics and TokenDiscoveryDiagnostics classes to run tests.
"""

import asyncio
import json
import logging
import os
import sys
import time
import traceback

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("api_health_dashboard.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("api_health_dashboard")

# Import diagnostics
try:
    from api_self_diagnostics import ApiDiagnostics
    from token_discovery_diagnostics import TokenDiscoveryDiagnostics
except ImportError:
    logger.error("Failed to import diagnostic modules. Make sure they exist.")
    sys.exit(1)
    
class HealthDashboard:
    """API Health Dashboard class"""
    
    def __init__(self):
        """Initialize the health dashboard"""
        self.api_diagnostics = ApiDiagnostics()
        self.token_diagnostics = TokenDiscoveryDiagnostics()
        
    async def run_diagnostics(self) -> dict:
        """
        Run full API diagnostics and return results
        
        Returns:
            Dict with diagnostic results
        """
        try:
            # Run API diagnostics
            logger.info("Running API diagnostics...")
            api_results = await self.api_diagnostics.diagnose_all_services()
            
            # Run token discovery diagnostics
            logger.info("Running token discovery diagnostics...")
            discovery_results = await self.token_diagnostics.diagnose_discovery_process()
            
            # Combine results
            dashboard_results = {
                "timestamp": time.time(),
                "api_status": api_results.get("status", "unknown"),
                "discovery_status": discovery_results.get("status", "unknown"),
                "services": api_results.get("services", {}),
                "discovery_issues": discovery_results.get("affected_services", []),
                "recommendations": discovery_results.get("recommendations", [])
            }
            
            # Save results
            self._save_results(dashboard_results)
            
            return dashboard_results
        except Exception as e:
            logger.error(f"Error running diagnostics: {e}")
            logger.error(traceback.format_exc())
            return {
                "timestamp": time.time(),
                "api_status": "error",
                "discovery_status": "error",
                "error": str(e)
            }
            
    def _save_results(self, results: dict) -> None:
        """
        Save dashboard results to file
        
        Args:
            results: Dashboard results to save
        """
        try:
            os.makedirs("data/diagnostics", exist_ok=True)
            with open("data/diagnostics/health_dashboard.json", "w") as f:
                json.dump(results, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving dashboard results: {e}")
            
    def _format_status(self, status: str) -> str:
        """
        Format status for display
        
        Args:
            status: Status string
            
        Returns:
            Formatted status string
        """
        if status == "healthy":
            return "\033[92m✓ Healthy\033[0m"
        elif status == "degraded":
            return "\033[93m⚠ Degraded\033[0m"
        elif status == "critical":
            return "\033[91m✗ Critical\033[0m"
        else:
            return "\033[90m? Unknown\033[0m"
            
    def display_dashboard(self, results: dict) -> None:
        """
        Display dashboard results in terminal
        
        Args:
            results: Dashboard results to display
        """
        print("\n" + "=" * 80)
        print(f"🔍 API HEALTH DASHBOARD - {time.strftime('%Y-%m-%d %H:%M:%S')}")
        print("=" * 80)
        
        # Overall status
        api_status = results.get("api_status", "unknown")
        discovery_status = results.get("discovery_status", "unknown")
        
        print(f"\nOverall API Status: {self._format_status(api_status)}")
        print(f"Token Discovery Status: {self._format_status(discovery_status)}")
        
        # Service details
        print("\nService Health:")
        print("-" * 80)
        print(f"{'Service':<20} {'Status':<20} {'Last Check':<20} {'Notes'}")
        print("-" * 80)
        
        for service, details in results.get("services", {}).items():
            status = details.get("status", "unknown")
            last_check = time.strftime("%H:%M:%S", time.localtime(details.get("timestamp", 0)))
            notes = details.get("notes", "") or details.get("error", "")
            notes = (notes[:40] + "...") if len(notes) > 40 else notes
            
            print(f"{service:<20} {self._format_status(status):<20} {last_check:<20} {notes}")
            
        # Discovery issues
        if discovery_issues := results.get("discovery_issues", []):
            print("\nToken Discovery Issues:")
            for service in discovery_issues:
                print(f"  - {service}")
                
        # Recommendations
        if recommendations := results.get("recommendations", []):
            print("\nRecommendations:")
            for rec in recommendations:
                priority = rec.get("priority", "medium")
                service = rec.get("service", "general")
                message = rec.get("message", "")
                
                priority_marker = "🔴" if priority == "critical" else "🟠" if priority == "high" else "🟡"
                print(f"  {priority_marker} [{service}] {message}")
                
        print("\n" + "=" * 80)
        
async def main():
    """Main function"""
    try:
        dashboard = HealthDashboard()
        results = await dashboard.run_diagnostics()
        dashboard.display_dashboard(results)
    except Exception as e:
        logger.error(f"Error in dashboard: {e}")
        traceback.print_exc()
        
if __name__ == "__main__":
    asyncio.run(main())
#!/usr/bin/env python3
"""
Run Enhanced Discovery

This script runs the enhanced token discovery with flexible filtering,
combining all our improvements to maximize discovery while maintaining
appropriate filtering criteria.
"""

import os
import sys
import json
import time
import logging
import asyncio
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/enhanced_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)

# Import our modules
from optimized_discovery import OptimizedDiscovery
from flexible_token_filter import FlexibleTokenFilter
from enhanced_api_clients import EnhancedApiManager

class EnhancedDiscoveryRunner:
    """
    Runs enhanced token discovery with flexible filtering
    """
    
    def __init__(self):
        """Initialize the enhanced discovery runner"""
        self.discovery = OptimizedDiscovery()
        self.filter = FlexibleTokenFilter()
        self.api_manager = EnhancedApiManager()
        
        # Token storage
        self.discovered_tokens = []
        self.filtered_tokens = {
            "discovery": [],
            "base": [],
            "strict": []
        }
        
        # Run metadata
        self.metadata = {
            "timestamp": time.time(),
            "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "stats": {
                "api_health": {},
                "discovery": {},
                "filtering": {},
                "verification": {}
            }
        }
    
    async def check_api_health(self):
        """
        Check the health of all APIs
        """
        logger.info("Checking API health")
        
        # Get API health
        health = await self.api_manager.health_check()
        
        # Save to metadata
        self.metadata["stats"]["api_health"] = health
        
        # Log results
        healthy_apis = [api for api, status in health.items() if status == "healthy"]
        failed_apis = [api for api, status in health.items() if status != "healthy"]
        
        logger.info(f"Healthy APIs: {', '.join(healthy_apis)}")
        if failed_apis:
            logger.warning(f"Failed APIs: {', '.join(failed_apis)}")
        
        return health
    
    async def run_enhanced_discovery(self):
        """
        Run enhanced token discovery
        
        Returns:
            Tuple of (discovered_tokens, discovery_filtered, base_filtered, strict_filtered)
        """
        logger.info("Starting enhanced token discovery")
        
        try:
            # First check API health
            await self.check_api_health()
            
            # Run discovery
            self.discovered_tokens, discovery_filtered, strict_filtered = await self.discovery.run_discovery()
            
            # Save the discovery metadata
            self.metadata["stats"]["discovery"] = self.discovery.stats
            
            # Apply flexible filtering
            self.filtered_tokens = self.filter.filter_tokens(
                self.discovered_tokens,
                output_file="data/enhanced_filtered_tokens.json",
                adapt=True
            )
            
            # Save filter metadata
            self.metadata["stats"]["filtering"] = self.filter.stats
            
            # Save complete results
            self.save_results()
            
            # Generate report
            await self.generate_report()
            
            logger.info("Enhanced discovery completed successfully")
            
            return (
                self.discovered_tokens,
                self.filtered_tokens["discovery"],
                self.filtered_tokens["base"],
                self.filtered_tokens["strict"]
            )
        except Exception as e:
            logger.error(f"Error during enhanced discovery: {str(e)}")
            raise
        finally:
            # Close API clients
            await self.api_manager.close()
            await self.discovery.api_manager.close()
    
    def save_results(self):
        """Save all results to files"""
        logger.info("Saving enhanced discovery results")
        
        # Save metadata
        with open("data/enhanced_discovery_metadata.json", "w") as f:
            json.dump(self.metadata, f, indent=2)
        
        # Tokens are already saved by discovery and filter modules
        
        logger.info("Enhanced discovery results saved")
    
    async def generate_report(self):
        """Generate a report of the discovery run"""
        # Build report
        report = f"""# Enhanced Discovery Report

Date: {self.metadata['discovery_date']}

## API Health
"""
        
        # API health
        for api, status in self.metadata["stats"]["api_health"].items():
            status_emoji = "✅" if status == "healthy" else "❌"
            report += f"- {status_emoji} {api}: {status}\n"
        
        # Discovery stats
        report += f"""
## Discovery Results
- Total discovered tokens: {self.metadata["stats"]["discovery"]["tokens"]["discovered"]}
- Sources used:
"""
        
        for source, count in self.metadata["stats"]["discovery"]["sources"].items():
            report += f"  - {source}: {count} tokens\n"
        
        # Filtering stats
        report += f"""
## Filtering Results
- Discovery filter: {len(self.filtered_tokens["discovery"])} tokens passed
- Base filter: {len(self.filtered_tokens["base"])} tokens passed
- Strict filter: {len(self.filtered_tokens["strict"])} tokens passed
"""
        
        if self.metadata["stats"]["filtering"]["adaptation"]["applied"]:
            report += f"""
## Filter Adaptation
- Reason: {self.metadata["stats"]["filtering"]["adaptation"]["reason"]}
- Changes applied:
"""
            
            for change in self.metadata["stats"]["filtering"]["adaptation"]["changes"]:
                report += f"  - {change}\n"
        
        # Save report
        with open("enhanced_discovery_report.md", "w") as f:
            f.write(report)
        
        logger.info("Enhanced discovery report generated")

async def main():
    """Main function"""
    logger.info("Starting enhanced discovery runner")
    
    # Create runner
    runner = EnhancedDiscoveryRunner()
    
    try:
        # Run enhanced discovery
        discovered, discovery_filtered, base_filtered, strict_filtered = await runner.run_enhanced_discovery()
        
        # Print summary
        print("\nEnhanced Discovery Summary:")
        print(f"Discovered Tokens: {len(discovered)}")
        print(f"Discovery Filtered: {len(discovery_filtered)}")
        print(f"Base Filtered: {len(base_filtered)}")
        print(f"Strict Filtered: {len(strict_filtered)}")
        
        print("\nSee enhanced_discovery_report.md for details")
    except Exception as e:
        logger.error(f"Error in main: {str(e)}")

if __name__ == "__main__":
    asyncio.run(main())
"""
Integrate Better Token Discovery System

This module connects the improved token discovery system
with the main pipeline to find more high-quality tokens meeting criteria.
"""

import os
import json
import logging
import asyncio
from typing import Dict, List, Any, Optional

from better_token_discovery import better_discovery
from optimized_dex_discovery import OptimizedDexDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("integrate_better.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("integrate_better")

# Create directories
os.makedirs("data/better_integration", exist_ok=True)

class BetterDiscoveryIntegration:
    """
    Integration adapter to connect the better discovery system
    with the main pipeline.
    """
    
    def __init__(self):
        """Initialize the integration adapter"""
        # Access existing discovery components
        self.better_discovery = better_discovery
        self.dex_discovery = None  # Will be initialized on first use
        
        # Pipeline output file
        self.output_path = "data/better_integration/discovered_tokens.json"
        
        # Success metrics
        self.total_discovered = 0
        self.new_tracked = 0
        self.keywords_used = []
        
        # Lower filter thresholds to discover more tokens
        self.filter_criteria = {
            "market_cap": {
                "min": 30000,   # Reduced from $40K to $30K
                "max": 15000000  # $15M unchanged
            },
            "volume": {
                "min_5min": 500,  # Reduced from $1K to $500
            },
            "age": {
                "max_hours": 96  # Increased from 72 to 96 hours
            }
        }
        
        logger.info("Better discovery integration initialized")
    
    async def ensure_dex_discovery(self):
        """Ensure we have an active DexScreener discovery client"""
        if self.dex_discovery is None:
            self.dex_discovery = OptimizedDexDiscovery()
            await self.dex_discovery.ensure_session()
            
            # Set our discovery filter criteria
            self.better_discovery.filter_criteria = self.filter_criteria
    
    async def _save_discovered_tokens(self, tokens: List[Dict[str, Any]]):
        """
        Save discovered tokens to file for pipeline consumption.
        """
        try:
            timestamp = {"timestamp": {"$date": {"$numberLong": str(int(asyncio.get_event_loop().time() * 1000))}}}
            
            # Tag tokens with discovery source and priority
            for token in tokens:
                token["source"] = "better_discovery"
                token["high_priority"] = True  # Mark as high priority for processing
            
            # Add timestamp
            data = {"tokens": tokens, "metadata": timestamp}
            
            with open(self.output_path, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} tokens to {self.output_path}")
            
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {e}")
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new tokens using the better discovery system.
        
        Returns:
            List of discovered tokens
        """
        try:
            # Ensure discovery client
            await self.ensure_dex_discovery()
            
            # Use the better discovery system
            new_tokens = await self.better_discovery.discover_new_tokens()
            
            # Save for pipeline consumption
            if new_tokens:
                await self._save_discovered_tokens(new_tokens)
            
            # Update metrics
            self.total_discovered = len(new_tokens)
            
            # Get the keywords that were used
            self.keywords_used = self.better_discovery.keyword_manager.get_next_keywords(5)
            
            logger.info(f"Better discovery found {len(new_tokens)} tokens")
            
            # Get truly new tokens (found in last 24 hours)
            truly_new = self.better_discovery.token_tracker.get_truly_new_tokens()
            logger.info(f"Found {len(truly_new)} truly new tokens (in last 24h)")
            
            # Return the newly discovered tokens
            return new_tokens
            
        except Exception as e:
            logger.error(f"Error in better token discovery: {e}")
            return []
    
    def get_discovery_summary(self) -> Dict[str, Any]:
        """
        Get a summary of the discovery process.
        
        Returns:
            Dictionary with discovery summary
        """
        # Get basic discovery stats
        token_stats = self.better_discovery.token_tracker.get_discovery_stats()
        
        # Add our metrics
        summary = {
            "tokens_found": self.total_discovered,
            "new_tokens_tracked": self.new_tracked,
            "keywords_used": self.keywords_used,
            "token_stats": token_stats,
            "filter_criteria": self.filter_criteria
        }
        
        return summary
    
    async def close(self):
        """Close resources"""
        if self.dex_discovery:
            await self.dex_discovery.close()

# Global instance
integration = BetterDiscoveryIntegration()

async def discover_new_tokens() -> List[Dict[str, Any]]:
    """
    Main entry point to discover new tokens.
    
    Returns:
        List of discovered tokens
    """
    return await integration.discover_tokens()

async def get_discovery_summary() -> Dict[str, Any]:
    """
    Get discovery summary.
    
    Returns:
        Dictionary with discovery summary
    """
    return integration.get_discovery_summary()

async def main():
    """Main entry point"""
    try:
        # Discover new tokens
        tokens = await discover_new_tokens()
        
        print(f"Discovered {len(tokens)} tokens")
        
        # Print first few tokens
        for token in tokens[:5]:
            print(f"Token: {token.get('symbol')} ({token.get('name')})")
            print(f"  Address: {token.get('address')}")
            print(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
            print(f"  Volume 5m: ${token.get('_parsed_volume_5m', 0):,.2f}")
            print(f"  Age: {token.get('age_hours', 0):.1f} hours")
            print()
            
        # Get summary
        summary = await get_discovery_summary()
        print("\nDiscovery Summary:")
        print(f"Total tokens tracked: {summary['token_stats']['total_tracked']}")
        print(f"New tokens (24h): {summary['token_stats']['discovered_24h']}")
        print(f"Keywords used: {', '.join(summary['keywords_used'])}")
        
    finally:
        # Close resources
        await integration.close()

if __name__ == "__main__":
    asyncio.run(main())
"""
Integrate Rate-Limited Token Discovery

This module connects the rate-limited token discovery system with the pipeline
to ensure we can find new tokens without hitting API rate limits.
"""

import os
import json
import logging
import asyncio
from typing import Dict, List, Any, Optional

from rate_limited_discovery import token_search, discover_new_tokens, get_recently_discovered_tokens, get_token_stats

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("rate_limited_integration.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("rate_limited_integration")

# Create directories
os.makedirs("data/pipeline_integration", exist_ok=True)

class RateLimitedIntegration:
    """
    Integrates the rate-limited token discovery system with the pipeline.
    """
    
    def __init__(self):
        """Initialize the integration"""
        # Output file for pipeline consumption
        self.output_path = "data/pipeline_integration/discovered_tokens.json"
        
        # Track metrics
        self.total_discovered = 0
        self.truly_new = 0
        
        # Set default filters - use more permissive settings
        self.filter_criteria = {
            "market_cap": {
                "min": 20000,   # Reduced from $40K to $20K
                "max": 15000000  # $15M unchanged
            },
            "volume": {
                "min_5min": 500,  # Reduced from $2K to $500
            },
            "age": {
                "max_hours": 96  # Increased from 72 to 96 hours
            }
        }
        
        # Update token search filter criteria
        token_search.filter_criteria = self.filter_criteria
        
        logger.info("Rate-limited integration initialized")
    
    async def _save_discovered_tokens(self, tokens: List[Dict[str, Any]]):
        """
        Save discovered tokens to file for pipeline consumption.
        
        Args:
            tokens: List of token dictionaries
        """
        try:
            timestamp = {"timestamp": {"$date": {"$numberLong": str(int(asyncio.get_event_loop().time() * 1000))}}}
            
            # Tag tokens with discovery source and priority
            for token in tokens:
                token["source"] = "rate_limited_discovery"
                token["high_priority"] = True  # Mark as high priority for processing
            
            # Add timestamp
            data = {"tokens": tokens, "metadata": timestamp}
            
            with open(self.output_path, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} tokens to {self.output_path}")
            
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {e}")
    
    async def find_new_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new tokens using the rate-limited discovery system.
        
        Returns:
            List of newly discovered tokens
        """
        try:
            # Set discovery filter criteria
            token_search.filter_criteria = self.filter_criteria
            
            # Discover new tokens
            logger.info("Starting rate-limited token discovery...")
            discovered_tokens = await discover_new_tokens()
            
            # Update metrics
            self.total_discovered = len(discovered_tokens)
            
            # Save tokens for pipeline consumption
            if discovered_tokens:
                await self._save_discovered_tokens(discovered_tokens)
            
            # Get truly new tokens (found in last 24 hours)
            truly_new = await get_recently_discovered_tokens(24)
            self.truly_new = len(truly_new)
            
            logger.info(f"Rate-limited discovery found {self.total_discovered} tokens, {self.truly_new} are truly new")
            
            return discovered_tokens
            
        except Exception as e:
            logger.error(f"Error in rate-limited token discovery: {e}")
            return []
    
    async def get_discovery_summary(self) -> Dict[str, Any]:
        """
        Get a summary of the discovery process.
        
        Returns:
            Dictionary with discovery summary
        """
        try:
            # Get token stats
            stats = await get_token_stats()
            
            # Add our metrics
            summary = {
                "tokens_found": self.total_discovered,
                "truly_new_24h": self.truly_new,
                "token_stats": stats,
                "filter_criteria": self.filter_criteria
            }
            
            return summary
            
        except Exception as e:
            logger.error(f"Error getting discovery summary: {e}")
            return {
                "tokens_found": 0,
                "truly_new_24h": 0,
                "token_stats": {"total_tracked": 0, "discovered_24h": 0},
                "filter_criteria": self.filter_criteria
            }

# Global instance
rate_limited_integration = RateLimitedIntegration()

async def discover_tokens() -> List[Dict[str, Any]]:
    """
    Main entry point to discover new tokens.
    
    Returns:
        List of discovered tokens
    """
    return await rate_limited_integration.find_new_tokens()

async def get_summary() -> Dict[str, Any]:
    """
    Get discovery summary.
    
    Returns:
        Dictionary with discovery summary
    """
    return await rate_limited_integration.get_discovery_summary()

async def main():
    """Main entry point"""
    try:
        # Discover new tokens
        tokens = await discover_tokens()
        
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
        summary = await get_summary()
        print("\nDiscovery Summary:")
        print(f"Total tracked tokens: {summary['token_stats']['total_tracked']}")
        print(f"New tokens (24h): {summary['token_stats']['discovered_24h']}")
        
    except Exception as e:
        logger.error(f"Error in main: {e}")
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
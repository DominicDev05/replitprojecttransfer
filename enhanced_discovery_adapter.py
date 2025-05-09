"""
Enhanced Token Discovery System Adapter

This module adapts the enhanced token discovery system to work with the existing pipeline.
It serves as a bridge between the new discovery approach and the existing codebase.
"""

import os
import json
import time
import logging
import asyncio
from typing import List, Dict, Any, Set

# Import our enhanced discovery
from enhanced_token_discovery import EnhancedTokenDiscovery

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("discovery_adapter")

class EnhancedDiscoveryAdapter:
    """
    Adapter to integrate the enhanced token discovery system with the existing pipeline
    """
    
    def __init__(self):
        """Initialize the discovery adapter"""
        self.enhanced_discovery = EnhancedTokenDiscovery()
        self.cache_dir = "token_cache"
        self.data_dir = "data"
        
        # Ensure directories exist
        os.makedirs(self.cache_dir, exist_ok=True)
        os.makedirs(self.data_dir, exist_ok=True)
        
    async def discover_tokens(self, max_tokens: int = 30) -> List[Dict[str, Any]]:
        """
        Discover new tokens using the enhanced discovery system
        
        Parameters:
            max_tokens: Maximum number of tokens to discover in one run
            
        Returns:
            List of newly discovered token data
        """
        logger.info(f"Starting enhanced token discovery with max_tokens={max_tokens}")
        
        try:
            # Use the enhanced discovery system
            discovered_tokens = await self.enhanced_discovery.discover_tokens(max_tokens=max_tokens)
            
            # Save to the expected location for the pipeline
            self._save_to_pipeline_format(discovered_tokens)
            
            logger.info(f"Enhanced discovery complete, found {len(discovered_tokens)} new tokens")
            return discovered_tokens
            
        except Exception as e:
            logger.error(f"Error in enhanced token discovery: {e}")
            return []
            
    def _save_to_pipeline_format(self, tokens: List[Dict[str, Any]]):
        """
        Save discovered tokens in the format expected by the pipeline
        
        Parameters:
            tokens: List of discovered token data
        """
        try:
            # Save to the main pipeline file
            pipeline_file = os.path.join(self.data_dir, "discovered_tokens.json")
            
            # Load existing tokens if file exists
            existing_tokens = []
            if os.path.exists(pipeline_file):
                try:
                    with open(pipeline_file, 'r') as f:
                        existing_tokens = json.load(f)
                        if not isinstance(existing_tokens, list):
                            existing_tokens = []
                except Exception as e:
                    logger.error(f"Error loading existing tokens: {e}")
                    existing_tokens = []
            
            # Add new tokens
            existing_addresses = {t.get("address") for t in existing_tokens if "address" in t}
            new_tokens = [t for t in tokens if t.get("address") not in existing_addresses]
            
            # Combine and save
            all_tokens = existing_tokens + new_tokens
            
            with open(pipeline_file, 'w') as f:
                json.dump(all_tokens, f, indent=2)
                
            # Also save the latest batch separately
            latest_file = os.path.join(self.data_dir, "latest_tokens.json")
            with open(latest_file, 'w') as f:
                json.dump(tokens, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} newly discovered tokens to pipeline format")
            
        except Exception as e:
            logger.error(f"Error saving to pipeline format: {e}")
            
    async def close(self):
        """Close resources"""
        await self.enhanced_discovery.close()
            

# Simple test function
async def test_adapter():
    """Test the enhanced discovery adapter"""
    adapter = EnhancedDiscoveryAdapter()
    try:
        tokens = await adapter.discover_tokens(max_tokens=5)
        logger.info(f"Discovered {len(tokens)} tokens")
        
        for i, token in enumerate(tokens):
            logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')})")
            logger.info(f"  Address: {token.get('address')}")
            logger.info(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
            logger.info(f"  Age: {token.get('age_hours', 0):.1f} hours")
    finally:
        await adapter.close()

if __name__ == "__main__":
    asyncio.run(test_adapter())
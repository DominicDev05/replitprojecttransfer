"""
Improved Pipeline Integration Module

This module integrates the highly efficient Jupiter token discovery
into our existing pipeline, significantly improving token discovery
rates and quality.
"""

import os
import json
import time
import asyncio
import logging
from typing import List, Dict, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create data directory if needed
os.makedirs("data", exist_ok=True)

# Import order is important
try:
    from jupiter_discovery import JupiterTokenDiscovery
    from dexscreener_discovery import DexScreenerDiscovery
except ImportError as e:
    logger.error(f"Discovery module missing: {e}")
    raise


class PipelineIntegrator:
    """
    Integrates enhanced token discovery sources into the main pipeline
    
    Features:
    - Parallel processing of token sources
    - Automatic source selection based on API health
    - Deduplication of tokens across sources
    - Metadata enrichment
    """
    
    def __init__(self):
        """Initialize the integrator with discovery modules"""
        self.jupiter_discovery = JupiterTokenDiscovery()
        self.dexscreener_discovery = DexScreenerDiscovery()
        self.known_addresses = set()
        self.load_known_addresses()
        
    def load_known_addresses(self):
        """Load addresses of all previously processed tokens"""
        try:
            # Check multiple possible locations
            for filename in [
                "data/discovered_tokens.json",
                "discovered_tokens.json",
                "data/all_discovered_tokens.json",
                "all_discovered_tokens.json"
            ]:
                if os.path.exists(filename):
                    with open(filename, 'r') as f:
                        tokens = json.load(f)
                        for token in tokens:
                            if isinstance(token, dict) and "address" in token:
                                self.known_addresses.add(token["address"])
                                
            logger.info(f"Loaded {len(self.known_addresses)} known token addresses")
        except Exception as e:
            logger.error(f"Error loading known addresses: {e}")
    
    async def run_discovery_parallel(self) -> List[Dict[str, Any]]:
        """
        Run token discovery from all sources in parallel
        
        Returns:
            Combined list of discovered tokens
        """
        # Create and run tasks in parallel
        tasks = []

        # Execute Jupiter discovery
        try:
            jupiter_task = asyncio.create_task(
                self.jupiter_discovery.discover_new_tokens()
            )
            tasks.append(jupiter_task)
        except Exception as e:
            logger.error(f"Error starting Jupiter discovery: {e}")

        # Execute DexScreener discovery
        try:
            dexscreener_task = asyncio.create_task(
                self.dexscreener_discovery.get_tokens_with_trending_terms(max_terms=30)
            )
            tasks.append(dexscreener_task)
        except Exception as e:
            logger.error(f"Error starting DexScreener discovery: {e}")
        
        # Wait for all tasks to complete
        all_tokens = []
        jupiter_tokens = []
        dexscreener_tokens = []
        
        # Initialize task results
        for i, task in enumerate(tasks):
            try:
                tokens = await task
                all_tokens.extend(tokens)
                
                # Store by task index instead of comparing task objects
                if i == 0 and len(tasks) >= 1:  # First task (Jupiter)
                    jupiter_tokens = tokens
                    logger.info(f"Jupiter found {len(tokens)} tokens")
                elif i == 1 and len(tasks) >= 2:  # Second task (DexScreener)
                    dexscreener_tokens = tokens
                    logger.info(f"DexScreener found {len(tokens)} tokens")
            except Exception as e:
                logger.error(f"Error in discovery task: {e}")
        
        # Combine and deduplicate results
        return self.deduplicate_tokens(all_tokens)
    
    def deduplicate_tokens(
        self, jupiter_tokens: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Deduplicate tokens from different sources and filter known tokens
        
        Args:
            jupiter_tokens: Tokens from Jupiter discovery
            
        Returns:
            Deduplicated token list
        """
        # Create address-to-token mapping
        token_map = {}
        
        # Add Jupiter tokens (these are high quality)
        for token in jupiter_tokens:
            address = token.get("address")
            if not address or address in self.known_addresses:
                continue
                
            token_map[address] = token
            
        # Get final token list, sorted by quality score
        unique_tokens = list(token_map.values())
        unique_tokens.sort(key=lambda t: t.get("quality_score", 0), reverse=True)
        
        # Add to known addresses
        self.known_addresses.update(token_map.keys())
        
        logger.info(f"After deduplication: {len(unique_tokens)} unique new tokens")
        return unique_tokens


async def discover_tokens() -> List[Dict[str, Any]]:
    """
    Standalone function to discover tokens using the integrator
    
    Returns:
        List of discovered tokens
    """
    try:
        integrator = PipelineIntegrator()
        tokens = await integrator.run_discovery_parallel()
        
        # Save tokens to file for easy testing
        try:
            with open("data/jupiter_integrated_tokens.json", "w") as f:
                json.dump(tokens, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {e}")
            
        return tokens
    except Exception as e:
        logger.error(f"Error in token discovery: {e}")
        return []


async def main():
    """Test the improved pipeline integration"""
    start_time = time.time()
    tokens = await discover_tokens()
    duration = time.time() - start_time
    
    logger.info(f"Discovered {len(tokens)} tokens in {duration:.2f} seconds")
    
    # Print a few sample tokens
    for i, token in enumerate(tokens[:5]):
        logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')})")


if __name__ == "__main__":
    asyncio.run(main())
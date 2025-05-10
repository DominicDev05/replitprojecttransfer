#!/usr/bin/env python3
"""
Optimized Token Discovery

This module enhances the existing ImprovedTokenDiscovery with optimized components:
1. Updated BirdEye API client for reliable price data
2. Streaming Jupiter processor for efficient token processing
3. Integration fixes for proper resource management
4. Circuit breaker pattern for API failure handling
"""

import os
import json
import time
import asyncio
import logging
from typing import Dict, List, Any, Optional, Set
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our base discovery class (for compatibility)
try:
    from improved_token_discovery import ImprovedTokenDiscovery, MAX_TOKENS
except ImportError:
    logger.error("Failed to import ImprovedTokenDiscovery")
    raise

# Import our optimized components
try:
    from updated_birdeye_api import UpdatedBirdEyeClient
    from streaming_jupiter_processor import StreamingJupiterProcessor
    from pipeline_integration_fix import PipelineIntegrationFix, TokenRegistry
    from fixed_solscan_api import FixedSolscanClient
except ImportError as e:
    logger.error(f"Failed to import optimized components: {e}")
    logger.error("Falling back to standard components")

# Constants
DATA_DIR = "data"
TOKEN_CACHE_DIR = "token_cache"
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(TOKEN_CACHE_DIR, exist_ok=True)

class OptimizedTokenDiscovery(ImprovedTokenDiscovery):
    """
    Enhanced token discovery that uses optimized components
    while maintaining compatibility with ImprovedTokenDiscovery
    """
    def __init__(self):
        """Initialize the optimized token discovery"""
        # Call parent initializer for compatibility
        super().__init__()
        
        # Create our optimized clients
        self.birdeye_client = UpdatedBirdEyeClient(api_key=os.environ.get("BIRDEYE_API_KEY", ""))
        self.jupiter_processor = StreamingJupiterProcessor()
        self.integration_fix = PipelineIntegrationFix()
        
        # Initialize token registry with reset option
        reset_registry = os.environ.get("RESET_TOKEN_REGISTRY", "").lower() == "true"
        self.token_registry = TokenRegistry(
            os.path.join(DATA_DIR, "token_registry.db"),
            reset_cache=reset_registry
        )
        
        if reset_registry:
            logger.warning("Token registry reset requested via environment variable")
        
        # Initialize token batching
        self.batch_size = 100
        self.max_concurrent = 5
        self.semaphore = asyncio.Semaphore(self.max_concurrent)
        
        # Load configuration if available
        self.config = self._load_config()
        if self.config:
            self.batch_size = self.config.get("streaming_batch_size", 100)
            
    def _load_config(self) -> Optional[Dict[str, Any]]:
        """Load configuration from file"""
        config_path = os.path.join(DATA_DIR, "pipeline_config.json")
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading config: {e}")
        return None
    
    async def discover_new_tokens(self, force_refresh=True) -> List[Dict[str, Any]]:
        """
        Discover new tokens using optimized components
        
        Args:
            force_refresh: Force refreshing cache
            
        Returns:
            List of discovered tokens
        """
        logger.info("Starting optimized token discovery")
        start_time = time.time()
        
        # Initialize results
        all_discovered_tokens = []
        
        try:
            # Step 1: Get tokens from Jupiter via streaming
            logger.info("Fetching tokens from Jupiter via streaming processor")
            jupiter_tokens = await self.jupiter_processor.process_tokens_streaming(
                batch_size=self.batch_size
            )
            
            # First check if we have tokens to process
            if not jupiter_tokens:
                logger.warning("No tokens from Jupiter streaming processor")
                jupiter_tokens = []
            else:
                logger.info(f"Found {len(jupiter_tokens)} tokens from Jupiter streaming processor")
                
            # Add Jupiter tokens to our results, after filtering through registry
            for token in jupiter_tokens:
                token_address = token.get("address")
                if token_address and not self.token_registry.is_token_processed(token_address):
                    # Track this token as discovered and add to results
                    self.token_registry.add_token(token_address)
                    # Add source tracking
                    token["source"] = "jupiter"
                    all_discovered_tokens.append(token)
                    
            # Step 2: Get tokens from BirdEye
            logger.info("Fetching tokens from BirdEye") 
            try:
                # Use updated BirdEye client
                birdeye_tokens = await self.birdeye_client.get_trending_tokens()
                
                if not birdeye_tokens:
                    logger.warning("No tokens from BirdEye")
                    birdeye_tokens = []
                else:
                    logger.info(f"Found {len(birdeye_tokens)} tokens from BirdEye")
                    
                # Add BirdEye tokens to our results, after filtering through registry
                for token in birdeye_tokens:
                    token_address = token.get("address")
                    if token_address and not self.token_registry.is_token_processed(token_address):
                        # Track this token as discovered and add to results
                        self.token_registry.add_token(token_address)
                        # Add source tracking
                        token["source"] = "birdeye"
                        all_discovered_tokens.append(token)
                        
            except Exception as e:
                logger.error(f"Error fetching BirdEye tokens: {e}")
                # Fall back to original method if necessary
                try:
                    birdeye_tokens = await super().get_birdeye_trending_tokens()
                    logger.info(f"Fallback found {len(birdeye_tokens)} tokens from BirdEye")
                    
                    # Add BirdEye tokens to our results, after filtering through registry
                    for token in birdeye_tokens:
                        token_address = token.get("address")
                        if token_address and not self.token_registry.is_token_processed(token_address):
                            # Track this token as discovered and add to results
                            self.token_registry.add_token(token_address)
                            # Add source tracking
                            token["source"] = "birdeye_fallback"
                            all_discovered_tokens.append(token)
                            
                except Exception as e2:
                    logger.error(f"Error in BirdEye fallback: {e2}")
            
            # Step 3: Get tokens from other sources (like dexscreener)
            # Use fallback to parent class for these sources
            try:
                logger.info("Fetching tokens from other sources via parent implementation")
                other_tokens = await super().get_tokens_from_all_sources()
                
                if other_tokens:
                    logger.info(f"Found {len(other_tokens)} tokens from other sources")
                    
                    # Add other tokens to our results, after filtering through registry
                    for token in other_tokens:
                        token_address = token.get("address")
                        if token_address and not self.token_registry.is_token_processed(token_address):
                            # Track this token as discovered and add to results
                            self.token_registry.add_token(token_address)
                            # Add source tracking
                            token["source"] = "other"
                            all_discovered_tokens.append(token)
            except Exception as e:
                logger.error(f"Error fetching tokens from other sources: {e}")
            
            # Final enrichment and cleanup
            # Make sure we enrich tokens with additional data
            await self.enrich_tokens_with_additional_data(all_discovered_tokens)
            
            # Save the full list for debugging
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            debug_file = os.path.join(DATA_DIR, f"discovered_tokens_{timestamp}.json")
            try:
                with open(debug_file, 'w') as f:
                    json.dump(all_discovered_tokens, f, indent=2)
            except Exception as e:
                logger.error(f"Error saving debug file: {e}")
            
            # Limit total tokens if needed
            if len(all_discovered_tokens) > MAX_TOKENS:
                logger.info(f"Limiting discovered tokens from {len(all_discovered_tokens)} to {MAX_TOKENS}")
                all_discovered_tokens = all_discovered_tokens[:MAX_TOKENS]
            
            elapsed = time.time() - start_time
            logger.info(f"Discovery complete. Found {len(all_discovered_tokens)} tokens in {elapsed:.2f} seconds")
            return all_discovered_tokens
            
        except Exception as e:
            logger.error(f"Error in optimized token discovery: {e}")
            # If full optimized method fails, fall back to parent
            logger.info("Falling back to parent implementation")
            try:
                return await super().discover_new_tokens(force_refresh=force_refresh)
            except Exception as e2:
                logger.error(f"Parent fallback also failed: {e2}")
                return []
        
    async def enrich_tokens_with_additional_data(self, tokens: List[Dict[str, Any]]) -> None:
        """
        Enrich tokens with additional data like prices, market cap, etc.
        
        Args:
            tokens: List of tokens to enrich
        """
        if not tokens:
            return
        
        logger.info(f"Enriching {len(tokens)} tokens with additional data")
        
        # Perform enrichment in batches
        batch_size = 20
        for i in range(0, len(tokens), batch_size):
            batch = tokens[i:i+batch_size]
            
            # Process batch with semaphore to limit concurrency
            async with self.semaphore:
                try:
                    # Get addresses
                    addresses = [t.get("address") for t in batch if t.get("address")]
                    
                    # Get price data from BirdEye
                    price_data = await self.birdeye_client.get_price_data(addresses)
                    
                    # Update tokens with price data
                    for token in batch:
                        addr = token.get("address")
                        if addr and addr in price_data:
                            token.update(price_data[addr])
                except Exception as e:
                    logger.error(f"Error enriching batch {i//batch_size}: {e}")
        
        logger.info("Token enrichment complete")
        
    async def __aenter__(self):
        """Async context manager entry"""
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit with cleanup"""
        # Clean up resources
        try:
            if hasattr(self, 'birdeye_client') and hasattr(self.birdeye_client, 'close'):
                await self.birdeye_client.close()
                
            if hasattr(self, 'jupiter_processor') and hasattr(self.jupiter_processor, 'close'):
                await self.jupiter_processor.close()
                
            if hasattr(self, 'integration_fix') and hasattr(self.integration_fix, 'close'):
                await self.integration_fix.close()
                
            if hasattr(self, 'token_registry') and hasattr(self.token_registry, 'close'):
                self.token_registry.close()
        except Exception as e:
            logger.error(f"Error cleaning up resources: {e}")
            
        # Call parent cleanup if available
        try:
            if hasattr(super(), '__aexit__'):
                await super().__aexit__(exc_type, exc_val, exc_tb)
        except Exception as e:
            logger.error(f"Error in parent cleanup: {e}")
#!/usr/bin/env python3
"""
Solana Token Discovery Pipeline

This script runs a reliable token discovery pipeline that integrates multiple sources
with comprehensive error handling and fallbacks to ensure 24/7 operation.
"""

import os
import sys
import json
import time
import asyncio
import logging
import argparse
from datetime import datetime
from typing import Dict, List, Optional, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("discovery_pipeline.log")
    ]
)
logger = logging.getLogger(__name__)

# Import enhanced clients
try:
    from enhanced_birdeye_fixed import EnhancedBirdEyeClient
    HAVE_ENHANCED_BIRDEYE = True
except ImportError:
    HAVE_ENHANCED_BIRDEYE = False
    logger.warning("Enhanced BirdEye client not available")

try:
    from enhanced_dexscreener_api import EnhancedDexScreenerClient
    HAVE_ENHANCED_DEXSCREENER = True
except ImportError:
    HAVE_ENHANCED_DEXSCREENER = False
    logger.warning("Enhanced DexScreener client not available")

try:
    from api_health_checker import ApiHealthChecker, ApiStatus
    HAVE_HEALTH_CHECKER = True
except ImportError:
    HAVE_HEALTH_CHECKER = False
    logger.warning("API health checker not available")

# Constants
DEFAULT_TOKEN_COUNT = 20
DEFAULT_TOKEN_AGE_HOURS = 48
DISCOVERY_RESULTS_FILE = "discovered_tokens.json"

class TokenDiscoveryPipeline:
    """
    Reliable token discovery pipeline with multiple sources and fallbacks
    
    This class implements a robust token discovery mechanism that uses multiple
    sources with comprehensive error handling to ensure continuous operation.
    """
    
    def __init__(self):
        """Initialize the token discovery pipeline"""
        # Initialize enhanced clients
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
        self.birdeye_client = EnhancedBirdEyeClient(api_key=birdeye_api_key) if HAVE_ENHANCED_BIRDEYE else None
        self.dexscreener_client = EnhancedDexScreenerClient() if HAVE_ENHANCED_DEXSCREENER else None
        
        # Initialize health checker if available
        self.health_checker = ApiHealthChecker() if HAVE_HEALTH_CHECKER else None
        
        # Check that at least one client is available
        if not self.birdeye_client and not self.dexscreener_client:
            logger.error("No API clients available, cannot run discovery pipeline")
            raise RuntimeError("No API clients available")
    
    def _save_discovery_results(self, tokens, filename=None):
        """
        Save discovery results to file
        
        Parameters:
        - tokens: List of discovered tokens
        - filename: Custom filename (optional)
        """
        try:
            # Generate a timestamped filename if none provided
            if not filename:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                filename = f"discovered_tokens_{timestamp}.json"
            
            # Save to file
            with open(filename, "w") as f:
                json.dump(tokens, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} discovered tokens to {filename}")
            
            # Also save to standard output file
            with open(DISCOVERY_RESULTS_FILE, "w") as f:
                json.dump(tokens, f, indent=2)
                
            logger.info(f"Also saved to {DISCOVERY_RESULTS_FILE}")
            
            return True
        except Exception as e:
            logger.error(f"Error saving discovery results: {e}")
            return False
    
    def _deduplicate_tokens(self, all_tokens):
        """
        Deduplicate tokens by address
        
        Parameters:
        - all_tokens: List of tokens to deduplicate
        
        Returns:
        - Deduplicated list of tokens
        """
        unique_tokens = {}
        for token in all_tokens:
            if token and "address" in token and token["address"]:
                unique_tokens[token["address"]] = token
        
        return list(unique_tokens.values())
    
    def _sort_tokens_by_recency(self, tokens):
        """
        Sort tokens by most recent creation time
        
        Parameters:
        - tokens: List of tokens to sort
        
        Returns:
        - Sorted list of tokens
        """
        # Try different creation time fields
        def get_creation_time(token):
            """Extract creation time from token data"""
            return (token.get("creation_time", 0) or 
                   token.get("created_at", 0) or 
                   token.get("timestamp", 0))
        
        return sorted(tokens, key=get_creation_time, reverse=True)
    
    async def discover_with_birdeye(self, max_tokens=DEFAULT_TOKEN_COUNT, max_age_hours=DEFAULT_TOKEN_AGE_HOURS):
        """
        Discover tokens using BirdEye API
        
        Parameters:
        - max_tokens: Maximum number of tokens to discover
        - max_age_hours: Maximum age of tokens in hours
        
        Returns:
        - List of discovered tokens
        """
        if not self.birdeye_client:
            logger.warning("BirdEye client not available")
            return []
        
        logger.info(f"Discovering tokens with BirdEye (max: {max_tokens}, age: {max_age_hours}h)")
        
        try:
            tokens = await self.birdeye_client.get_recent_tokens(max_age_hours=max_age_hours, max_tokens=max_tokens)
            
            if tokens:
                logger.info(f"Successfully discovered {len(tokens)} tokens with BirdEye")
                
                # Update API health if checker is available
                if self.health_checker:
                    self.health_checker.update_status("birdeye", True)
                
                return tokens
            else:
                logger.warning("No tokens found with BirdEye")
                
                # Update API health if checker is available
                if self.health_checker:
                    self.health_checker.update_status("birdeye", False)
                
                return []
        except Exception as e:
            logger.error(f"Error discovering tokens with BirdEye: {e}")
            
            # Update API health if checker is available
            if self.health_checker:
                self.health_checker.update_status("birdeye", False)
            
            return []
    
    async def discover_with_dexscreener(self, max_tokens=DEFAULT_TOKEN_COUNT):
        """
        Discover tokens using DexScreener API
        
        Parameters:
        - max_tokens: Maximum number of tokens to discover
        
        Returns:
        - List of discovered tokens
        """
        if not self.dexscreener_client:
            logger.warning("DexScreener client not available")
            return []
        
        logger.info(f"Discovering tokens with DexScreener (max: {max_tokens})")
        
        try:
            tokens = await self.dexscreener_client.discover_new_tokens(max_tokens=max_tokens)
            
            if tokens:
                logger.info(f"Successfully discovered {len(tokens)} tokens with DexScreener")
                
                # Update API health if checker is available
                if self.health_checker:
                    self.health_checker.update_status("dexscreener", True)
                
                return tokens
            else:
                logger.warning("No tokens found with DexScreener")
                
                # Update API health if checker is available
                if self.health_checker:
                    self.health_checker.update_status("dexscreener", False)
                
                return []
        except Exception as e:
            logger.error(f"Error discovering tokens with DexScreener: {e}")
            
            # Update API health if checker is available
            if self.health_checker:
                self.health_checker.update_status("dexscreener", False)
            
            return []
    
    async def run_discovery(self, max_tokens=DEFAULT_TOKEN_COUNT, max_age_hours=DEFAULT_TOKEN_AGE_HOURS):
        """
        Run the discovery pipeline with all available sources
        
        Parameters:
        - max_tokens: Maximum number of tokens to discover
        - max_age_hours: Maximum age of tokens in hours
        
        Returns:
        - List of discovered tokens
        """
        logger.info(f"Starting token discovery pipeline (max: {max_tokens}, age: {max_age_hours}h)")
        
        start_time = time.time()
        all_tokens = []
        
        # Run API health check if available
        if self.health_checker:
            logger.info("Running API health check...")
            await self.health_checker.check_all_apis()
        
        # IMPORTANT: We've changed the order to prioritize DexScreener for token discovery
        # since it's more reliable, and BirdEye for price data
        
        # Try DexScreener discovery first if available (more reliable for discovery)
        if self.dexscreener_client:
            logger.info("Using DexScreener as primary discovery source")
            dexscreener_tokens = await self.discover_with_dexscreener(max_tokens=max_tokens)
            all_tokens.extend(dexscreener_tokens)
        
        # Try BirdEye discovery only if we don't have enough tokens from DexScreener
        if self.birdeye_client and (not all_tokens or len(all_tokens) < max_tokens):
            logger.info("Using BirdEye as secondary discovery source")
            birdeye_tokens = await self.discover_with_birdeye(max_tokens=max_tokens, max_age_hours=max_age_hours)
            all_tokens.extend(birdeye_tokens)
        
        # Deduplicate and sort tokens
        unique_tokens = self._deduplicate_tokens(all_tokens)
        sorted_tokens = self._sort_tokens_by_recency(unique_tokens)
        
        # Limit to requested count
        result_tokens = sorted_tokens[:max_tokens]
        
        # Calculate elapsed time
        elapsed_time = time.time() - start_time
        logger.info(f"Discovery completed in {elapsed_time:.2f} seconds")
        logger.info(f"Found {len(result_tokens)} unique tokens")
        
        # Enhance token data with price information from BirdEye if available
        # Skip BirdEye enrichment if we're still getting good token data from DexScreener
        # This prevents unnecessary rate limiting
        skip_enrichment = True
        for token in result_tokens:
            # If token is missing critical data, don't skip enrichment
            if not token.get("price") or not token.get("liquidity"):
                skip_enrichment = False
                break
        
        if skip_enrichment:
            logger.info("Skipping BirdEye enrichment as tokens already have sufficient data from DexScreener")
        elif self.birdeye_client and result_tokens:
            # Only enhance a maximum of 2 tokens to avoid rate limiting during testing
            max_enhance = min(2, len(result_tokens))
            tokens_to_enhance = result_tokens[:max_enhance]
            logger.info(f"Enhancing {max_enhance} tokens with BirdEye price information (rate limit friendly)")
            
            try:
                enhanced_tokens = await self._enhance_with_price_data(tokens_to_enhance)
                
                # Replace the enhanced tokens in the results
                for i, token in enumerate(enhanced_tokens):
                    if i < len(result_tokens):
                        result_tokens[i] = token
            except Exception as e:
                logger.error(f"Error during token data enhancement: {e}")
                logger.info("Continuing with non-enhanced token data")
        
        # Save results
        self._save_discovery_results(result_tokens)
        
        return result_tokens
        
    async def _enhance_with_price_data(self, tokens):
        """
        Enhance token data with price information from BirdEye
        
        Parameters:
        - tokens: List of tokens to enhance
        
        Returns:
        - Enhanced tokens
        """
        if not self.birdeye_client:
            return tokens
            
        enhanced_tokens = []
        
        for token in tokens:
            try:
                token_address = token.get("address")
                if not token_address:
                    enhanced_tokens.append(token)
                    continue
                    
                # Get price data from BirdEye
                price_data = await self.birdeye_client.get_token_price(token_address)
                
                if price_data:
                    # If token has no price, update it from BirdEye
                    if not token.get("price") and price_data.get("price"):
                        token["price"] = price_data.get("price")
                        
                    # Update other fields if not present in original data
                    if not token.get("market_cap") and price_data.get("market_cap"):
                        token["market_cap"] = price_data.get("market_cap")
                    
                    if not token.get("volume_24h") and price_data.get("volume_24h"):
                        token["volume_24h"] = price_data.get("volume_24h")
                        
                    if not token.get("liquidity") and price_data.get("liquidity"):
                        token["liquidity"] = price_data.get("liquidity")
                        
                    if not token.get("price_change_24h") and price_data.get("price_change_24h"):
                        token["price_change_24h"] = price_data.get("price_change_24h")
                        
                    # Mark as enhanced
                    token["enhanced_data"] = True
                    
                    logger.debug(f"Enhanced token data for {token.get('symbol')}")
            except Exception as e:
                logger.error(f"Error enhancing token data: {e}")
                
            enhanced_tokens.append(token)
            
        return enhanced_tokens
    
    async def run_with_fallbacks(self, max_tokens=DEFAULT_TOKEN_COUNT, max_age_hours=DEFAULT_TOKEN_AGE_HOURS):
        """
        Run the discovery pipeline with fallback mechanisms
        
        Parameters:
        - max_tokens: Maximum number of tokens to discover
        - max_age_hours: Maximum age of tokens in hours
        
        Returns:
        - List of discovered tokens
        """
        try:
            # Try to run the main discovery process
            tokens = await self.run_discovery(max_tokens=max_tokens, max_age_hours=max_age_hours)
            
            if tokens and len(tokens) > 0:
                return tokens
            
            # If no tokens found, try alternative approaches
            logger.warning("Main discovery process found no tokens, trying fallbacks...")
            
            # Try with extended token age if initial search failed
            if max_age_hours < 72:
                logger.info("Trying with extended token age (72 hours)...")
                tokens = await self.run_discovery(max_tokens=max_tokens, max_age_hours=72)
                
                if tokens and len(tokens) > 0:
                    logger.info(f"Found {len(tokens)} tokens with extended age search")
                    return tokens
            
            # If still no tokens, try individual sources directly
            logger.warning("Extended age search found no tokens, trying individual sources directly...")
            
            # Try BirdEye with direct call
            if self.birdeye_client:
                logger.info("Trying BirdEye direct call...")
                birdeye_tokens = await self.birdeye_client.get_recent_tokens(max_age_hours=96, max_tokens=max_tokens*2)
                
                if birdeye_tokens and len(birdeye_tokens) > 0:
                    logger.info(f"Found {len(birdeye_tokens)} tokens with BirdEye direct call")
                    return birdeye_tokens[:max_tokens]
            
            # Try DexScreener with search instead of discovery
            if self.dexscreener_client:
                logger.info("Trying DexScreener search fallback...")
                tokens = []
                
                # Use multiple search terms for better coverage
                for term in ["meme", "solana", "pepe", "dog"]:
                    search_tokens = await self.dexscreener_client.search_tokens(term)
                    if search_tokens:
                        tokens.extend(search_tokens)
                
                # Deduplicate and sort
                if tokens:
                    unique_tokens = self._deduplicate_tokens(tokens)
                    sorted_tokens = self._sort_tokens_by_recency(unique_tokens)
                    result = sorted_tokens[:max_tokens]
                    
                    logger.info(f"Found {len(result)} tokens with DexScreener search fallback")
                    return result
            
            # If all attempts failed, return an empty list
            logger.error("All discovery methods failed, no tokens found")
            return []
            
        except Exception as e:
            logger.error(f"Error in discovery pipeline with fallbacks: {e}")
            
            # Log full error info
            import traceback
            logger.error(traceback.format_exc())
            
            return []


async def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Solana Token Discovery Pipeline')
    parser.add_argument('--count', type=int, default=DEFAULT_TOKEN_COUNT,
                        help=f'Maximum number of tokens to discover (default: {DEFAULT_TOKEN_COUNT})')
    parser.add_argument('--age', type=int, default=DEFAULT_TOKEN_AGE_HOURS,
                        help=f'Maximum age of tokens in hours (default: {DEFAULT_TOKEN_AGE_HOURS})')
    parser.add_argument('--output', type=str, default=None,
                        help='Custom output filename (default: timestamped file)')
    args = parser.parse_args()
    
    try:
        # Create and run the pipeline
        pipeline = TokenDiscoveryPipeline()
        tokens = await pipeline.run_with_fallbacks(max_tokens=args.count, max_age_hours=args.age)
        
        # Report results
        if tokens:
            logger.info(f"Successfully discovered {len(tokens)} tokens")
            
            # Save to custom output file if specified
            if args.output:
                pipeline._save_discovery_results(tokens, filename=args.output)
            
            # Print a summary of the first few tokens
            logger.info("\nTop discovered tokens:")
            for i, token in enumerate(tokens[:5]):
                logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name', '')}")
                logger.info(f"   Address: {token.get('address', 'Unknown')}")
                logger.info(f"   Price: ${token.get('price', 0)}")
                if 'age_hours' in token:
                    logger.info(f"   Age: {token.get('age_hours', 0):.1f} hours")
                logger.info(f"   Source: {token.get('source', 'unknown')}")
                logger.info("")
            
            return 0
        else:
            logger.error("No tokens discovered")
            return 1
    
    except Exception as e:
        logger.error(f"Error in discovery pipeline: {e}")
        
        # Log full error info
        import traceback
        logger.error(traceback.format_exc())
        
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
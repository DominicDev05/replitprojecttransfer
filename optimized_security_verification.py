#!/usr/bin/env python3
"""
Optimized Security Verification

This module enhances the existing SecurityVerifier with optimized components:
1. Fixed SolScan API client with robust error handling and circuit breakers
2. Improved reliability through automatic retries and backoff
3. Token-specific verification optimizations
"""

import os
import json
import time
import asyncio
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our base verification class (for compatibility)
try:
    from security_verification import SecurityVerifier
except ImportError:
    logger.error("Failed to import SecurityVerifier")
    raise

# Import our optimized components
try:
    from fixed_solscan_api import FixedSolscanClient
    from pipeline_integration_fix import PipelineIntegrationFix
except ImportError as e:
    logger.error(f"Failed to import optimized components: {e}")
    logger.error("Falling back to standard components")

# Constants
DATA_DIR = "data"
SECURITY_RESULTS_DIR = os.path.join(DATA_DIR, "security_results")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(SECURITY_RESULTS_DIR, exist_ok=True)

class OptimizedSecurityVerifier(SecurityVerifier):
    """
    Enhanced security verification that uses optimized components
    while maintaining compatibility with SecurityVerifier
    """
    def __init__(self):
        """Initialize the optimized security verifier"""
        # Call parent initializer for compatibility
        super().__init__()
        
        # Create our optimized clients
        self.solscan_client = FixedSolscanClient(api_key=os.environ.get("SOLSCAN_API_KEY", ""))
        self.integration_fix = PipelineIntegrationFix()
        
        # Initialize token batching
        self.batch_size = 10
        self.max_concurrent = 3
        self.semaphore = asyncio.Semaphore(self.max_concurrent)
        
        # Load configuration if available
        self.config = self._load_config()
        if self.config:
            self.batch_size = self.config.get("security_batch_size", 10)
            self.max_concurrent = self.config.get("security_max_concurrent", 3)
            self.semaphore = asyncio.Semaphore(self.max_concurrent)
            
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
    
    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Verify multiple tokens using optimized components
        
        Args:
            tokens: List of tokens to verify
            
        Returns:
            List of verified tokens that passed security checks
        """
        logger.info(f"Starting optimized security verification for {len(tokens)} tokens")
        start_time = time.time()
        
        # Initialize results
        verified_tokens = []
        
        try:
            # Process tokens in batches to avoid overwhelming the API
            for i in range(0, len(tokens), self.batch_size):
                batch = tokens[i:i+self.batch_size]
                logger.info(f"Processing security verification batch {i//self.batch_size + 1}/{(len(tokens) + self.batch_size - 1)//self.batch_size}")
                
                # Process tokens in parallel with limited concurrency
                batch_tasks = []
                for token in batch:
                    task = asyncio.create_task(self.verify_token_with_semaphore(token))
                    batch_tasks.append(task)
                
                # Wait for all tasks to complete
                batch_results = await asyncio.gather(*batch_tasks, return_exceptions=True)
                
                # Process results, adding verified tokens to our list
                for result in batch_results:
                    if result is not None and not isinstance(result, Exception):
                        # Check if token was verified successfully
                        if result.get("security_verification_status") == "passed":
                            verified_tokens.append(result)
                    elif isinstance(result, Exception):
                        logger.error(f"Error in batch verification: {result}")
            
            # Save verified tokens to file for debugging
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            debug_file = os.path.join(SECURITY_RESULTS_DIR, f"verified_tokens_{timestamp}.json")
            try:
                with open(debug_file, 'w') as f:
                    json.dump(verified_tokens, f, indent=2)
            except Exception as e:
                logger.error(f"Error saving debug file: {e}")
            
            elapsed = time.time() - start_time
            logger.info(f"Security verification complete. {len(verified_tokens)}/{len(tokens)} tokens passed in {elapsed:.2f} seconds")
            return verified_tokens
            
        except Exception as e:
            logger.error(f"Error in optimized security verification: {e}")
            # If full optimized method fails, fall back to parent
            logger.info("Falling back to parent implementation")
            try:
                return await super().verify_tokens(tokens)
            except Exception as e2:
                logger.error(f"Parent fallback also failed: {e2}")
                return []
    
    async def verify_token_with_semaphore(self, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Verify a single token with semaphore for concurrency control
        
        Args:
            token: Token to verify
            
        Returns:
            Verified token data or None if verification failed
        """
        async with self.semaphore:
            try:
                return await self.verify_token(token)
            except Exception as e:
                logger.error(f"Error verifying token {token.get('address', 'unknown')}: {e}")
                return None
    
    async def verify_token(self, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Verify a single token using optimized SolScan client
        
        Args:
            token: Token to verify (either dict with address or just address string)
            
        Returns:
            Verified token data or None if verification failed
        """
        # Handle both token dict and address string
        token_address = token if isinstance(token, str) else token.get("address")
        if not token_address:
            logger.warning("No token address provided")
            return None
        
        logger.info(f"Verifying token {token_address}")
        start_time = time.time()
        
        try:
            # Step 1: Get token metadata
            metadata = await self.solscan_client.get_token_metadata(token_address)
            if not metadata:
                logger.warning(f"No metadata found for token {token_address}")
                return None
            
            # Step 2: Get token holders
            holders = await self.solscan_client.get_token_holders(token_address)
            if not holders:
                logger.warning(f"No holders found for token {token_address}")
                holders = []
            
            # Step 3: Get market data (supply, etc.)
            market_data = await self.solscan_client.get_token_market_data(token_address)
            if not market_data:
                logger.warning(f"No market data found for token {token_address}")
                market_data = {}
            
            # Step 4: Perform security checks
            # Create a new token dict if we were given just an address
            result_token = token if isinstance(token, dict) else {"address": token_address}
            
            # Update token with all the collected data
            result_token.update({
                "metadata": metadata,
                "holders": holders[:10] if holders else [],  # Limit to top 10 holders
                "holder_count": len(holders),
                "market_data": market_data,
                "top_holder_percentage": self._calculate_top_holder_percentage(holders),
                "security_verification_time": datetime.now().isoformat(),
            })
            
            # Step 5: Calculate security score
            result_token["security_score"] = self._calculate_security_score(result_token)
            
            # Step 6: Determine verification status
            if result_token["security_score"] >= 70:  # Minimum threshold
                result_token["security_verification_status"] = "passed"
            else:
                result_token["security_verification_status"] = "failed"
            
            elapsed = time.time() - start_time
            logger.info(f"Token {token_address} verification completed in {elapsed:.2f}s with score {result_token['security_score']}")
            return result_token
            
        except Exception as e:
            logger.error(f"Error verifying token {token_address}: {e}")
            # Fall back to parent implementation
            try:
                return await super().verify_token(token_address)
            except Exception as e2:
                logger.error(f"Parent fallback also failed: {e2}")
                return None
                
    def _calculate_top_holder_percentage(self, holders: List[Dict[str, Any]]) -> float:
        """
        Calculate the percentage held by the top holder
        
        Args:
            holders: List of token holders
            
        Returns:
            Percentage held by top holder (0-100)
        """
        if not holders:
            return 0.0
        
        try:
            # Try to get amount and owner from first holder
            top_holder = holders[0]
            amount = float(top_holder.get("amount", 0))
            
            # Try to get total supply
            total_supply = 0.0
            for holder in holders:
                total_supply += float(holder.get("amount", 0))
            
            if total_supply > 0:
                return (amount / total_supply) * 100
            return 0.0
        except Exception as e:
            logger.error(f"Error calculating top holder percentage: {e}")
            return 0.0
    
    def _calculate_security_score(self, token: Dict[str, Any]) -> int:
        """
        Calculate a security score for the token (0-100)
        
        Args:
            token: Token data with metadata, holders, etc.
            
        Returns:
            Security score (0-100)
        """
        # Start with base score
        score = 50
        
        try:
            # Check top holder percentage (lower is better)
            top_holder_pct = token.get("top_holder_percentage", 100)
            if top_holder_pct < 10:
                score += 20
            elif top_holder_pct < 20:
                score += 10
            elif top_holder_pct < 30:
                score += 5
            elif top_holder_pct > 50:
                score -= 20
            
            # Check holder count (higher is better)
            holder_count = token.get("holder_count", 0)
            if holder_count > 1000:
                score += 20
            elif holder_count > 500:
                score += 15
            elif holder_count > 100:
                score += 10
            elif holder_count > 50:
                score += 5
            elif holder_count < 10:
                score -= 10
            
            # Check if the token has a name and symbol
            metadata = token.get("metadata", {})
            if metadata.get("name") and metadata.get("symbol"):
                score += 5
            else:
                score -= 5
            
            # Enforce score range (0-100)
            score = max(0, min(100, score))
            return score
            
        except Exception as e:
            logger.error(f"Error calculating security score: {e}")
            return 50  # Default to middle score on error
            
    async def __aenter__(self):
        """Async context manager entry"""
        return self
        
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit with cleanup"""
        # Clean up resources
        try:
            if hasattr(self, 'solscan_client') and hasattr(self.solscan_client, 'close'):
                await self.solscan_client.close()
                
            if hasattr(self, 'integration_fix') and hasattr(self.integration_fix, 'close'):
                await self.integration_fix.close()
        except Exception as e:
            logger.error(f"Error cleaning up resources: {e}")
            
        # Call parent cleanup if available
        try:
            if hasattr(super(), '__aexit__'):
                await super().__aexit__(exc_type, exc_val, exc_tb)
        except Exception as e:
            logger.error(f"Error in parent cleanup: {e}")
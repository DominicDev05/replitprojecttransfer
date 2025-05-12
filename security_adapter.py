"""
Security Verification Adapter

This module serves as an adapter for the security verification functionality,
ensuring proper export of the verify_batch_tokens function that's causing import errors.
"""

import asyncio
import logging
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import the SecurityVerifier class directly to avoid circular imports
from security_verification import SecurityVerifier

async def verify_batch_tokens(token_addresses: List[str]) -> Dict[str, Dict[str, Any]]:
    """
    Verify a batch of tokens for security risks
    
    Parameters:
    - token_addresses: List of Solana token addresses
    
    Returns:
    - Dictionary mapping token addresses to verification results
    """
    logger.info(f"Starting batch security verification for {len(token_addresses)} tokens")
    
    verifier = SecurityVerifier()
    results = {}
    
    # Process tokens in batches to avoid overwhelming APIs
    batch_size = 5
    for i in range(0, len(token_addresses), batch_size):
        batch = token_addresses[i:i+batch_size]
        logger.info(f"Processing batch {i//batch_size + 1}: {len(batch)} tokens")
        
        # Process batch in parallel
        tasks = []
        for token_address in batch:
            tasks.append(verifier.verify_token(token_address))
            
        batch_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle results
        for j, result in enumerate(batch_results):
            token_address = batch[j]
            
            if isinstance(result, Exception):
                logger.error(f"Error verifying token {token_address}: {str(result)}")
                results[token_address] = {
                    "passed": False,
                    "score": 0,
                    "risk_level": 5,
                    "issues": ["Verification error"],
                    "error": str(result)
                }
            else:
                results[token_address] = result
    
    # Log verification stats
    passed = sum(1 for r in results.values() if r.get("passed", False))
    logger.info(f"Batch verification completed: {passed}/{len(token_addresses)} passed")
    
    return results
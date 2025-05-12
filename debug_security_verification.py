#!/usr/bin/env python3
"""
Debug script for security verification
"""

import asyncio
import logging

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("debug")

# Import the SecurityVerifier
from security_verification import SecurityVerifier

async def test_token():
    """Test security verification for the problematic token"""
    sv = SecurityVerifier()
    
    token_address = 'FfCMECrcJu23fAdhCfriGWw2mTKARkAGe5isxKzQpump'
    
    # Get token security info
    security_info = await sv._get_token_security_info(token_address)
    
    # Print metadata info
    metadata = security_info.get("metadata", {})
    created_at = metadata.get("created_at")
    logger.info(f"Token metadata created_at: {created_at} (type: {type(created_at).__name__})")
    
    # Print holders info
    holders = security_info.get("holders", [])
    logger.info(f"Token holders type: {type(holders).__name__}, count: {len(holders) if isinstance(holders, list) else 'N/A'}")
    
    if isinstance(holders, list) and len(holders) > 0:
        first_holder = holders[0]
        logger.info(f"First holder: {first_holder}")
        if isinstance(first_holder, dict):
            percentage = first_holder.get("percentage")
            logger.info(f"First holder percentage: {percentage} (type: {type(percentage).__name__})")
    
    # Try evaluating security with debug logging enabled
    try:
        is_secure, rejection_reason, security_data = sv._evaluate_security(security_info)
        logger.info(f"Evaluation result: secure={is_secure}, reason={rejection_reason}")
    except Exception as e:
        logger.error(f"Error in security evaluation: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_token())
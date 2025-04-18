#!/usr/bin/env python3
"""
Quick debug script to test pipeline components
"""
import os
import sys
import logging
import asyncio

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("quick_debug")

async def main():
    # Test dependencies
    try:
        # Import pipeline components
        logger.info("Importing pipeline components...")
        from enhanced_dexscreener_discovery import discover_tokens
        from token_filter import filter_tokens
        from security_verification import verify_batch_tokens
        from social_verification import verify_batch_social_signals
        
        logger.info("All imports successful")
        
        # Test token discovery
        logger.info("Testing token discovery...")
        tokens = await discover_tokens(max_tokens=5, max_age_hours=48)
        logger.info(f"Discovery success! Found {len(tokens)} tokens")
        
        # Test token filtering
        if tokens:
            logger.info("Testing token filtering...")
            filtered = filter_tokens(tokens)
            logger.info(f"Filtering success! {len(filtered)} tokens passed filter")
            
            # Test security verification
            if filtered:
                logger.info("Testing security verification...")
                token_addresses = [token["address"] for token in filtered[:3]]
                security_results = await verify_batch_tokens(token_addresses)
                logger.info(f"Security verification success! Results: {security_results}")
                
                # Test social verification
                logger.info("Testing social verification...")
                social_results = await verify_batch_social_signals(filtered[:3])
                logger.info(f"Social verification success! Results: {social_results}")
        
        logger.info("All tests completed successfully!")
        
    except ImportError as e:
        logger.error(f"Import error: {e}")
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)

if __name__ == "__main__":
    asyncio.run(main())
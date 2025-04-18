"""
Security Verification Test

This script tests the security verification module with known token addresses.
"""

import asyncio
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("security_test")

async def test_security_verification():
    """Test the security verification module"""
    from security_verification import verify_batch_tokens
    
    logger.info("Testing security verification module")
    logger.info("=" * 50)
    
    # Test token addresses (discovered in our quick test)
    test_tokens = [
        "BQX1cjcRHXmrqNtoFWwmE5bZj7RPneTmqXB979b2pump",  # Italianrot
        "FtUEW73K6vEYHfbkfpdBZfWpxgQar2HipGdbutEhpump",  # titcoin
        "UbESBaztbkxJRWxPcfDeK8Fft15igTbrv3sed1bsegM"   # GCATS
    ]
    
    # Run verification
    logger.info(f"Verifying {len(test_tokens)} tokens...")
    verification_results = await verify_batch_tokens(test_tokens)
    
    # Display results
    logger.info("\nVerification Results:")
    for address, result in verification_results.items():
        status = "PASSED" if result["passed"] else "REJECTED"
        reason = f" - {result['rejection_reason']}" if not result["passed"] else ""
        logger.info(f"{address}: {status}{reason}")
        logger.info(f"  Risk Level: {result['risk_level']}/5, Score: {result['risk_score']}/100")
        logger.info(f"  Honeypot: {result['is_honeypot']}, Liquidity Locked: {result['liquidity_locked']}")
        logger.info(f"  Issues Found: {result['issues_found']}")
    
    # Summarize
    passed_count = sum(1 for result in verification_results.values() if result["passed"])
    pass_rate = passed_count / len(test_tokens) * 100 if test_tokens else 0
    
    logger.info("\nSummary:")
    logger.info(f"Total tokens: {len(test_tokens)}")
    logger.info(f"Passed verification: {passed_count} ({pass_rate:.1f}%)")
    logger.info(f"Failed verification: {len(test_tokens) - passed_count} ({100 - pass_rate:.1f}%)")
    logger.info("=" * 50)

if __name__ == "__main__":
    asyncio.run(test_security_verification())
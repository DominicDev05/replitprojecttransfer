"""
Integrate Enhanced Security Verification

This script connects our enhanced security verification component to the main pipeline.
"""

import os
import asyncio
import logging
from typing import Dict, List, Any

from enhanced_security_verification import EnhancedSecurityVerifier

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("security_integration")

async def verify_token_batch(tokens: List[Dict]) -> List[Dict]:
    """
    Verify security for a batch of tokens.
    
    Args:
        tokens: List of token objects
        
    Returns:
        List of verified tokens with security data
    """
    verifier = EnhancedSecurityVerifier()
    
    try:
        logger.info(f"Verifying security for {len(tokens)} tokens")
        
        results = await verifier.bulk_verify_tokens(tokens)
        
        logger.info(f"Security verification completed for {len(results)} tokens")
        
        # Filter safe tokens
        safe_tokens = [t for t in results if t.get("is_safe", False)]
        
        logger.info(f"Found {len(safe_tokens)} safe tokens")
        
        return results
        
    except Exception as e:
        logger.error(f"Error in security verification: {e}")
        return []
        
    finally:
        await verifier.close()

def log_token_risk_factors(token_result: Dict) -> None:
    """
    Log token risk factors for analysis.
    
    Args:
        token_result: Token security verification result
    """
    token_name = f"{token_result.get('symbol', '')} ({token_result.get('name', '')})"
    risk_level = token_result.get('risk_level', 'unknown')
    risk_score = token_result.get('risk_score', 'N/A')
    
    logger.info(f"Token: {token_name}")
    logger.info(f"Risk Level: {risk_level.upper()}")
    logger.info(f"Risk Score: {risk_score}")
    
    # Log risk factors
    risk_factors = token_result.get('risk_factors', [])
    if risk_factors:
        logger.info(f"Risk Factors ({len(risk_factors)}):")
        for factor in risk_factors:
            logger.info(f"  - {factor.get('name', '')}: {factor.get('description', '')} ({factor.get('severity', '')})")
    else:
        logger.info("No risk factors detected")
        
    # Log holder analysis
    holder_analysis = token_result.get('holder_analysis', {})
    if holder_analysis:
        holder_risk = holder_analysis.get('risk_level', 'unknown')
        holder_reason = holder_analysis.get('reason', '')
        logger.info(f"Holder Analysis: {holder_risk.upper()} - {holder_reason}")
        
        top_holder = holder_analysis.get('top_holder_percentage', 0)
        top5 = holder_analysis.get('top5_percentage', 0)
        holders = holder_analysis.get('holder_count', 0)
        
        logger.info(f"  - Top Holder: {top_holder:.1f}%")
        logger.info(f"  - Top 5 Holders: {top5:.1f}%")
        logger.info(f"  - Holder Count: {holders}")
    
    logger.info("-" * 50)

async def test_integration():
    """Test security verification integration."""
    # Sample tokens (replace with actual tokens)
    test_tokens = [
        {
            "symbol": "TIME", 
            "name": "What if you could buy Time?", 
            "address": "FGS3T6FU4KKNYssZU4eLGZb5UemUabw79tNXNLCVv1bu",
            "market_cap": 501040.0
        },
        {
            "symbol": "IMT", 
            "name": "INTERNET MONEY THINGYS", 
            "address": "3EMheh5MPVWpAGDdXnGBgs6uaukKL29zv65uuXxspump",
            "market_cap": 185164.0
        }
    ]
    
    results = await verify_token_batch(test_tokens)
    
    for result in results:
        log_token_risk_factors(result)

if __name__ == "__main__":
    asyncio.run(test_integration())
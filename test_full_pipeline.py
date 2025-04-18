"""
Full Pipeline Quick Test

This script tests the full pipeline with a small set of pre-discovered tokens.
"""

import asyncio
import logging
import json
import time
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("pipeline_test")

# Sample tokens (found in previous runs)
SAMPLE_TOKENS = [
    {
        "symbol": "Italianrot",
        "address": "BQX1cjcRHXmrqNtoFWwmE5bZj7RPneTmqXB979b2pump",
        "age_hours": 12.0,
        "market_cap": 4111271.0,
        "volume_24h": 6044297.42,
        "liquidity": 326413.19
    },
    {
        "symbol": "titcoin",
        "address": "FtUEW73K6vEYHfbkfpdBZfWpxgQar2HipGdbutEhpump",
        "age_hours": 12.0,
        "market_cap": 14140798.0,
        "volume_24h": 2822710.15,
        "liquidity": 1055925.24
    },
    {
        "symbol": "GCATS",
        "address": "UbESBaztbkxJRWxPcfDeK8Fft15igTbrv3sed1bsegM",
        "age_hours": 12.0,
        "market_cap": 2194466.0,
        "volume_24h": 6194714.02,
        "liquidity": 198585.70
    }
]

async def run_pipeline_test():
    """Run a quick test of the full pipeline"""
    from token_filter import filter_tokens
    from security_verification import verify_batch_tokens
    
    logger.info("Starting full pipeline test with sample tokens")
    logger.info("=" * 50)
    
    # Stage 1: Token Discovery (using sample data)
    logger.info("Stage 1: Token Discovery (using sample data)")
    discovered_tokens = SAMPLE_TOKENS
    logger.info(f"Using {len(discovered_tokens)} sample tokens")
    
    # Print token details
    for i, token in enumerate(discovered_tokens):
        logger.info(f"  {i+1}. {token['symbol']} - {token['address']}")
        logger.info(f"     Age: {token['age_hours']} hours")
        logger.info(f"     Market Cap: ${token['market_cap']:.2f}")
        logger.info(f"     Volume 24h: ${token['volume_24h']:.2f}")
        logger.info(f"     Liquidity: ${token['liquidity']:.2f}")
    
    # Stage 2: Token Filtering
    logger.info("\nStage 2: Token Filtering")
    filtering_start = time.time()
    filtered_tokens = filter_tokens(discovered_tokens)
    filtering_time = time.time() - filtering_start
    
    # Calculate pass rate
    pass_rate = len(filtered_tokens) / len(discovered_tokens) * 100 if discovered_tokens else 0
    logger.info(f"Filtering completed in {filtering_time:.2f} seconds")
    logger.info(f"Passed {len(filtered_tokens)}/{len(discovered_tokens)} tokens ({pass_rate:.1f}%)")
    
    # Get filter stats
    from token_filter import get_filter_stats
    stats = get_filter_stats()
    logger.info("Rejection reasons:")
    for reason, count in sorted(stats["rejection_reasons"].items(), key=lambda x: x[1], reverse=True):
        if count > 0:
            logger.info(f"  - {reason}: {count}")
    
    # Print filtered tokens
    if filtered_tokens:
        logger.info("\nTokens that passed filtering:")
        for i, token in enumerate(filtered_tokens):
            logger.info(f"  {i+1}. {token['symbol']} - {token['address']}")
            logger.info(f"     Market Cap: ${token['market_cap']:.2f}")
            logger.info(f"     Volume 24h: ${token['volume_24h']:.2f}")
            logger.info(f"     Liquidity: ${token['liquidity']:.2f}")
    
    # Stage 3: Security Verification
    logger.info("\nStage 3: Security Verification")
    verified_tokens = []  # Define this variable with a default value
    
    if not filtered_tokens:
        logger.info("No tokens to verify (all were filtered out)")
    else:
        verification_start = time.time()
        token_addresses = [token["address"] for token in filtered_tokens]
        verification_results = await verify_batch_tokens(token_addresses)
        verification_time = time.time() - verification_start
        
        # Count verified tokens
        verified_tokens = []
        for token in filtered_tokens:
            address = token["address"]
            if address in verification_results and verification_results[address]["passed"]:
                token_with_security = token.copy()
                token_with_security["security"] = verification_results[address]
                verified_tokens.append(token_with_security)
        
        # Calculate security pass rate
        security_pass_rate = len(verified_tokens) / len(filtered_tokens) * 100 if filtered_tokens else 0
        logger.info(f"Security verification completed in {verification_time:.2f} seconds")
        logger.info(f"Passed {len(verified_tokens)}/{len(filtered_tokens)} tokens ({security_pass_rate:.1f}%)")
        
        # Print verified tokens
        if verified_tokens:
            logger.info("\nTokens that passed security verification:")
            for i, token in enumerate(verified_tokens):
                logger.info(f"  {i+1}. {token['symbol']} - {token['address']}")
                logger.info(f"     Market Cap: ${token['market_cap']:.2f}")
                logger.info(f"     Risk Level: {token['security']['risk_level']}/5")
                logger.info(f"     Risk Score: {token['security']['risk_score']}/100")
        
        # Print rejected tokens
        rejected_count = len(filtered_tokens) - len(verified_tokens)
        if rejected_count > 0:
            logger.info("\nTokens that failed security verification:")
            for token in filtered_tokens:
                address = token["address"]
                if address in verification_results and not verification_results[address]["passed"]:
                    logger.info(f"  {token['symbol']} - {address}")
                    logger.info(f"     Reason: {verification_results[address]['rejection_reason']}")
    
    # Stage 4: Signal Generation
    if verified_tokens:
        logger.info("\nStage 4: Signal Generation")
        from signal_generator import generate_signals
        
        signal_start = time.time()
        signals = generate_signals(verified_tokens)
        signal_time = time.time() - signal_start
        
        # Count buy signals
        buy_signals = sum(1 for signal in signals if signal["signal_type"] == "BUY")
        
        logger.info(f"Signal generation completed in {signal_time:.2f} seconds")
        logger.info(f"Generated {len(signals)} signals: {buy_signals} BUY, {len(signals) - buy_signals} SKIP")
        
        # Print buy signals
        if buy_signals > 0:
            logger.info("\nBUY signals generated:")
            for signal in signals:
                if signal["signal_type"] == "BUY":
                    logger.info(f"  {signal['token_symbol']} - {signal['token_address']}")
                    logger.info(f"     Confidence Score: {signal['confidence_score']}%")
                    logger.info(f"     Market Cap: ${signal['market_cap']:.2f}")
                    logger.info(f"     Risk Level: {signal['risk_level']}/5")
                    logger.info(f"     Reasoning: {signal['reasoning']}")
    else:
        logger.info("\nStage 4: Signal Generation")
        logger.info("No tokens to generate signals for (all were filtered out or failed security)")
    
    logger.info("\nTest completed")
    logger.info("=" * 50)
    
    return {
        "discovered": len(discovered_tokens),
        "filtered": len(filtered_tokens),
        "verified": len(verified_tokens),
        "buy_signals": buy_signals if 'buy_signals' in locals() else 0
    }

if __name__ == "__main__":
    asyncio.run(run_pipeline_test())
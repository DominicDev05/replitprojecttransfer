#!/usr/bin/env python3
"""
Debug Real Pipeline Data Flow

This script runs each stage of the pipeline with a small number of tokens
and shows the detailed output to prove real data is flowing through all stages.
"""

import asyncio
import json
import logging
import sys
import os
import time
from typing import Dict, List, Any
from datetime import datetime

# Configure very verbose logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('debug_pipeline.log')
    ]
)

logger = logging.getLogger("debug_pipeline")

# Import pipeline components
try:
    from enhanced_dexscreener_discovery import discover_tokens
    from token_filter import filter_tokens
    from security_verification import verify_tokens_security
    from social_verification import verify_tokens_social  
    from signal_generator import generate_signals
    logger.info("Successfully imported all pipeline components")
except ImportError as e:
    logger.error(f"Error importing pipeline components: {str(e)}")
    sys.exit(1)

async def run_discovery_with_real_data():
    """Run token discovery with real data"""
    logger.info("=" * 80)
    logger.info("STAGE 1: Running token discovery with REAL data")
    logger.info("=" * 80)
    
    start_time = time.time()
    discovered_tokens = await discover_tokens(max_tokens=10, max_age_hours=48)
    elapsed = time.time() - start_time
    
    logger.info(f"Discovery stage completed in {elapsed:.2f}s")
    logger.info(f"Discovered {len(discovered_tokens)} tokens")
    
    # Print details of the first 3 discovered tokens
    for i, token in enumerate(discovered_tokens[:3]):
        logger.info(f"Token {i+1}:")
        for key, value in token.items():
            logger.info(f"  - {key}: {value}")
    
    # Save the discovered tokens to a file for inspection
    with open("debug_discovered_tokens.json", "w") as f:
        json.dump(discovered_tokens, f, indent=2)
    
    logger.info("Saved discovered tokens to debug_discovered_tokens.json")
    return discovered_tokens

def run_filtering_with_real_data(discovered_tokens):
    """Run token filtering with real data"""
    logger.info("=" * 80)
    logger.info("STAGE 2: Running token filtering with REAL data")
    logger.info("=" * 80)
    
    start_time = time.time()
    
    filtered_tokens = filter_tokens(
        discovered_tokens,
        min_market_cap=50000,   # $50K
        max_market_cap=500000,  # $500K
        min_volume=5000,        # $5K
        min_liquidity=25000,    # $25K
        max_age_hours=48        # 48 hours
    )
    
    elapsed = time.time() - start_time
    
    logger.info(f"Filtering stage completed in {elapsed:.2f}s")
    logger.info(f"Filtered {len(filtered_tokens)} tokens out of {len(discovered_tokens)}")
    
    # Print details of filtering decisions
    logger.info("Filtering decisions for first few tokens:")
    for i, token in enumerate(discovered_tokens[:5]):
        if token.get("filter_status") == "passed":
            status = "PASSED"
        else:
            status = f"REJECTED: {token.get('rejection_reason', 'unknown')}"
        
        logger.info(f"Token {token.get('symbol', 'Unknown')}: {status}")
        logger.info(f"  Market Cap: ${token.get('market_cap', 0):,}")
        logger.info(f"  Volume: ${token.get('volume_24h', 0):,}")
        logger.info(f"  Liquidity: ${token.get('liquidity', 0):,}")
        logger.info(f"  Age: {token.get('age_hours', 'Unknown')} hours")
    
    # Save the filtered tokens to a file for inspection
    with open("debug_filtered_tokens.json", "w") as f:
        json.dump(filtered_tokens, f, indent=2)
    
    logger.info("Saved filtered tokens to debug_filtered_tokens.json")
    return filtered_tokens

async def run_security_with_real_data(filtered_tokens):
    """Run security verification with real data"""
    logger.info("=" * 80)
    logger.info("STAGE 3: Running security verification with REAL data")
    logger.info("=" * 80)
    
    start_time = time.time()
    security_tokens = await verify_tokens_security(filtered_tokens)
    elapsed = time.time() - start_time
    
    logger.info(f"Security verification stage completed in {elapsed:.2f}s")
    logger.info(f"Verified {len(security_tokens)} tokens out of {len(filtered_tokens)}")
    
    # Print details of security verification results
    logger.info("Security verification results for tokens:")
    for i, token in enumerate(filtered_tokens[:5]):
        logger.info(f"Token {token.get('symbol', 'Unknown')}:")
        logger.info(f"  Status: {token.get('security_status', 'Unknown')}")
        if token.get('security_status') == 'rejected':
            logger.info(f"  Rejection reason: {token.get('security_reason', 'Unknown')}")
        logger.info(f"  Security score: {token.get('security_score', 0)}")
        logger.info(f"  Contract verified: {token.get('security_details', {}).get('contract_verified', False)}")
        logger.info(f"  Liquidity locked: {token.get('security_details', {}).get('liquidity_locked', False)}")
        logger.info(f"  Lock percentage: {token.get('security_details', {}).get('lock_percentage', 0)}%")
    
    # Save the security verified tokens to a file for inspection
    with open("debug_security_tokens.json", "w") as f:
        json.dump(security_tokens, f, indent=2)
    
    logger.info("Saved security verified tokens to debug_security_tokens.json")
    return security_tokens

async def run_social_with_real_data(security_tokens):
    """Run social verification with real data"""
    logger.info("=" * 80)
    logger.info("STAGE 4: Running social verification with REAL data")
    logger.info("=" * 80)
    
    start_time = time.time()
    social_tokens = await verify_tokens_social(security_tokens)
    elapsed = time.time() - start_time
    
    logger.info(f"Social verification stage completed in {elapsed:.2f}s")
    logger.info(f"Socially verified {len(social_tokens)} tokens out of {len(security_tokens)}")
    
    # Print details of social verification results
    logger.info("Social verification results for tokens:")
    for i, token in enumerate(security_tokens[:5]):
        logger.info(f"Token {token.get('symbol', 'Unknown')}:")
        logger.info(f"  Status: {token.get('social_status', 'Unknown')}")
        if token.get('social_status') == 'rejected':
            logger.info(f"  Rejection reason: {token.get('social_reason', 'Unknown')}")
        logger.info(f"  Social score: {token.get('social_details', {}).get('social_score', 0)}")
        logger.info(f"  Twitter metrics:")
        twitter = token.get('social_details', {}).get('twitter', {})
        logger.info(f"    Tweet count: {twitter.get('tweet_count_24h', 0)}")
        logger.info(f"    Viral coefficient: {twitter.get('viral_coefficient', 0)}")
        logger.info(f"  Telegram metrics:")
        telegram = token.get('social_details', {}).get('telegram', {})
        logger.info(f"    Has channel: {telegram.get('has_official_channel', False)}")
        logger.info(f"    Members: {telegram.get('channel_members', 0)}")
        logger.info(f"    Active members: {telegram.get('active_members', 0)}")
    
    # Save the socially verified tokens to a file for inspection
    with open("debug_social_tokens.json", "w") as f:
        json.dump(social_tokens, f, indent=2)
    
    logger.info("Saved socially verified tokens to debug_social_tokens.json")
    return social_tokens

def run_signals_with_real_data(social_tokens):
    """Run signal generation with real data"""
    logger.info("=" * 80)
    logger.info("STAGE 5: Running signal generation with REAL data")
    logger.info("=" * 80)
    
    start_time = time.time()
    signals = generate_signals(social_tokens)
    elapsed = time.time() - start_time
    
    logger.info(f"Signal generation stage completed in {elapsed:.2f}s")
    logger.info(f"Generated {len(signals)} signals out of {len(social_tokens)} socially verified tokens")
    
    # Print details of generated signals
    logger.info("Generated signals:")
    for i, signal in enumerate(signals):
        logger.info(f"Signal {i+1}:")
        logger.info(f"  Type: {signal.get('signal_type', 'Unknown')}")
        logger.info(f"  Token: {signal.get('token_symbol', 'Unknown')}")
        logger.info(f"  Confidence: {signal.get('confidence', 0)}%")
        logger.info(f"  Market Cap: ${signal.get('market_cap', 0):,}")
        logger.info(f"  Price: ${signal.get('current_price', 0)}")
        logger.info(f"  Reason: {signal.get('reason', 'Unknown')}")
    
    # Save the generated signals to a file for inspection
    with open("debug_signals.json", "w") as f:
        json.dump(signals, f, indent=2)
    
    logger.info("Saved signals to debug_signals.json")
    return signals

async def main():
    """Run the debug pipeline with real data"""
    logger.info("Starting debug pipeline with REAL data")
    
    # Record start time
    start_time = time.time()
    
    # Stage 1: Token Discovery
    discovered_tokens = await run_discovery_with_real_data()
    
    # Stage 2: Token Filtering
    filtered_tokens = run_filtering_with_real_data(discovered_tokens)
    
    # Exit early if no tokens passed filtering
    if not filtered_tokens:
        logger.warning("No tokens passed filtering, ending debug pipeline early")
        return
    
    # Stage 3: Security Verification
    security_tokens = await run_security_with_real_data(filtered_tokens)
    
    # Exit early if no tokens passed security verification
    if not security_tokens:
        logger.warning("No tokens passed security verification, ending debug pipeline early")
        return
    
    # Stage 4: Social Verification
    social_tokens = await run_social_with_real_data(security_tokens)
    
    # Exit early if no tokens passed social verification
    if not social_tokens:
        logger.warning("No tokens passed social verification, ending debug pipeline early")
        return
    
    # Stage 5: Signal Generation
    signals = run_signals_with_real_data(social_tokens)
    
    # Calculate total elapsed time
    total_elapsed = time.time() - start_time
    
    # Generate detailed summary
    summary = f"""
=======================================
DEBUG PIPELINE SUMMARY WITH REAL DATA
=======================================
Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Pipeline Flow (tokens flowing through each stage):
- Discovered:        {len(discovered_tokens)}
- After filtering:   {len(filtered_tokens)}
- Security verified: {len(security_tokens)}
- Social verified:   {len(social_tokens)}
- Signals generated: {len(signals)}

Conversion rates:
- Discovery → Filtering:    {len(filtered_tokens) / max(1, len(discovered_tokens)) * 100:.1f}%
- Filtering → Security:     {len(security_tokens) / max(1, len(filtered_tokens)) * 100:.1f}%
- Security → Social:        {len(social_tokens) / max(1, len(security_tokens)) * 100:.1f}%
- Social → Signals:         {len(signals) / max(1, len(social_tokens)) * 100:.1f}%
- Overall (Discovery→Signals): {len(signals) / max(1, len(discovered_tokens)) * 100:.1f}%

Total pipeline time: {total_elapsed:.2f} seconds

Results are stored in:
- debug_discovered_tokens.json
- debug_filtered_tokens.json  
- debug_security_tokens.json
- debug_social_tokens.json
- debug_signals.json
"""
    
    logger.info(summary)
    
    # Save the summary to a file
    with open("debug_pipeline_summary.txt", "w") as f:
        f.write(summary)
    
    logger.info("Debug pipeline completed successfully")

if __name__ == "__main__":
    try:
        # Install the python-dotenv package if not already installed
        import importlib.util
        if importlib.util.find_spec("dotenv") is None:
            import subprocess
            subprocess.check_call([sys.executable, "-m", "pip", "install", "python-dotenv"])
        
        # Load environment variables before running the pipeline
        import dotenv
        dotenv.load_dotenv()
        
        # Run the debug pipeline
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Debug pipeline interrupted by user")
    except Exception as e:
        logger.error(f"Error in debug pipeline: {str(e)}", exc_info=True)
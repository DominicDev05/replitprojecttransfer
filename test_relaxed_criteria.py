#!/usr/bin/env python3
import asyncio
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger('relaxed_criteria_test')

async def test_with_extremely_relaxed_criteria():
    """Test with extremely relaxed criteria to see if any tokens can be found."""
    from optimized_dex_discovery import OptimizedDexDiscovery
    
    logger.info("Testing with extremely relaxed criteria...")
    
    # Initialize the optimized DEX discovery client
    dex_discovery = OptimizedDexDiscovery()
    
    try:
        # Try to find tokens with completely relaxed criteria
        logger.info("Searching for ANY tokens with extremely relaxed criteria...")
        
        # Almost no filtering at all
        tokens = await dex_discovery.find_new_tokens_with_criteria(
            max_age_hours=240,      # 10 days
            min_market_cap=1,       # $1
            max_market_cap=1000000000000,  # $1T
            min_volume_5m=0.01,     # 1 cent
        )
        
        logger.info(f"Found {len(tokens)} tokens with extremely relaxed criteria")
        
        if tokens:
            logger.info("Sample token data:")
            for i, token in enumerate(tokens[:5]):
                logger.info(f"Token {i+1}:")
                logger.info(f"  Name: {token.get('name')}")
                logger.info(f"  Symbol: {token.get('symbol')}")
                logger.info(f"  Address: {token.get('address')}")
                logger.info(f"  Market Cap: {token.get('market_cap')}")
                logger.info(f"  Volume (5m): {token.get('volume_5m')}")
                logger.info(f"  Age (hours): {token.get('age_hours')}")
                
                # Calculate if it would pass our current criteria
                would_pass = (
                    40000 <= token.get('market_cap', 0) <= 15000000 and
                    token.get('volume_5m', 0) >= 5000 and
                    token.get('age_hours', 999) <= 72
                )
                
                logger.info(f"  Would pass current criteria: {would_pass}")
                
                if not would_pass:
                    reasons = []
                    if token.get('market_cap', 0) < 40000:
                        reasons.append(f"Market cap too low: {token.get('market_cap')} < 40,000")
                    elif token.get('market_cap', 0) > 15000000:
                        reasons.append(f"Market cap too high: {token.get('market_cap')} > 15,000,000")
                    
                    if token.get('volume_5m', 0) < 5000:
                        reasons.append(f"Volume too low: {token.get('volume_5m')} < 5,000")
                    
                    if token.get('age_hours', 999) > 72:
                        reasons.append(f"Too old: {token.get('age_hours')} > 72 hours")
                    
                    logger.info(f"  Failure reasons: {' AND '.join(reasons)}")
        else:
            logger.warning("No tokens found even with extremely relaxed criteria - possible API issue")
        
        # Now, check raw pairs from a DEX to see if any tokens exist at all
        logger.info("\nChecking raw DEX pairs to confirm data availability...")
        raw_pairs = await dex_discovery._fetch_pairs_from_dex("raydium")
        
        if raw_pairs:
            logger.info(f"Found {len(raw_pairs)} raw pairs from raydium")
            # Check first 3 pairs
            for i, pair in enumerate(raw_pairs[:3]):
                token_name = pair.get('baseToken', {}).get('name')
                token_symbol = pair.get('baseToken', {}).get('symbol')
                timestamp = pair.get('pairCreatedAt')
                market_cap = pair.get('fdv')
                volume_5m = pair.get('volume', {}).get('m5')
                
                logger.info(f"Raw pair {i+1}:")
                logger.info(f"  Token: {token_name} ({token_symbol})")
                logger.info(f"  Market Cap: {market_cap}")
                logger.info(f"  Volume (5m): {volume_5m}")
                
                if timestamp:
                    try:
                        created_at = datetime.fromtimestamp(timestamp / 1000)
                        age_hours = (datetime.now() - created_at).total_seconds() / 3600
                        logger.info(f"  Age: {age_hours:.2f} hours ({created_at})")
                    except Exception as e:
                        logger.error(f"  Error calculating age: {e}")
                else:
                    logger.warning("  No creation timestamp!")
        else:
            logger.warning("No raw pairs found from raydium - possible API issue")
            
    except Exception as e:
        logger.error(f"Error testing with relaxed criteria: {e}")
    finally:
        await dex_discovery.close()

async def main():
    logger.info("Starting relaxed criteria test...")
    await test_with_extremely_relaxed_criteria()
    logger.info("Test complete")

if __name__ == "__main__":
    asyncio.run(main())
# DexScreener-Only Memecoin Discovery System

## Overview

This redesigned discovery system focuses exclusively on DexScreener for high-quality memecoin discovery, completely removing the inefficient Jupiter integration. DexScreener provides superior filtering capabilities by:

1. **Age** - DexScreener includes creation timestamps, making age filtering possible
2. **Market Cap** - Available directly from DexScreener's API
3. **Liquidity** - Available directly from DexScreener's API
4. **Volume** - Available directly from DexScreener's API 

## Why We Removed Jupiter

Jupiter's token list was causing information overload without providing quality data:
- 8,712 total tokens, most of which had no useful metadata
- No creation timestamps, making age filtering impossible
- No market cap data, making market cap filtering impossible
- No reliable liquidity data, making liquidity filtering impossible

By focusing exclusively on DexScreener, we get higher quality tokens that can be properly filtered according to our memecoin criteria.

## New System Components

1. **Robust DexScreener Client (`robust_dexscreener.py`)**
   - Self-healing client that overcomes Cloudflare protection
   - Multiple fallback endpoints
   - Advanced retry mechanisms
   - Browser signature rotation to avoid blocks

2. **Enhanced Token Discovery (`enhanced_token_discovery.py`)**
   - Prioritizes tokens by age, market cap, and liquidity
   - Implements smart token scoring based on multiple factors
   - No more inefficient loading of entire Jupiter token list

3. **API Health Fix System (`api_health_fix.py`)**
   - Ensures that the API health monitoring system properly handles DexScreener
   - Continuously monitors and fixes API issues
   - Integrates with the DexScreener fixer

4. **DexScreener Force Worker (`dex_force_work.py`)**
   - Ensures DexScreener API stays operational
   - Implements aggressive Cloudflare bypass techniques
   - Rotates between multiple endpoints to ensure uptime

## Running the System

Simply execute the main launch script:

```bash
chmod +x start_discovery_pipeline.sh
./start_discovery_pipeline.sh
```

This will:
1. Fix the API health monitoring system
2. Start a continuous health check in the background
3. Force DexScreener to work
4. Start the DexScreener-focused discovery pipeline

## Benefits

1. **Efficiency** - No more processing thousands of irrelevant tokens
2. **Quality** - Better filtering by age, market cap, and liquidity
3. **Reliability** - Self-healing system ensures DexScreener stays operational
4. **Focus** - More targeted memecoin discovery with higher quality results

## Additional Information

This system includes tokens that match memecoin criteria:
- Age: Less than 48 hours old
- Market Cap: Between $10K and $10M
- Liquidity: Minimum of $5K
- Keywords: Match memecoin-related terms (pepe, doge, shib, cat, dog, etc.)

Discovered tokens are scored based on:
- Keyword relevance
- Age (newer is better)
- Market cap (closer to target is better)
- Liquidity (higher is better)
- Symbol quality (short, all caps symbols preferred)

Result: A focused discovery system that delivers high-quality memecoin candidates.
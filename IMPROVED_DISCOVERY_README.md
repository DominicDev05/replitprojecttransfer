# Enhanced Token Discovery System

This document explains the improvements made to the token discovery system to better discover new tokens matching our criteria.

## Key Improvements

1. **Smart Keyword Rotation**
   - Trending keywords are checked more frequently (up to every hour)
   - Regular keywords are checked every 12 hours
   - Baseline keywords are checked every 48 hours
   - System tracks which keywords produce the best results and prioritizes them

2. **Rate Limit Aware Discovery**
   - Respects API rate limits to avoid 429 errors
   - Implements exponential backoff when limits are hit
   - Staggers requests to avoid overwhelming APIs
   - Tracks success/failure rates for each endpoint

3. **Relaxed Discovery Criteria**
   - Market cap minimum reduced from $40K to $20K
   - 5-minute volume minimum reduced from $2K to $500
   - Maximum age increased from 72 to 96 hours
   - Helps discover more promising tokens earlier

4. **Duplicate Token Prevention**
   - Tracks all discovered tokens to avoid processing the same token multiple times
   - Properly identifies truly new tokens (discovered in the last 24 hours)
   - Maintains statistics on discovery rates and token freshness

5. **Trending Keyword Generation**
   - Automatically generates new keywords matching current trends
   - Analyzes successful tokens to identify narrative patterns
   - Rotates in new trending keywords as they emerge

## Components

### Better Token Discovery
Implements smart keyword rotation and tracking to better identify truly new tokens.

### Rate-Limited Discovery
Ensures we respect API rate limits while discovering tokens, implementing proper backoff strategies.

### Advanced Discovery Connector
Combines multiple discovery strategies into a unified system that can be easily integrated with the main pipeline.

## Usage

The advanced discovery connector can be used to discover new tokens:

```python
import asyncio
from advanced_token_discovery_connector import discover_tokens, get_discovery_summary

async def find_new_tokens():
    # Discover new tokens
    tokens = await discover_tokens()
    
    # Get discovery summary
    summary = await get_discovery_summary()
    
    return tokens, summary

# Run the discovery process
tokens, summary = asyncio.run(find_new_tokens())
```

## Integration with Pipeline

The discovery system outputs discovered tokens to a JSON file in the following location:
- `data/advanced_discovery/discovered_tokens.json`

This file can be read by the main pipeline to process newly discovered tokens for security and social verification.
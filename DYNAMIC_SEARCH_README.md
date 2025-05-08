# Dynamic Search Term Generator

## Overview

The Dynamic Search Term Generator is a significant enhancement to our Solana memecoin discovery system. This feature automatically analyzes trending tokens and market narratives to generate relevant search terms, refreshing every 12 hours to stay current with rapidly changing memecoin themes.

## How It Works

1. **Data Collection**: The system pulls data from multiple sources:
   - BirdEye's hot pairs API endpoint
   - DexScreener's trending pairs for Solana
   - Historical discovery data (when available)

2. **Keyword Extraction**: For each trending token, the system:
   - Extracts word components from token names and symbols
   - Removes common words and non-alphanumeric characters
   - Identifies unique keywords that might represent current narratives

3. **Term Prioritization**: Keywords are ranked based on:
   - Frequency of appearance in trending tokens
   - Recent popularity growth
   - Presence in successful tokens
   - Novelty compared to previous terms

4. **Refresh Cycle**: Terms are refreshed every 12 hours to:
   - Capture emerging narratives
   - Drop outdated terms
   - Maintain a diverse set of search parameters

5. **Failover System**: If dynamic generation fails:
   - System falls back to a set of static search terms
   - Logs the failure and continues operation
   - Attempts regeneration at the next cycle

## Benefits

- **Improved Discovery Rate**: By targeting currently trending token themes, we capture new tokens earlier in their lifecycle
- **Reduced Noise**: Focus on current narratives reduces false positives from outdated memes
- **Adaptability**: System automatically adjusts to market shifts without manual intervention
- **Resilience**: Fallback mechanisms ensure continuous operation even if trend analysis fails

## Usage

The Dynamic Search Term Generator is integrated with both the DexScreener discovery module and the Enhanced Resilient Discovery system. It provides up to 50 relevant search terms that are used in parallel token discovery processes.

## Testing

You can manually test the dynamic search functionality with:

```
python test_dynamic_search.py
```

This will generate a `dynamic_search_results.json` file with the current set of search terms.

## Performance Metrics

We expect to see the following improvements with this feature:
- 30-50% increase in discovery of relevant new tokens
- Faster discovery (average 1-2 hours earlier in token lifecycle)
- Reduced processing of irrelevant tokens, improving system efficiency
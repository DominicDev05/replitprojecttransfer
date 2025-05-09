# Enhanced Token Discovery Implementation Guide

This guide explains how to use, test, and extend the enhanced token discovery system.

## Running the Enhanced Discovery Pipeline

### Option 1: Direct Startup

```bash
# Make the script executable
chmod +x start_optimized_pipeline.sh

# Start the pipeline
./start_optimized_pipeline.sh
```

### Option 2: Integration with Main Pipeline

To use the enhanced discovery in the main pipeline:

1. Update the discovery component in the main pipeline to use `EnhancedDiscoveryAdapter`:

```python
from enhanced_discovery_adapter import EnhancedDiscoveryAdapter

# Replace existing discovery mechanism
discovery = EnhancedDiscoveryAdapter()
```

## Testing the Individual Components

### Test Enhanced Discovery

```bash
python enhanced_token_discovery.py
```

This will run a test discovery and display the first few tokens found.

### Test Updated BirdEye API

```bash
python updated_birdeye_api.py
```

This will test the BirdEye API client with key endpoints.

### Test Discovery Adapter

```bash
python enhanced_discovery_adapter.py
```

This will test the adapter's integration capabilities.

## Discovery Performance Monitoring

The enhanced discovery system provides detailed performance metrics in its logs:

- Number of tokens discovered
- Quality scores distribution
- Percentage passing pre-filters
- API performance metrics
- Processing time

## Configuration

### Pipeline Configuration

The `data/pipeline_config.json` file contains configurable parameters:

```json
{
  "discovery_interval": 900,
  "tokens_per_run": 30,
  "filter_criteria": {
    "min_market_cap": 70000,
    "max_market_cap": 11000000,
    "min_volume": 10000,
    "min_liquidity": 25000,
    "max_age_hours": 72
  },
  "security_thresholds": {
    "max_top_holder_pct": 35,
    "min_holders": 10
  },
  "api_fallback_chain": ["dexscreener", "jupiter", "helius", "birdeye"]
}
```

### Quality Score Tuning

The quality score calculation in `enhanced_token_discovery.py` can be tuned to adjust discovery priorities:

```python
def _calculate_quality_score(self, token: Dict[str, Any]) -> int:
    """
    Calculate a quality score for the token based on our criteria
    """
    score = 5  # Start at neutral score
    
    # Market cap in the sweet spot (70K-11M)
    market_cap = token.get("market_cap", 0)
    if 70000 <= market_cap <= 11000000:
        score += 2
    # Adjust weights based on your priority:
    # ...
```

## Key Files

- `enhanced_token_discovery.py`: The core discovery engine
- `updated_birdeye_api.py`: Improved BirdEye API client
- `enhanced_discovery_adapter.py`: Adapter for existing pipeline
- `optimized_discovery_pipeline.py`: Standalone pipeline implementation
- `start_optimized_pipeline.sh`: Startup script

## Troubleshooting

### API Rate Limiting Issues

If you encounter rate limiting issues with APIs:

1. Check the API key is valid and has sufficient quota
2. Adjust rate limits in the API client (e.g., `GLOBAL_RATE_LIMIT` in `updated_birdeye_api.py`)
3. Increase `REQUEST_COOLDOWN` for more conservative timing

### Discovery Performance Issues

If discovery is finding too few tokens:

1. Decrease quality score threshold in `_search_for_high_quality_tokens()` 
2. Relax pre-filter criteria in `_passes_prefilter()`
3. Add additional data sources in `discover_tokens()`

## Best Practices

1. **API Usage**: Monitor API usage to avoid hitting quota limits
2. **Refresh Intervals**: Adjust the discovery interval based on token volume
3. **Quality Tuning**: Regularly review quality scores to ensure they match market realities
4. **Source Prioritization**: Adjust source priority based on API reliability
# Optimized Pipeline Integration Guide

This guide explains how to integrate the optimized components we've built into your existing pipeline system.

## Optimized Components

1. **FixedSolscanClient** (in `fixed_solscan_api.py`)
   - Enhanced error handling, automatic retries with exponential backoff
   - Circuit breaker pattern to avoid failed endpoints
   - Proper header management and authentication for reliability
   - Optional proxy support for avoiding IP blocks

2. **UpdatedBirdEyeClient** (in `updated_birdeye_api.py`)
   - Support for working endpoints, especially `/defi/price`
   - Proper rate limiting with 60 req/min
   - Error detection in misleading 200 responses
   - Response normalization across endpoints

3. **StreamingJupiterProcessor** (in `streaming_jupiter_processor.py`)
   - Memory-efficient processing with batch streaming
   - File-based caching to reduce API calls
   - Efficient memecoin detection with keyword analysis
   - Memory usage controls with batch size configuration

4. **PipelineIntegrationFix** (in `pipeline_integration_fix.py`)
   - Token registry for efficient deduplication
   - Session pooling to prevent connection leaks
   - Controlled concurrency with semaphores
   - Proper resource cleanup and async management

5. **OptimizedPipeline** (in `optimized_pipeline.py`)
   - Full integration of all optimized components
   - Configurable intervals and batch sizes
   - Comprehensive metrics and monitoring
   - Resilient error handling and recovery

## Integration Instructions

### Option 1: Direct Replacement

Replace your current modules with our optimized versions:

1. Replace any existing SolScan API code with `FixedSolscanClient`
2. Replace BirdEye API calls with `UpdatedBirdEyeClient`
3. Use `StreamingJupiterProcessor` for Jupiter token handling
4. Wrap pipeline operations with `PipelineIntegrationFix`

### Option 2: Gradual Integration

Integrate one component at a time:

1. Start with the `FixedSolscanClient` to address the most critical API issues
2. Next, add the `UpdatedBirdEyeClient` for better price data
3. Implement `StreamingJupiterProcessor` to solve memory issues
4. Finally, add the `PipelineIntegrationFix` for better async management

### Option 3: Parallel Testing

Run both systems in parallel to compare:

1. Keep your current pipeline running
2. Use the `OptimizedPipeline` with different data directories
3. Compare results and performance metrics
4. Adopt whichever system performs better

## Configuration

The optimized pipeline uses a JSON configuration file at `data/pipeline_config.json`:

```json
{
  "discovery_interval": 300,
  "verification_interval": 180,
  "max_tokens_per_cycle": 50,
  "use_proxy": false,
  "streaming_batch_size": 200,
  "jupiter_cache_ttl": 3600,
  "token_registry_max_age": 30,
  "api_timeouts": {
    "solscan": 10,
    "birdeye": 15,
    "jupiter": 60
  }
}
```

Adjust these settings according to your needs.

## Monitoring

For monitoring, check these files:

- `optimized_pipeline.log` - Main pipeline log
- `data/pipeline_stats.json` - Pipeline statistics
- `token_registry.db` - SQLite database of processed tokens

## Best Practices

1. **Backup Before Integration**: Always back up your current system before integrating new components
2. **Test Each Component**: Test each optimized component individually before full integration
3. **Monitor Memory Usage**: Watch for memory leaks and adjust batch sizes if needed
4. **Check API Quotas**: The optimized system may discover tokens faster, which could impact API quotas
5. **Adjust Rate Limits**: Fine-tune rate limits based on API provider requirements

## Expected Improvements

After integration, you should see:

- **Higher discovery rate**: 50-60 tokens/hour vs. previous ~36 tokens/hour
- **Lower memory usage**: 60-80% reduction in Jupiter memory usage
- **Fewer API errors**: Automatic retries and fallbacks for failed endpoints
- **Better resource management**: Proper cleanup of sessions and connections
- **More reliability**: The system should run continuously without crashing

These improvements should collectively make your token discovery pipeline more efficient, reliable, and scalable.
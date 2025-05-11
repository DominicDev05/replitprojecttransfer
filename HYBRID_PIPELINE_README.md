# Hybrid Token Pipeline

## Overview

The Hybrid Token Pipeline is an optimized architecture that combines batch processing with token prioritization and backpressure mechanisms. It aims to increase efficiency, improve token discovery rates, and ensure balanced resource usage across all pipeline stages.

## Key Features

1. **Priority-Based Token Processing**
   - Tokens are assigned priority scores based on factors like age, market cap, and liquidity
   - Higher priority tokens are processed first in each stage
   - Tokens already in-process maintain highest priority to ensure they complete the pipeline

2. **Backpressure Mechanisms**
   - Each pipeline stage monitors downstream queue sizes
   - Processing is automatically throttled when downstream stages are nearing capacity
   - Prevents overwhelming slower verification stages with too many tokens

3. **API Rate Limiting**
   - Tracks API calls per minute for each external service
   - Automatically reduces processing rate when approaching API limits
   - Ensures sustainable API usage and prevents rate limit errors

4. **Health-Based Adaptive Processing**
   - Monitors health status of all external APIs
   - Dynamically adjusts processing rates based on API health
   - Gracefully handles degraded API performance

5. **Optimized Queue Management**
   - Each pipeline stage has its own prioritized queue
   - Queue size limits prevent memory issues
   - Ensures continuous flow of tokens through all stages

## Performance Improvements

The hybrid pipeline is expected to deliver significant improvements over the previous approach:

1. **Higher Discovery Rate**: From ~16 to 40+ tokens per hour by using multiple data sources and parallel processing.

2. **Better Token Quality**: Prioritization ensures the most promising tokens get processed first.

3. **Reduced API Failures**: Adaptive throttling and health monitoring prevent overwhelming APIs.

4. **More Efficient Resource Usage**: Backpressure prevents any single stage from consuming too many resources.

5. **Continuous Operation**: Balanced processing ensures the pipeline runs smoothly without bottlenecks.

## Architecture

The hybrid pipeline consists of four main stages:

1. **Discovery Stage**
   - Discovers tokens from multiple sources (DexScreener, Helius)
   - Combines and deduplicates tokens
   - Assigns initial priority scores
   - Respects filter queue capacity

2. **Filtering Stage**
   - Processes tokens in priority order
   - Applies token filtering criteria
   - Respects security queue capacity
   - Dynamically adjusts processing rate

3. **Security Verification Stage**
   - Processes tokens in priority order
   - Verifies token security metrics
   - Respects social queue capacity
   - Monitors API health and rate limits

4. **Social Verification Stage**
   - Processes tokens in priority order
   - Verifies token social metrics
   - Completes token processing
   - Outputs fully verified tokens

## Usage

### Starting the Pipeline

```bash
# Start the hybrid pipeline
python start_hybrid_pipeline.py
```

### Testing and Monitoring

```bash
# Run tests and monitoring
python test_hybrid_pipeline.py
```

### Configuration

The hybrid pipeline is configured with sensible defaults but can be modified:

- `CYCLE_INTERVAL`: How often to run discovery cycles (default: 600 seconds/10 minutes)
- `MAX_*_PARALLEL`: Maximum parallel processing for each stage
- `MAX_*_QUEUE_SIZE`: Maximum queue size for each stage
- `API_RATE_LIMITS`: Rate limits for each API (calls per minute)

## Queue Management

The pipeline implements a sophisticated queue management system:

1. **Prioritized Queues**: Higher priority tokens move to the front of each queue.
2. **In-Process Tracking**: Tokens already in process maintain highest priority.
3. **Queue Size Limits**: Each queue has a maximum size to prevent memory issues.
4. **Backpressure**: Upstream stages slow down when downstream queues near capacity.

## Implementation Notes

1. The hybrid approach balances continuous processing with controlled batch cycles.
2. New discovery cycles only start when all previous tokens have been processed.
3. API health status influences processing rates across all stages.
4. Pipeline statistics are regularly saved for monitoring and analysis.
5. Each stage has independent error handling to prevent cascading failures.

## Maintenance and Monitoring

Monitor the hybrid pipeline using:

1. Log files: `hybrid_pipeline.log` contains detailed operation logs
2. Stats file: `data/pipeline_stats.json` contains up-to-date statistics
3. Test reports: `hybrid_pipeline_report.json` contains test results
4. Queue size monitoring: Track size of each stage's queue over time
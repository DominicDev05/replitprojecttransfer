# Solana Memecoin Discovery System

A robust, reliable Solana blockchain token discovery platform with multi-source integration and advanced error handling.

## System Overview

The Solana Memecoin Discovery System autonomously discovers, analyzes, and generates trading signals for new memecoin tokens on the Solana blockchain. The system employs a hybrid multi-source architecture with intelligent error recovery to ensure reliable operation even when primary data sources experience issues.

## Key Features

- **Hybrid Multi-Source Integration**: Combines data from DexScreener, BirdEye, and Helius APIs with intelligent fallback mechanisms
- **Adaptive Filtering**: Dynamically adjusts token criteria based on market conditions
- **Advanced Error Handling**: Circuit breakers, exponential backoff, and API health monitoring
- **Security Verification**: Analyzes token contracts for potential risks and scams
- **Signal Generation**: Creates buy/sell signals with confidence scores and risk assessments

## Pipeline Architecture

The discovery pipeline operates in two main stages:

1. **DISCOVERY**: Finds tokens meeting basic criteria
   - Age < 48 hours
   - 5min volume > $10,000
   - Market cap $50,000 - $10,000,000

2. **FILTERING**: Applies stricter criteria
   - Age < 48 hours
   - Liquidity $50,000 - $300,000 (adaptable)
   - Market cap $50,000 - $10,000,000
   - 24h volume > $500,000 (adaptable)

## Running the Pipeline

The system includes several scripts for different use cases:

### Fast Discovery (Quick Results)

For rapid testing and discovery:

```bash
python fast_discovery.py
```

This will search using a limited set of keywords and produce results in seconds.

### Integrated Pipeline (Comprehensive Results)

For complete discovery with security verification and signal generation:

```bash
python integrated_memecoin_discoverer.py
```

### Continuous Operation

To run the pipeline continuously with scheduled intervals:

```bash
python run_optimized_pipeline.py --continuous --interval 3600
```

This will run the pipeline every hour (3600 seconds) with graceful error handling and shutdown.

## Configuration

The system uses adaptive filtering to adjust criteria based on market conditions. The default parameters are:

- **Strict Parameters**:
  - Market cap: $50,000 - $10,000,000
  - Liquidity: $50,000 - $300,000
  - 24h volume: > $500,000

- **Relaxed Parameters** (used when strict criteria find too few tokens):
  - Market cap: $50,000 - $10,000,000
  - Liquidity: $20,000 - $400,000
  - 24h volume: > $250,000

## Signal Generation

The system generates signals for tokens that pass all filtering and verification stages:

- **Buy Signal**: Confidence score ≥ 70%
- **Watch Signal**: Confidence score < 70%

Each signal includes a take-profit target (100% gain) and stop-loss level (10% loss).

## Recent Results

The system successfully discovered the MEME token:
- Symbol: MEME
- Name: Management & Ecology of Malaysia  
- Age: 1.2 hours
- Volume: $2.8M
- Liquidity: $41k
- Market Cap: $85k
- Confidence: 90%
- Risk Level: Low

## Directory Structure

- `data/`: Stores discovered token data and statistics
- `logs/`: Contains pipeline log files
- `signals/`: Stores generated trading signals

## Dependencies

- aiohttp: For async HTTP requests
- asyncio: For asynchronous operations
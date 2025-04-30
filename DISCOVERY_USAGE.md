# Token Discovery System Usage Guide

This document explains how to use the improved token discovery system in your Solana memecoin pipeline.

## Overview

The token discovery system has been completely refactored to ensure it:
1. Properly tracks previously discovered tokens
2. Avoids rediscovering the same tokens repeatedly
3. Prioritizes finding genuinely new tokens
4. Operates 24/7 with minimal maintenance

## Components

The improved system consists of:

1. **Core Discovery Engine** (`improved_token_discovery.py`)
   - Maintains history of all discovered tokens
   - Performs diverse searches with multiple keywords
   - Standardizes token data format
   - Calculates memecoin scores

2. **Scheduled Discovery** (`scheduled_discovery.py`)
   - Runs discovery on a configurable schedule
   - Tracks discovery performance metrics
   - Saves latest discoveries for pipeline use

3. **Launcher Script** (`start_discovery_pipeline.sh`)
   - Starts/stops discovery process
   - Handles background execution
   - Ensures only one instance runs

4. **Integrated Pipeline** (`integrated_pipeline.py`)
   - Full integration of improved discovery with pipeline
   - Comprehensive state tracking and reporting

## How to Use

### Option 1: Run Discovery Once

To test the system or run a single discovery:

```bash
python scheduled_discovery.py --once
```

This will:
- Find new tokens not previously discovered
- Save them to `data/latest_discoveries.json`
- Update the token history database

### Option 2: Run Continuous Discovery

To run discovery on a schedule (15-minute default interval):

```bash
./start_discovery_pipeline.sh
```

This will:
- Start the discovery process in the background
- Log activity to `discovery_pipeline.log`
- Automatically discover new tokens every 15 minutes

### Option 3: Integrated Pipeline

To run the complete pipeline with improved discovery:

```bash
python run_integrated_pipeline.py
```

## Configuration Options

### Scheduled Discovery

```bash
python scheduled_discovery.py --interval 1800 --max-tokens 30
```

- `--interval`: Time between discovery runs in seconds (default: 900)
- `--max-tokens`: Maximum tokens to discover per run (default: 20)
- `--once`: Run once and exit

### Startup Script

Edit the variables at the top of `start_discovery_pipeline.sh`:

```bash
LOG_FILE="discovery_pipeline.log"
INTERVAL=900  # 15 minutes in seconds
MAX_TOKENS=25
```

## Monitoring

- Check `discovery_pipeline.log` for activity and errors
- View `discovery_status.json` for performance metrics
- Latest discoveries are in `data/latest_discoveries.json`

## Database Growth Management

The system automatically tracks all discovered tokens in `data/discovery_history.json`. This file will grow over time as more tokens are discovered, but the growth is manageable as only token addresses are stored.

## Troubleshooting

1. **No new tokens discovered**
   - Check your internet connection
   - Verify API access and rate limits
   - Might be a quiet period with no new tokens created

2. **Pipeline crashes or hangs**
   - Check logs for API errors
   - Ensure adequate memory available
   - Restart with `./start_discovery_pipeline.sh`

3. **Process not starting**
   - Ensure Python environment is correctly set up
   - Check for errors in the log file
   - Verify needed packages are installed
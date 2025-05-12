# Event-Driven Token Discovery Pipeline

## Overview

This document describes the new event-driven token discovery pipeline that replaces the previous cycle-based approach. The new architecture provides continuous processing with back-pressure management, making the system more efficient and responsive.

## Key Features

1. **Continuous Processing**: Instead of running on fixed 10-minute cycles, the pipeline continuously processes tokens as they are discovered
2. **Back-Pressure Management**: Queue size limits (3 tokens per stage) prevent overloading later stages
3. **Dynamic Resource Allocation**: Processing focuses where it's needed most at any given moment
4. **Efficiency**: No wasteful scanning when there's already a backlog to process
5. **Responsiveness**: New tokens get processed immediately rather than waiting for the next cycle

## Pipeline Stages

The pipeline consists of the following stages:

1. **Discovery**: Finds new tokens from DexScreener and SolScan APIs
2. **Filtering**: Applies basic filtering criteria (age, market cap, volume)
3. **Security Verification**: Checks for security risks and scam indicators
4. **Social Verification**: Evaluates social media presence and community engagement
5. **Signal Generation**: Creates buy signals for tokens that pass all verification stages

## How It Works

The pipeline uses a continuous processing model with stage-specific queues:

```
[Discovery] → [discovery_queue] → [Filtering] → [filter_queue] → 
[Security] → [security_queue] → [Social] → [social_queue] → [Signals]
```

Each queue has a maximum size of 3 tokens. When a queue reaches its limit, upstream stages pause until space becomes available. This creates back-pressure that efficiently manages system resources.

### Processing Logic

1. If the filter queue has fewer than 3 tokens, run discovery
2. If the security queue has fewer than 3 tokens and there are tokens in the filter queue, run filtering
3. If the social queue has fewer than 3 tokens and there are tokens in the security queue, run security verification
4. If there are tokens in the social queue, run social verification and generate signals

This approach ensures the pipeline is always working on the most pressing tasks at any moment, rather than running fixed cycles regardless of the current workload.

## Implementation Details

The event-driven pipeline is implemented in two main files:

1. `event_driven_pipeline.py`: Core pipeline implementation with queue management
2. `start_event_driven_pipeline.py`: Launcher script that manages the pipeline process

The pipeline integrates with the existing web dashboard through `app.py`, which has been updated to work with the new event-driven approach.

## Benefits Over Cycle-Based Approach

1. **Improved Efficiency**: No waiting for arbitrary cycle completion
2. **Reduced Resource Usage**: Processing only what's needed when it's needed
3. **Faster Token Processing**: New tokens proceed through stages immediately
4. **Better API Usage**: More evenly distributed API calls without artificial pauses
5. **Resilience**: Better handling of slow API responses or temporary outages

## Usage

To start the event-driven pipeline:

```bash
python start_event_driven_pipeline.py
```

The launcher will ensure the pipeline keeps running, restarting it if necessary. The web dashboard shows the current pipeline state and statistics.
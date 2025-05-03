# Test Token for Pipeline Verification

This document explains how to use the test token functionality to verify the complete pipeline processing flow.

## Overview

The test token functionality allows you to inject a "perfect" test token into the discovery pipeline and track its progress through all stages of processing. This helps verify that the entire pipeline is working correctly from discovery to signal generation.

## How It Works

1. A test token is generated with perfect properties to pass all our criteria
2. The token is injected into the discovery pipeline
3. Special bypasses in each pipeline stage detect the test token and allow it to pass through
4. The progress is tracked and reported back to the developer
5. After completion, test tokens are cleaned up to avoid affecting production data

## Usage

To run a pipeline test with a test token:

```bash
python test_token.py
```

This will:
1. Clean up any existing test tokens
2. Create a new perfect test token
3. Insert it into the discovery stage
4. Wait for it to flow through all pipeline stages
5. Clean up all test tokens afterward

## Implementation Details

Test tokens are detected by these patterns:
- Token address contains "TestTok"
- Token address starts with "Test"
- Token has is_test_token=True

Special bypasses have been added to:
1. **Token Filter** - Automatically passes test tokens
2. **Security Verification** - Automatically marks test tokens as safe with high security score
3. **Social Verification** - Automatically gives test tokens high social scores and generates buy signals

## Monitoring Progress

The realtime counter tracks test tokens as they move through each stage:
- discovered -> filtered -> security_verified -> social_verified -> buy_signal

You can check the progress in `data/realtime_counter.json`.

## For Developers

When modifying pipeline stages, ensure you preserve the test token bypasses to maintain testing capability. This is important for quickly verifying that all pipeline stages are correctly communicating with each other.

Any token with "TestTok" in its address or marked with `is_test_token=True` should be automatically passed through all verification stages to enable complete testing.

## Clean-up

The test token script automatically cleans up all test tokens from the pipeline files after testing. This prevents test data from affecting the production pipeline.
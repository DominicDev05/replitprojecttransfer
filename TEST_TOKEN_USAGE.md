# Test Token Functionality

This document explains how to use the test token functionality to verify the end-to-end pipeline operation.

## Overview

The test token functionality allows you to insert a "perfect" token into the discovery pipeline that will automatically pass through all verification stages. This is useful for:

1. Verifying that the entire pipeline is working correctly
2. Testing changes to pipeline components without waiting for real tokens
3. Troubleshooting pipeline flow issues

## How It Works

The test token system:

1. Creates a synthetic test token with perfect attributes (market cap, liquidity, etc.)
2. Inserts it into the discovery pipeline
3. Automatically detects the test token at each stage and bypasses normal verification
4. Tracks the token's progress through each pipeline stage
5. Generates analytics and buy signals for the test token
6. Cleans up test tokens afterward to avoid polluting the real data

## Running a Pipeline Test

To run a full pipeline test:

```bash
python test_token.py
```

This will:
1. Clean up any existing test tokens
2. Create a new perfect test token
3. Insert the token into the discovery pipeline
4. Trigger pipeline processing
5. Track the token through all stages
6. Clean up the test token

## Test Token Detection

The test token is automatically detected in each pipeline stage:

- **Token Filter**: Detects test tokens and passes them through regardless of market cap, liquidity, etc.
- **Security Verification**: Detects test tokens and assigns perfect security scores
- **Social Verification**: Detects test tokens and assigns perfect social scores

## Implementation Details

Test tokens are identified by:
- The `is_test_token: true` property
- Token names containing "test"
- Token addresses starting with "test"

Each pipeline component has special logic to detect and handle test tokens:

```python
# Example detection in token_filter.py
if token.get("is_test_token") or token.get("address", "").startswith("test"):
    logger.info(f"Test token detected: {token.get('address')}. Automatically passing token filter.")
    # Pass the test token through
    return True
```

## Test Token Properties

The test tokens have the following "perfect" properties:

- Market Cap: $3,000,000 (within the ideal range)
- 24h Volume: $500,000 (high trading activity)
- Liquidity: $100,000 (good liquidity)
- Age: 5 hours (new token)
- Security Score: 100/100 (no security risks)
- Social Score: 90/100 (high social activity)
- Holders: 500 (healthy distribution)
- Top Holder %: 5% (no concentration risk)

## Cleanup

Test tokens are automatically cleaned up after testing to avoid polluting your data. You can also manually clean them:

```python
# Clean up test tokens
await cleanup_test_token()
```

## Troubleshooting

If test tokens aren't flowing through the pipeline:

1. Check the logs for errors in each stage
2. Verify that each component has the test token detection logic
3. Ensure the pipeline processing is running

## Example Output

A successful test will show output like:

```
2025-05-03 10:49:37,850 - test_token - INFO - Test token cleanup completed
2025-05-03 10:49:37,851 - test_token - INFO - Created perfect test token: PerfectTest 9377 (TEST9377)
2025-05-03 10:49:37,893 - realtime_counter - INFO - Incremented discovered counter to 42
2025-05-03 10:49:37,894 - test_token - INFO - Test token added to discovery stage
...
2025-05-03 10:50:29,974 - test_token - INFO - ✓ Pipeline test completed successfully!
2025-05-03 10:50:29,978 - test_token - INFO - ✓ Buy signal generated for test token
```
# GoPlus API Self-Healing Integration

## Overview

This document describes the implementation of the GoPlus API self-healing capabilities in the Solana Token Discovery system. GoPlus API provides critical security information used in the token verification stage of the discovery pipeline.

## Key Features

1. **Endpoint Diagnostics**: Tests both GoPlus API endpoints for availability and correctness
2. **Health Data Generation**: Creates and maintains a health data file with working endpoints
3. **Adaptive Client**: Uses health data to prioritize working endpoints and avoid failed ones
4. **Circuit Breaker**: Prevents repeated calls to failing endpoints

## Diagnostic Process

The GoPlus API diagnostics test two key endpoints:
- `https://api.gopluslabs.io/api/v1/token_security/solana`
- `https://api.gopluslabs.io/token_security/solana`

For each endpoint, the diagnostics:
1. Attempt to retrieve security data for a test token
2. Verify the response format and content
3. Measure response time and reliability

Based on the results, endpoints are categorized as:
- **Healthy**: Responding correctly with expected data
- **Degraded**: Responding with partial data or high latency
- **Critical**: Not responding or returning errors

## Healing Process

When issues are detected, the self-healing system:

1. Identifies working endpoints from the diagnostics results
2. Creates or updates the `data/goplus_health.json` file with:
   - List of working endpoints
   - List of failed endpoints
   - Timestamp of last update
   - Chain ID information

## Adaptive Client Integration

The `AdaptiveGoPlusClient` class integrates with the self-healing system by:

1. Loading health data on initialization
2. Prioritizing endpoints known to be working
3. Implementing its own circuit breaker for temporary failures
4. Automatically rotating endpoints when failures occur

Example of the client adaptation:

```python
def _load_health_data(self) -> None:
    """
    Load API health data from the file created by the self-healing system.
    This prioritizes endpoints that are known to be working.
    """
    try:
        if os.path.exists("data/goplus_health.json"):
            with open("data/goplus_health.json", "r") as f:
                health_data = json.load(f)
                
            # Load working endpoints with priority
            if "working_endpoints" in health_data:
                for endpoint in health_data["working_endpoints"]:
                    base_url, endpoint_type = endpoint
                    if endpoint_type == "token_security":
                        self.base_urls.insert(0, base_url)
    except Exception as e:
        logger.error(f"Error loading GoPlus health data: {str(e)}")
```

## Testing and Verification

The GoPlus API self-healing integration includes a dedicated test script (`test_goplus_api.py`) that:

1. Tests the diagnostic capabilities
2. Tests the healing capabilities
3. Verifies that the adaptive client correctly uses the health data

## Monitoring and Alerting

The system monitors GoPlus API health:

1. Health status is logged in `api_health.log`
2. Circuit breaker status is tracked in `data/goplus_circuit_breaker.json`
3. Critical failures trigger alerts in the main pipeline logs

## Integration with Main Pipeline

The GoPlus API self-healing is integrated with the main token discovery pipeline:

1. The security verification stage uses the adaptive client
2. Periodic health checks are performed during pipeline execution
3. Healing operations are triggered when issues are detected

## Future Improvements

Planned enhancements for the GoPlus API self-healing:

1. Additional test cases for more comprehensive diagnostics
2. Support for multiple chain IDs beyond Solana
3. Machine learning-based prediction of API failures
4. Enhanced monitoring with visual dashboards
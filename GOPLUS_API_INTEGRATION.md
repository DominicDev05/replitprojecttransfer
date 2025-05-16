# GoPlus API Integration for Security Verification

## Overview

This document describes the integration of GoPlus API into the self-healing pipeline for enhanced token security verification. GoPlus provides security analysis for blockchain tokens, helping identify potential scams, honeypots, and other security risks.

## Implementation Details

### 1. GoPlus API Diagnostics

The system now includes GoPlus API in the diagnostics process, automatically checking:
- API availability status
- Endpoint health (healthy, degraded, critical)
- Response times and error rates

### 2. Self-Healing Capabilities

The self-healing pipeline can now automatically fix GoPlus API issues:
- Prioritizes working endpoints when degraded endpoints are detected
- Updates API endpoint configuration to ensure optimal performance
- Maintains a health data file for the adaptive client to use
- Records healing actions and their results for monitoring

### 3. Endpoint Configuration

GoPlus API uses two primary endpoints:
- `https://api.gopluslabs.io/api/v1/token_security/solana` - The primary endpoint (v1 API)
- `https://api.gopluslabs.io/token_security/solana` - The fallback endpoint

### 4. Testing Utilities

Created testing utilities to verify GoPlus integration:
- `test_goplus_api.py` - Tests both diagnostics and healing
- Detailed logging of GoPlus API status and healing actions
- Healing result verification to ensure proper endpoint prioritization

## Current Status

As of May 16, 2025, the GoPlus API integration is:
- Fully integrated with the self-healing pipeline
- Functioning with 1 healthy endpoint and 1 degraded endpoint
- Properly prioritizing the working `api/v1` endpoint
- Not requiring an API key (GoPlus allows limited access without authentication)

## Security Verification Benefits

With GoPlus API integration, the token discovery pipeline now benefits from:
- Enhanced token security validation
- Automatic adaptation to API changes
- Resilience against GoPlus API service disruptions
- Better detection of potential scams and malicious tokens

## Adaptive Client Implementation

The AdaptiveGoPlusClient class has been created to work with the self-healing system:

1. **Health Data Loading**: Loads health data from `data/goplus_health.json` to prioritize working endpoints
2. **Endpoint Rotation**: Automatically rotates between endpoints when failures occur
3. **Circuit Breaker**: Prevents repeated calls to failed endpoints
4. **Caching**: Implements token security data caching to reduce API load

Example of the `_load_health_data` method:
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

## Documentation

For detailed information about the GoPlus API self-healing implementation, see:

- [GOPLUS_SELF_HEALING.md](./GOPLUS_SELF_HEALING.md) - Comprehensive documentation of the GoPlus self-healing implementation
- [SELF_HEALING_SYSTEM.md](./SELF_HEALING_SYSTEM.md) - Overview of the entire self-healing system
- [test_goplus_api.py](./test_goplus_api.py) - Test script for GoPlus API diagnostics and healing

## Future Improvements

Potential enhancements for the GoPlus integration:
1. Add support for GoPlus Pro API key for higher rate limits
2. Implement additional security checks from GoPlus API (e.g., address security, approval security)
3. Extend self-healing to support multiple chain IDs
4. Add predictive error prevention using historical health data
5. Enhance caching of security validation results to reduce API calls

---

*Document created: May 16, 2025*
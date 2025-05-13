# Self-Healing API Integration System

## Overview

The Self-Healing API Integration System provides a robust, resilient foundation for interacting with multiple blockchain APIs. The system automatically detects API failures, employs circuit breakers to prevent API hammering, and uses intelligent fallback mechanisms to maintain service availability even when some APIs are experiencing issues.

## Key Components

### 1. API Self-Healing Manager (`api_self_healing_manager.py`)

Central coordination point for the entire self-healing system. It:
- Manages startup and shutdown of all API components
- Provides a unified interface for API operations
- Handles error recovery and graceful degradation
- Maintains system health statistics

Usage:
```python
from api_self_healing_manager import api_manager

# Start the manager
await api_manager.start()

# Get token information
token_info = await api_manager.get_token_info("TOKEN_ADDRESS")

# Get token price
price = await api_manager.get_token_price("TOKEN_ADDRESS")

# Get system status
status = api_manager.get_status()

# Shut down the manager
await api_manager.stop()
```

### 2. Universal API Integration (`universal_api_integration.py`)

Intelligent router that selects the best API for each operation based on health status and implements fallback mechanisms between different APIs.

Features:
- API prioritization for different operation types
- Automatic detection of API capabilities
- Intelligent error handling
- Statistics collection

### 3. API Health Monitor (`api_health_monitor.py`)

Continuously monitors the health of all APIs and controls circuit breakers.

Features:
- Active health checking
- Circuit breaker pattern implementation
- Health status reporting
- Automatic circuit reset

### 4. Adaptive API Clients

Self-healing, adaptive clients for various APIs:
- `adaptive_solscan_client.py` - SolScan API
- `adaptive_birdeye_client.py` - BirdEye API
- `adaptive_dexscreener_client.py` - DexScreener API
- `adaptive_jupiter_client.py` - Jupiter API
- `adaptive_helius_client.py` - Helius API
- `adaptive_goplus_client.py` - GoPlus Security API

Each client provides:
- Automatic session management
- Response caching
- Circuit breaker integration
- Error recovery

## Fallback Mechanisms

The system implements multi-layered fallback mechanisms:

1. **API Endpoint Fallbacks**: If a specific endpoint fails, the system tries alternative endpoints for the same API.

2. **Cross-API Fallbacks**: If an entire API fails, the system automatically tries an alternative API that provides similar functionality.

3. **Degraded Mode Operation**: If all preferred APIs fail, the system will still attempt to provide data from any available source.

4. **Security Verification Fallbacks**: If GoPlus API fails, the system implements alternative security verification using token metadata and holder information from other available sources.

## Testing Components

1. `test_self_healing_system.py` - Comprehensive test of the entire self-healing system
2. `test_solscan_fallback.py` - Specific test of SolScan API fallback mechanisms
3. `test_single_token_fallback.py` - Simplified test for single token operations
4. `test_security_verification.py` - Test for security verification with GoPlus and fallback mechanisms

## Integration with Main Application

The API Self-Healing System is integrated into the main application through the `app.py` module, which automatically initializes the API manager during application startup.

## Error Handling and Logging

All components include comprehensive error handling and logging to assist with troubleshooting. Logs are saved to:
- `api_healing_manager.log` - API manager logs
- `api_health.log` - Health monitoring logs
- `universal_api.log` - Universal API integration logs

## Best Practices

1. Always use the API manager interface instead of directly accessing individual API clients.
2. Check the API status before performing critical operations.
3. Handle potential failures gracefully in your application logic.
4. Monitor the API health dashboard regularly.
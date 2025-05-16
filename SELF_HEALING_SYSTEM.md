# Self-Healing System

## Overview

The Self-Healing System is a critical component of the Solana Token Discovery platform, designed to automatically detect and fix API-related issues without human intervention. This system ensures continuous operation of the token discovery pipeline even when external APIs experience downtime or changes.

## Key Components

1. **API Diagnostics**: Continuously monitors all API services for health status
2. **Self-Healing Pipeline**: Applies fixes to degraded or critical APIs
3. **Adaptive Clients**: API clients that can adapt to endpoint changes using health data

## Implemented Services

| Service | Status | Healing Capabilities |
|---------|--------|----------------------|
| GoPlus API | ✅ Implemented | - Endpoint health monitoring<br>- Working endpoint prioritization<br>- Health data file generation |
| BirdEye API | ⚠️ Partially Implemented | - Coming soon |
| DexScreener API | ⚠️ Partially Implemented | - Coming soon |
| Jupiter API | ⚠️ Partially Implemented | - Coming soon |
| SolScan API | ⚠️ Partially Implemented | - Coming soon |
| Helius API | ⚠️ Partially Implemented | - Coming soon |

## Technical Implementation

The self-healing system follows a three-step process:

1. **Diagnose**: The `ApiDiagnostics` class tests each endpoint for each API service
2. **Heal**: The `SelfHealingPipeline` class applies appropriate fixes based on diagnosis results
3. **Verify**: After healing, the system re-runs diagnostics to verify improvements

## Healing Actions

For each API service, the system can:
- Update API configurations to prioritize working endpoints
- Generate health data files for adaptive clients
- Implement fallback mechanisms when primary endpoints fail
- Reset circuit breakers for temporary failures

## GoPlus API Integration

GoPlus API provides critical security information for token verification. The implementation includes:

1. **Diagnostics**: Tests both endpoints (`/api/v1/token_security/solana` and `/token_security/solana`)
2. **Healing**: Creates and updates `data/goplus_health.json` with working endpoints
3. **Adaptation**: `AdaptiveGoPlusClient` uses the health data to prioritize working endpoints

## System Details

The self-healing system autonomously detects and remedies API and token discovery issues without human intervention. It consists of three main components:

1. **Diagnostics System**: Identifies issues with API endpoints and token discovery functionality
2. **Healing Pipeline**: Implements fixes for identified issues
3. **Integration Components**: Connects the self-healing system to the main pipeline

## Detailed Components

### API Self-Diagnostics

The `api_self_diagnostics.py` module tests API endpoints across multiple services:

- **BirdEye API**: Tests price and data endpoints
- **DexScreener API**: Tests token lookup and search
- **Jupiter API**: Tests price lookups
- **SolScan API**: Tests token data retrieval
- **Helius API**: Tests blockchain queries

It identifies issues and categorizes them as:
- **Healthy**: API is working normally
- **Degraded**: API has issues but is partially functional
- **Critical**: API is not functioning at all

### Token Discovery Diagnostics

The `token_discovery_diagnostics.py` module verifies token discovery functionality:

- Tests token lookup via multiple services
- Verifies search capabilities
- Confirms data quality
- Validates automated fallback mechanisms

### Self-Healing Pipeline

The `api_self_healing_pipeline.py` implements fixes for identified issues:

- Changes endpoint URLs
- Modifies API call patterns
- Implements fallback strategies
- Updates configuration files
- Manages circuit breakers for failing services

## How Self-Healing Works

1. **Detection**: Diagnostics continuously monitor API services and token discovery functionality
2. **Analysis**: Issues are analyzed to determine root causes
3. **Healing**: Appropriate fixes are applied based on the diagnosis
4. **Verification**: The system verifies that the fixes resolved the issues
5. **Reporting**: Results are logged and stored for auditing

## Self-Healing Capabilities

The system can automatically:

- Switch between multiple API base URLs when the primary one fails
- Adjust rate limiting parameters to avoid throttling
- Change request patterns to optimize for service limitations
- Configure fallback routes between different API services
- Update internal caches to maintain service during outages
- Self-update endpoint configurations based on API responses

## How to Run Self-Healing

You can run self-healing in three ways:

1. **Auto-Healing**: The system automatically runs healing operations when integrated into the main pipeline
2. **Manual Healing**: Run `python run_self_healing.py` to execute healing operations on demand
3. **Health Dashboard**: Run `python api_health_dashboard.py` to view current API health status

## Health Dashboard

The health dashboard provides:

- Overall API status across all services
- Token discovery functionality status
- Per-service health details
- Specific recommendations for fixing issues
- Timestamps for last checks

## Integration with Main Pipeline

The self-healing system is integrated into the UltimatePipeline class through:

1. **Health Monitoring**: Continuous health checks of API services
2. **Automatic Healing**: Scheduled healing runs to fix issues
3. **Circuit Breakers**: Prevent repeated calls to failing services
4. **Adaptive Routing**: Dynamically adjust API service usage based on health

## Configuration

No manual configuration is required. The system automatically:

- Discovers available API endpoints
- Tests endpoint reliability
- Configures optimal settings
- Manages service usage patterns

## For Developers

When adding new API services, make sure to:

1. Add diagnostics for the new service in `api_self_diagnostics.py`
2. Implement healing logic in `api_self_healing_pipeline.py`
3. Update token discovery tests in `token_discovery_diagnostics.py` if needed

## Troubleshooting

If self-healing isn't working as expected:

1. Check the logs in `api_self_healing.log`
2. Verify that API keys are properly set in environment variables
3. Run `python api_health_dashboard.py` to get detailed diagnostics
4. Check circuit breaker status in `data/circuit_breakers.json`

## Future Improvements

Planned enhancements include:

1. Machine learning-based anomaly detection
2. More sophisticated healing strategies
3. Predictive maintenance to prevent issues
4. Extended self-healing capabilities for more components
5. Better visualization of system health
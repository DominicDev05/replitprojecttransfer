# Enhanced Security Verification System

## Overview

The Enhanced Security Verification System integrates GoPlus API to significantly improve token security analysis, focusing on detecting rug pulls and other security risks in memecoin tokens.

## Key Features

- **Comprehensive Contract Risk Analysis**: Utilizes GoPlus API's specialized token security checks
- **Honeypot Detection**: Identifies contracts that prevent selling (honeypot)
- **Improved Liquidity Lock Detection**: Better analysis of locked liquidity
- **Top Holder Analysis**: More detailed analysis of token distribution
- **Proxy Contract Detection**: Identifies contracts with potentially hidden code

## Setup

1. Obtain a GoPlus Auth Token from [GoPlus Labs](https://gopluslabs.io/)
2. Add the auth token to your `.env` file:
   ```
   GOPLUS_AUTH_TOKEN=your_auth_token_here
   ```
3. Run the test script to verify your integration:
   ```
   python test_goplus_security.py
   ```

## Integration

The system is already integrated into our pipeline through:

- **Enhanced Security Verifier**: Uses GoPlus API as primary security check
- **Fallback Mechanism**: Falls back to original verification if GoPlus is unavailable
- **Risk Classification**: Improved 5-level risk classification system
- **Extended Security Data**: More detailed security information available for UI and signals

## How It Works

1. Token is discovered through the normal pipeline
2. Enhanced security verification checks token with GoPlus API
3. If successful, security scores and risk levels are assigned based on comprehensive checks
4. If API is unavailable, system falls back to our original security verification
5. Tokens that pass verification continue to social verification stage

## Security Score Components

The enhanced security score evaluates:

1. **Token Supply Control**:
   - Is the token mintable? (can the supply be arbitrarily increased)
   - Is the token frozen? (frozen tokens indicate potential admin control)

2. **Ownership Concentration**:
   - What percentage does the top holder own?
   - Are there known liquidity lock contracts holding tokens?

3. **Contract Security**:
   - Is the contract a proxy (potentially hiding code)?
   - Does the contract have honeypot characteristics?

4. **Liquidity Security**:
   - Is liquidity locked?
   - For how long is liquidity locked?

The risk level ranges from 1 (very low risk) to 5 (very high risk).

## Maintenance

The security verification system is built with:
- **Caching**: Results are cached to reduce API usage
- **Graceful Degradation**: System automatically falls back to original verification
- **Detailed Logging**: All security checks are logged for auditing

---

Remember to obtain your GoPlus API key to enable these enhanced security features.
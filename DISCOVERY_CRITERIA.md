# Solana Token Discovery Criteria

## Current Discovery Configuration

The discovery system is configured to find only high-quality tokens meeting the following criteria:

| Parameter | Value | Description |
|-----------|-------|-------------|
| **Market Cap** | $50,000 - $10,000,000 | Range prevents both micro-cap scams and established large tokens |
| **Liquidity** | $50,000 - $300,000 | Ensures enough liquidity for trading but not too established |
| **24h Volume** | $500,000 minimum | Only tokens with significant trading activity |
| **Age** | Less than 48 hours | Focus on newly created tokens |

## Discovery Sources

| Source | Status | Notes |
|--------|--------|-------|
| **DexScreener** | ✅ Primary Source | Applies filters directly during API calls; checks raydium, orca, and jupiter pairs |
| **BirdEye** | ❌ Disabled | Not used for discovery (no pre-filtering support) |
| **Jupiter** | ❌ Disabled | Not used for discovery (no pre-filtering support) |
| **SolScan** | ⚠️ Secondary | Used for security verification, not discovery |
| **Helius** | ⚠️ Fallback | Available as fallback but not actively used |

## Discovery Flow

1. The system attempts discovery through the API Fallback Adapter
2. If no tokens are found, it falls back to direct DexScreener API calls
3. Found tokens are filtered by keywords and filtering criteria
4. Only tokens meeting all criteria move to verification stages
5. Discovery process runs continuously with rerun interval of 15 seconds

## Expected Behavior

Finding no tokens is expected behavior since the criteria are very strict. Only high-quality tokens meeting all the criteria will be discovered. The system is designed to find real opportunities rather than every new token.

To adjust these criteria, manual modification must be made to the codebase with proper authorization.
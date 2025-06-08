# SOLANA TOKEN DISCOVERY SYSTEM - EXPERT BUILD DOCUMENT

## GOAL
Build a Solana cryptocurrency trading bot that discovers new tokens with strict filtering criteria and sends buy/sell signals via Telegram.

## CRITICAL PROBLEM
The current system is discovering tokens with market caps below $30K (like $3,190, $29,148) despite supposedly having server-side filtering for 30K-200K range. This proves the filtering is NOT working correctly.

## REQUIRED FILTERING CRITERIA (STRICT)
1. **Market Cap**: $30,000 - $200,000 (NO exceptions)
2. **5-minute Volume**: Minimum $1,000
3. **Token Age**: 45 minutes to 72 hours old
4. **Liquidity**: Minimum $15,000 for tradeable positions

## CURRENT SYSTEM ARCHITECTURE

### Primary Discovery System: `solana_tracker_filtered_discovery.py`
```python
# Current API parameters being sent
params = {
    "minMarketCap": 30000,    # $30K minimum
    "maxMarketCap": 200000,   # $200K maximum  
    "minLiquidity": 15000,    # $15K minimum
    "minVolume_5m": 1000,     # $1K 5-minute volume
    "minCreatedAt": timestamp_72h_ago,  # 72h ago
    "maxCreatedAt": timestamp_45min_ago # 45min ago
}
```

**API Endpoint**: `https://data.solanatracker.io/search`
**API Key**: Available in environment variable `SOLANA_TRACKER_API_KEY`

### Secondary Validation: `simple_market_validator.py`
After discovery, each token goes through additional market cap validation using DexScreener API.

### Processing Pipeline: `main.py`
Main application that:
1. Calls discovery system every 5 minutes
2. Validates each token's market cap
3. Runs security verification (risk scoring)
4. Performs social verification (Twitter metrics)
5. Generates buy/sell signals using conviction scoring
6. Sends signals via Telegram

## EVIDENCE OF FAILURE

### Recent Log Examples (System NOT Working):
```
2025-06-08 10:14:35,531 - main - WARNING - ❌ Market cap filter: PENIS OF THE UNITED STATES has $29,148 - outside 30K-200K range
2025-06-08 10:14:35,669 - main - WARNING - ❌ Market cap filter: CatWifMaskWifHatWifHelmetWifCroc has $3,190 - outside 30K-200K range
2025-06-08 10:14:35,748 - main - WARNING - ❌ Market cap filter: runner of the day has $3,190 - outside 30K-200K range
```

**Problem**: If Solana Tracker API was properly filtering server-side, these tokens should NEVER appear in the results.

## SEARCH FUNCTION SPECIFICATIONS

### Primary Search Function Location
File: `solana_tracker_filtered_discovery.py`
Function: `search_filtered_tokens()`

### Current Implementation Analysis
```python
def search_filtered_tokens(self) -> List[Dict[str, Any]]:
    """Search for tokens using Solana Tracker API with server-side filtering."""
    url = f"{self.base_url}/search"
    
    params = {
        "minMarketCap": self.filters["min_market_cap"],      # 30000
        "maxMarketCap": self.filters["max_market_cap"],      # 200000
        "minLiquidity": self.filters["min_liquidity"],       # 15000
        "minVolume_5m": self.filters["min_volume_5m"],       # 1000
        "minCreatedAt": timestamp_72h_ago,
        "maxCreatedAt": timestamp_45min_ago
    }
    
    response = requests.get(url, headers=self.headers, params=params, timeout=30)
```

### Issues to Investigate
1. **API Parameter Names**: Are we using correct parameter names? (minMarketCap vs market_cap_min)
2. **API Endpoint**: Is `/search` the correct endpoint for filtered results?
3. **API Response**: Are we parsing the response correctly?
4. **API Key**: Is the API key valid and has correct permissions?

## FALLBACK DISCOVERY SYSTEMS (All Currently Failing)

### 1. DexScreener API Discovery
File: `adaptive_dexscreener_client.py`
Status: Not returning properly filtered results

### 2. Jupiter API Discovery  
File: `adaptive_jupiter_client.py`
Status: Limited filtering capabilities

### 3. BirdEye API Discovery
File: `adaptive_birdeye_client.py`
Status: Not consistently available

## REQUIRED EXPERT ACTIONS

### 1. Verify Solana Tracker API Integration
- Test API endpoints and parameter names
- Verify response format and data structure
- Ensure filtering is actually applied server-side
- Check API documentation for correct usage

### 2. Implement Robust Filtering Verification
- Add logging to verify every token meets criteria BEFORE processing
- Implement hard stops if invalid tokens are detected
- Create validation checksums for filter compliance

### 3. Build Reliable Backup Discovery
- Implement DexScreener with proper client-side filtering
- Add Jupiter API as secondary source with strict filtering
- Ensure all sources respect the 30K-200K market cap requirement

### 4. Fix Data Structure Issues
- Resolve dictionary vs list inconsistencies in `discovered_tokens`
- Ensure consistent data types throughout pipeline
- Fix all TypeError and AttributeError issues

## CURRENT CODE FILES TO EXAMINE

### Core Discovery Files
- `solana_tracker_filtered_discovery.py` - Primary discovery system (BROKEN)
- `adaptive_dexscreener_client.py` - Secondary discovery
- `simple_market_validator.py` - Market cap validation
- `main.py` - Main application and processing pipeline

### Supporting Files
- `V2_conviction_scoring_complete.py` - Signal generation logic
- `reliable_telegram_sender.py` - Telegram signal dispatch
- `integrated_security_verification.py` - Security risk scoring

## SUCCESS CRITERIA

The system is ONLY working correctly when:
1. **ZERO tokens below $30K market cap appear in logs**
2. **ZERO tokens above $200K market cap appear in logs** 
3. **ALL discovered tokens are between $30K-$200K range**
4. **5-minute volume is consistently above $1K**
5. **Token age is between 45 minutes and 72 hours**

## ENVIRONMENT VARIABLES AVAILABLE
- `SOLANA_TRACKER_API_KEY` - Primary API key
- `TELEGRAM_BOT_TOKEN` - For signal delivery
- `TELEGRAM_CHAT_ID` - Signal destination
- `DATABASE_URL` - PostgreSQL database

## IMMEDIATE PRIORITY
Fix the Solana Tracker API integration to ensure it actually filters tokens server-side according to the specified criteria. If the API doesn't support proper filtering, implement client-side filtering with proper validation to ensure NO tokens outside the 30K-200K range are processed.

The current system is fundamentally broken because it's processing tokens that don't meet the basic market cap requirement.
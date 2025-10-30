# Database Architecture Analysis Report
## Solana Memecoin Trading Bot - October 30, 2025

---

## Executive Summary

The system uses **12 PostgreSQL tables** with **significant redundancy** between `exit_signals` and `token_performance`. Both tables track the same exit data but in different formats, leading to duplicate writes and potential data corruption.

### Critical Findings:
1. **Data Corruption Confirmed**: LYNX shows $178M market cap (should be ~$235K) - inflated FDV bug
2. **Data Corruption Confirmed**: QCAT shows +13% ROI (should be -100%) - rug pull not recorded correctly
3. **Redundant Tables**: `exit_signals` and `token_performance` serve overlapping purposes
4. **Missing Validation**: No data integrity checks on market cap values before database writes

---

## Complete Table Analysis

### 1. **discovered_tokens** (46 rows)
**Purpose**: First-line defense against duplicate token processing

**Columns**:
- `token_address` (unique) - Primary token identifier
- `token_name`, `token_symbol` - Token metadata
- `first_discovered_at`, `last_seen_at` - Discovery timeline
- `discovery_count` - How many times rediscovered
- `was_signaled`, `signal_type`, `signal_sent_at` - Signal tracking
- `entry_price`, `entry_market_cap`, `entry_liquidity` - Entry metrics
- `monitoring_started`, `monitoring_session_id` - Monitoring state
- `final_outcome`, `final_roi` - Outcome tracking

**AI Learning Usage**: 
- Tracks which tokens were discovered vs signaled (conversion rate)
- Entry conditions for tokens that became signals
- Helps identify optimal discovery parameters

**Potential Issues**:
- **REDUNDANCY**: Entry metrics duplicated in `signal_history`, `exit_signals`, and `token_performance`
- **STALE DATA**: `final_outcome` and `final_roi` may not update if monitoring system crashes

---

### 2. **entry_chart_patterns** (0 rows)
**Purpose**: Stores chart patterns at BUY signal for pattern-based learning

**Columns**:
- `token_address`, `token_symbol`, `signal_timestamp` - Signal identification
- `candlestick_pattern`, `candlestick_confidence` - Candlestick patterns (doji, hammer, engulfing)
- `chart_formation`, `formation_signal`, `formation_confidence` - Formations (head_shoulders, triangle, wedge)
- `rsi`, `rsi_signal`, `trend_direction`, `trend_strength` - Technical indicators
- `support_level`, `resistance_level`, `entry_position` - Support/resistance analysis
- `distance_from_support_pct`, `distance_from_resistance_pct` - Entry positioning
- `fibonacci_retracement`, `at_fibonacci_level` - Fibonacci analysis
- `volume_trend`, `volume_breakout` - Volume patterns
- `entry_quality`, `overextended_signals` - Entry timing quality
- `final_roi`, `max_roi`, `was_profitable`, `hit_target`, `was_rug` - Outcome tracking
- `pattern_led_to_success` - Pattern success flag

**AI Learning Usage**:
- **Critical for Entry AI**: Identifies which chart setups lead to 100%+ gains vs rugs
- Pattern success correlation (e.g., "hammer at support + bullish trend" → 80% success rate)
- Entry timing optimization (good vs poor entry quality outcomes)

**Potential Issues**:
- **EMPTY TABLE**: Not currently being populated - AI entry learning disabled!
- **OUTCOME TRACKING**: Requires manual updates when token exits - prone to missing data

---

### 3. **exit_chart_patterns** (0 rows)
**Purpose**: Stores chart patterns at EXIT signals for exit AI learning

**Columns**:
- `token_address`, `token_symbol`, `exit_timestamp`, `exit_type` - Exit identification
- `roi_at_exit`, `max_roi_before_exit`, `drawdown_from_peak` - Exit context
- `candlestick_pattern`, `candlestick_signal`, `candlestick_confidence` - Candlestick patterns
- `chart_formation`, `formation_signal`, `formation_confidence` - Chart formations
- `rsi`, `rsi_signal`, `trend_direction`, `trend_strength` - Technical indicators
- `support_level`, `resistance_level`, `distance_to_support_pct`, `distance_to_resistance_pct` - Levels
- `volume_trend`, `volume_spike` - Volume analysis
- `reversal_signals` - Number of reversal indicators
- `roi_after_exit_1h`, `roi_after_exit_24h` - Post-exit tracking
- `exit_was_correct` - Whether exit was optimal

**AI Learning Usage**:
- **Critical for Exit AI**: Learns which patterns signal reversals vs continued pumps
- Post-exit tracking validates AI decisions (did price dump or pump after exit?)
- Pattern-based exit optimization (e.g., "rising wedge + divergence" → exit signal)

**Potential Issues**:
- **EMPTY TABLE**: Not currently being populated - AI exit learning disabled!
- **POST-EXIT TRACKING**: Requires background job to update `roi_after_exit_1h/24h` - likely not running

---

### 4. **exit_signals** (42 rows)
**Purpose**: Atomic log of every single exit/TP/SELL signal with full context

**Columns**:
- `token_address`, `token_name`, `token_symbol` - Token identification
- `entry_timestamp`, `entry_price`, `entry_market_cap`, `entry_liquidity` - Entry metrics
- `entry_signal_type`, `entry_conviction_score`, `entry_ai_confidence` - Entry signal details
- `exit_timestamp`, `exit_price`, `exit_market_cap` - Exit metrics
- `exit_type`, `exit_roi_pct`, `max_roi_pct`, `hours_held` - Exit performance
- `percent_to_exit`, `weighted_avg_roi` - Position sizing
- `ai_exit_reasoning`, `ai_exit_confidence` - AI decision context
- `chart_pattern`, `trend_direction`, `support_level`, `resistance_level` - Technical context
- `outcome_category` - WIN/LOSS/BREAKEVEN

**AI Learning Usage**:
- **Primary AI Learning Source**: Every exit decision with full context
- Pattern analysis: What entry conditions + exit conditions → best ROI
- AI reasoning validation: Did AI confidence correlate with outcome?
- Position sizing optimization: Which partial exit % maximized returns?

**Potential Issues**:
- **DATA CORRUPTION**: QCAT shows +13% ROI when it should be -100% (rug pull)
- **NO VALIDATION**: Market cap values saved without checking if FDV vs marketCap
- **PARTIAL REDUNDANCY**: Overlaps with `token_performance` but stores each exit separately

---

### 5. **hourly_statistics** (1 row)
**Purpose**: Real-time pipeline statistics, resets hourly

**Columns**:
- `discovered`, `validation_passed`, `security_passed` - Pipeline funnel
- `volume_blocked`, `chart_blocked`, `market_failed`, `security_failed`, `social_failed` - Rejection counts
- `social_passed`, `ai_analyzed`, `buy_signals`, `learning_signals`, `total_signals` - Success metrics
- `tp_signals`, `sell_signals`, `telegram_sent`, `telegram_failed` - Signal delivery
- `api_errors`, `rate_limits` - System health
- `unique_tokens`, `rejected_reasons`, `top_performers` - JSON data
- `last_report_time`, `last_report_slot`, `start_time`, `updated_at` - Timing

**AI Learning Usage**:
- Not directly used for AI learning
- Operational metrics for pipeline optimization

**Potential Issues**:
- **SINGLE ROW**: Only stores current hour, historical data lost after hourly report
- **NO HISTORY**: Can't analyze pipeline performance trends over time

---

### 6. **processing_stats** (0 rows)
**Purpose**: Daily aggregated statistics for pipeline analysis

**Columns**:
- `date` (unique) - Daily partition key
- `tokens_discovered`, `tokens_processed` - Volume metrics
- `hard_filter_rejections`, `bot_volume_rejections`, `chart_filter_rejections` - Rejection breakdown
- `market_validation_rejections`, `security_rejections`, `social_rejections` - More rejections
- `tokens_reaching_social`, `signals_generated` - Success funnel
- `avg_processing_time_ms`, `api_calls_made`, `api_errors` - Performance

**AI Learning Usage**:
- Not directly used for AI learning
- Pipeline optimization and bottleneck analysis

**Potential Issues**:
- **EMPTY TABLE**: Not being populated - daily analytics unavailable
- **REDUNDANCY**: Overlaps with `hourly_statistics` (just different time window)

---

### 7. **production_logs** (480 rows)
**Purpose**: Real-time event logging for deployment visibility

**Columns**:
- `timestamp`, `level`, `event_type` - Event classification
- `token_address`, `token_name`, `token_symbol` - Token context
- `message`, `details` - Event description
- `error_type`, `stack_trace` - Error tracking
- `execution_time_ms` - Performance tracking

**AI Learning Usage**:
- Not used for AI learning
- Debugging and operational monitoring

**Potential Issues**:
- **RETENTION POLICY**: Auto-deletes logs >7 days old
- **GROWING SIZE**: 480 rows, could become large over time

---

### 8. **rejection_analytics** (0 rows)
**Purpose**: Aggregated patterns of token rejections

**Columns**:
- `rejection_pattern`, `pattern_count` - Pattern identification
- `avg_market_cap`, `avg_liquidity`, `avg_volume_24h` - Associated metrics
- `first_seen`, `last_seen` - Time range
- `trend_direction`, `impact_score` - Trend analysis

**AI Learning Usage**:
- Could be used to identify common scam patterns
- Helps optimize rejection filters

**Potential Issues**:
- **EMPTY TABLE**: Not being populated
- **UNCLEAR VALUE**: Similar insights available from `token_rejections` raw data

---

### 9. **signal_history** (2 rows)
**Purpose**: Persistent tracking of ALL signals sent, survives restarts

**Columns**:
- `token_address`, `token_name`, `token_symbol` - Token identification
- `signal_type`, `signal_timestamp` - Signal details
- `roi_at_signal`, `price_at_signal`, `market_cap_at_signal` - Signal metrics
- `monitoring_active`, `tp_count` - Monitoring state
- `monitoring_session_id`, `monitoring_session_start` - Session tracking

**AI Learning Usage**:
- **Session Management**: Tracks monitoring sessions for TP numbering
- **Duplicate Prevention**: Database-level unique constraint prevents duplicate signals
- **Signal Timeline**: Complete chronological history of all signals

**Potential Issues**:
- **PARTIAL REDUNDANCY**: Signal data also in `exit_signals` and `token_performance`
- **UNIQUE CONSTRAINT**: Can fail if duplicate signal attempted (intentional safety)

---

### 10. **telegram_audit_log** (111 rows)
**Purpose**: Audit trail for all Telegram messages

**Columns**:
- `message_type`, `channel_id` - Message classification
- `message_text`, `message_length` - Content
- `token_address`, `token_name`, `token_symbol` - Token context
- `status_code`, `success`, `error_message` - Delivery status
- `sent_at`, `report_hour_slot` - Timing
- `telegram_response` - API response

**AI Learning Usage**:
- Not used for AI learning
- Ensures message delivery and prevents duplicates

**Potential Issues**:
- **GROWING SIZE**: 111 rows, will grow indefinitely
- **NO RETENTION POLICY**: Old messages never deleted

---

### 11. **token_performance** (2 rows - PRODUCTION ONLY)
**Purpose**: Consolidated performance tracking, one row per token with all exits

**Columns**:
- `token_address` (unique), `token_name`, `token_symbol` - Token identification
- `entry_timestamp`, `entry_market_cap`, `entry_price` - Entry metrics
- `exit1_timestamp`, `exit1_market_cap`, `exit1_price`, `exit1_roi_pct`, `exit1_type`, `exit1_reason`, `exit1_percent_sold` - Exit 1
- `exit2_timestamp`, `exit2_market_cap`, `exit2_price`, `exit2_roi_pct`, `exit2_type`, `exit2_reason`, `exit2_percent_sold` - Exit 2
- `exit3_timestamp`, `exit3_market_cap`, `exit3_price`, `exit3_roi_pct`, `exit3_type`, `exit3_reason`, `exit3_percent_sold` - Exit 3
- `total_time_held_hours`, `total_roi_pct`, `max_roi_pct` - Overall performance
- `investment_10_return` - Investment calculator
- `outcome_category` - Performance category
- `last_updated` - Metadata

**AI Learning Usage**:
- **Easy Analysis**: Single row per token makes queries simple
- **Investment Calculator**: Shows exact returns following bot's exit strategy
- **Performance Categories**: Quick filtering by WIN/LOSS outcomes

**Potential Issues**:
- **🚨 DATA CORRUPTION**: LYNX shows $178M market cap (should be ~$235K)
- **🚨 DATA CORRUPTION**: QCAT shows +13% ROI (should be -100% rug pull)
- **MAJOR REDUNDANCY**: Same data as `exit_signals` but in wide format (denormalized)
- **UPDATE COMPLEXITY**: Requires complex logic to map exit_signals → exit1/exit2/exit3 slots
- **LIMITED TO 3 EXITS**: Cannot handle tokens with >3 exit signals

---

### 12. **token_rejections** (0 rows)
**Purpose**: Comprehensive tracking of every rejected token

**Columns**:
- `token_address`, `token_name`, `token_symbol` - Token identification
- `rejection_stage`, `rejection_reason`, `rejection_timestamp` - Rejection details
- `market_cap`, `liquidity`, `volume_24h`, `volume_5m`, `price` - Metrics at rejection
- `chart_trend`, `chart_score`, `chart_stage` - Chart analysis
- `volume_mc_ratio`, `liquidity_mc_ratio` - Ratios
- `token_age_hours` - Age data

**AI Learning Usage**:
- **Filter Optimization**: Identifies which filters are too strict/lenient
- **Bottleneck Analysis**: Which stage rejects the most tokens?
- **False Negative Prevention**: Track tokens rejected that later mooned

**Potential Issues**:
- **EMPTY TABLE**: Not being populated - rejection analytics disabled
- **POTENTIAL LARGE VOLUME**: Could be 1000s of rows per day if all rejections logged

---

## Redundancy Analysis

### Critical Redundancies:

#### 1. **exit_signals vs token_performance** (MAJOR)
**Overlap**: Both track exit data
- `exit_signals`: One row per exit (normalized) - 42 rows
- `token_performance`: One row per token with exit1/exit2/exit3 columns (denormalized) - 2 rows

**Recommendation**: 
- **KEEP**: `exit_signals` (normalized, unlimited exits, full context)
- **CONSIDER REMOVING**: `token_performance` (complex updates, limited to 3 exits, prone to corruption)
- **ALTERNATIVE**: Generate `token_performance` views dynamically from `exit_signals` using SQL

#### 2. **hourly_statistics vs processing_stats** (MODERATE)
**Overlap**: Both track pipeline statistics
- `hourly_statistics`: Current hour only, resets hourly
- `processing_stats`: Daily aggregates

**Recommendation**: 
- **KEEP BOTH** but ensure `hourly_statistics` data flows into `processing_stats` at end of day
- Currently `processing_stats` is empty (not being populated)

#### 3. **Entry Metrics Duplication** (MINOR)
Entry data duplicated across 4 tables:
- `discovered_tokens`: entry_price, entry_market_cap, entry_liquidity
- `signal_history`: price_at_signal, market_cap_at_signal
- `exit_signals`: entry_price, entry_market_cap, entry_liquidity
- `token_performance`: entry_price, entry_market_cap

**Recommendation**: 
- Acceptable redundancy for performance (avoids joins)
- **BUT**: Must ensure data consistency across all tables

---

## AI Learning Architecture

### Current AI Learning Data Flow:

1. **Entry Pattern Learning** (BROKEN):
   - Source: `entry_chart_patterns` table
   - Status: ❌ EMPTY - Not being populated
   - Impact: Entry AI cannot learn from historical patterns

2. **Exit Pattern Learning** (BROKEN):
   - Source: `exit_chart_patterns` table
   - Status: ❌ EMPTY - Not being populated
   - Impact: Exit AI cannot learn from chart-based reversals

3. **Exit Decision Learning** (WORKING):
   - Source: `exit_signals` table
   - Status: ✅ 42 rows - Actively populated
   - Impact: AI learns from exit decisions and outcomes

4. **Performance Analysis** (CORRUPTED):
   - Source: `token_performance` table
   - Status: ⚠️ 2 rows - Corrupted data (LYNX market cap, QCAT ROI)
   - Impact: Investment calculator and performance metrics unreliable

### What AI Learning Actually Needs:

1. **Entry Decision Context** → `exit_signals.entry_*` columns ✅
2. **Exit Decision Context** → `exit_signals.exit_*` columns ✅
3. **AI Reasoning** → `exit_signals.ai_exit_reasoning` ✅
4. **Outcome Classification** → `exit_signals.outcome_category` ✅
5. **Technical Patterns** → `entry_chart_patterns` + `exit_chart_patterns` ❌ EMPTY
6. **Post-Exit Validation** → `exit_chart_patterns.roi_after_exit_*` ❌ EMPTY

---

## Root Cause of Data Corruption

### LYNX Market Cap Corruption
**Corrupted Value**: $178,283,028
**Correct Value**: ~$235,000
**Root Cause**: Bot read `fdv` instead of `marketCap` from DexScreener API
**When Saved**: Before market cap bug fix (Oct 30, 2025)
**Impact**: 759x inflation, ROI calculations completely wrong

### QCAT ROI Corruption  
**Corrupted Value**: +13.52% ROI
**Correct Value**: -100% ROI (rug pull)
**Root Cause**: Liquidity state not updated when liquidity=0, rug detection never triggered
**When Saved**: Before rug detection bug fix (Oct 30, 2025)
**Impact**: AI learning sees rug pull as profitable trade

### Why This Happened:
1. **No Data Validation**: Values saved directly from API without sanity checks
2. **Timestamp Race**: Data corruption bugs existed before fixes deployed
3. **No Rollback**: Corrupted data persists in production database

---

## Deployment Log Search Keywords

To validate data and investigate corruption in production logs, search for:

### For LYNX (Iberian Lynx):
```
LYNX
71xBjAC32xhBR8HmR05dgZe
market_cap
fdv
178283028
261435
exit_signals
token_performance
```

### For QCAT (Quantum Cat):
```
QCAT
EDfca4j65Gdc8LumXUdgMpU9
Liquidity=$0
zero_liquidity_count
rug
exit_signals
token_performance
13.52
-100
```

### General Validation:
```
_update_token_performance
Saved exit signal to database
market_cap vs fdv
current_liquidity update
zero_liquidity_count
```

---

## Recommendations

### Immediate Actions:
1. ✅ **FIXED**: Market cap reading (now reads `marketCap` first)
2. ✅ **FIXED**: Rug detection (now updates state on valid zeros)
3. ⚠️ **TODO**: Add data validation before database writes (sanity checks)
4. ⚠️ **TODO**: Clean corrupted production data for LYNX and QCAT

### Schema Improvements:
1. **Consider removing `token_performance`**: Generates corruption-prone denormalized views
2. **Populate `entry_chart_patterns`**: Critical for entry AI learning
3. **Populate `exit_chart_patterns`**: Critical for exit AI learning  
4. **Add database constraints**: CHECK constraints for ROI ranges, market cap minimums
5. **Implement background jobs**: Post-exit tracking for `roi_after_exit_1h/24h`

### Data Quality:
1. Add validation layer before all database writes
2. Implement sanity checks (market cap >0, ROI >-100%, liquidity ≥0)
3. Log warnings when data looks suspicious (market cap >$1B, ROI >10000%)
4. Add database triggers for data integrity enforcement

---

## Summary

The database architecture has **significant redundancy** between `exit_signals` and `token_performance`, with the latter being:
- More complex to maintain
- Limited to 3 exits
- Prone to corruption (as evidenced by LYNX and QCAT)

**AI learning is partially broken** - entry and exit chart pattern tables are empty, disabling pattern-based learning.

**The bug fixes deployed today** prevent future corruption, but existing production data remains corrupted and requires manual cleanup or regeneration from `exit_signals` source data.

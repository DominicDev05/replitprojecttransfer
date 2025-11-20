# AI Exit & Take-Profit Strategy - Technical Deep Dive
## Comprehensive System Documentation for Expert Review

**Purpose:** This document provides a complete technical breakdown of the AI-powered exit strategy, scoring mechanisms, and learning systems for Pump.fun memecoin trading. Use this to identify improvements and optimize profit-taking behavior.

**Last Updated:** November 20, 2025  
**Status:** PRODUCTION - Active Issues Identified

---

## Table of Contents
1. [System Overview](#system-overview)
2. [Exit Decision Architecture](#exit-decision-architecture)
3. [Scoring Systems Deep Dive](#scoring-systems-deep-dive)
4. [Context-Driven TP Scheduler](#context-driven-tp-scheduler)
5. [Technical Context Service](#technical-context-service)
6. [AI Learning Systems](#ai-learning-systems)
7. [Critical Issues & Bugs](#critical-issues--bugs)
8. [Code Flow Examples](#code-flow-examples)
9. [Recommendations for Improvement](#recommendations-for-improvement)

---

## 1. System Overview

### High-Level Philosophy
**Goal:** Take profits at market peaks using qualitative chart analysis while avoiding premature exits during normal memecoin volatility.

**Design Principles:**
- ✅ NO hard-coded ROI thresholds (user requirement)
- ✅ Context-driven decisions (bullish/bearish/exhausted)
- ✅ Multi-layered safety (AI + fallback trailing stops)
- ✅ Adaptive learning from post-exit performance

### Architecture Components
```
Entry Signal (≥65% AI confidence + ≥9 conviction)
    ↓
Token Monitoring Manager (continuous monitoring)
    ↓
┌─────────────────────────────────────────────────┐
│     AI Exit Decision Engine (Primary)          │
│  - Exit Score Composer                         │
│  - HOLD Score Composer                         │
│  - Context Classifier                          │
│  - TP Scheduler                                │
└─────────────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────────────┐
│     Fallback Trailing Stop (Secondary)         │
│  - ATH tracking                                │
│  - Drawdown monitoring                         │
│  - TPScheduler gating                          │
└─────────────────────────────────────────────────┘
    ↓
Exit Signal (TP_1, TP_2, TP_3, or SELL)
    ↓
Passive Learning Tracker (7-day post-exit monitoring)
```

---

## 2. Exit Decision Architecture

### 2.1 Decision Flow (`ai_exit_decision_engine.py`)

**Main Entry Point:** `should_exit_position(token_data) → (should_exit, action_type, reasoning)`

**Decision Logic:**
```python
1. Calculate exit_scores for all exit types:
   - PARTIAL_10 (10% position exit)
   - PARTIAL_25 (25% position exit)
   - PARTIAL_40 (40% position exit)
   - FULL_EXIT (100% position exit)

2. Calculate hold_score (reasons to stay in position)

3. Find best_exit_score from all exit types

4. Compare: best_exit_score vs hold_score
   - If (best_exit_score - hold_score) ≥ 0.40:
       → EXIT with best exit type
   - Else:
       → HOLD (continue monitoring)

5. TP Scheduler Gate:
   - All TP signals check TPScheduler.should_fire_tp()
   - Context must shift bearish for TP to execute
```

**Key Threshold:** Exit gap must be **≥0.40** to trigger exit
- Example: exit=0.60, hold=0.15 → gap=0.45 → EXIT ✅
- Example: exit=0.50, hold=0.90 → gap=-0.40 → HOLD ❌

---

## 3. Scoring Systems Deep Dive

### 3.1 Exit Score Composition (`exit_score_composer.py`)

**Weighted Components:**
```python
exit_score = (
    trend_score * 0.20 +          # Price trend direction
    structure_score * 0.20 +      # Support/resistance breaks
    momentum_score * 0.15 +       # Momentum exhaustion
    volume_score * 0.15 +         # Volume drying up
    ml_risk_score * 0.15 +        # ML-based risk prediction
    reversal_score * 0.15         # Reversal pattern detection
)
```

**Component Details:**

#### Trend Score (20% weight)
```python
# From technical_context_service.py
if trend_direction == "bearish":
    trend_score = 0.8
elif trend_direction == "neutral":
    trend_score = 0.5
else:  # bullish
    trend_score = 0.2
```

#### Structure Score (20% weight)
```python
# Support/resistance break penalty
if price_below_support:
    structure_score = -0.6  # Strong sell signal
elif near_resistance:
    structure_score = 0.3   # Approaching exit zone
else:
    structure_score = 0.0
```

#### Momentum Score (15% weight)
```python
# From momentum analysis
if momentum < -0.2:
    momentum_score = 0.8  # Losing momentum fast
elif momentum > 0.3:
    momentum_score = 0.2  # Still strong
else:
    momentum_score = 0.5
```

#### ML Risk Score (15% weight)
```python
# From dump_depth_predictor.py
risk_factors = {
    'velocity': 'rapid_decline',      # +3 points
    'acceleration': 'accelerating_down',  # +2 points
    'ath_dump': 'moderate',           # +2 points
    'reversal_risk': 'moderate'       # +1 point
}
# Total: 8/10 points = 0.80 risk score
```

---

### 3.2 HOLD Score Composition (`ai_exit_decision_engine.py`)

**Base HOLD Score:**
```python
base_hold = 1.0 - exit_score  # Inverse of exit score
```

**Additive Boosts (🚨 CRITICAL - Source of Current Bug):**
```python
# 1. Chart-Aware HOLD Boost
if structure_score >= 0:  # ANY non-negative structure
    hold_boost += 0.5  # "Chart looks stable, don't sell"

# 2. Near-Entry Protection
if minutes_since_entry < 15 and current_loss < 0.15:
    hold_boost += 0.3  # "Too early to exit small loss"

# 3. Momentum Continuation Boost
if momentum > 0.3:
    hold_boost += 0.2  # "Strong momentum, stay in"

# Final HOLD Score
hold_score = min(1.0, base_hold + total_boosts)
```

**🔴 IDENTIFIED BUG:**
- These boosts NEVER turn off when ROI > 25%
- Token at +90% ROI still gets +0.5 chart boost
- Result: HOLD score stays at 0.9 even during clear exhaustion

---

### 3.3 Current Scoring Example (Token "23" at +90% ROI)

**Production Logs Show:**
```
Exit Score Breakdown:
- trend: 0.35 * 0.20 = 0.070
- structure: 0.00 * 0.20 = 0.000
- momentum: 0.60 * 0.15 = 0.090
- volume: 0.40 * 0.15 = 0.060
- ml_risk: 0.10 * 0.15 = 0.015
- reversal: 0.20 * 0.15 = 0.030
─────────────────────────────
Total Exit Score: 0.265

Base HOLD: 1.0 - 0.265 = 0.735
+ Chart Boost: +0.500 (structure >= 0)
+ Momentum Boost: +0.200 (momentum positive)
─────────────────────────────
Total HOLD Score: 1.000 (capped)

Gap: 0.265 - 1.000 = -0.735 (need 0.40 to exit)
Decision: HOLD ❌

ACTUAL OUTCOME: Token dumped from +90% to -13%
```

---

## 4. Context-Driven TP Scheduler

### 4.1 Philosophy (`tp_scheduler.py`)

**Design Goal:** Replace hard-coded ROI/time thresholds with qualitative context analysis.

**Key Concept:** Each TP requires a NEW bearish signal or context shift.

### 4.2 Context Classification (`context_classifier.py`)

**Aggregates Multiple Signals:**
```python
def classify_context(token_data) → (context, bearishness_score):
    
    # Collect signals from:
    signals = {
        'trend': analyze_trend(),          # Bullish/bearish/neutral
        'structure': check_support(),       # Breaks/holds
        'momentum': measure_momentum(),     # Gaining/losing
        'volume': analyze_volume(),         # Expanding/contracting
        'multi_timeframe': check_mtf()      # 5m, 1h, 4h alignment
    }
    
    # Calculate bearishness (0.0 = very bullish, 1.0 = very bearish)
    bearishness = weighted_average(signals)
    
    # Classify context
    if bearishness > 0.75:
        return "very_bearish", bearishness
    elif bearishness > 0.55:
        return "bearish", bearishness
    elif bearishness < 0.35:
        return "bullish", bearishness
    else:
        return "neutral", bearishness
```

### 4.3 TP Firing Logic

**TP1 (First 40% Exit):**
```python
def should_fire_tp1(current_context, roi_pct):
    # Requirements:
    # 1. Currently profitable (roi > 0)
    # 2. Context turns bearish while in profit
    
    if roi_pct <= 0:
        return False
        
    if current_context in ["bearish", "very_bearish"]:
        return True  # Take 40% off at first bearish signal
    
    return False
```

**TP2 (Second 40% Exit):**
```python
def should_fire_tp2(current_context, state):
    # Requirements:
    # 1. TP1 already fired
    # 2. Context MORE bearish than at TP1
    #    OR new high + reversal risk
    #    OR bullish recovery (take more profit)
    
    if not state.tp1_fired:
        return False
    
    bearishness_now = current_context.bearishness
    bearishness_at_tp1 = state.bearishness_at_tp1
    
    # More bearish than TP1
    if bearishness_now > bearishness_at_tp1 + 0.15:
        return True
    
    # New high with reversal risk
    if state.highest_price_since_tp1 > state.price_at_tp1 * 1.15:
        if bearishness_now > 0.5:  # Moderate bearish
            return True
    
    # Bullish recovery (lock in more)
    if current_context == "bullish" and roi_pct > 20:
        return True
    
    return False
```

**TP3 (Final 20% Exit):**
```python
def should_fire_tp3(current_context, state):
    # Requirements:
    # 1. TP1 and TP2 already fired
    # 2. Very bearish context
    #    OR activity dropping
    #    OR stagnation (no new highs in 2+ hours)
    
    if not (state.tp1_fired and state.tp2_fired):
        return False
    
    # Very bearish
    if current_context.bearishness > 0.75:
        return True
    
    # Activity exhaustion
    if state.volume_declining and state.momentum < 0:
        return True
    
    # Stagnation check
    hours_since_last_tp = (now - state.last_tp_time) / 3600
    if hours_since_last_tp > 2 and not state.made_new_high:
        return True
    
    return False
```

### 4.4 Context State Persistence

**Saved to TrackingState JSON:**
```json
{
  "token_address": "4wDBLK2S...",
  "context_at_tp1": {
    "classification": "bearish",
    "bearishness": 0.62,
    "trend": "neutral",
    "momentum": 0.45
  },
  "bearishness_at_tp1": 0.62,
  "price_at_tp1": 0.00015,
  "highest_price_since_tp1": 0.00018,
  "highest_price_since_tp2": null,
  "tp1_fired_at": 1700501234,
  "tp2_fired_at": null,
  "tp3_fired_at": null,
  "last_tp_time": 1700501234
}
```

**🚨 CRITICAL LIMITATION:** Context snapshots rely on `ContextClassifier` getting fresh technical scores. If technical scores are cached/stale, context never changes.

---

## 5. Technical Context Service

### 5.1 Purpose (`technical_context_service.py`)

Provides chart analysis scores used by ContextClassifier and scoring systems.

### 5.2 Caching Implementation

**🔴 IDENTIFIED BUG - Stale Cache:**
```python
class TechnicalContextService:
    def __init__(self):
        self.cache = {}  # {cache_key: (scores, timestamp)}
        self.cache_ttl = 60  # 60 seconds
    
    def get_technical_scores(self, token_data):
        # Generate cache key
        cache_key = f"{token_data['address']}_{int(time.time() / 60)}"
        
        # Check cache
        if cache_key in self.cache:
            cached_scores, cached_time = self.cache[cache_key]
            if time.time() - cached_time < self.cache_ttl:
                return cached_scores  # 🚨 Returns same scores for 60s
        
        # Calculate fresh scores
        scores = self._analyze_charts(token_data)
        
        # Store in cache
        self.cache[cache_key] = (scores, time.time())
        
        return scores
```

**Problem:**
- Cache key includes `int(time.time() / 60)` → same key for entire minute
- During pumps, monitoring checks every 5-30 seconds
- All checks within same minute get IDENTICAL scores
- Production logs show: `trend=0.35, structure=0.00, momentum=0.60` for HOURS

**Why This Breaks TP System:**
1. Context never changes (always sees same scores)
2. `ContextClassifier` never detects bearish shift
3. `TPScheduler` conditions never met
4. TPs never fire even at exhaustion

---

### 5.3 Score Calculation (`_analyze_charts`)

**Trend Score:**
```python
def calculate_trend_score(candles):
    # Uses 1h candles for trend
    h1_change = (current_price - price_1h_ago) / price_1h_ago
    
    if h1_change > 0.2:
        return 0.8, "bullish"
    elif h1_change < -0.1:
        return 0.2, "bearish"
    else:
        return 0.5, "neutral"
```

**Structure Score:**
```python
def calculate_structure_score(candles, support, resistance):
    current_price = candles[-1].close
    
    # Below support = bearish
    if current_price < support * 0.98:
        return -0.6
    
    # At resistance = cautious
    if current_price > resistance * 0.98:
        return 0.4
    
    # Between support/resistance = neutral
    return 0.0
```

**Momentum Score:**
```python
def calculate_momentum_score(candles):
    # Uses 5m candles for momentum
    recent_velocity = (current_price - price_5m_ago) / price_5m_ago
    
    if recent_velocity > 0.05:
        return 0.8  # Strong momentum
    elif recent_velocity < -0.03:
        return 0.2  # Losing momentum
    else:
        return 0.5  # Neutral
```

---

## 6. AI Learning Systems

### 6.1 Learning Architecture

**Three-Stage Learning Loop:**
```
Stage 1: Entry Pattern Learning
    ↓
Stage 2: Real-Time Exit Decision
    ↓
Stage 3: Post-Exit Performance Tracking (7 days)
    ↓
    ↓ (Feedback Loop)
    ↓
Stage 1: Improve Future Entries/Exits
```

### 6.2 Database Schema (`models.py`)

**Exit Signals Table** (Complete Learning Record)
```python
class ExitSignal(db.Model):
    # Entry metrics (for pattern matching)
    entry_timestamp = DateTime
    entry_price = Float
    entry_market_cap = Float
    entry_social_score = Float
    entry_conviction_score = Integer
    entry_ai_confidence = Float
    
    # Exit metrics (what we did)
    exit_timestamp = DateTime
    exit_price = Float
    exit_roi_pct = Float  # ROI at our exit
    max_roi_pct = Float   # Peak ROI we achieved
    exit_type = String    # TP_1, TP_2, TP_3, SELL
    
    # AI decision context (why we exited)
    ai_exit_reasoning = Text
    ai_exit_confidence = Float
    chart_pattern = String
    trend_direction = String
    
    # 📚 POST-EXIT LEARNING (passive tracker updates)
    roi_7d_later = Float           # What ROI was 7 days later
    missed_roi_pct = Float         # Profit we missed (7d_roi - exit_roi)
    learning_outcome = String      # "sold_too_early", "sold_perfectly"
    exit_quality_score = Float     # 0-100 score
    ai_learned_at = DateTime       # When learning completed
```

### 6.3 Passive Learning Tracker (`exit_strategy_ai_learning.py`)

**Purpose:** Monitor tokens for 7 days after exit to learn if we exited too early/late.

**Learning Process:**
```python
def passive_learning_update(exit_signal_id):
    """Called daily for 7 days after exit"""
    
    signal = db.query(ExitSignal).filter_by(id=exit_signal_id).first()
    
    # Fetch current price
    current_data = fetch_token_data(signal.token_address)
    
    # Calculate current ROI from entry
    current_roi = (current_data.price - signal.entry_price) / signal.entry_price * 100
    
    # Update tracking fields
    if current_roi > signal.roi_7d_later:
        signal.roi_7d_later = current_roi  # Track peak after exit
    
    # On day 7, calculate learning outcome
    if days_since_exit == 7:
        missed_profit = signal.roi_7d_later - signal.exit_roi_pct
        
        # Classify outcome
        if missed_profit > 50:
            signal.learning_outcome = "sold_too_early"
            signal.exit_quality_score = 30
        elif missed_profit > 20:
            signal.learning_outcome = "could_have_held_longer"
            signal.exit_quality_score = 60
        elif abs(missed_profit) < 10:
            signal.learning_outcome = "sold_at_good_time"
            signal.exit_quality_score = 85
        else:  # Token dumped after we exited
            signal.learning_outcome = "sold_perfectly"
            signal.exit_quality_score = 100
        
        signal.ai_learned_at = datetime.utcnow()
        db.commit()
        
        # Feed into ML model for future predictions
        update_ml_patterns(signal)
```

### 6.4 Learning Pattern Matching

**How AI Uses Past Exits:**
```python
def find_similar_past_exits(current_token):
    """Find similar historical exits to learn from"""
    
    similar_exits = db.query(ExitSignal).filter(
        # Similar market cap
        ExitSignal.entry_market_cap.between(
            current_token.market_cap * 0.7,
            current_token.market_cap * 1.3
        ),
        # Similar social score
        ExitSignal.entry_social_score.between(
            current_token.social_score - 10,
            current_token.social_score + 10
        ),
        # Similar chart pattern
        ExitSignal.chart_pattern == current_token.chart_pattern,
        # Learning completed
        ExitSignal.ai_learned_at.isnot(None)
    ).all()
    
    # Analyze outcomes
    early_exits = [e for e in similar_exits if e.learning_outcome == "sold_too_early"]
    perfect_exits = [e for e in similar_exits if e.learning_outcome == "sold_perfectly"]
    
    # If similar tokens pumped after exit, be more patient
    if len(early_exits) > len(perfect_exits):
        return "increase_hold_patience"
    else:
        return "maintain_current_strategy"
```

---

## 7. Critical Issues & Bugs

### 🔴 Issue #1: HOLD Boosts Override Exit Signals During Pumps

**Bug Location:** `ai_exit_decision_engine.py` - HOLD score composition

**Problem:**
```python
# Current Code (BROKEN):
if structure_score >= 0:  # ❌ Always true except support breaks
    hold_boost += 0.5

if minutes_since_entry < 15 and current_loss < 0.15:
    hold_boost += 0.3  # ❌ Never checks if ROI > 0
```

**Impact:**
- Token at +90% ROI gets +0.5 chart boost (structure_score = 0.0)
- HOLD score reaches 0.9-1.0
- Exit score stays at 0.05-0.3
- Gap never reaches 0.40 threshold
- System holds through entire dump

**Evidence:**
- Token "23": +90% → -13% (held for 8 hours, never took TP)
- Token "4biz": +100% → -7% (held 0.6 hours, no TP)

**Fix Required:**
```python
# Proposed Fix:
if structure_score >= 0 and roi_pct < 25:  # ✅ Only boost if not in big profit
    hold_boost += 0.5

if minutes_since_entry < 15 and current_loss < 0.15 and roi_pct < 10:
    hold_boost += 0.3  # ✅ Disable boost once profitable
```

---

### 🔴 Issue #2: Technical Scores Cached and Never Update

**Bug Location:** `technical_context_service.py` - Cache implementation

**Problem:**
```python
# Current Code (BROKEN):
cache_key = f"{token_address}_{int(time.time() / 60)}"  # ❌ Same key for 60s
```

**Impact:**
- All monitoring checks within same minute get identical scores
- `trend=0.35, structure=0.00, momentum=0.60` repeated for hours
- ContextClassifier never sees bearish shift
- TPScheduler conditions never met
- TPs never fire

**Evidence:**
Production logs show same scores across entire 8-hour monitoring period.

**Fix Required:**
```python
# Proposed Fix Option 1: No caching
def get_technical_scores(self, token_data):
    return self._analyze_charts(token_data)  # Fresh every time

# Proposed Fix Option 2: 5-second cache with price hash
cache_key = f"{token_address}_{current_price}_{int(time.time() / 5)}"
```

---

### 🔴 Issue #3: Exit Score Weights Too Weak vs HOLD Boosts

**Bug Location:** `exit_score_composer.py` - Component weights

**Problem:**
```python
# Current Weights:
ml_risk_score * 0.15    # ❌ Only 15% of total exit score
reversal_score * 0.15   # ❌ Only 15% of total exit score

# Meanwhile:
hold_boost = 0.5 + 0.3 = 0.8  # ❌ Can add 80% to HOLD score
```

**Impact:**
- Even when dump predictor shows `"rapid_decline" + "ath_dump: moderate"`
- ML risk contributes only 0.15 * 0.8 = 0.12 to exit score
- HOLD boosts add 0.8 directly
- Exit score can't overcome HOLD score

**Fix Required:**
```python
# Proposed Fix: Rebalance weights
ml_risk_score * 0.25       # ✅ Increase from 15% to 25%
reversal_score * 0.20      # ✅ Increase from 15% to 20%

# AND reduce HOLD boosts when in profit
max_hold_boost = 0.3 if roi_pct > 25 else 0.8
```

---

### 🟡 Issue #4: Database Schema Error

**Bug Location:** SQL queries in logs

**Problem:**
```sql
-- ❌ Column 'symbol' doesn't exist in exit_signals table
SELECT ... token_symbol ...  -- Actual column name
-- vs
SELECT ... symbol ...        -- What some queries try to use
```

**Impact:**
- Doesn't block real-time exits
- May affect analytics/learning queries
- Could prevent AI from loading similar past exits

**Fix Required:**
Audit all SQL queries to use correct column name: `token_symbol` not `symbol`

---

## 8. Code Flow Examples

### 8.1 Successful TP Flow (Expected)

```
1. Entry at $100K market cap, ROI = 0%
   ├─ HOLD boost: 0.8 (near entry protection)
   └─ Exit score: 0.1 → HOLD (gap = -0.7)

2. Pump to $150K, ROI = +50%
   ├─ Technical scores: trend=0.6, momentum=0.7
   ├─ Context: "bullish" (bearishness=0.3)
   └─ Exit score: 0.2, HOLD: 0.7 → HOLD (gap = -0.5)

3. Peak at $200K, ROI = +100%
   ├─ Technical scores: trend=0.4, momentum=0.3 (slowing)
   ├─ Context shifts: "bearish" (bearishness=0.65)
   ├─ TPScheduler: should_fire_tp1() = True ✅
   └─ TP1 fired: Exit 40% at +100% ROI

4. Pullback to $170K, ROI = +70% (on remaining 60%)
   ├─ Context: MORE bearish (bearishness=0.75)
   ├─ TPScheduler: should_fire_tp2() = True ✅
   └─ TP2 fired: Exit 40% more at +70% ROI

5. Dump to $120K, ROI = +20% (on remaining 20%)
   ├─ Context: "very_bearish" (bearishness=0.85)
   ├─ TPScheduler: should_fire_tp3() = True ✅
   └─ TP3 fired: Exit final 20% at +20% ROI

Weighted Average Exit ROI: 40%×100% + 40%×70% + 20%×20% = 72% ✅
```

### 8.2 Actual Production Flow (Broken)

```
1. Entry at $110K, ROI = 0%
   ├─ HOLD boost: 0.8
   └─ Exit score: 0.1 → HOLD ✅

2. Pump to $200K, ROI = +90%
   ├─ Technical scores: trend=0.35, structure=0.0, momentum=0.6 (CACHED)
   ├─ Context: "neutral" (bearishness=0.45) ❌ Should be bullish
   ├─ HOLD boost: 0.5 (structure >= 0) ❌ Should be disabled
   ├─ Exit score: 0.27, HOLD: 0.90 → HOLD ❌ Should be TP1
   └─ TPScheduler: should_fire_tp1() = False ❌ Context not bearish

3. Start of dump to $170K, ROI = +55%
   ├─ Technical scores: STILL SAME (trend=0.35, momentum=0.6) ❌ Cache stale
   ├─ Context: STILL "neutral" ❌ Should be bearish
   ├─ Dump predictor: "rapid_decline, ath_dump: moderate" ✅ Correct
   ├─ But ML risk weight (0.15) too weak vs HOLD boosts (0.8)
   ├─ Exit score: 0.38, HOLD: 0.85 → HOLD ❌
   └─ TPScheduler: still False ❌

4. Dump to $96K, ROI = -13%
   ├─ Fallback trailing stop triggers (61.9% drawdown from ATH)
   └─ SELL signal: -13% final ROI ❌ Should have exited at +90%

Actual Exit ROI: -13% ❌
Missed Profit: 103% (90% - (-13%))
```

---

## 9. Recommendations for Improvement

### Priority 1: Fix HOLD Boost Logic ⚡ CRITICAL

**Current Problem:** Boosts never turn off during profits

**Recommendation:**
```python
def calculate_hold_score(self, token_data, exit_score):
    base_hold = 1.0 - exit_score
    total_boost = 0.0
    
    roi_pct = token_data.get('roi_pct', 0)
    tp_count = token_data.get('tp_count', 0)
    
    # Chart-aware boost: ONLY if not in major profit
    if structure_score >= 0 and roi_pct < 25 and tp_count == 0:
        total_boost += 0.5
        logger.info("Chart boost applied (ROI below 25%)")
    
    # Near-entry protection: ONLY if actually near entry AND not profitable
    minutes_since_entry = (time.time() - token_data['entry_time']) / 60
    if minutes_since_entry < 15 and roi_pct < 5:
        total_boost += 0.3
        logger.info("Near-entry protection applied")
    
    # Momentum boost: Reduce if already took profits
    if momentum_score > 0.3 and tp_count == 0:
        total_boost += 0.2
    elif momentum_score > 0.3 and tp_count < 2:
        total_boost += 0.1  # Reduced boost after TP1
    
    # Cap total boost based on ROI
    if roi_pct > 50:
        total_boost = min(total_boost, 0.2)  # Max 0.2 boost when up 50%+
    
    return min(1.0, base_hold + total_boost)
```

---

### Priority 2: Fix Technical Score Caching ⚡ CRITICAL

**Current Problem:** Scores cached for 60s, never update during volatility

**Recommendation Option A - No Cache:**
```python
def get_technical_scores(self, token_data):
    # No caching - always fresh
    return self._analyze_charts(token_data)
```

**Recommendation Option B - Smart Cache:**
```python
def get_technical_scores(self, token_data):
    current_price = token_data.get('current_price', 0)
    entry_price = token_data.get('entry_price', 0)
    roi_pct = ((current_price - entry_price) / entry_price) * 100
    
    # Cache key includes price movement
    cache_key = f"{token_data['address']}_{int(roi_pct/5)}_{int(time.time()/5)}"
    # Invalidates every 5 seconds OR every 5% price move
    
    if cache_key in self.cache:
        return self.cache[cache_key]
    
    scores = self._analyze_charts(token_data)
    self.cache[cache_key] = scores
    
    # Evict old cache entries
    if len(self.cache) > 100:
        oldest_key = min(self.cache.keys())
        del self.cache[oldest_key]
    
    return scores
```

---

### Priority 3: Rebalance Scoring Weights 🔥 HIGH

**Current Problem:** Exit components too weak vs HOLD boosts

**Recommendation:**
```python
# OLD WEIGHTS:
exit_score = (
    trend * 0.20 +
    structure * 0.20 +
    momentum * 0.15 +
    volume * 0.15 +
    ml_risk * 0.15 +
    reversal * 0.15
)

# NEW WEIGHTS:
exit_score = (
    trend * 0.15 +          # Reduce (lagging indicator)
    structure * 0.15 +      # Reduce (can be stable during pump)
    momentum * 0.20 +       # Increase (leading indicator)
    volume * 0.15 +         # Keep (important)
    ml_risk * 0.25 +        # INCREASE (ML predictions are valuable)
    reversal * 0.10         # Reduce (often false signals)
)
```

---

### Priority 4: Add Exhaustion Detector 🔥 HIGH

**Current Gap:** System doesn't explicitly detect pump exhaustion

**Recommendation - New Component:**
```python
class ExhaustionDetector:
    """Detect when a pump is running out of steam"""
    
    def detect_exhaustion(self, token_data, candles):
        exhaustion_score = 0.0
        
        # 1. Volume Divergence (price up, volume down)
        if self._is_volume_divergence(candles):
            exhaustion_score += 0.3
            logger.info("📉 EXHAUSTION: Volume divergence detected")
        
        # 2. Momentum Deceleration (still positive but slowing)
        if self._is_momentum_decelerating(candles):
            exhaustion_score += 0.25
            logger.info("📉 EXHAUSTION: Momentum decelerating")
        
        # 3. Multiple Rejections at Resistance
        if self._multiple_resistance_rejections(candles):
            exhaustion_score += 0.25
            logger.info("📉 EXHAUSTION: Multiple resistance rejections")
        
        # 4. RSI Divergence (price higher, RSI lower)
        if self._rsi_divergence(candles):
            exhaustion_score += 0.20
            logger.info("📉 EXHAUSTION: RSI divergence")
        
        return min(1.0, exhaustion_score)

# Add to exit score composition:
exhaustion_score * 0.15  # New component
```

---

### Priority 5: Dynamic Exit Threshold 💡 MEDIUM

**Current Problem:** Fixed 0.40 gap threshold may be too high

**Recommendation:**
```python
def calculate_exit_threshold(self, token_data):
    """Dynamic threshold based on position state"""
    
    roi_pct = token_data.get('roi_pct', 0)
    tp_count = token_data.get('tp_count', 0)
    time_held_hours = token_data.get('time_held_hours', 0)
    
    base_threshold = 0.40
    
    # Lower threshold if in big profit (easier to exit)
    if roi_pct > 100:
        base_threshold = 0.25  # More sensitive exits
    elif roi_pct > 50:
        base_threshold = 0.30
    
    # Lower threshold if held long time
    if time_held_hours > 12:
        base_threshold *= 0.8  # 20% easier to exit
    
    # Lower threshold after TPs (partial exits de-risk)
    if tp_count >= 1:
        base_threshold = 0.30  # Easier to exit remaining position
    
    return base_threshold
```

---

### Priority 6: Improve TP Scheduler Context Detection 💡 MEDIUM

**Current Problem:** Relies on technical scores that are cached/stale

**Recommendation:**
```python
class ImprovedContextClassifier:
    """Context classification with direct price action analysis"""
    
    def classify_context(self, token_data, candles):
        # Don't rely solely on cached technical scores
        # Calculate fresh signals directly from price action
        
        current_price = candles[-1].close
        
        # Direct momentum calculation
        price_5m_ago = candles[-6].close  # 6 candles back (5min chart)
        price_15m_ago = candles[-16].close
        
        momentum_5m = (current_price - price_5m_ago) / price_5m_ago
        momentum_15m = (current_price - price_15m_ago) / price_15m_ago
        
        # Direct volume analysis
        recent_volume = sum(c.volume for c in candles[-6:])  # Last 5min
        older_volume = sum(c.volume for c in candles[-12:-6])  # Prior 5min
        volume_change = recent_volume / older_volume if older_volume > 0 else 1.0
        
        # Direct price action
        recent_high = max(c.high for c in candles[-6:])
        recent_low = min(c.low for c in candles[-6:])
        
        # Calculate bearishness directly
        bearishness = 0.0
        
        if momentum_5m < -0.02:  # Declining
            bearishness += 0.25
        
        if momentum_15m < -0.05:  # Strong decline
            bearishness += 0.25
        
        if volume_change < 0.7:  # Volume dropping
            bearishness += 0.20
        
        if current_price < recent_high * 0.95:  # Rejected from high
            bearishness += 0.15
        
        if momentum_5m < 0 and momentum_15m < 0:  # Downtrend confirmed
            bearishness += 0.15
        
        # Classify
        if bearishness > 0.75:
            return "very_bearish", bearishness
        elif bearishness > 0.55:
            return "bearish", bearishness
        elif bearishness < 0.30:
            return "bullish", bearishness
        else:
            return "neutral", bearishness
```

---

### Priority 7: Add Confidence Decay Over Time 💡 LOW

**Idea:** Reduce HOLD confidence as position ages

**Recommendation:**
```python
def apply_time_decay_to_hold(self, hold_score, time_held_hours):
    """Reduce HOLD confidence for aging positions"""
    
    if time_held_hours < 2:
        return hold_score  # No decay
    
    # Decay factor: 5% per hour after 2 hours
    decay = 0.05 * (time_held_hours - 2)
    decayed_score = hold_score * (1.0 - min(decay, 0.30))  # Max 30% decay
    
    logger.info(f"Time decay applied: {hold_score:.2f} → {decayed_score:.2f} ({time_held_hours:.1f}h)")
    return decayed_score
```

---

## 10. Testing & Validation Plan

### Test Case 1: Replay Failed Trades
```python
# Replay token "23" with fixes applied
test_data = {
    'entry_price': 0.000110,
    'peak_price': 0.000209,  # +90% ROI
    'final_price': 0.000096,  # -13% ROI
    'candles': load_production_candles('4wDBLK2S')
}

expected_results = {
    'tp1_should_fire_at_roi': 80-90,   # Near peak
    'tp2_should_fire_at_roi': 50-60,   # During pullback
    'tp3_should_fire_at_roi': 20-30,   # Final exit
    'final_weighted_roi': '>40%'       # Much better than -13%
}
```

### Test Case 2: Validate Cache Invalidation
```python
# Ensure technical scores update during volatility
monitoring_pass_1 = get_technical_scores(token_data)  # ROI = +10%
time.sleep(30)  # Wait 30 seconds
token_data['current_price'] *= 1.5  # Simulate 50% pump
monitoring_pass_2 = get_technical_scores(token_data)  # ROI = +65%

assert monitoring_pass_1 != monitoring_pass_2, "Scores should update!"
```

### Test Case 3: HOLD Boost Disabling
```python
# Verify boosts turn off at high ROI
token_data = {'roi_pct': 80, 'structure_score': 0.0}
hold_score = calculate_hold_score(token_data, exit_score=0.3)

assert hold_score < 0.5, "HOLD should be low when ROI > 50%"
```

---

## 11. Monitoring & Observability

### Key Metrics to Log

**Every Monitoring Check:**
```python
logger.info(f"""
🔍 EXIT ANALYSIS for {symbol}
├─ ROI: {roi_pct:.1f}% (Peak: {max_roi_pct:.1f}%)
├─ Time Held: {time_held_hours:.1f}h
├─ Technical Scores:
│  ├─ Trend: {trend:.2f} ({trend_direction})
│  ├─ Structure: {structure:.2f}
│  ├─ Momentum: {momentum:.2f}
│  └─ [FRESH: {not_from_cache}]  # ← Critical to log!
├─ Context: {context_classification} (bearishness: {bearishness:.2f})
├─ Exit Score: {exit_score:.3f}
│  ├─ Components: trend={t}, struct={s}, momentum={m}, vol={v}, ml={ml}, rev={r}
│  └─ Best Type: {best_exit_type}
├─ HOLD Score: {hold_score:.3f}
│  ├─ Base: {base_hold:.3f}
│  ├─ Chart Boost: {chart_boost:.2f} [reason]
│  ├─ Near-Entry Boost: {entry_boost:.2f} [reason]
│  └─ Momentum Boost: {momentum_boost:.2f} [reason]
├─ Gap: {gap:.3f} (threshold: {threshold:.2f})
└─ Decision: {'EXIT' if gap >= threshold else 'HOLD'}
""")
```

---

## Summary for Your Expert Friend

**What's Working:**
✅ Context-driven TP scheduler (good design)
✅ Database learning system (complete 7-day tracking)
✅ Multi-layered safety (AI + fallback)
✅ No hard-coded thresholds (flexible)

**What's Broken (Critical Bugs):**
🔴 HOLD boosts stay active during 90%+ pumps → blocks all exits
🔴 Technical scores cached for 60s → context never updates → TPs never fire
🔴 Exit score weights too weak vs HOLD boosts → even dump signals can't overcome

**Impact:**
- Token "23": +90% ROI → -13% final (missed 103% profit)
- Token "4biz": +100% ROI → -7% final (missed 107% profit)
- 0% of TPs fired when they should have

**Quick Wins:**
1. Disable HOLD boosts when ROI > 25% (5-minute fix)
2. Remove technical score cache or reduce to 5s (5-minute fix)
3. Increase ML risk weight from 0.15 to 0.25 (1-minute fix)

**Strategic Improvements:**
1. Add exhaustion detector (volume divergence, momentum deceleration)
2. Dynamic exit thresholds (lower when in profit)
3. Time decay on HOLD confidence (reduce grip as position ages)

**Expected Outcome After Fixes:**
- Capture 60-80% of peak ROI (vs current -10% to -15%)
- TP1 fires at 70-90% ROI (peak detection)
- TP2 fires at 40-60% ROI (pullback protection)
- TP3 fires at 15-30% ROI (final cleanup)
- Weighted average exit: 50-70% ROI (vs current losses)

---

**Questions for Expert Review:**

1. Is 0.40 exit gap threshold too conservative? Should it be dynamic?
2. Are HOLD boost values (0.5, 0.3, 0.2) appropriate for memecoins?
3. Should we add volume-weighted exit scoring (higher volume = trust exit signal more)?
4. Is 7-day passive learning sufficient or should we extend to 14/30 days?
5. Should TP percentages (40%/40%/20%) be dynamic based on conviction score?
6. Any other signals we're missing for pump exhaustion detection?

---

**End of Technical Report**
Generated: November 20, 2025
For review by expert memecoin trader & programmer

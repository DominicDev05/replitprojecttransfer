# Current Exit AI System Analysis

## Overview
This document describes how the exit AI currently works, including all decision points, thresholds, and logic paths.

---

## Exit AI Pipeline (How Decisions Are Made)

### Stage 1: Token Monitoring Loop
**File**: `token_monitoring_manager.py`

**Frequency**: 
- Fast checks (10s) for tokens with recent price changes
- Slower checks (30-60s) for stabilized tokens

**Process**:
1. Fetch current price from DexScreener
2. Update state (current ROI, max ROI, drawdown from peak)
3. Check for hard stops (rug detection, 3 TPs already sent)
4. Run exit decision pipeline

---

### Stage 2: Exit Decision Pipeline
**File**: `ai_exit_decision_engine.py`

**Steps**:
1. **Gather Context** → Technical indicators, market data, position state
2. **Calculate Exit Scores** → Multiple scoring systems produce HOLD vs EXIT scores
3. **ML Pattern Analysis** → AI predicts if this looks like a good exit point
4. **Make Decision** → Combine all scores, decide HOLD/TP/SELL

---

## Current Hard-Coded Thresholds (What You're Concerned About)

### 1. Drawdown Guard (token_monitoring_manager.py, lines 1288-1369)

**Trigger**: Drawdown from peak ≥35%

**Logic**:
```python
if drawdown >= 35%:
    # Three paths to ALLOW exit:
    
    # Path 1: Standard Gates
    time_gate_met = hours_held >= 0.5  # 30 MINUTES MINIMUM ⚠️
    profit_gate_met = max_roi >= 30.0  # 30% MAX ROI MINIMUM ⚠️
    
    # Path 2: Fast Pump
    high_roi_achieved = max_roi >= 50.0  # 50% ROI THRESHOLD ⚠️
    
    # Path 3: Profit Protection
    in_profit_zone = current_roi >= 10.0  # 10% CURRENT ROI THRESHOLD ⚠️
    
    allow_exit = (
        (time_gate_met and profit_gate_met) or
        high_roi_achieved or
        (in_profit_zone and profit_gate_met)
    )
    
    if not allow_exit:
        # BLOCK EXIT - Force HOLD regardless of AI decision
        return
```

**Impact**: 
- ❌ Ignores AI completely when blocking
- ❌ Forces 30-minute minimum hold in some cases
- ❌ Has fixed 30%, 50%, 10% ROI thresholds

---

### 2. Take-Profit Levels (token_monitoring_manager.py, lines 1112-1262)

**Fixed TP Thresholds**:
```python
# TP_1: 80% ROI ⚠️
if current_roi >= 80 and not state.tp1_sent:
    send_tp1_signal()

# TP_2: 50% ROI ⚠️
if current_roi >= 50 and not state.tp2_sent:
    send_tp2_signal()

# TP_3: 25% ROI ⚠️
if current_roi >= 25 and not state.tp3_sent:
    send_tp3_signal()

# TP_4: 15% ROI ⚠️
if current_roi >= 15 and not state.tp4_sent:
    send_tp4_signal()
```

**Impact**:
- ❌ Fixed profit levels, not AI-driven
- ❌ Ignores market context (could TP at 80% when going to 200%)
- ❌ No learning from past performance

---

### 3. New Position HOLD Boost (exit_score_composer.py, lines 198-208)

**Logic**:
```python
position_age_minutes = (time.time() - entry_time) / 60

if position_age_minutes < 45:  # 45 MINUTE THRESHOLD ⚠️
    decay_factor = 1.0 - (position_age_minutes / 45)
    hold_boost = 0.30 * decay_factor  # FIXED +0.30 BOOST ⚠️
    
    # Adds boost to HOLD score regardless of AI prediction
```

**Impact**:
- ❌ Forces protection for first 45 minutes
- ❌ Fixed decay curve, not adaptive
- ❌ Overrides AI judgment

---

### 4. HOLD Boost Gating (ai_exit_decision_engine.py, lines 979-1029)

**Logic**:
```python
if current_roi >= 50:  # 50% ROI THRESHOLD ⚠️
    max_boost = 0.15  # HARD CAP ⚠️
elif current_roi >= 20:  # 20% ROI THRESHOLD ⚠️
    max_boost = 0.4
else:
    max_boost = 0.8

# Caps ALL HOLD boosts at these levels
```

**Impact**:
- ❌ Fixed ROI breakpoints (20%, 50%)
- ❌ Fixed cap values (0.15, 0.4, 0.8)
- ❌ Not learned from data

---

### 5. Exit Threshold Calculation (dynamic_exit_threshold.py)

**Logic**:
```python
base_threshold = 0.55  # FIXED BASE ⚠️

# Adjustments based on context
if current_roi > 100:  # 100% ROI THRESHOLD ⚠️
    threshold -= 0.10
elif current_roi > 50:  # 50% ROI THRESHOLD ⚠️
    threshold -= 0.05
    
if hours_held > 2:  # 2 HOUR THRESHOLD ⚠️
    threshold += 0.05
```

**Impact**:
- ❌ Fixed base threshold 0.55
- ❌ Fixed ROI breakpoints
- ❌ Fixed time breakpoints

---

### 6. ML Weight Distribution (exit_score_composer.py, lines 42-48)

**Fixed Weights**:
```python
weights = {
    'ml_risk': 0.25,        # FIXED ⚠️
    'momentum': 0.20,       # FIXED ⚠️
    'trend_exhaustion': 0.15,  # FIXED ⚠️
    'hold_time': 0.15,      # FIXED ⚠️
    'reversal': 0.15,       # FIXED ⚠️
    'continuation': 0.10    # FIXED ⚠️
}
```

**Impact**:
- ❌ Weights never adjust based on performance
- ❌ No learning which signals work best
- ❌ Fixed allocation regardless of market conditions

---

## AI Components (What IS Dynamic)

### 1. ML Pattern Similarity (ai_exit_decision_engine.py)
**What it does**: Compares current chart pattern to historical exits
**Output**: Risk score 0-1, predicted outcome

### 2. Technical Analysis (technical_context_service.py)
**What it does**: RSI, momentum, volume, support/resistance
**Output**: Context scores, no hard decisions

### 3. Exhaustion Detector (exhaustion_detector.py)
**What it does**: Detects if pump is running out of steam
**Output**: Exhaustion score 0-1

### 4. Reversal Detector (reversal_detector.py)
**What it does**: Multi-timeframe reversal detection
**Output**: Reversal probability 0-1

---

## Decision Flow (Current System)

```
1. Check Hard Stops
   ├─ Rug detected? → SELL immediately
   ├─ 3 TPs sent? → Stop monitoring
   └─ Continue...

2. Check Fixed TP Levels
   ├─ ROI ≥ 80%? → Send TP_1
   ├─ ROI ≥ 50%? → Send TP_2
   ├─ ROI ≥ 25%? → Send TP_3
   └─ Continue...

3. Check Drawdown Guard
   ├─ Drawdown ≥ 35%?
   │  ├─ Gates met? → Allow exit decision
   │  └─ Gates NOT met? → FORCE HOLD (ignore AI)
   └─ Continue...

4. Run AI Exit Decision
   ├─ Gather technical context
   ├─ Calculate exit scores
   ├─ Apply new position boost
   ├─ Apply HOLD boost caps
   ├─ Run ML pattern analysis
   ├─ Combine scores with fixed weights
   └─ Compare to dynamic threshold

5. Make Decision
   ├─ Exit score > threshold? → SELL
   └─ Exit score ≤ threshold? → HOLD
```

---

## Problems With Current System (Your Concerns)

### ❌ Problem 1: Fixed TP Levels
- TPs fire at 80%, 50%, 25% regardless of context
- Doesn't learn from outcomes
- Might TP at 80% when token goes to 300%

### ❌ Problem 2: Minimum Hold Times
- Drawdown guard forces 30-minute minimum in some cases
- New position boost protects first 45 minutes
- Prevents AI from exiting even if it predicts dump

### ❌ Problem 3: Hard-Coded Thresholds
- 35% drawdown trigger
- 30%, 50%, 10% ROI gates
- 20%, 50% HOLD boost breakpoints
- All fixed, never adaptive

### ❌ Problem 4: No Learning
- Weights never adjust based on what works
- Thresholds never optimize based on results
- System can't improve over time

### ❌ Problem 5: AI Override
- Drawdown guard can completely ignore AI decision
- TP levels bypass AI completely
- HOLD boosts can force hold against AI judgment

---

## What You Probably Want (Based on "NO hard-coded thresholds")

### ✅ Pure AI-Driven System
- AI decides when to exit based on pattern analysis
- No fixed TP levels - AI predicts optimal exit points
- No minimum hold times - AI can exit in 5 minutes if it sees dump coming
- No fixed thresholds - all decisions based on learned patterns

### ✅ Adaptive Learning
- System learns from every exit outcome
- Weights adjust based on what signals work best
- Thresholds optimize based on performance data
- Continuous improvement over time

### ✅ Context-Aware Decisions
- Consider market conditions (trending up/down)
- Consider token characteristics (volume, volatility)
- Consider historical patterns (what happened to similar tokens)
- Make decision based on full context, not fixed rules

---

## Key Questions for You

1. **Take-Profit System**: 
   - Should AI predict exit points dynamically? (no fixed 80%, 50%, 25%)
   - Or remove TP concept entirely, just SELL when AI says exit?

2. **Drawdown Protection**:
   - Remove completely? (let AI decide even at -30% after 5 min)
   - Or keep but make it AI-driven? (AI decides if drawdown is risky or recoverable)

3. **New Position Protection**:
   - Remove completely? (AI can exit 2 minutes after entry if it sees dump)
   - Or keep but make it adaptive? (learn how much protection is optimal)

4. **Exit Threshold**:
   - Should be purely AI confidence-based? (exit if AI >X% confident it's a dump)
   - Or keep dynamic threshold but make it learned? (optimize threshold based on outcomes)

5. **Learning System**:
   - Should weights auto-adjust based on what works?
   - Should thresholds optimize themselves?
   - How aggressive should learning be?

---

## Files Involved

**Core Exit Logic**:
- `token_monitoring_manager.py` - Main loop, TP checks, drawdown guard
- `ai_exit_decision_engine.py` - AI decision pipeline, HOLD boost caps
- `exit_score_composer.py` - Score combination, weights, new position boost

**Supporting Systems**:
- `technical_context_service.py` - TA indicators
- `dynamic_exit_threshold.py` - Threshold calculation
- `exhaustion_detector.py` - Pump exhaustion detection
- `reversal_detector.py` - Reversal pattern detection
- `hold_time_decay.py` - Time-based adjustments

---

## Next Steps

**Tell me**:
1. Which hard-coded elements to remove completely
2. Which to keep but make AI-driven/adaptive
3. How aggressive the AI should be (can it exit 5 min after entry?)
4. How the learning system should work

Then I'll implement your vision of a pure AI-driven exit system.

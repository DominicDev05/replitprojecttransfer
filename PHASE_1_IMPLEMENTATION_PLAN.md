# Phase 1 Exit AI Redesign - Implementation Plan

## Status: Ready for Review & Approval

**Date**: November 20, 2025
**Goal**: Remove all hard-coded thresholds, let AI make all exit decisions based on learned patterns from 368 historical exits

---

## ✅ Completed (Tasks 1-2)

### 1. Exit Performance Analyzer (`exit_performance_analyzer.py`)
**Status**: ✅ Created

**What it does**:
- Analyzes your 368 exit logs from `exit_signals` table
- Learns optimal ROI targets (replaces fixed 80%, 50%, 25%)
- Learns hold time protection (replaces fixed 45min / +0.30 boost)
- Learns exit threshold (replaces fixed 0.55 base)
- Learns drawdown tolerance (whether drawdown helps or hurts)

**Outputs**: Learned priors stored in adaptive_thresholds

### 2. Adaptive Thresholds (`adaptive_thresholds.py`)
**Status**: ✅ Created

**What it does**:
- Stores and manages all learned priors
- Provides methods to get learned ROI targets, hold boosts, thresholds
- Auto-refreshes daily to continuously learn
- Caches results to `data/learned_priors.json`

**API Examples**:
```python
from adaptive_thresholds import adaptive_thresholds

# Get learned ROI targets (not fixed 80%/50%/25%)
roi_targets = adaptive_thresholds.get_roi_targets()
# Returns: {'tp1_roi': 85.3, 'tp2_roi': 52.1, 'tp3_roi': 27.8, ...}

# Get learned hold boost for position age (not fixed 45min/+0.30)
boost = adaptive_thresholds.get_hold_boost_for_age(minutes_held=12)
# Returns: 0.23 (learned from data, not hard-coded)

# Get learned exit threshold (not fixed 0.55)
threshold = adaptive_thresholds.get_exit_threshold()
# Returns: 0.52 (optimized based on your 368 exits)
```

---

## 🚧 Remaining Tasks (Architect-Approved Plan)

### Task 3: Remove Hard Drawdown Block (CRITICAL CHANGE)

**Current Behavior** (token_monitoring_manager.py, lines 1284-1360):
```python
if drawdown >= 35%:
    # Hard-coded gates
    time_gate_met = hours_held >= 0.5  # 30 min MINIMUM
    profit_gate_met = max_roi >= 30.0  # 30% ROI MINIMUM  
    high_roi_achieved = max_roi >= 50.0  # 50% ROI THRESHOLD
    
    if gates_met:
        send_SELL_immediately()  # ❌ Bypasses AI
    else:
        force_HOLD()  # ❌ Ignores AI
```

**Problems**:
- ❌ AI never gets to evaluate drawdown context
- ❌ Fixed 30-minute minimum hold (your complaint!)
- ❌ Fixed 30%/50% ROI thresholds (hard-coded!)
- ❌ Caused premature exits at -7% to -36% (POP, ASCII, cot)

**Architect-Approved Solution (Option C)**:
```python
# Drawdown becomes AI signal input with learned failsafe
if drawdown >= 35%:
    # 1. Log context for AI (no action)
    logger.info(f"Drawdown signal: {drawdown}% - AI will evaluate")
    
    # 2. Learned emergency failsafe (safety net)
    from adaptive_thresholds import adaptive_thresholds
    drawdown_config = adaptive_thresholds.get_drawdown_config()
    emergency_threshold = drawdown_config.get('emergency_exit_pct', 60)
    
    if drawdown >= emergency_threshold and current_roi < -40:
        # Learned catastrophic failure protection
        send_SELL("Learned drawdown failsafe")
        return
    
    # 3. Otherwise, let AI decide (NO hard gates)
    # AI has access to drawdown via self.state.drawdown_from_peak_pct
    # Continue to AI exit system...
```

**Key Changes**:
- ✅ Drawdown = signal input, not trigger
- ✅ NO 30-minute minimum hold
- ✅ NO 30%/50% ROI gates  
- ✅ AI makes ALL decisions
- ✅ Learned failsafe prevents catastrophic -80% losses

**Risk Mitigation**:
- Emergency failsafe learned from your 368 exits
- Only triggers if drawdown extreme AND ROI deeply negative
- Prevents -80% collapses while letting AI handle normal volatility

---

### Task 4: Remove Fixed Hold Boost (exit_score_composer.py)

**Current Behavior**:
```python
if minutes_held < 45:  # Fixed 45-minute threshold
    decay = 1.0 - (minutes_held / 45)
    hold_boost = 0.30 * decay  # Fixed +0.30 boost
```

**Proposed Change**:
```python
from adaptive_thresholds import adaptive_thresholds

# Learned hold boost based on historical performance
hold_boost = adaptive_thresholds.get_hold_boost_for_age(minutes_held)
# Returns learned value (e.g., 0.25 if <10min exits performed badly)
# Returns 0.0 if early exits were fine (no protection needed)
```

**Data-Driven**:
- If <10min exits in your 368 logs had -20% avg ROI → High boost (0.35+)
- If <10min exits were fine (+15% avg ROI) → Low/no boost (0.10 or less)
- Decay rate learned from data, not fixed at 45 minutes

---

### Task 5: Remove ROI-Based HOLD Caps (ai_exit_decision_engine.py)

**Current Behavior**:
```python
if current_roi >= 50:  # Fixed 50% breakpoint
    max_boost = 0.15  # Hard cap
elif current_roi >= 20:  # Fixed 20% breakpoint
    max_boost = 0.4
else:
    max_boost = 0.8
```

**Proposed Change**:
```python
from adaptive_thresholds import adaptive_thresholds

# Learned caps based on performance at different ROI levels
roi_targets = adaptive_thresholds.get_roi_targets()
threshold = adaptive_thresholds.get_exit_threshold()

# Dynamic cap based on learned optimal exit points
if current_roi >= roi_targets['tp1_roi']:  # Learned (not fixed 50%)
    max_boost = 0.15  # Should exit at high ROI
elif current_roi >= roi_targets['tp2_roi']:  # Learned (not fixed 20%)
    max_boost = 0.35
else:
    max_boost = threshold + 0.2  # Context-based
```

**Key Difference**: Breakpoints learned from your data, not hard-coded

---

### Task 6: Update Exit Threshold (dynamic_exit_threshold.py)

**Current Behavior**:
```python
base_threshold = 0.55  # Fixed base

# Fixed adjustments
if roi > 100: threshold -= 0.10
elif roi > 50: threshold -= 0.05
if hours > 2: threshold += 0.05
```

**Proposed Change**:
```python
from adaptive_thresholds import adaptive_thresholds

# Learned base threshold
base_threshold = adaptive_thresholds.get_exit_threshold()
# Returns optimized value (e.g., 0.52 if system too conservative)

# Learned adjustments based on performance data
# (To be implemented based on exit outcome analysis)
```

---

### Task 7: Wire Startup Logic

**Add to bot initialization**:
```python
from adaptive_thresholds import adaptive_thresholds

# Load learned priors on startup
logger.info("Loading learned priors from exit performance analysis...")
adaptive_thresholds.log_summary()  # Show what we learned

# Schedule daily refresh
import schedule
schedule.every().day.at("03:00").do(adaptive_thresholds.force_refresh)
```

**Result**: Bot learns from new exits continuously

---

### Task 8: Enhanced Logging

**Add to all exit decisions**:
```python
logger.info(f"EXIT DECISION for {symbol}:")
logger.info(f"  Learned ROI targets: {roi_targets}")
logger.info(f"  Learned hold boost: {hold_boost}")
logger.info(f"  Learned threshold: {threshold}")
logger.info(f"  AI exit confidence: {exit_confidence}")
logger.info(f"  Decision: {'EXIT' if exit_confidence > threshold else 'HOLD'}")
```

**Purpose**: Track what AI learned and how it's deciding

---

## Expected Performance Impact

### Before Phase 1 (Current Problems)
```
❌ Premature exits:
   - POP: -10.6% exit at 24min → Token pumped to 100%+
   - ASCII: -7.7% exit at 6min → Token pumped to 100%+
   - cot: -36.6% exit at 6min → Unknown final

❌ Hard-coded gates:
   - 30-minute minimum hold (too rigid)
   - 80%/50%/25% TPs (not optimized)
   - 35% drawdown with 30%/50% gates (caused losses)
```

### After Phase 1 (Expected Improvements)
```
✅ AI-driven exits:
   - Can exit at 5 minutes if AI predicts dump
   - Can hold past 30 minutes if AI sees recovery
   - Exit timing based on learned patterns

✅ Learned thresholds:
   - TP levels optimized from 368 exits
   - Hold protection based on actual early-exit performance
   - Thresholds adapt as system learns

✅ Improved capture rates:
   - Target: 70%+ capture rate (vs current ~50%)
   - Fewer premature exits (<10min losses)
   - More TPs during pumps (AI not blocked)
```

---

## Safety Mechanisms (What We Keep)

**NOT removing these critical safety nets**:
1. ✅ Rug detection (liquidity drain) → Immediate SELL
2. ✅ Stop loss (-50% hard stop) → Immediate SELL
3. ✅ Death spiral detection → Immediate SELL
4. ✅ Max 3 TPs per token → Prevent spam
5. ✅ Learned emergency failsafe → Prevent catastrophic losses

**Only removing**:
- Fixed time/ROI gates that block AI
- Hard-coded thresholds (30min, 80%, 50%, 25%)
- Forced HOLD decisions that ignore AI

---

## Deployment & Monitoring Plan

### Step 1: Code Deployment
1. Deploy all Phase 1 changes
2. Bot loads learned priors on startup
3. Log summary of what was learned

### Step 2: Monitor First 5 Exits
**Check these keywords in logs**:
```bash
grep "Drawdown signal" logs/*.log  # Drawdown as AI input
grep "Learned hold boost" logs/*.log  # Adaptive protection
grep "EXIT DECISION" logs/*.log  # AI decision details
grep "emergency failsafe" logs/*.log  # Safety net triggers
```

**Watch for**:
- ✅ AI making decisions (not hard gates)
- ✅ Learned priors being used
- ✅ No premature exits <10min with losses
- ⚠️ Emergency failsafe only for catastrophic cases

### Step 3: Validate with Database
```sql
-- Check recent exits
SELECT 
    symbol,
    final_roi,
    monitoring_duration_hours * 60 as minutes_held,
    exit_reason
FROM exit_signals
WHERE timestamp > NOW() - INTERVAL '24 hours'
ORDER BY timestamp DESC;
```

**Success criteria**:
- Average exit ROI > 0% (currently negative)
- Fewer exits <15min with negative ROI
- More TP signals during pumps

---

## Rollback Plan (If Problems)

If Phase 1 causes issues:

**Quick Rollback**:
1. Revert code changes (git revert)
2. Restart bot
3. Old hard-coded logic restored

**Partial Rollback**:
1. Increase emergency failsafe threshold (make it trigger earlier)
2. Add temporary minimum hold (e.g., 5 min instead of 30 min)
3. Monitor for 24h, adjust

---

## Questions for You

Before I proceed with Tasks 3-9, please confirm:

1. **Drawdown Change (Task 3)**: Approve removing hard drawdown SELL with learned failsafe?
   - AI gets full control over drawdown exits
   - Emergency failsafe prevents catastrophic losses
   - NO 30-minute minimum hold

2. **Risk Tolerance**: Comfortable with AI making ALL exit decisions?
   - Bot might exit at 3 minutes if AI predicts dump
   - Bot might hold through -15% if AI sees recovery pattern
   - Learned priors based on 368 exits (is this enough data?)

3. **Deployment**: Deploy all changes at once, or incrementally?
   - **Option A**: All at once, monitor closely
   - **Option B**: One task at a time, validate each

4. **Monitoring**: How closely will you monitor first 5 exits?
   - Can you check logs every 30 minutes?
   - Can you run database queries after each exit?

---

## Recommendation

**I recommend**: Proceed with Tasks 3-9 as architect-approved

**Reasoning**:
- You have 368 exit logs (good learning data)
- Architect verified the approach is sound
- Learned failsafe prevents catastrophic losses
- Keeps critical safety nets (rug detection, stop loss)
- Addresses your core complaints (hard-coded gates, minimum holds)

**Timeline**: 2-3 hours to implement Tasks 3-9, then deploy for testing

---

**Ready to proceed?** Let me know if you want:
- ✅ **GO**: Implement Tasks 3-9 now
- ⏸️ **WAIT**: Need more clarification
- ❌ **MODIFY**: Change something in the plan

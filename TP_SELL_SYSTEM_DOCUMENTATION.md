# Take Profit & Sell System Documentation
**Date**: February 1, 2026  
**Version**: 2.0  

---

# PART 1: SIMPLE VERSION (For You)

## How It Works in Plain English

When you buy a token, the bot starts watching it. It needs to decide two things:
1. **When to take profit** (the token is going UP)
2. **When to cut losses** (the token is going DOWN)

---

## The 3 Modes (How the Bot Treats Each Token)

Think of these like "protection levels":

### MODE A - Weak Token (Tight Leash)
- **When**: Token shows danger signs (liquidity dropping, holders leaving, whale dumping)
- **Stop-Loss**: -15% (sells quickly if losing)
- **Take Profit**: Earlier and smaller chunks

### MODE B - Normal Token (Standard Protection)
- **When**: Token looks healthy but normal
- **Stop-Loss**: -22% with a "wait and see" period
- **Take Profit**: Standard levels

### MODE C - Runner Token (Let It Run!)
- **When**: Token is pumping hard (already +40% or more) OR high ignition score
- **Stop-Loss**: No fixed percentage - uses "structure breaks" instead
- **Take Profit**: Lets winners run much longer (up to +500%)

---

## Take Profit Levels (When the Bot Sells for Profit)

| Mode | TP1 | TP2 | TP3 | TP4 | Full Exit |
|------|-----|-----|-----|-----|-----------|
| **MODE A** (Weak) | +25% | +40% | +60% | - | +100% |
| **MODE B** (Normal) | +30% | +50% | +75% | +120% | +180% |
| **MODE C** (Runner) | +40% | +80% | +150% | +300% | +500% |

At each level, the bot sells a portion (15-35%) and keeps the rest running.

---

## Stop-Loss (When the Bot Cuts Losses)

| Mode | What Happens |
|------|--------------|
| **MODE A** | Sells at -15% immediately |
| **MODE B** | Waits a bit at -15%, then sells at -22% if no recovery |
| **MODE C** | Watches for "structure breaks" (price patterns showing weakness) |

---

## FAILSAFE (Emergency Stop)

If something goes really wrong:
- **First 45 minutes**: Disabled (gives the token time to stabilize)
- **After 45 minutes**: Kicks in at these levels:
  - MODE A: -25%
  - MODE B: -35%
  - MODE C: -45%
- **Absolute disaster stop**: -65% (always fires, no matter what)

---

## What Data It Uses

1. **Current Price** - From DexScreener (every 15-30 seconds)
2. **Entry Price** - What you bought at
3. **ROI %** - How much you're up or down
4. **Support Level** - The lowest recent price (floor)
5. **Higher-Low** - Is price making higher bottoms? (bullish)
6. **Volume** - Is buying pressure still there?
7. **Liquidity** - Is the pool still healthy?
8. **AI Analysis** - Pattern recognition from past trades

---

## The Current Problem (Why Exits Are Broken)

**Problem 1**: The bot sells after just 2 candle closes (2 minutes!). That's way too fast.

**Problem 2**: Telegram isn't sending the signals (API error), so you don't see when it buys/sells.

**What Should Happen**: The bot should wait at least 10-15 minutes before making structural exit decisions.

---

---

# PART 2: DETAILED EXPERT VERSION

## System Architecture Overview

The exit system is a multi-layered architecture designed to balance profit-taking with loss minimization. It operates within `token_monitoring_manager.py` and leverages `layered_exit_system.py` for mode classification and exit logic.

---

## Core Components

### 1. Mode Classification System (`LayeredExitSystem.classify_stop_mode()`)

Each token is assigned one of three stop modes based on real-time analysis:

**StopMode.MODE_A_HARD** (Weak Token)
- Triggered by CRITICAL signals (any one):
  - Liquidity dropped >30% from entry
  - Whale dump detected (>5% single sell)
  - Holder exodus (holders dropping rapidly)
  - Honeypot flags detected
- Also triggered by 2+ NON-CRITICAL weakness signals:
  - Volume declining
  - RSI overbought
  - Negative price slope
  - Distribution phase detected
- Stop behavior: Hard -15% stop, no cooldown

**StopMode.MODE_B_SOFT** (Healthy Token)
- Default mode for tokens without critical weakness
- Applies when:
  - No critical signals detected
  - <2 weakness signals
  - Healthy volume and liquidity
- Stop behavior: Soft -22% stop with 15-minute cooldown period
- MODE_B also uses volatility-aware structural exits

**StopMode.MODE_C_TRAILING** (Runner Token)
- Triggered by:
  - ROI >= 40% (automatic upgrade)
  - High ignition score (>=70) at entry
  - TP1+ already taken (profit secured)
- Stop behavior: Structural exits only (no fixed percentage)
- Exits on: Higher-low breaks, volume collapse, drawdown from local high

---

### 2. Take Profit Engine (`_check_take_profit_signals()`)

Operates on a tiered percentage system based on current mode:

**MODE_A Take Profit Levels:**
```python
25: {'action': TP15, 'cumulative': 15},   # Sell 15% at +25%
40: {'action': TP25, 'cumulative': 40},   # Sell 25% at +40%
60: {'action': TP25, 'cumulative': 65},   # Sell 25% at +60%
100: {'action': TP35, 'cumulative': 100}, # Full exit at +100%
```

**MODE_B Take Profit Levels:**
```python
30: {'action': TP15, 'cumulative': 15},   # Sell 15% at +30%
50: {'action': TP25, 'cumulative': 40},   # Sell 25% at +50%
75: {'action': TP15, 'cumulative': 55},   # Sell 15% at +75%
120: {'action': TP25, 'cumulative': 80},  # Sell 25% at +120%
180: {'action': TP35, 'cumulative': 100}, # Full exit at +180%
```

**MODE_C Take Profit Levels:**
```python
40: {'action': TP15, 'cumulative': 15},   # Safety skim at +40%
80: {'action': TP15, 'cumulative': 30},   # TP2 at +80%
150: {'action': TP25, 'cumulative': 55},  # TP3 at +150%
300: {'action': TP25, 'cumulative': 80},  # TP4 at +300%
500: {'action': TP35, 'cumulative': 100}, # Full exit at +500%
```

---

### 3. Stop-Loss Engine (`_apply_hybrid_stop()`)

**MODE_A Logic:**
```python
if current_roi <= -15.0:
    # Immediate SELL signal
    return FULL_EXIT
```

**MODE_B Logic (Volatility-Aware):**
```python
# Primary: Structure break detection
if closes_below_higher_low >= 2:  # <-- CURRENT ISSUE: Too few closes
    return FULL_EXIT  # "MODE_B STRUCTURE BREAK: 2 closes below HL"

# Secondary: Hard floor
if current_roi <= -22.0:
    return FULL_EXIT
```

**MODE_C Logic (Structural Only):**
```python
# No fixed percentage stop
# Evaluates:
# - Higher-low break (price making lower-lows)
# - Volume collapse (buying pressure gone)
# - Drawdown from local high (-10% from peak after TP taken)
```

---

### 4. FAILSAFE System

Operates as a last-resort protection layer:

```python
FAILSAFE_COOLDOWN_MINUTES = 45  # Disabled for first 45 min

FAILSAFE_THRESHOLDS = {
    'MODE_A_HARD': -25.0,
    'MODE_B_SOFT': -35.0,
    'MODE_C_TRAILING': -45.0,
}

ABSOLUTE_DISASTER_STOP = -65.0  # Always fires
```

Logic flow:
1. Check if monitoring time < 45 minutes → Skip FAILSAFE
2. If monitoring time >= 45 minutes:
   - Check current ROI against mode-specific threshold
   - If breached → FULL_EXIT
3. If ROI <= -65% → FULL_EXIT (regardless of everything)

---

### 5. Support Break Kill-Switch

Monitors support level violations:

```python
# Time gate: 10 minutes minimum hold before kill-switch can fire
if minutes_held < 10:
    return SKIP  # Allow normal volatility

# Severe break override: 30%+ below support always fires
if percent_below_support >= 30:
    return FULL_EXIT  # Likely rug/exploit

# Normal support break: Start 3-minute timer
if price < support * 0.98:
    start_support_break_timer()
    if no_reclaim_in_3_minutes:
        return FULL_EXIT
```

---

## Data Sources Used

| Data Point | Source | Update Frequency |
|------------|--------|------------------|
| Current Price | DexScreener API | Every 15-30 seconds |
| Market Cap | DexScreener API | Every 15-30 seconds |
| Liquidity | DexScreener API | Every 15-30 seconds |
| OHLCV Candles | DexPaprika API | 1-minute candles |
| Holder Count | Helius/SolScan API | On-demand |
| Support/Resistance | ChartAnalyzer | Calculated from candles |
| Higher-Low Detection | Internal logic | Real-time |
| AI Exit Decision | ai_exit_decision_engine.py | Every monitoring tick |

---

## Current Issues Identified

### Issue 1: Premature Structure Break Exits

**Location**: `layered_exit_system.py` and/or `token_monitoring_manager.py`

**Problem**: The condition `closes_below_higher_low >= 2` fires after just 2 candles (2 minutes with 1-min candles).

**Evidence**:
- MoltNet: Exited at +6.7% after 1.5 minutes (went to +100%)
- Moltmint: Exited at -28.4% after 1 minute (went to +160%)
- Open.fun: Exited at -17.1% after ~1 minute (went to +70%)

**Required Fix**:
1. Increase candle requirement from 2 to 4-5 closes
2. Add minimum hold time (10-15 minutes) before structural exits can fire

### Issue 2: Telegram API_ERROR_400

**Location**: `unified_sender.py:_send_telegram_message()`

**Problem**: Messages use Markdown formatting (`**bold**`) but likely missing `parse_mode` parameter.

**Evidence**: All signals show `"error": "API_ERROR_400"` in telegram_audit_log

**Required Fix**: Add `parse_mode="Markdown"` to the Telegram API request payload.

---

## Signal Flow (Expected Behavior)

```
Token Enters Monitoring
        ↓
Mode Classification (A/B/C)
        ↓
Monitoring Loop (every 15-30 seconds):
    1. Fetch current price from DexScreener
    2. Calculate ROI
    3. Check Take Profit levels → If hit, send TP signal
    4. Check Stop-Loss conditions → If hit, send SELL signal
    5. Check FAILSAFE (after 45 min) → If hit, send SELL signal
    6. AI Exit Engine evaluation → If SELL recommended, evaluate
    7. Repeat
        ↓
Exit Signal Generated
        ↓
Send to Telegram (BUY/SELL/TP)
        ↓
Stop Monitoring
```

---

## Code File Locations

| Function | File | Line (Approx) |
|----------|------|---------------|
| Mode Classification | `layered_exit_system.py` | ~440-610 |
| Take Profit Levels | `layered_exit_system.py` | ~240-270 |
| Hybrid Stop Logic | `layered_exit_system.py` | ~730-880 |
| FAILSAFE | `token_monitoring_manager.py` | ~1990-2100 |
| Support Break Timer | `token_monitoring_manager.py` | ~1020-1050 |
| Telegram Sending | `unified_sender.py` | ~2140-2200 |
| AI Exit Decisions | `ai_exit_decision_engine.py` | Throughout |

---

## Recommended Fixes Summary

1. **Fix Telegram**: Add `parse_mode="Markdown"` to `_send_telegram_message()`
2. **Minimum Hold Time**: Add 10-15 minute gate before structural exits
3. **Increase Candle Count**: Require 4-5 closes below HL instead of 2
4. **Entry Acceptance Period**: 5-minute grace period after entry

---

*Documentation prepared February 1, 2026*

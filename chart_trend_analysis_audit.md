# Chart Trend Analysis / Death Spiral Filter — Full Audit

**Date:** April 8, 2026
**Scope:** How the chart trend analysis and death spiral filter works, where it sits, what it blocks, and potential issues.

---

## 1. WHERE IT SITS IN THE PIPELINE

The chart trend check runs in `start_bot.py` at line 1182, **BEFORE the security gate**.

**Full pipeline order:**
1. Token discovery (DexScreener)
2. Basic filters (liquidity, market cap, age)
3. Volume manipulation guards
4. Real-time market validation
5. **>>> CHART TREND ANALYSIS (line 1182) <<<** — Death spiral + chart safety
6. **>>> CHART SAFETY FILTER (line 1198) <<<** — `should_block_signal()` second pass
7. Security gate (Pump.fun security checks)
8. AI decision agent OR legacy entry gates

**Impact:** Any token killed here never reaches the security gate or AI agent. If this filter is too aggressive, it silently removes potential winners before they get evaluated properly.

---

## 2. WHAT EXACTLY GETS BLOCKED

There are **TWO sequential chart checks** that run back-to-back:

### Check 1: Death Spiral Filter (line 1190)
```python
if trend_direction == 'death_spiral' or trend_score <= -4:
```
Blocks if EITHER condition is true:
- `trend_direction == 'death_spiral'` (detected by death_signals >= 4)
- `trend_score <= -4` (composite score from direction + lifecycle + penalties)

### Check 2: should_block_signal() (line 1198)
Runs immediately after. Blocks on ANY of these:
- `trend_direction == 'death_spiral'` (DUPLICATE of Check 1)
- `peak_distance > 80` (80%+ down from peak)
- `h1_change < -40` (40%+ drop in last hour)
- `trend_score <= -4` (DUPLICATE of Check 1)
- `lifecycle_stage == 'death'` (lifecycle classified as dead)

**FINDING: Check 1 and Check 2 overlap significantly.** Death spiral and trend_score <= -4 are checked twice. The only UNIQUE blocks from Check 2 are: peak_distance > 80%, h1_change < -40%, and lifecycle == 'death'.

---

## 3. HOW DEATH SPIRAL IS DETECTED

In `chart_analyzer.py` lines 2525-2539, a point system:

| Condition | Points | What it means |
|-----------|--------|---------------|
| peak_distance > 85% | +2 | Token crashed 85%+ from its high |
| change_h1 < -50% | +2 | Flash crash: 50%+ drop in 1 hour |
| change_h4 < -70% | +2 | Sustained collapse: 70%+ drop in 4 hours |
| price_slope < 0 AND short_momentum < 0 | +1 | Consistent downtrend |

**Trigger: death_signals >= 4**

So the minimum combos to trigger death_spiral:
- peak_distance > 85% (2pts) + h1 < -50% (2pts) = 4 ✓
- peak_distance > 85% (2pts) + h4 < -70% (2pts) = 4 ✓
- h1 < -50% (2pts) + h4 < -70% (2pts) = 4 ✓
- peak_distance > 85% (2pts) + negative slope+momentum (1pt) + ANY other = 4+ ✓
- h1 < -50% (2pts) + negative slope (1pt) + negative momentum (1pt) = 4 ✓ 
  - Wait, slope and momentum are checked as ONE condition (+1 total), so this combo = 3 pts, NOT enough

The thresholds were calibrated for memecoins (raised from older defaults).

---

## 4. HOW TREND SCORE IS CALCULATED

In `chart_analyzer.py` lines 2618-2659:

```
trend_score = base_score(direction) + lifecycle_adjustment + peak_penalty
```

| Direction | Base Score |
|-----------|-----------|
| bullish | +3 |
| neutral | 0 |
| bearish | -3 |
| death_spiral | -5 |

| Lifecycle | Adjustment |
|-----------|------------|
| growth | +1 |
| birth | 0 |
| peak | -1 |
| decline | -1 |
| death | -2 |

| Peak Penalty | |
|---|---|
| peak_distance > 90% | -1 |

**Range: -5 to +3 (capped)**

### Score scenarios that trigger blocking (trend_score <= -4):
- death_spiral (-5) + anything = -5 or lower → always blocked
- bearish (-3) + decline (-1) = -4 → **BLOCKED**
- bearish (-3) + death (-2) = -5 → **BLOCKED**
- bearish (-3) + peak (-1) = -4 → **BLOCKED**
- neutral (0) + death (-2) + peak > 90% (-1) = -3 → PASSES
- bearish (-3) + birth (0) = -3 → PASSES
- bearish (-3) + growth (+1) = -2 → PASSES

**KEY FINDING:** A bearish token in decline, peak, OR death lifecycle stages gets blocked even without being a death spiral. Score = -4 from bearish (-3) + decline/peak (-1) is enough.

---

## 5. LIFECYCLE CLASSIFICATION ISSUES

`classify_lifecycle_stage()` (line 2579) uses these thresholds:

| Stage | Condition |
|-------|-----------|
| death | peak_distance > 80% OR change_h24 < -70% |
| decline | peak_distance > 50% OR change_h24 < -40% |
| peak | peak_distance > 20% AND change_h24 < -10% |
| growth | change_h24 > 50% AND volume_h24 > 100000 |
| birth | abs(change_h24) < 50% |

**PROBLEM 1: Pump.fun tokens routinely pull back 50-70% and recover.** A token at peak_distance = 55% is classified "decline" — then if it's also bearish (which it likely is in a pullback), it gets trend_score = -4 and is BLOCKED. This is a normal Pump.fun lifecycle, not necessarily a dead token.

**PROBLEM 2: `change_h24` and `change_h4` data may not exist.** When using real 1m candles (the primary path), the `calculate_trend_indicators_from_candles()` function only calculates `change_h1` (and extrapolates from 30m if needed). It does NOT calculate `change_h4` or `change_h24` at all. These default to 0 via `.get('change_h4', 0)`.

---

## 6. CRITICAL DATA GAP: Missing change_h4 and change_h24

### When real candles are used (primary path):
- `change_h1` ✅ calculated from candle data (line 612-628)
- `change_m5` ✅ calculated (line 631-634)
- `change_h4` ❌ NOT CALCULATED — defaults to 0
- `change_h24` ❌ NOT CALCULATED — defaults to 0
- `volume_h24` ❌ NOT CALCULATED — defaults to 0

### When DexScreener fallback is used:
- `change_h1` ✅ from DexScreener API
- `change_h4` ✅ from DexScreener API (line 509-513, timeframe 'h4')
- `change_h24` ✅ from DexScreener API
- `volume_h24` ✅ from DexScreener API

### Impact on death spiral detection:
When using real candles, `change_h4` is always 0. This means:
- The condition `change_h4 < -70` (worth 2 death_signals) **NEVER triggers** on the candle path
- Death spiral requires 4 signals, so losing this 2-point contributor makes it **harder to trigger**
- This doesn't necessarily make it wrong, but it means the system behaves differently depending on data source

### Impact on lifecycle classification:
When using real candles:
- `change_h24` is always 0, so `change_h24 < -70%` (death stage) never triggers from h24
- `change_h24 < -40%` (decline stage) never triggers from h24
- **Lifecycle classification relies entirely on peak_distance when candles are used**
- `volume_h24` is always 0, so the growth stage check (`change_h24 > 50% AND volume_h24 > 100000`) **NEVER triggers**
- Most tokens will fall into 'birth' (abs(change_h24) < 50 is true when change_h24 = 0)

**This means on the candle path, lifecycle is determined almost entirely by peak_distance_pct alone.**

---

## 7. PEAK DISTANCE CALCULATION — ONLY 1 HOUR WINDOW

When using real 1m candles (60 candles = 1 hour), `peak_distance_pct` is calculated as the drop from the highest close in those 60 candles.

**PROBLEM:** This is a 1-hour window. A token that peaked 3 hours ago and is now 60% down won't show up as 60% from peak — it'll show whatever happened in the last hour only. If the last hour was flat at the bottom, peak_distance might be 5%.

Conversely, a volatile token that spiked 10 minutes ago and dropped 50% in 10 minutes will show peak_distance = 50% even though it might just be a normal memecoin wick.

**When DexScreener fallback is used**, peak_distance is calculated from the max of 4-5 synthetic price points (m5, h1, h4, h6, h24 timeframes), giving a much broader view.

**Result: The two data paths produce fundamentally different peak_distance values.**

---

## 8. DOUBLE-BLOCKING ISSUE

The `should_block_signal()` function (line 3107) checks conditions that are ALREADY checked at line 1190:
- `death_spiral` → already blocked at 1190
- `trend_score <= -4` → already blocked at 1190

The only ADDITIONAL blocks from `should_block_signal()` are:
1. `peak_distance > 80%` — token crashed 80%+ from peak
2. `h1_change < -40%` — massive 1-hour drop (not as extreme as -50% death spiral threshold)
3. `lifecycle_stage == 'death'` — death lifecycle stage

These three conditions create a "wider net" beyond the death spiral. The 40% h1 drop in particular catches tokens that are dumping hard but haven't quite hit death spiral (which needs -50% h1).

---

## 9. REJECTION DATA ANALYSIS

Looking at historical rejection data across all available dates:

- Death spiral + chart safety rejections range from **1-51%** of all rejections on any given day
- Highest blocking days: Sep 14 (51.2%), Sep 16 (70.4%), Sep 17 (52.2%), Sep 24 (60.0%)
- On some days (Oct 6), chart_safety alone blocked 438 tokens (47.4% of all rejections)
- The filter is clearly active and blocking significant volume

**The "death lifecycle stage" sub-check is a significant contributor** — this catches tokens where peak_distance > 80% (regardless of whether they're actively dumping or just sitting at a low level after a previous dump that could recover).

---

## 10. KEY FINDINGS SUMMARY

### Finding 1: Data source inconsistency (SIGNIFICANT)
The candle-based path (primary) and DexScreener fallback path produce different indicator sets. When real candles are available, `change_h4`, `change_h24`, and `volume_h24` are all missing (default to 0). This means the death spiral, lifecycle classification, and bearish detection all behave differently depending on which data source was used. Two identical tokens could get different verdicts based on whether DexPaprika had candles or not.

### Finding 2: Lifecycle classification is over-aggressive for memecoins (SIGNIFICANT)
A peak_distance > 50% → "decline" stage. On Pump.fun, tokens routinely retrace 50-70% before their next leg up. Combined with a bearish trend (which a pullback naturally shows), this creates trend_score = -4, blocking the token before the AI ever sees it.

### Finding 3: Peak distance is only 1 hour deep on candle path (MODERATE)
When using 60 1m candles, the peak is only the highest price in the last hour. This misses the actual ATH for any token older than an hour, making peak_distance unreliable for older tokens. A token 80% off its 6-hour ATH but flat for the last hour will show a low peak_distance.

### Finding 4: Double-checking wastes no time but hides attribution (LOW)
The same conditions are checked at line 1190 (logged as DEATH_SPIRAL_FILTER) and again in `should_block_signal()` (logged as CHART_SAFETY_FILTER). The second check's unique additions (peak > 80%, h1 < -40%, lifecycle death) are reasonable but not logged distinctly from the duplicated checks.

### Finding 5: Bearish + peak/decline = silent block at -4 (SIGNIFICANT)
A token doesn't need to be a death spiral to be blocked. bearish (-3) + decline (-1) = -4 is enough. The bearish classification only needs 4 of: peak > 75%, h1 < -35%, h4 < -50%, negative slope, negative momentum. A healthy pullback on a memecoin easily hits 3-4 of these, especially combined with a >50% pullback triggering "decline" lifecycle.

### Finding 6: Growth stage almost never activates on candle path (MODERATE)
Growth requires `change_h24 > 50% AND volume_h24 > 100000`. On the candle path both are 0, so growth is impossible. Tokens will tend to be classified as 'birth' (change_h24 < 50 is trivially true when it's 0), which is neutral for scoring but means the lifecycle system isn't providing useful signal on the candle path.

---

## 11. IS IT "WORKING"?

**Technically yes — it's blocking tokens as designed.** The death spiral logic fires, the score math is correct, tokens get rejected.

**But it's probably over-blocking for Pump.fun memecoins because:**
1. The lifecycle thresholds (50% = decline) are too sensitive for the Pump.fun environment where 50-70% pullbacks are normal before continuation
2. The combination of bearish + decline at -4 catches too many tokens that are just pulling back
3. The 1-hour candle window means peak_distance doesn't reflect the real picture for older tokens
4. Missing h4/h24 data on the candle path means the system operates with incomplete information, defaulting various conditions to 0 in ways that change behavior unpredictably

**The `should_block_signal()` check adds three more independent blocking conditions** (peak > 80%, h1 < -40%, lifecycle death) that further widen the net. The lifecycle 'death' check (peak > 80% OR h24 < -70%) is particularly aggressive — an 80% pullback from a short-term 1-hour peak could just be a volatile wick.

---

## 12. FILES INVOLVED

| File | Lines | Role |
|------|-------|------|
| `start_bot.py` | 1182-1203 | Pipeline execution of both checks |
| `chart_analyzer.py` | 2525-2539 | Death spiral detection (point system) |
| `chart_analyzer.py` | 2541-2577 | Bearish/bullish/neutral classification |
| `chart_analyzer.py` | 2579-2616 | Lifecycle stage classification |
| `chart_analyzer.py` | 2618-2659 | Trend score calculation |
| `chart_analyzer.py` | 3107-3157 | `should_block_signal()` second check |
| `chart_analyzer.py` | 548-649 | Candle-based indicator calculation (missing h4/h24) |
| `chart_analyzer.py` | 459-546 | DexScreener fallback indicator calculation (has h4/h24) |
| `chart_analyzer.py` | 153-353 | Candle data fetching (DexPaprika → Birdeye → interpolated) |
| `entry_gates.py` | 4072-4087 | Separate HH/HL/LH/LL trend_score (not related to this check) |

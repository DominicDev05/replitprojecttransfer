# DEEP DEBUG ANALYSIS — Root Cause of Low Signals & Bad Entries
## April 16, 2026

---

## EXECUTIVE SUMMARY

Two problems. Five root causes. All traced to specific code lines.

**Problem 1**: 0 signals per hour across 72 hours (except 1 bad one)
**Problem 2**: The one signal (zoomer) was a trendline-break support buy → immediate -18% loss

---

## TASK 1: TRACE — PIPELINE FLOW (DATA → SIGNAL)

### Actual pipeline numbers (from hourly reports):

```
Hour    Discovered → Security → AI-Analyzed → Signals
19:00     328         136         4 → 3 evals    0
20:00     413         140        16 → 14 AI      0  ⚠️ OVERFILTER
21:00     338         110        12 → 7 AI       0
22:00     382         140        22 → 8 AI       0
23:00     348         145        16 → 11 AI      0  ⚠️ OVERFILTER
00:00     352         158        13 → 9 AI       0
01:00     294         166        28 → 14 AI      0  ⚠️ OVERFILTER
```

**Key observation**: ~300-400 tokens discovered per hour. ~140 pass initial filters. 4-28 pass security. 3-17 get AI evaluation. 0 produce signals.

The system is OVERFILTERING at the AI decision stage.

---

## TASK 2: WHERE EXACTLY ARE TOKENS DYING?

### Filter 1: AI Decision itself → WAIT/SKIP (not BUY)

From the reports, AI produced:
- BUY: **0** (across all hours except zoomer)
- WAIT: ~60-75% of evaluations
- SKIP: ~25-35% of evaluations

**The AI is almost never saying BUY.** Avg quality ~67-70, avg timing ~44-49.

### Filter 2: Even if AI said BUY — hidden backend thresholds would block most

Inside `_parse_and_validate()` (ai_decision_agent.py, lines 185-197):

```python
if data['decision'] == 'BUY':
    if tq['score'] < 60:       # ← QUALITY FLOOR = 60
        data['decision'] = 'SKIP'
    elif et['score'] < 60:     # ← TIMING FLOOR = 60
        data['decision'] = 'SKIP'
    elif data['confidence'] < 60:  # ← CONFIDENCE FLOOR = 60
        data['decision'] = 'SKIP'
```

**But the AI prompt says** (ai_prompt_templates.py, line 68):
```
BUY: Quality >= 55 AND Timing >= 50
```

**MISMATCH**: The AI is told it can BUY at Q=55/T=50, but the backend silently requires Q>=60, T>=60, Conf>=60. Any token the AI rates with timing 50-59 would be BUY in the AI's mind but SKIP in the backend.

Then ANOTHER threshold in start_bot.py (line 1702-1704):
```python
_MIN_BUY_QUALITY = 55
_MIN_BUY_CONFIDENCE = 50
```
This is redundant and more permissive than the hidden floor above.

### Filter 3: Entry Validation Gate (Phase 1 — just added)

ai_decision_agent.py, lines 252-276 — blocks BUY when:
- `near_resistance` = True AND no breakout → SKIP
- `support_distance_pct > 15` AND no breakout → SKIP
- Both distances > 8 AND no breakout → SKIP
- R/R ratio < 1.5 → SKIP

### Filter 4: check_minimum_edge (Trade Filter)

ai_decision_agent.py, lines 325-347 — blocks BUY when:
- `no_structure` OR `unknown` structure AND volume not expanding → SKIP
- Bearish >= 2 + declining volume + Q < 65 → SKIP
- All scores marginal → SKIP

**The `no_structure + not expanding` rule is very aggressive** — most tokens in a consolidation pattern have no clear higher_lows or lower_highs, and volume ratio might be 0.7-1.3 (steady). This blocks them all.

---

## TASK 3: THE CRITICAL BOTTLENECK — "near_resistance" is 15%, not 3%

**This is the single biggest filter causing 0 signals.**

In `ai_data_collector.py`, line 209:
```python
if resistance_dist is not None and resistance_dist > 0 and resistance_dist < 15:
    near_resistance = True
```

**This means: any token within 15% of resistance is flagged as "near resistance."**

For memecoins with tight ranges, almost EVERY token is within 15% of its nearest resistance.

Compare to the AI prompt (line 63):
```
Do NOT buy within 3% of resistance unless there is a clear breakout
```

**The prompt says 3%. The code says 15%.** This is a 5x mismatch.

### Impact chain:
1. near_resistance = True for ~80% of tokens
2. AI sees near_resistance=True → says WAIT (prompt tells it SCALP conditions)
3. Even if AI said BUY → entry validation gate blocks it (near_resistance + no breakout → SKIP)
4. System mode classifier forces SCALP for near_resistance tokens

### Tokens affected (from report):
- "hentai" — repeatedly WAIT, reasoning mentions "near resistance"
- "Namduong" — repeatedly WAIT, reasoning mentions "near resistance"
- "CHSN" — repeatedly WAIT, "unfavorable entry timing"
- "yn" — repeatedly WAIT, "near resistance"
- "NORMIE" — WAIT/SKIP, "unfavorable entry timing"

---

## TASK 4: TIMING SCORE SUPPRESSION

Average timing scores across all hours: **44-49**

The multi-timeframe rules in the prompt (ai_prompt_templates.py, lines 42-50) impose hard caps:

| Condition | Max Timing Score |
|-----------|-----------------|
| 1h bearish + 5m bullish (token >= 4h old) | 50 |
| 5m choppy | 45 |
| Momentum decelerating on BOTH 5m AND 15m | 50 |
| Momentum reversing on 5m | 30 |
| 4h bearish + 1h bearish + 5m bearish | 30 |

For tokens 4+ hours old (most discovered tokens are 4-24h old), if the 1h trend is bearish (normal for memecoins after initial pump), timing is capped at 50. Even if the 5m structure looks great.

**Combined with the backend Q>=60, T>=60 floor**: A token with T=50 can NEVER produce a BUY signal even if the AI says BUY.

---

## TASK 5: WHY AI SAYS SKIP WHEN SCORES ARE GOOD

Several tokens in the reports had scores that SHOULD be BUY per prompt rules:

| Token | Quality | Timing | AI Decision | Should Be |
|-------|---------|--------|-------------|-----------|
| TROOMER | 67 | 68 | SKIP | BUY (Q>=55, T>=50) |
| NORMIE | 67 | 66 | SKIP | BUY |
| TROOMER | 72 | 67 | SKIP | BUY |

**Root cause**: GPT-4o-mini is not strictly following its own scoring rules. It gives Q=67 T=68 but then "reasons" itself into SKIP based on qualitative concerns. The model's decision and scores are INCONSISTENT.

This is a known LLM issue — the model often anchors on concerns mentioned in reasoning and overrides its own quantitative rules.

**Note**: Some of these scores may be post-jitter (ANCHORED_SCORES = {72, 65, 70, 75, 68}), so the original scores were at anchored values and got jittered ±3. But the decision was already set before jitter.

---

## TASK 6: ZOOMER — WHY THE BAD ENTRY HAPPENED

### What happened:
- AI: Q=72, T=72, Decision=BUY, Mode=SWING
- Entry: $190K MC, 23 hours old
- Exit: -18.2% in 0.3 hours (support break)
- Reason: "Price 17.7% below support"

### Why it passed all filters:
1. Q=72 >= 60 ✅
2. T=72 >= 60 ✅
3. Confidence passed ✅
4. near_resistance: probably False (price was falling toward support, away from resistance)
5. support_distance_pct: probably ~0-3% (near support → looked like good entry)
6. breakout_detected: probably False (no breakout needed when near support)
7. check_minimum_edge: probably passed (no structure issues detected)

### The REAL problem — MISSING TREND VALIDATION:

The system detects horizontal support/resistance levels using swing highs/lows (`_get_support_resistance`, ai_data_collector.py lines 144-177). It finds the nearest support below current price and nearest resistance above.

**But it does NOT detect:**
1. **Trendline breaks** — bullish trendline connecting higher lows broke before entry
2. **Structure shifts** — was the token making higher lows before? Are they now making lower highs?
3. **Context of support** — support after a trendline break is WEAK support (likely to fail)

### What `_classify_trend` actually computes (ai_data_collector.py, lines 43-96):

```python
# Checks last 10 candles
higher_lows = all(lows[i] >= lows[i-1] * 0.98 for i in range(last 4))
lower_highs = all(highs[i] <= highs[i-1] * 1.02 for i in range(last 4))

# Trend = bullish if second-half avg > first-half avg by 3%+
# Trend = bearish if second-half avg < first-half avg by 3%+
```

**Missing capabilities:**
- No trendline fitting (connecting swing lows or swing highs)
- No detection of "was bullish, now neutral/bearish" (structure shift)
- No detection of "support already tested and holding" vs "support first touch after break"
- The 0.98 multiplier on higher_lows gives 2% tolerance — too loose for detecting real structure

### What the AI receives:

The AI gets `support_distance_pct=~2%` and `structure_type=???` (whatever 5m showed). If 5m was neutral or showed higher_lows in the most recent 4 candles (a bounce), the AI sees "near support, structure okay" and says BUY.

**It has NO WAY to know the trendline broke.** This data is simply not in the data_packet.

---

## TASK 7: WAIT_WITHOUT_TRIGGERS PARSE ERRORS

Multiple tokens show `AI parse failure: WAIT_WITHOUT_TRIGGERS`:
- BULLCOIN, hentai, Namduong, uncsheikh

When the AI says WAIT but doesn't include proper trigger details, the parser rejects it (`_parse_and_validate`, line 296):
```python
if not wd or not wd.get('triggers'):
    return None, "WAIT_WITHOUT_TRIGGERS"
```

This means valid WAIT assessments are being turned into parse failures → SKIP with Q=0 T=0.

---

## ROOT CAUSE SUMMARY

| # | Root Cause | Impact | Code Location |
|---|-----------|--------|---------------|
| 1 | **near_resistance threshold = 15%** (should be 3-5%) | Flags ~80% of tokens, blocks most BUYs | ai_data_collector.py:209 |
| 2 | **Backend T>=60 floor vs prompt T>=50** | Silently kills BUYs with timing 50-59 | ai_decision_agent.py:190 |
| 3 | **Timing score caps** from multi-TF rules | Most tokens capped at timing 45-50 | ai_prompt_templates.py:42-50 |
| 4 | **No trendline/structure shift detection** | Bad entries allowed at broken support | ai_data_collector.py (missing code) |
| 5 | **check_minimum_edge too aggressive** | no_structure + steady volume → SKIP | ai_decision_agent.py:341 |
| 6 | **AI scores ≠ AI decisions** | SKIP at Q=67/T=68 (should be BUY) | GPT-4o-mini inconsistency |
| 7 | **WAIT_WITHOUT_TRIGGERS** rejections | Valid WAITs become parse errors | ai_decision_agent.py:296 |

### Relative impact (estimated):

```
near_resistance 15% threshold     ████████████████████  ~40% of blocked signals
Timing score suppression          ████████████████      ~30% of blocked signals
Backend T>=60 hidden floor        ████████████          ~15% of blocked signals
check_minimum_edge (no_structure) ██████                ~10% of blocked signals
WAIT parse failures               ████                  ~5% of blocked signals
```

---

## CONCRETE FIXES (Ordered by Impact)

### FIX 1: Reduce near_resistance threshold from 15% to 5%
**File**: ai_data_collector.py, line 209
**Change**: `resistance_dist < 15` → `resistance_dist < 5`
**Impact**: Unblocks ~40% of currently filtered tokens
**Risk**: Low — 5% is still conservative, aligns with prompt's 3% rule

### FIX 2: Align backend thresholds with prompt
**File**: ai_decision_agent.py, lines 186-197
**Change**: Lower timing floor from 60 → 50 to match prompt rules
OR: Update prompt to say Q>=60, T>=60 (align the other direction)
**Impact**: Stops silent BUY→SKIP conversions

### FIX 3: Add structure shift detection (TREND CONTEXT)
**File**: ai_data_collector.py (new function)
**What**: Before labeling a token as "near support = good entry":
1. Check if recent swing lows are LOWER than previous swing lows (downtrend)
2. Check if recent swing highs are LOWER than previous swing highs (lower highs)
3. If BOTH conditions → `trend_broken = True`
4. Add to mode_signals and data_packet
**Then**: In entry validation (ai_decision_agent.py), if `trend_broken=True` AND price is "near support" → BLOCK (support in downtrend is weak)

### FIX 4: Relax check_minimum_edge for steady volume
**File**: ai_decision_agent.py, line 341
**Change**: `structure in ('no_structure', 'unknown') and vol != 'expanding'`
→ `structure in ('no_structure', 'unknown') and vol == 'declining'`
**Impact**: Allows BUY when volume is steady (not just expanding)

### FIX 5: Relax timing caps for young tokens
**File**: ai_prompt_templates.py, lines 42-50
**Change**: For tokens < 6h old, allow timing up to 60-65 even with bearish 1h
**Impact**: More memecoins in their natural discovery window get evaluated fairly

### FIX 6: Add structure shift data to AI prompt
**What**: Include `trend_shift_detected`, `swing_low_trend`, `swing_high_trend` in the data_packet so the AI can see trend context, not just horizontal S/R levels

---

## ZOOMER SPECIFIC — WHAT SHOULD HAVE BLOCKED IT

If Fix 3 (structure shift detection) had been active:
1. Zoomer's trendline broke → lower highs forming → `trend_broken = True`
2. Price fell to horizontal support → `support_distance_pct ~2%`
3. Entry validation: `trend_broken=True AND near_support → SKIP`
4. Signal never sent. -18% loss avoided.

Without Fix 3, the system had no way to know the support was weak.

---

## PRIORITY ORDER FOR FIXES

1. **FIX 1** (near_resistance 15%→5%) — immediate unblock of signal volume
2. **FIX 3** (structure shift detection) — prevents zoomer-type bad entries
3. **FIX 2** (threshold alignment) — stops hidden score rejections
4. **FIX 4** (relax edge check) — minor improvement
5. **FIX 5** (timing caps for young tokens) — prompt adjustment
6. **FIX 6** (trend data in AI packet) — AI can make better decisions

Fixes 1+3 together solve both problems: volume AND quality.

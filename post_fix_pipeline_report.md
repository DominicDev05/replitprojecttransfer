# Post-Implementation Pipeline Report
**Date:** April 2, 2026
**Scope:** All changes through Task #40 + Pipeline Restructuring T001–T006
**Basis:** Actual code in `entry_gates.py`, `pumpfun_security_gate.py`, `bullish_pattern_detector.py`, `start_bot.py`

---

## 1. FULL PIPELINE FLOW (STEP BY STEP)

### Discovery → Signal Execution Order

```
1. Token Discovery          (start_bot.py) — DexScreener API polling
2. Early Deduplication      (start_bot.py) — check_token_already_discovered()
3. Security Verification    (pumpfun_security_gate.py) — PumpFunSecurityGate.full_security_check()
4. Entry Gates evaluate()   (entry_gates.py) — SmartEntryGates.evaluate()
   ├── Gate 0.0: Live Regime Classifier (Stage 1 block)
   ├── Gate 0.1: Lifetime P&D Gate (hard block with recovery clause)
   ├── Gate 0.5: Expansion Trigger Engine (size penalty if no expansion)
   ├── Holder Concentration Gate (defer/penalty)
   ├── Stage 1 Gates A–E (momentum/lifecycle)
   ├── P&D History Gate (PND_CYCLE, PND_VERTICAL_DUMPS, PUMP_HISTORY_KILLER)
   ├── Dead Token Filter
   └── _run_stages_2_to_4():
        ├── Stage 2: Structure Score + Pattern Detection + Signal Type
        ├── Stage 3: Entry Quality (resistance, breakout, risk/reward)
        └── Stage 4: Final Scoring + Decision
5. SuperAI Analysis         (start_bot.py → super_ai_engine.py)
6. Micro-Exhaustion Check   (start_bot.py → micro_exhaustion_detector.py)
7. Signal Sent              (start_bot.py → unified_sender.py → Telegram)
```

### Data Flow Between Stages

- **Discovery** produces `token_data` dict (name, address, price, volume, liquidity, MC, holders, age).
- **Security Gate** adds: `security_confidence_penalty` (0–1 float), `wallet_cluster_risk`, `top_holder_pct`, `top5_combined_pct`, holder classification (TYPE_A through TYPE_D).
- **evaluate()** runs all gates sequentially. Each gate reads from and writes to `token_data`. Key fields passed downstream:
  - `token_stage` (lifecycle classification from Stage 1)
  - `structure_score` (0–100, computed in Stage 2)
  - `confirmed_pattern`, `pattern_confidence`, `pattern_stage`, `pressure_score` (from BullishPatternDetector)
  - `entry_score` (0–100 composite), `signal_tier` (STRONG_BUY/BUY/SPECULATIVE), `entry_type` (BREAKOUT/SUPPORT/TREND)
  - `s3_contextual_penalty` (total penalty from Stage 3 entry quality checks)
  - `score_factors` dict: `{stage, pattern, volume, pressure, structure, penalty}`
- **SuperAI** receives the full enriched `token_data` as `ai_token_data` with all pipeline-computed fields (entry_type, signal_tier, entry_score, confirmed_pattern, pattern_confidence, pressure_score, etc.).

---

## 2. SECURITY LAYER (PRE-PIPELINE)

Security runs in `start_bot.py` before `evaluate()` is called. Two systems:

### 2.1 PumpFunSecurityGate (pumpfun_security_gate.py)

Three-layer defense architecture:

#### Layer 1: GoPlus API (`GoPlusAdapter.check()`)
| Check | Condition | Action |
|-------|-----------|--------|
| Mint authority | `mint_authority` is not null/empty/0 | **HARD BLOCK** |
| Freeze authority | `freeze_authority` is not null/empty/0 | **HARD BLOCK** |
| Honeypot | `is_honeypot == '1'` | **HARD BLOCK** |
| Holder count | `holder_count < 5` | Warning flag (no block) |
| API failure | Non-200 status or timeout | UNKNOWN (confidence penalty) |

#### Layer 2: On-Chain Authority Inspector (`OnChainAuthorityInspector.check()`)
| Check | Condition | Action |
|-------|-----------|--------|
| Mint authority (on-chain) | `mintAuthority is not None` | **HARD BLOCK** |
| Freeze authority (on-chain) | `freezeAuthority is not None` | **HARD BLOCK** |
| API failure | Timeout / RPC error | UNKNOWN (confidence penalty) |

#### Layer 3: Holder Concentration Analyzer (`HolderConcentrationAnalyzer`)

**4-Tier Classification System (after LP address exclusion):**

| Tier | Condition | Action |
|------|-----------|--------|
| TYPE_D (Rug) | Any cluster ≥ 30% OR Top5 ≥ 55% OR deployer-linked ≥ 15% | **HARD BLOCK** |
| TYPE_C (Coordinated) | Any cluster ≥ 20% OR Top10 ≥ 50% OR (3+ linked wallets ≥ 20%) | **HARD BLOCK** |
| TYPE_B (Early Team) | Top1 > 10% (but ≤ 20%) OR Top10 > 50% (but ≤ 50%) | CONDITIONAL PASS (risk flag) |
| TYPE_A (Natural) | Top1 ≤ 10% AND Top10 ≤ 50% AND no cluster > 10% | **PASS** |

**Cluster Detection Methods:**
- Helius RPC `getTokenLargestAccounts` (with permanent kill-switch after 100 consecutive 429s)
- Bubblemaps cluster API (fallback)
- Public Solana RPC for wallet-age and shared-funder analysis
- Statistical sybil detection (coordinated-buy timing analysis)

**LP Addresses Excluded:** Pump.fun program authority, PumpSwap authority, Raydium AMM V4, Jupiter v6, and prefix patterns.

### 2.2 Holder Density Analysis (`_check_holder_density()` in pumpfun_security_gate.py)

**Added in Apr 2026 restructuring (Pipeline 0).**

Expected holder ranges by market cap:
| Market Cap | Expected Holders |
|------------|-----------------|
| < $150K | 200 – 1,200 |
| $150K – $300K | 500 – 2,500 |
| > $300K | 1,000 – 5,000 |

`holder_density = holders / (market_cap / 1000)`

| Condition | Action |
|-----------|--------|
| MC < $500K AND density > 25 | **HARD BLOCK** |
| Holders > expected_high × 3 | **HARD BLOCK** |
| MC < $200K AND holders > 5,000 | **HARD BLOCK** |
| Top 10 holders > 60% | **HARD BLOCK** |
| MC < $500K AND density > 15 | Confidence penalty -25% |
| Holders > expected_high × 2 | Confidence penalty -10% |
| Top 10 holders > 40% | Confidence penalty -10% |
| Holders < expected_low | Confidence penalty -5% |

### 2.3 Pump.fun Origin Verification (`verify_pumpfun_origin()`)

Queries Pump.fun's public API for bonding curve data. Tokens not found in Pump.fun system → **HARD BLOCK** (Raydium-native token).

### 2.4 LP Lock Verification

Checked via RugCheck API in separate flow. Tokens without verified LP lock receive confidence penalty.

---

## 3. STAGE 1 — MOMENTUM / LIFECYCLE

Stage 1 runs inside `evaluate()` in `entry_gates.py`. It consists of:

### 3.1 Live Regime Classifier (Gate 0.0)
- Calls `_classify_live_regime()` using real-time candle data
- Classifies current regime: normal, distribution, dead_rebound, etc.
- **Blocked regimes → STAGE1_BAD_PHASE** (hard block, deferred for 3 minutes)
- Allowed regimes pass through

### 3.2 Stage 1 Gates A–E (`_check_lifecycle_momentum_gates()`)

**Gate A: Global HH/HL Weighted Trend Score**
- Window: Last 20 candles
- Computes `trend_score` from HH, HL, LH, LL counts (weighted +1/−1)
- Condition: `trend_score < -2` → **DEFER**
- Exempt stages: `shakeout`, `accumulation`, `pre_breakout_pressure`

**Gate B: Broken Bullish Structure**
- Window: Last 30 candles (split 60/40)
- Early phase: Must have ≥ 2 HH or ≥ 2 HL (confirming prior uptrend)
- Break detection: Price closes below peak × 0.88 for ≥ 3 consecutive candles
- Reclaim window: 5–10 candles after break, any close above break_level = reclaimed
- If NOT reclaimed → **DEFER**

**Gate C: ATH-Distance Dump/Bleed**
- Window: Last 50 candles
- Condition: > 40% below window ATH AND ATH occurred > 20 candles ago AND no Higher High post-ATH
- Action: **DEFER**

**Gate D: Blow-Off Top (UPDATED Apr 2026)**
- Detects 3-candle spike > +30%
- Requires ALL of: lower_high, volume > 15% of MC, price off spike by > 5%, net selling
- **New exemptions (Apr 2026):**
  - `_has_higher_lows`: ≥ 3 higher lows in last 10 candles → **DEFER with -10pt penalty** (not hard block)
  - `_price_holds_spike`: current price ≥ 70% of spike peak → **EXEMPT** (not a blow-off)
- Without exemptions: **DEFER** (blow-off distribution in progress)

**Gate E: Range / Chop Zone Detection**
- Window: Last 15 candles
- Condition: ≥ 3 highs within 3% of resistance AND ≥ 3 lows within 3% of support AND trend_score ∈ [-2, 2]
- Breakout escape: Close > resistance × 1.015 → exempt
- Action: **DEFER**

---

## 4. STAGE 2 — STRUCTURE / PATTERN

Stage 2 runs inside `_run_stages_2_to_4()`. It always runs fresh (no stale cache).

### 4.1 Structure Score (NEW — Apr 2026)

**Function:** `_compute_structure_score(token_data, chart_data, candle_data)` → int (0–100)

**Independent of pattern detection.** Evaluates raw chart structure:

| Component | Max Points | Logic |
|-----------|-----------|-------|
| Higher Lows | +20 | ≥ 2 higher lows in last 15 candles → 20pts; 1 higher low → 10pts. Threshold: each low > prior × 1.003 |
| Trendline Respected | +20 | `diagonal_analysis.ascending_support` or `trendline_respected` → 20pts; `trendline_score > 50` → 15pts |
| Resistance Touches | +20 | ≥ 3 touches within 3% of resistance level → 20pts; 2 touches → 10pts |
| Volume Trend | +20 | Volume increasing over last 6 candles: `vol_trend > 0.3` → 20pts; `> 0.1` → 12pts; `> 0` → 6pts |
| Tight Consolidation | +20 | Range width < 8% → 20pts; < 15% → 12pts; < 25% → 6pts |

**Total: 0–100**. Stored in `token_data['structure_score']`.

### 4.2 Pattern Detection (`BullishPatternDetector.detect_patterns()`)

**Patterns detected (with weights):**
| Pattern | Weight | Key Requirements |
|---------|--------|-----------------|
| Ascending Triangle | 25 | ≥ 2–3 resistance touches (3% band), ≥ 3 higher lows, pattern span ≥ 12 candles, last touch within 10 candles. Min touches = 2 when higher-lows confirmed (Task #40). |
| Bull Flag | 25 | Flagpole ≥ 20%, consolidation 5–25 candles, consolidation range ≤ 50% of flagpole |
| Staircase (HH+HL) | 20 | ≥ 3 HH and ≥ 3 HL in sequence |
| Flat Base | 18 | Range < 15%, ≥ 12 candles, volume at lows |
| Falling Wedge | 15 | Converging highs and lows, both declining |
| Liquidity Sweep Reversal | 15 | Break below support then recover above |
| Double Bottom | 12 | Two lows within 5%, recovery between |
| Symmetrical Triangle | 10 | Converging both lines, range compressing to < 60% |

**Universal Pre-Validation (ALL patterns):**
1. Data sufficiency: ≥ 20 candles
2. Noise filter: avg wick/body ratio ≤ 1.5 (raised to 2.0 when volume > 3% of MC — Task #40)
3. Trend context: ascending_triangle/bull_flag blocked in confirmed downtrend (unless breakout confirmed)
4. Compression: ascending_triangle/symmetrical_triangle must show narrowing range (< 60% ratio)

**Pressure Score (0–100):**
| Component | Max Points | Logic |
|-----------|-----------|-------|
| Higher Lows | 25 | Per higher low × 10, capped at 25 |
| Compression | 20 | Range < 5% → 20, < 10% → 15, < 20% → 8 |
| Volume Trend | 20 | Trend > 0.5 → 20, > 0.2 → 14, > 0 → 8 |
| Wick Rejections | 20 | Per rejection × 5, capped at 20 (lower wick > 35% of candle range) |
| Failed Breakdowns | 15 | Per failed breakdown × 8, capped at 15 |

**Decision output from detect_patterns():**
| Condition | Decision | Stage |
|-----------|----------|-------|
| Confirmed pattern (conf > 75, volume confirmed) | `ENTRY` | confirmed/breaking |
| `pressure_score ≥ 70` (no confirmed pattern) | `EARLY_ENTRY` | pressure |
| Forming pattern + `conf + pressure > 60` | `WATCHLIST` | forming |
| None of the above | `DEFER` | — |

### 4.3 Stage 2 Pass Logic

**Two paths through Stage 2:**

**Path 1: Pattern Decision = ENTRY or EARLY_ENTRY**
- Momentum path: Check if `vol_ratio ≥ 1.5` and breakout confirmed → `pattern_score = 30`, `signal_type = STRONG`, skip Stage 4
- Structure path: Run `_compute_structure_pattern_score()` for scoring

**Path 2: Pattern Decision = DEFER**
- If `structure_score ≥ 50` → **BYPASS** (developing setup allowed)
- If `pattern_confidence ≥ 45` → **BYPASS** (partial confidence allowed)
- Otherwise → **STAGE2_NO_BULLISH_PATTERN: DEFER** (return to watchlist)

**Pattern Scoring (reweighted Apr 2026):**
| Condition | Score | Signal Type |
|-----------|-------|-------------|
| Confirmed/breaking pattern, conf ≥ 45 | 30 | STRONG |
| Pressure ≥ 60 | 22 | EARLY |
| Pressure ≥ 45 + accumulation stage | 15 | SPECULATIVE |
| None | 0 | NONE |

**Hard Floor Check (updated Apr 2026):**
- `pattern_score < 15 AND structure_score < 50` → **STAGE2_NO_PATTERN: DEFER**
- Previously was `pattern_score < 12` with no structure bypass

---

## 5. STAGE 3 — ENTRY QUALITY

**Stage 3 was fully rewritten in Apr 2026 restructuring (T004). All security/safety/PND checks removed. Stage 3 is now PURE entry quality timing.**

### Current Stage 3 Checks (entry_gates.py, line 5733):

| Check | Condition | Penalty |
|-------|-----------|---------|
| Near Resistance | Resistance distance 0–5% | -10 pts |
| Weak Breakout | Entry is BREAKOUT type but `vol_ratio < 1.5x` | -12 pts |
| Bad Risk/Reward | `upside < 10%` OR `downside > 10%` | -8 pts |
| Near Resistance (legacy flag) | `s3_near_resistance` flag set | -5 pts |
| Pump Speed High (legacy flag) | `s3_pump_speed_high` flag set | -6 pts |
| Lifetime PND Recovery | Token passed LIFETIME_PND with recovery override | -15 pts |
| Blow-off HL Penalty | Token passed blow-off with higher-lows exemption | -10 pts |

**Important clarifications:**

- **No safety logic remains in Stage 3.** Holder checks, PND checks, Wyckoff detection — all moved to Pipeline 0 (Security) or removed.
- **No pattern logic in Stage 3.** Pattern confidence and structure score are evaluated in Stage 2 only.
- **Stage 3 does still use a penalty system** (not clean pass/fail). Each check adds to `ctx_penalty` which is subtracted from the final score in Stage 4. There are no hard blocks in Stage 3 — all penalties flow into Stage 4 scoring.
- **Legacy penalty paths exist** for `s3_near_resistance`, `s3_pump_speed_high` — these are flag-based penalties carried from earlier stages (not Stage 3's own checks).

### Dead Token Filter (runs before Stage 2, but logically a Stage 3 concern)

| Condition | Action |
|-----------|--------|
| Token age > 120 min AND max gain from first 15-min range < 15% (normal) or < 8% (relaxed) | **DEFER** |
| Above, but volume spike detected (recent max vol ≥ 1.5× median) | **PENALTY** path (not hard defer) |

---

## 6. STAGE 4 — SCORING & DECISION

### STAGE4_BYPASS Status
`STAGE4_BYPASS = False` — Stage 4 is **active** and runs for all tokens.

### Scoring Formula

```
volume_score:
  vol_ratio >= 2.0  → 30
  vol_ratio >= 1.5  → 22
  vol_ratio >= 1.0  → 12
  else              → 5

structure_bonus:
  structure_score >= 60  → +10
  structure_score >= 40  → +5
  else                   → 0

raw_score = stage_score + pattern_score + volume_score + pressure_contribution + structure_bonus
total_score = max(0, min(100, raw_score - ctx_penalty))
```

**Score Breakdown:**
| Factor | Range | Source |
|--------|-------|--------|
| stage_score | 0–25 | Stage 1 lifecycle classification confidence |
| pattern_score | 0–30 | Stage 2 pattern tier (30/22/15/0) |
| volume_score | 0–30 | Volume ratio classification (30/22/12/5) |
| pressure_contribution | 0–25 | Pressure score / 4, capped at 25 |
| structure_bonus | 0–10 | Based on structure_score thresholds |
| ctx_penalty | 0–∞ | Stage 3 accumulated penalties |

**Max theoretical score:** 120 (capped to 100)

### Pre-Stage-4 Gates

1. **Pattern Gate:** Must have confirmed_pattern OR pattern_stage in (forming/confirmed/breaking) OR `pattern_confidence ≥ 45` OR `structure_score ≥ 50`. If none → **STAGE4_NO_PATTERN: DEFER to Stage 2**.

2. **Zombie Eviction:** If `stage4_reentries_count > 2` → **STAGE4_ZOMBIE_EVICT: DEFER to Stage 2** (prevents infinite Stage 4 loops).

### Final Decision Rule

```
total_score >= 75  → STRONG_BUY  → SEND SIGNAL
total_score >= 60  → BUY         → SEND SIGNAL
total_score >= 50  → SPECULATIVE → SEND SIGNAL
total_score < 50   → STAGE_SCORE_LOW: DEFER to Stage 2
```

### Entry Type Determination

If score passes, `_determine_pipeline_entry_type()` classifies:
- SUPPORT_ENTRY: Price near support with confirmed ascending trendline
- BREAKOUT_ENTRY: Price above resistance with volume expansion
- TREND_ENTRY: Active ascending trendline with holding structure
- DEFER: No valid trigger → **STAGE4_ENTRY_TIMING: DEFER** (30-second re-check)

---

## 7. AI SYSTEM INTERACTION

### What Gets Sent to SuperAI

`ai_token_data` dict containing all enriched pipeline data:
- Price/volume/liquidity/MC/age
- Security results (penalty, whale tier, top holder %)
- Pipeline outputs: `entry_type`, `signal_tier`, `entry_score`, `confirmed_pattern`, `pattern_confidence`, `pattern_stage`, `pressure_score`, `token_stage`, `stage_score`, `pipeline_path`, `ignition_score`
- Chart analysis data

### SuperAI Decision

SuperAI returns:
- `signal_type`: BUY, REJECT, or LEARNING
- `confidence`: 0–100 (AI confidence)
- `conviction_score`: From AdaptiveConvictionSystem
- `category`: SNIPER, HIGH_CONVICTION, EARLY_ENTRY, etc.
- `ai_reasoning`: Text explanation

### Where AI Sits in Final Decision

AI is the **last gate** before signal delivery:

1. If entry gates failed (`entry_gate_failed = True`) → AI result overridden to **REJECT** regardless of AI decision
2. If entry gates passed AND AI returns REJECT → token is rejected (AI has veto power)
3. If entry gates passed AND AI returns BUY → runs micro-exhaustion check:
   - If `should_avoid_entry = True` → BUY downgraded to LEARNING
   - If exhaustion check passes → **BUY SIGNAL SENT**

### Confidence Penalty Application

Security confidence penalty is subtracted from AI confidence:
- BUY/REJECT: Full penalty applied (`confidence - penalty_points`)
- LEARNING: Only 25% of penalty applied

### AI Rejection Logging (Task #40 addition)

When AI returns REJECT, the rejection is logged to `AIRejection` table with:
- `rejection_category` (TOO_RISKY, etc.)
- `rejection_reason`
- `ai_confidence`, `ai_conviction`
- Token metadata for post-analysis

---

## 8. SCORE DISTRIBUTION (AFTER FIX)

### Strong Tokens (STRONG_BUY, score 75–100)

Typical profile:
- Confirmed ascending triangle or bull flag (pattern_score = 30)
- Volume ratio ≥ 2.0 (volume_score = 30)
- Stage confidence ~15+ (stage_score)
- Pressure ≥ 60 (pressure_contribution ≥ 15)
- Structure score ≥ 60 (structure_bonus = 10)
- Low/no penalties
- **Expected score: 80–100**

### Average Tokens (BUY, score 60–74)

Typical profile:
- Forming pattern with decent confidence (pattern_score = 22)
- Volume ratio 1.5–2.0 (volume_score = 22)
- Moderate stage confidence (~12)
- Some pressure (pressure_contribution ~10)
- Structure bonus 0–5
- Minor penalties (5–10 pts from Stage 3)
- **Expected score: 60–70**

### Weak Tokens (SPECULATIVE, score 50–59)

Typical profile:
- Early setup (pattern_score = 15 via pressure+accumulation)
- Volume ratio 1.0–1.5 (volume_score = 12)
- Low stage confidence (~8)
- Pressure contribution ~8
- Structure bonus possible but often 0
- Moderate penalties (10–15 pts)
- **Expected score: 50–58**

### Why Scores Cluster

The scoring system has natural clustering points:
- **Pattern score has 4 fixed tiers** (30/22/15/0) — no gradual gradient
- **Volume score has 4 fixed tiers** (30/22/12/5) — same effect
- This means the range between pattern=22+vol=22 (44) and pattern=30+vol=30 (60) is a common range where other factors determine pass/fail
- **Structure bonus is binary** (0/5/10) — adds step-function character
- **The 50-point threshold is well-calibrated**: a token typically needs at least tier-2 pattern + tier-2 volume + some stage/pressure, OR tier-3 pattern + tier-3 volume + good stage + structure bonus

---

## 9. TOKEN EXAMPLES

### Example 1: Token that PASSES (STRONG_BUY)

**Token:** Hypothetical $ALPHA — Ascending triangle confirmed, 3 higher lows, volume expanding, $180K MC, 45 min old

| Stage | Check | Result |
|-------|-------|--------|
| Security | Mint/freeze revoked, 600 holders at $180K, TYPE_A distribution | **PASS** |
| Holder Density | density = 3.3/1K MC, within expected range | **PASS** |
| Lifetime PND | Token < 30 min threshold → skip | **PASS** |
| Stage 1 Gate A | trend_score = +4 (3 HH, 2 HL, 0 LH, 1 LL) | **PASS** |
| Stage 1 Gate D | No 30%+ spike detected | **PASS** |
| Stage 2 | Pattern: ascending_triangle, conf=72, stage=confirmed, pressure=65 | pattern_score=30 |
| Stage 2 | structure_score = 70 (HL=20, trendline=20, resistance=10, volume=12, consolidation=8) | Bypass confirmed |
| Stage 3 | Resistance at 12%, upside 18%, downside 6% | ctx_penalty=0 |
| Stage 4 | stage=18 + pattern=30 + volume=30 (ratio=2.1) + pressure=16 + struct_bonus=10 - penalty=0 = **104→100** | **STRONG_BUY** |
| SuperAI | BUY (confidence 78%, conviction 8) | **BUY SIGNAL** |

### Example 2: Token that Gets BLOCKED

**Token:** Hypothetical $SCAM — Fake holders, past P&D cycle

| Stage | Check | Result |
|-------|-------|--------|
| Security | Holder analysis: Top 5 wallets control 58% | **TYPE_D_RUG: HARD BLOCK** |

Token never reaches entry gates. Blocked at security layer.

**Alternative block scenario — past LIFETIME_PND:**

| Stage | Check | Result |
|-------|-------|--------|
| Security | Distribution TYPE_B, conditional pass | **PASS** (with risk flag) |
| Lifetime PND | +250% pump then -65% dump detected. structure_score=30 (< 60), no ascending trendline | **HARD BLOCK** |

Token blocked at Gate 0.1 inside evaluate(). No further stages run.

### Example 3: Token that Gets DEFERRED

**Token:** Hypothetical $WAIT — Good structure forming but no confirmed breakout yet

| Stage | Check | Result |
|-------|-------|--------|
| Security | TYPE_A natural distribution | **PASS** |
| Stage 1 | trend_score = +1 (neutral, forming) | **PASS** |
| Stage 2 | Pattern: DEFER (no confirmed pattern), pressure=48, structure_score=55 | Structure bypass (≥50) |
| Stage 2 | pattern_score = 15 (pressure≥45 + accumulation), signal_type = SPECULATIVE | pattern_score=15 |
| Stage 3 | Resistance at 3.8% away → -10pts. Vol ratio 1.2 on breakout → -12pts. | ctx_penalty=22 |
| Stage 4 | stage=12 + pattern=15 + volume=12 + pressure=12 + struct_bonus=5 - penalty=22 = **34** | **STAGE_SCORE_LOW: DEFER** |

Token deferred to Stage 2 for re-evaluation in 30 seconds. If structure develops further (breakout confirms, volume rises), it may pass on re-check.

---

## 10. KNOWN LIMITATIONS (HONEST SECTION)

### 10.1 Pattern Score is Step-Function, Not Continuous

Pattern scores jump between 0/15/22/30 with no interpolation. A token with 44% confidence gets the same score as one with 20% confidence (both get 0 from pattern, must rely on structure_score bypass). This creates cliff effects near tier boundaries.

### 10.2 Structure Score Fallback Data

`_compute_structure_score()` relies on `diagonal_analysis` from ChartAnalyzer. When ChartAnalyzer hasn't run or returned empty data, the trendline component (20 pts) falls back to `trendline_score > 50` from `token_data`. If neither is available, up to 20 points of structure score are lost. The resistance touch detection depends on `chart_data.resistance_level` — if missing, those 20 points are also lost.

### 10.3 Stage 3 Penalty Accumulation

While Stage 3 was cleaned of safety logic, **penalties still accumulate additively**. A token can receive -10 (near resistance) + -12 (weak breakout) + -8 (bad R/R) + -15 (PND recovery) + -10 (blow-off HL) = -55 points. This can negate even a strong pipeline score of 80, pushing it below 50. The maximum possible penalty exceeds any single stage's contribution.

### 10.4 Legacy Penalty Flags

`s3_near_resistance` and `s3_pump_speed_high` are set by code paths outside of the current Stage 3 rewrite (they come from earlier in evaluate()). These add -5 and -6 pts respectively and may double-count with Stage 3's own near-resistance check (-10 pts). Potential double-penalty: a token at 4% from resistance could receive both -10 (Stage 3 check) and -5 (legacy flag) = -15 total for the same condition.

### 10.5 Dead Token Filter Placement

The Dead Token Filter runs before `_run_stages_2_to_4()` but after Stage 1 gates. Structurally it's a pre-Stage-2 check, but its defer labels use `STAGE3_REAL_FLAG` and `STAGE3_DT` keys. This is legacy naming that doesn't match the new architecture where Stage 3 is entry quality only. The filter itself works correctly; only the metrics labeling is misaligned.

### 10.6 Holder Density Data Dependency

`_check_holder_density()` in the security gate depends on `dexscreener_data` having `holders` and `marketCap` fields. When DexScreener doesn't return holder data (common for very new tokens), the check returns `None` and is skipped entirely. This means the holder density gate has no coverage for tokens where the data source doesn't provide holder counts.

### 10.7 Volume Ratio Calculation Variance

Volume ratio is calculated differently depending on available data:
- From `candle_data`: average of last 3 candles vs. average of all prior candles
- Fallback: `token_data.get('volume_ratio', 1.0)`
These can produce different results for the same token depending on which code path executes, leading to non-deterministic volume_score values.

### 10.8 PND Vertical Dumps Recency Weighting

Task #40 added recency weighting: dumps > 2 hours ago count as 0.5 instead of 1.0. This means `vertical_dump_count` is now a float, but the threshold comparison is integer (`>= 3`). A token with 5 old dumps gets count = 2.5, which passes. A token with 3 old dumps + 1 recent dump gets count = 2.5, which also passes. This is intentional but may be too lenient for tokens with many historical dumps.

### 10.9 No Win-Rate Feedback Loop

The pipeline thresholds are static. There is no automated system that adjusts thresholds based on actual trade outcomes. Optimization requires manual analysis of trade results and manual threshold adjustment. This means the system cannot self-correct if market conditions change.

### 10.10 Breakout Quality Filter (BQF) Interaction

BQF runs as part of Stage 2 momentum path and can hard-reject tokens (`BQF_REJECT`) or defer them (`BQF_DEFER`). Its volume conviction threshold uses a separate calculation from Stage 3's weak breakout check, potentially applying redundant volume-based penalties.

---

*Report generated from actual code analysis. All thresholds, formulas, and conditions verified against source files as of April 2, 2026.*

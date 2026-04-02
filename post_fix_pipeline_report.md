# Post-Implementation Pipeline Report (v2)
**Date:** April 2, 2026
**Scope:** All changes through Task #40 + Pipeline Restructuring T001–T006 + Advisor Fix Round (3 issues)
**Basis:** Actual code in `entry_gates.py`, `pumpfun_security_gate.py`, `bullish_pattern_detector.py`, `start_bot.py`

---

## ADVISOR FIX SUMMARY (What Changed Since v1)

| Issue | Before | After |
|-------|--------|-------|
| Structure Score dominance | Structure >= 50 = bypass only | Structure >= 55 = **independent Stage 2 pass** |
| Stage 3 design | Penalty-based (-10, -12, -8 pts subtracted from score) | **Binary PASS/DEFER** — no score influence at all |
| Score spread | Compressed by penalties, structure bonus 10/5/0 | **No penalties**, structure bonus 15/8/0, pressure cap 28 |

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
        ├── Stage 3: Binary PASS/DEFER entry timing filter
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
  - `score_factors` dict: `{stage, pattern, volume, pressure, structure}`
  - `size_adjustment` (position sizing multiplier, may be reduced by PND recovery/blow-off/no expansion)
- **SuperAI** receives the full enriched `token_data` as `ai_token_data` with all pipeline-computed fields.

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

### 2.3 Pump.fun Origin Verification

Queries Pump.fun's public API for bonding curve data. Tokens not found → **HARD BLOCK**.

### 2.4 LP Lock Verification

Checked via RugCheck API. Tokens without verified LP lock receive confidence penalty.

---

## 3. STAGE 1 — MOMENTUM / LIFECYCLE

### 3.1 Live Regime Classifier (Gate 0.0)
- Classifies current regime: normal, distribution, dead_rebound, etc.
- **Blocked regimes → STAGE1_BAD_PHASE** (hard block)

### 3.2 Stage 1 Gates A–E (`_check_lifecycle_momentum_gates()`)

**Gate A: Global HH/HL Weighted Trend Score**
- Window: Last 20 candles
- `trend_score < -2` → **DEFER**
- Exempt stages: `shakeout`, `accumulation`, `pre_breakout_pressure`

**Gate B: Broken Bullish Structure**
- Window: Last 30 candles (split 60/40)
- Must have ≥ 2 HH or ≥ 2 HL in early phase
- Price below peak × 0.88 for ≥ 3 consecutive candles, no reclaim in 5–10 candles → **DEFER**

**Gate C: ATH-Distance Dump/Bleed**
- Window: Last 50 candles
- > 40% below ATH AND ATH > 20 candles ago AND no HH post-ATH → **DEFER**

**Gate D: Blow-Off Top**
- 3-candle spike > +30% + lower_high + volume > 15% MC + price off spike + net selling
- **Exemptions:**
  - ≥ 3 higher lows in last 10 candles → **DEFER with size_down 0.5x** (not hard block)
  - Price ≥ 70% of spike peak → **EXEMPT** (not a blow-off)
- Without exemptions → **DEFER**

**Gate E: Range / Chop Zone Detection**
- ≥ 3 highs within 3% of resistance AND ≥ 3 lows within 3% of support AND neutral trend → **DEFER**
- Close > resistance × 1.015 → exempt

---

## 4. STAGE 2 — STRUCTURE / PATTERN (Structure Score Now Dominant)

### 4.1 Structure Score (0–100) — Independent Pass Path

**Function:** `_compute_structure_score()` → int (0–100)

| Component | Max Points | Logic |
|-----------|-----------|-------|
| Higher Lows | +20 | ≥ 2 higher lows → 20pts; 1 → 10pts |
| Trendline Respected | +20 | Ascending support or trendline_score > 50 |
| Resistance Touches | +20 | ≥ 3 touches within 3% → 20pts; 2 → 10pts |
| Volume Trend | +20 | Increasing volume: > 0.3 → 20pts; > 0.1 → 12pts; > 0 → 6pts |
| Tight Consolidation | +20 | Range < 8% → 20pts; < 15% → 12pts; < 25% → 6pts |

**KEY CHANGE: Structure Score >= 55 independently passes Stage 2, even if pattern confidence is low.**
This catches early bullish setups BEFORE pattern confirmation — critical for memecoins that move fast.

### 4.2 Pattern Detection (`BullishPatternDetector.detect_patterns()`)

**Patterns detected (with weights):**
| Pattern | Weight |
|---------|--------|
| Ascending Triangle | 25 |
| Bull Flag | 25 |
| Staircase (HH+HL) | 20 |
| Flat Base | 18 |
| Falling Wedge | 15 |
| Liquidity Sweep Reversal | 15 |
| Double Bottom | 12 |
| Symmetrical Triangle | 10 |

**Universal Pre-Validation (ALL patterns):**
1. Data sufficiency: ≥ 20 candles
2. Noise filter: avg wick/body ratio ≤ 1.5 (raised to 2.0 when volume > 3% of MC)
3. Trend context: ascending_triangle/bull_flag blocked in confirmed downtrend
4. Compression: ascending_triangle/symmetrical_triangle must show narrowing range (< 60% ratio)

**Pressure Score (0–100):**
| Component | Max Points |
|-----------|-----------|
| Higher Lows | 25 |
| Compression | 20 |
| Volume Trend | 20 |
| Wick Rejections | 20 |
| Failed Breakdowns | 15 |

### 4.3 Stage 2 Pass Logic (Updated)

**Three independent pass paths:**

```
IF structure_score >= 55:
    → PASS (structure independently confirms bullish setup)

IF pattern_confidence >= 45:
    → PASS (partial pattern confidence sufficient)

ELSE:
    → DEFER (wait for structure or pattern to develop)
```

**Pattern Scoring Tiers:**
| Condition | Score | Signal Type |
|-----------|-------|-------------|
| Confirmed/breaking pattern, conf ≥ 45 | 30 | STRONG |
| Pressure ≥ 60 | 22 | EARLY |
| Pressure ≥ 45 + accumulation stage | 15 | SPECULATIVE |
| None | 0 | NONE |

**Hard Floor Check:**
- `pattern_score < 15 AND structure_score < 55` → **STAGE2_NO_PATTERN: DEFER**

---

## 5. STAGE 3 — BINARY ENTRY TIMING FILTER (Completely Redesigned)

**Stage 3 is now a pure PASS/DEFER gate with ZERO score influence.**

### How It Works

Stage 3 checks entry timing conditions. If ANY condition fails → immediate DEFER. If all pass → PASS unchanged (score untouched).

### Entry Timing Checks

| Check | Condition | Action |
|-------|-----------|--------|
| Near Resistance | Price within 0–3% of resistance | **DEFER** (wait for breakout or pullback) |
| Weak Breakout | Breakout-intent entry but vol < 1.3x | **DEFER** (insufficient volume conviction) |
| Bad Risk/Reward | Upside < 8% AND downside > 12% | **DEFER** (unfavorable entry) |

**Breakout Intent Detection** (provisional — computed before Stage 4 assigns entry type):
- `force_entry_type == 'BREAKOUT'` (momentum fast-track)
- `token_data['entry_type'] == 'BREAKOUT'` (already classified)
- `pipeline_path == 'MOMENTUM'` (momentum path tokens are breakout-intent)
- Price is above resistance level

### Size Adjustments (Not Penalties)

Conditions that previously applied score penalties now apply position size reductions:

| Condition | Action |
|-----------|--------|
| PND Recovery Override (token passed LIFETIME_PND with recovery clause) | `size_adjustment = 0.5x` |
| Blow-Off Higher-Lows (token passed blow-off with HL exemption) | `size_adjustment = 0.5x` |

These reduce position size but DO NOT affect the pipeline score.

### What Was Removed

- All `-N pts` penalty logic (was -10, -12, -8, -5, -6, -15, -10)
- Legacy penalty flags (`s3_near_resistance`, `s3_pump_speed_high`) — still set by earlier code but no longer consumed
- `ctx_penalty` variable — eliminated entirely from scoring formula
- Penalty accumulation / stacking problem — gone

---

## 6. STAGE 4 — SCORING & DECISION (Improved Score Spread)

### STAGE4_BYPASS Status
`STAGE4_BYPASS = False` — Stage 4 is **active** and runs for all tokens.

### Scoring Formula (Updated)

```
volume_score:
  vol_ratio >= 2.0  → 30
  vol_ratio >= 1.5  → 22
  vol_ratio >= 1.0  → 12
  else              → 5

structure_bonus (INCREASED):
  structure_score >= 60  → +15  (was +10)
  structure_score >= 40  → +8   (was +5)
  else                   → 0

pressure_contribution (INCREASED):
  min(28, pressure_score × 0.30)  (was min(25, × 0.28))

total_score = min(100, stage_score + pattern_score + volume_score + pressure_contribution + structure_bonus)
```

**NO PENALTY SUBTRACTION — Stage 3 is binary, score is clean.**

### Score Breakdown
| Factor | Range | Source |
|--------|-------|--------|
| stage_score | 0–25 | Stage 1 lifecycle classification confidence |
| pattern_score | 0–30 | Stage 2 pattern tier (30/22/15/0) |
| volume_score | 0–30 | Volume ratio classification (30/22/12/5) |
| pressure_contribution | 0–28 | Pressure score × 0.30, capped at 28 |
| structure_bonus | 0–15 | Based on structure_score thresholds |

**Max theoretical score:** 128 (capped to 100)

### Pre-Stage-4 Gates

1. **Pattern Gate:** Must have confirmed_pattern OR forming/confirmed/breaking stage OR `pattern_confidence ≥ 45` OR `structure_score ≥ 55`. If none → **STAGE4_NO_PATTERN: DEFER to Stage 2**.

2. **Zombie Eviction:** `stage4_reentries_count > 2` → **STAGE4_ZOMBIE_EVICT** (prevents infinite loops).

### Final Decision Rule

```
total_score >= 75  → STRONG_BUY  → SEND SIGNAL
total_score >= 60  → BUY         → SEND SIGNAL
total_score >= 50  → SPECULATIVE → SEND SIGNAL
total_score < 50   → STAGE_SCORE_LOW: DEFER to Stage 2
```

### Entry Type Determination

- SUPPORT_ENTRY: Price near support with confirmed ascending trendline
- BREAKOUT_ENTRY: Price above resistance with volume expansion
- TREND_ENTRY: Active ascending trendline with holding structure
- DEFER: No valid trigger → **STAGE4_ENTRY_TIMING: DEFER** (30-second re-check)

---

## 7. AI SYSTEM INTERACTION

### What Gets Sent to SuperAI

Full enriched `token_data` including all pipeline outputs: `entry_type`, `signal_tier`, `entry_score`, `confirmed_pattern`, `pattern_confidence`, `pressure_score`, `token_stage`, `stage_score`, `pipeline_path`, `ignition_score`.

### SuperAI Decision

Returns: `signal_type` (BUY/REJECT/LEARNING), `confidence` (0–100), `conviction_score`, `category`, `ai_reasoning`.

### Where AI Sits in Final Decision

1. Entry gates failed → AI overridden to **REJECT**
2. Entry gates passed AND AI returns REJECT → rejected (AI has veto power)
3. Entry gates passed AND AI returns BUY → micro-exhaustion check:
   - `should_avoid_entry = True` → BUY downgraded to LEARNING
   - Exhaustion passes → **BUY SIGNAL SENT**

### Confidence Penalty Application

- BUY/REJECT: Full security penalty applied
- LEARNING: Only 25% of penalty applied

---

## 8. SCORE DISTRIBUTION (AFTER ALL FIXES)

### Strong Tokens (STRONG_BUY, score 75–100)

Typical profile:
- Confirmed ascending triangle or bull flag (pattern_score = 30)
- Volume ratio ≥ 2.0 (volume_score = 30)
- Stage confidence ~15 (stage_score)
- Pressure ≥ 60 (pressure_contribution = 18)
- Structure score ≥ 60 (structure_bonus = 15)
- **Expected score: 85–100** (no penalty drag)

### Average Tokens (BUY, score 60–74)

Typical profile:
- Forming pattern with decent confidence (pattern_score = 22)
- Volume ratio 1.5–2.0 (volume_score = 22)
- Moderate stage confidence (~12)
- Pressure ~50 (pressure_contribution = 15)
- Structure score ≥ 40 (structure_bonus = 8)
- **Expected score: 65–75**

### Weak Tokens (SPECULATIVE, score 50–59)

Typical profile:
- Early setup (pattern_score = 15)
- Volume ratio 1.0–1.5 (volume_score = 12)
- Low stage confidence (~8)
- Pressure ~35 (pressure_contribution = 10)
- Structure bonus = 0
- **Expected score: 50–55**

### Tokens That Don't Pass (score < 50)

- pattern_score = 0 (no pattern or pressure too low)
- volume_score = 5 (vol < 1.0x)
- Minimal stage/pressure/structure
- **Expected score: 20–40** — clearly separated from passable tokens

### Why Score Spread Is Now Better

1. **No penalty compression** — previously a token with raw 70 could be dragged to 48 by penalties; now 70 stays 70
2. **Structure bonus increased** — strong structures get +15 (was +10), adding clear separation
3. **Pressure contribution increased** — high-pressure tokens get up to +28 (was +25)
4. **Stage 3 bad entries DEFER instead of penalize** — bad timing doesn't compress good tokens' scores, it just waits

---

## 9. TOKEN EXAMPLES

### Example 1: Token that PASSES (STRONG_BUY)

**Token:** $ALPHA — Ascending triangle confirmed, 3 higher lows, volume expanding, $180K MC

| Stage | Check | Result |
|-------|-------|--------|
| Security | Mint/freeze revoked, 600 holders, TYPE_A | **PASS** |
| Stage 1 | trend_score = +4, no blow-off, no bleed | **PASS** |
| Stage 2 | structure_score = 70, ascending_triangle conf=72 | **PASS** (both paths) |
| Stage 3 | Resistance 12% away, vol=2.1x, upside=18%, downside=6% | **PASS** (all timing checks OK) |
| Stage 4 | stage=15 + pattern=30 + volume=30 + pressure=18 + struct=15 = **100** | **STRONG_BUY** |
| SuperAI | BUY (confidence 78%, conviction 8) | **BUY SIGNAL SENT** |

### Example 2: Token that Gets BLOCKED at Security

**Token:** $SCAM — Fake holders, coordinated wallets

| Stage | Check | Result |
|-------|-------|--------|
| Security | Top 5 wallets control 58% | **TYPE_D_RUG: HARD BLOCK** |

Never reaches entry gates.

### Example 3: Token DEFERRED at Stage 3 (bad timing)

**Token:** $CLOSE — Good structure but entering near ceiling

| Stage | Check | Result |
|-------|-------|--------|
| Security | TYPE_A | **PASS** |
| Stage 1 | trend_score = +3 | **PASS** |
| Stage 2 | structure_score = 62, bull_flag forming | **PASS** |
| Stage 3 | Price is 2.1% from resistance | **DEFER** (near resistance, wait for breakout) |

Token deferred. Re-evaluated in 30 seconds. If price breaks resistance, it passes Stage 3 on re-check.

### Example 4: Token PASSES on Structure Score alone (NEW)

**Token:** $EARLY — No confirmed pattern but strong bullish structure developing

| Stage | Check | Result |
|-------|-------|--------|
| Security | TYPE_A | **PASS** |
| Stage 1 | trend_score = +2, accumulation stage | **PASS** |
| Stage 2 | pattern=DEFER (no confirmed pattern), but structure_score = 58 | **PASS** (structure >= 55 independent pass) |
| Stage 2 | pattern_score = 15 (pressure=48 + accumulation) | pattern_score=15 |
| Stage 3 | Resistance 15% away, vol=1.8x, good R/R | **PASS** |
| Stage 4 | stage=12 + pattern=15 + volume=22 + pressure=14 + struct=8 = **71** | **BUY** |
| SuperAI | BUY (confidence 65%) | **BUY SIGNAL SENT** |

This token would have been DEFERRED in the old system (structure was only 50 threshold, and penalties would have dragged score down).

---

## 10. KNOWN LIMITATIONS (HONEST SECTION)

### 10.1 Pattern Score is Step-Function, Not Continuous

Pattern scores jump between 0/15/22/30 with no interpolation. This creates cliff effects near tier boundaries.

### 10.2 Structure Score Data Dependency

`_compute_structure_score()` relies on `diagonal_analysis` from ChartAnalyzer. When ChartAnalyzer data is missing, up to 40 points (trendline + resistance) can be lost, making the 55-threshold harder to reach. Tokens with incomplete chart data are disadvantaged.

### 10.3 Dead Token Filter Placement

The Dead Token Filter runs before `_run_stages_2_to_4()` but uses `STAGE3_REAL_FLAG` labels. This is legacy naming that doesn't match the new architecture. The filter works correctly; only metrics labeling is misaligned.

### 10.4 Holder Density Data Dependency

When DexScreener doesn't return holder data (common for very new tokens), the holder density gate is skipped entirely.

### 10.5 Volume Ratio Calculation Variance

Volume ratio is calculated differently for momentum vs structure paths (breakout candle ratio vs 5-min average). Can produce different volume_score values for the same token depending on pipeline path.

### 10.6 PND Vertical Dumps Recency Weighting

Dumps > 2 hours old count as 0.5 instead of 1.0. A token with 5 old dumps gets count = 2.5, passing the >= 3 threshold. Intentional but potentially too lenient for tokens with many historical dumps.

### 10.7 No Win-Rate Feedback Loop

Pipeline thresholds are static. No automated system adjusts them based on actual trade outcomes. Requires manual analysis and adjustment.

### 10.8 Stage 3 Binary = All-or-Nothing

The new binary Stage 3 means a token that is 2.9% from resistance gets DEFERRED, but one at 3.1% passes freely. There's no intermediate "caution" state. The size_down mechanism only applies to PND/blow-off conditions, not to borderline timing cases.

### 10.9 Breakout Quality Filter (BQF) Overlap

BQF in Stage 4 has its own volume conviction check. Combined with Stage 3's weak-breakout DEFER (vol < 1.3x), breakout entries are volume-gated twice. BQF uses a separate threshold (configurable), which could create inconsistency.

---

*Report generated from actual code analysis. All thresholds, formulas, and conditions verified against source files as of April 2, 2026. Reflects all 3 advisor-requested fixes.*

# Layer 1 — Decision Quality Fix Plan (Apr 14, 2026)

## Status: PHASE 1 IMPLEMENTED (Expert Approved)

Expert approved the plan. Phase 1 (Tasks 1, 2, 5) implemented. Phase 2 (Tasks 3, 4) and Phase 3 (Task 6) pending.

---

## WHAT'S ALREADY DONE (committed before this plan)

Three changes were implemented in the prior commit. They are live but can be reverted:

### A. Entry Validation Gate (ai_decision_agent.py lines 205–222)
- After AI returns BUY, checks `mode_signals`:
  - `near_resistance=True` AND `breakout_detected=False` → forces WAIT
  - `support_distance_pct > 15` AND `breakout_detected=False` → forces WAIT
- Also added `support_distance_pct` to `_compute_mode_signals()` output

### B. Mode-Aware Peak Protection (ai_exit_decision_engine.py lines 2585–2603)
- `_check_peak_profit_protection` now accepts `tracking_state` and reads `ai_tp_mode`
- RUNNER: 60/55/65% drawdown tolerance (was 30/40/50)
- SCALP: 25/35/40% tolerance (tighter than default)
- SWING/default: 30/40/50% (unchanged)

### C. Mode-Aware Hard Trailing Floor (ai_exit_decision_engine.py lines 2747–2769)
- RUNNER: keep 40% of gains at 100+ peak, 35% at 50+ (wider swing room)
- SCALP: keep 70% at 100+, 60% at 50+ (lock profits fast)
- SWING/default: keep 60%/50% (unchanged)

### D. Universal TP Bypass for Mode Tokens (layered_exit_system.py line 2385)
- Universal +20% TP is SKIPPED when `ai_tp_mode` is set on tracking_state
- This lets mode-specific TP ladder in `_evaluate_layer0_autopilot` actually run

### E. Confidence Anchoring Fix (ai_decision_agent.py line 138)
- Added 75 and 68 to `ANCHORED_SCORES` (was {72, 65, 70}, now {72, 65, 70, 75, 68})

---

## WHAT STILL NEEDS TO BE BUILT

---

## TASK 1 — STRENGTHEN ENTRY VALIDATION (Upgrade existing gate)

### Current gap
The existing gate (done above) converts BUY→WAIT for near-resistance and extended-from-support. But:
1. WAIT tokens get re-evaluated and can eventually BUY at the same bad price (CATZILLA pattern)
2. "Mid-range" entries (not near support, not a breakout) are still allowed
3. No R/R ratio enforcement

### Proposed changes

**File: `ai_decision_agent.py`**

Upgrade the entry validation block (lines 205–222) to:

```
if data['decision'] == 'BUY':
    ms = mode_signals or {}
    entry_block_reason = None
    nr = ms.get('near_resistance')
    bo = ms.get('breakout_detected', False)
    sup_dist = ms.get('support_distance_pct')
    res_dist = ms.get('resistance_distance_pct')  # NEW

    # Rule 1: Near resistance without breakout → SKIP (not WAIT)
    if nr is True and not bo:
        entry_block_reason = 'NEAR_RESISTANCE_NO_BREAKOUT'
        force_skip = True

    # Rule 2: Extended from support without breakout → SKIP
    elif sup_dist is not None and sup_dist > 15 and not bo:
        entry_block_reason = 'EXTENDED_FROM_SUPPORT'
        force_skip = True

    # Rule 3: Mid-range — not near support AND not breakout → SKIP
    # "Mid-range" = support > 8% away AND resistance > 8% away AND no breakout
    elif (sup_dist is not None and res_dist is not None
          and sup_dist > 8 and res_dist > 8 and not bo):
        entry_block_reason = 'MID_RANGE_NO_EDGE'
        force_skip = True

    # Rule 4: Bad R/R ratio — more downside than upside → SKIP
    elif (sup_dist is not None and res_dist is not None
          and sup_dist > 0 and res_dist > 0):
        rr_ratio = res_dist / sup_dist
        if rr_ratio < 1.5:
            entry_block_reason = f'BAD_RR_RATIO_{rr_ratio:.1f}'
            force_skip = True

    if entry_block_reason:
        data['decision'] = 'SKIP'  # Changed from WAIT to SKIP
        data['_override_reason'] = entry_block_reason
```

**Key change: SKIP instead of WAIT.** The CATZILLA problem was that WAIT re-evaluations eventually pushed timing above 60 and triggered a BUY. By using SKIP, the token won't enter the WAIT queue and re-evaluate at bad levels.

**File: `ai_data_collector.py`**

Add `resistance_distance_pct` to mode_signals output (it's already computed in `sr_data` but not included in `_compute_mode_signals`):

```python
return {
    ...existing fields...
    'support_distance_pct': support_dist_pct,
    'resistance_distance_pct': sr_data.get('resistance_distance_pct'),  # NEW
}
```

### CATZILLA simulation with these rules

| Time | Price vs Support | Breakout? | R/R | Rule Hit | Result |
|------|-----------------|-----------|-----|----------|--------|
| 01:00 | +18% from support | No | 0.8:1 | EXTENDED_FROM_SUPPORT | SKIP |
| 02:00 | +22% from support | No | 0.6:1 | EXTENDED_FROM_SUPPORT + BAD_RR | SKIP |
| 02:30 | +25% from support | No | 0.4:1 | EXTENDED_FROM_SUPPORT | SKIP |

Result: CATZILLA never enters. Loss of -23.2% avoided.

---

## TASK 2 — MODE CLASSIFICATION ENFORCEMENT (Strengthen existing guardrails)

### Current state
- AI suggests tp_mode (SCALP/SWING/RUNNER)
- Backend validates RUNNER: quality<75 or timing<65 → downgrade to SWING
- Backend validates RUNNER: volume declining or bearish TFs ≥ 2 → downgrade to SWING
- No backend enforcement for SCALP conditions

### Problem
The AI can assign SWING to a token that clearly has RUNNER characteristics (BLOCKADE pattern). The AI interprets signals generically and defaults to SWING.

### Proposed changes

**File: `ai_decision_agent.py`**

Add a SYSTEM-LEVEL mode override that runs AFTER AI suggestion. The system independently evaluates mode_signals and can UPGRADE or DOWNGRADE the AI's choice:

```python
# After existing RUNNER downgrade logic (line 200), add system-level classification:

def _system_classify_mode(ai_mode, mode_signals, quality, timing):
    """System-level mode classification that can override AI suggestion."""
    ms = mode_signals or {}
    bo = ms.get('breakout_detected', False)
    vol = ms.get('volume_trend')
    alignment = ms.get('multi_tf_alignment', 0)
    bearish = ms.get('multi_tf_bearish_count', 0)
    nr = ms.get('near_resistance')
    structure = ms.get('structure_type', 'unknown')

    # RUNNER upgrade: AI said SWING but signals clearly match RUNNER
    if ai_mode == 'SWING':
        if (bo and vol == 'expanding' and alignment >= 3
                and bearish == 0 and quality >= 75 and timing >= 65):
            return 'RUNNER', 'SYSTEM_UPGRADE_RUNNER_SIGNALS_MET'

    # SCALP enforcement: if near resistance + weak momentum, force SCALP
    if ai_mode in ('SWING', 'RUNNER'):
        if (nr is True and not bo and vol in ('declining', 'steady')
                and structure != 'higher_lows'):
            return 'SCALP', 'SYSTEM_DOWNGRADE_WEAK_NEAR_RESISTANCE'

    # SCALP enforcement: multiple bearish timeframes = not a swing
    if ai_mode == 'SWING':
        if bearish >= 3 and vol == 'declining':
            return 'SCALP', 'SYSTEM_DOWNGRADE_BEARISH_DECLINING'

    return ai_mode, None
```

This adds:
1. **RUNNER upgrade** — if AI says SWING but all RUNNER conditions are met, system overrides to RUNNER
2. **SCALP downgrade** — if near resistance with weak momentum, force SCALP regardless of AI
3. **SCALP downgrade** — if 3+ bearish timeframes + declining volume, force SCALP

### BLOCKADE simulation

| Signal | Value |
|--------|-------|
| breakout_detected | True (price above resistance, volume 2.1x) |
| volume_trend | expanding |
| multi_tf_alignment | 3 (5m, 15m, 1h bullish) |
| multi_tf_bearish_count | 0 |
| quality | 73 |

AI assigned: SWING
System check: breakout=True, vol=expanding, alignment=3, bearish=0 — BUT quality=73 < 75 threshold
Result: Stays SWING (quality gate still prevents upgrade)

**Discussion point for expert:** Should we lower the RUNNER quality gate to 70? BLOCKADE scored 73 and went +300%. The 75 threshold is strict — a 2-point miss loses the RUNNER classification. Options:
- A) Lower to 70 (more RUNNER signals, slightly more risk)
- B) Keep at 75 but add momentum override: if breakout + expanding volume + alignment ≥ 3, allow RUNNER at quality 70+
- C) Keep strict at 75 (fewer false RUNNER signals)

---

## TASK 3 — MODE MUST CONTROL EXECUTION (Architecture fix)

### Current execution order (what happens per monitoring tick)

```
1. Rug Kill-Switch (liquidity=0)               → 100% exit    [KEEP]
2. Support Break Kill-Switch (>12% below)       → 100% exit    [KEEP]
3. Hard Drawdown Guard (>20% from ATH, 1h+)     → 100% exit    [KEEP]
4. Peak Profit Protection (drawdown from peak)   → partial exit [NOW MODE-AWARE ✅]
5. Hard Trailing Floor (max drawdown from peak)  → 100% exit    [NOW MODE-AWARE ✅]
6. Layered Exit System:
   6a. Hybrid Stop Check                         → stop-loss    [NEEDS MODE INTEGRATION]
   6b. Stagnation Exit                           → full exit    [ALREADY DONE]
   6c. Breakout Failure Exit                     → full exit    [ALREADY DONE]
   6d. Runner Dynamic Stop                       → stop adjust  [ALREADY DONE]
   6e. Time Pressure                             → partial/full [ALREADY DONE]
   6f. Universal +20% TP                         → 30% exit     [NOW BYPASSED FOR MODE ✅]
   6g. MODE_C structural exit OR Layer0 Autopilot → mode TPs    [NEEDS CLEANUP]
7. Layer 1 - Anticipatory Exit                   → partial exit [NEEDS MODE RULES]
8. Layer 2 - Contextual Exit                     → partial exit [NEEDS MODE RULES]
9. Layer 3 - Defensive Exit                      → partial exit [NEEDS MODE RULES]
10. Legacy AI Scoring                            → varies       [KEEP AS LAST RESORT]
```

### What's already fixed (prior commit)
- Step 4: Peak Protection is mode-aware (RUNNER has wider tolerance)
- Step 5: Hard Floor is mode-aware
- Step 6f: Universal TP skipped for mode-enabled tokens

### What still needs fixing

**A. Hybrid Stop (step 6a) must respect mode stops**

Currently `layered_exit_system.py` has `_tp_mode_stop_config`:
```python
'SCALP': {'hard_stop': -12.0, 'post_tp_trail': -10.0},
'SWING': {'hard_stop': -18.0, 'post_tp_trail': -12.0},
'RUNNER': {'hard_stop': -15.0, 'post_tp_trail': -10.0, 'breakeven_after_tp1': True},
```

But the hybrid stop check (`_evaluate_hybrid_stop`, around line 1030) uses `MODE_A/MODE_B/MODE_C` thresholds from `_classify_stop_mode`, NOT the AI tp_mode stops. The two systems are independent.

**Proposed fix:** In `_evaluate_hybrid_stop`, if `ai_tp_mode` is set on tracking_state, use the `_tp_mode_stop_config` thresholds instead of the MODE_A/B/C thresholds:

```python
# Inside _evaluate_hybrid_stop:
tp_mode = getattr(state, 'ai_tp_mode', None) if state else None
if tp_mode and tp_mode in self._tp_mode_stop_config:
    mode_stop = self._tp_mode_stop_config[tp_mode]
    hard_stop_threshold = mode_stop['hard_stop']
    # Override MODE_A/B/C threshold with mode-specific one
else:
    # Fall back to existing MODE_A/B/C classification
    ...
```

**B. Layers 1-3 (Anticipatory, Contextual, Defensive) need mode awareness**

Currently these layers evaluate RSI exhaustion, momentum decay, support/resistance breaks etc. They are mode-agnostic — they don't know if the token is SCALP (exit aggressively) or RUNNER (hold through volatility).

**Proposed fix:** Add mode-dependent signal thresholds:

```
SCALP: Lower the bar for anticipatory/contextual exits
  - RSI exhaustion trigger at RSI > 65 (instead of 75)
  - Momentum decay triggers faster (2 signals instead of 3)

SWING: Keep current thresholds (they were designed for this)

RUNNER: Raise the bar significantly
  - RSI exhaustion only at RSI > 85
  - Momentum decay needs 4+ signals
  - Contextual exit disabled unless structure break is confirmed
  - Defensive exit only on confirmed lower-high + lower-low
```

This ensures RUNNER tokens aren't exited prematurely by cautious layer signals.

**C. SCALP time limit enforcement**

SCALP tokens should have a hard time limit. The time pressure system already exists (added in T005) but it uses:
- SWING: 90min partial, 180min full
- All modes: 180min full

**Proposed fix:** SCALP-specific time pressure:
- 60min: partial exit (50%)
- 120min: full exit (SCALP shouldn't run 2+ hours)

**D. RUNNER moon bag enforcement**

After RUNNER hits TP3 (+100%), the remaining position should be a "moon bag" (15-25% of original) that only exits on structure break, never on time pressure or momentum decay.

**Proposed fix:** After RUNNER TP3 fires, set a flag `runner_moon_bag_active=True` on tracking_state. When this flag is True:
- Time pressure: disabled
- Anticipatory exit: disabled
- Contextual exit: only on confirmed structure break
- The only exit triggers: rug detection, support break kill-switch, confirmed lower-high+lower-low

---

## TASK 4 — REMOVE LOGIC CONFLICTS (Clear priority chain)

### Current conflicts identified

**Conflict 1: _classify_stop_mode (MODE_A/B/C) vs ai_tp_mode (SCALP/SWING/RUNNER)**

These are TWO independent classification systems that both affect execution:
- `_classify_stop_mode` dynamically reclassifies based on in-trade behavior (momentum, structure)
- `ai_tp_mode` is set at entry and determines TP ladder

They can conflict: a RUNNER token that dips briefly gets reclassified to MODE_A (weak), triggering MODE_A hard stop at -15% while RUNNER hard stop is -15% but with breakeven logic.

**Proposed resolution:**
When `ai_tp_mode` is set:
- `_classify_stop_mode` still runs but its output is INFORMATIONAL (logged, not acted upon)
- The actual stop thresholds come from `_tp_mode_stop_config[ai_tp_mode]`
- Exception: MODE_A "Critical Signals" (continuation fail, distribution>60%, cluster danger) ALWAYS override — these are "the token is rugging" signals, not momentum signals

**Conflict 2: Regime Guard can block mode TPs**

The Regime Guard Authority Layer (in `_create_result`) can convert a TP decision to HOLD. This means even if SWING TP1 fires at +20%, the Regime Guard can block it.

**Proposed resolution:** Regime Guard should NOT block mode-specific TPs for the first TP in the ladder (TP1). Rationale: TP1 is risk-off profit locking. Blocking TP1 defeats the purpose of the mode system. Regime Guard can still block TP2+ if conditions are unfavorable.

**Conflict 3: Multiple partial exits can exceed 100%**

Peak Protection can fire 75% exit, then a mode TP can fire 25% exit, then another layer can fire 25% — total exceeds 100%. The cumulative_tp_pct tracking exists but Peak Protection doesn't check it.

**Proposed resolution:** All exit paths must check `cumulative_tp_pct`. If remaining position < exit_percent requested, cap at remaining position.

### Proposed priority chain (final)

```
PRIORITY 1 — EMERGENCY (unconditional, all modes)
  1a. Rug detection (liquidity=0)
  1b. Support Break Kill-Switch (>12% below support, confirmed)
  1c. Extreme drawdown (ATH drop >60%)

PRIORITY 2 — STRUCTURE BREAK (mode-influenced)
  2a. Hard Drawdown Guard (mode-aware thresholds)
  2b. Hybrid Stop-Loss (uses ai_tp_mode thresholds, not MODE_A/B/C)
  2c. Hard Trailing Floor (mode-aware, already done)

PRIORITY 3 — PROFIT PROTECTION (mode-controlled)
  3a. Peak Profit Protection (mode-aware, already done)

PRIORITY 4 — MODE-SPECIFIC TP LADDER (the core system)
  4a. SCALP: +10/+20/+30% ladder
  4b. SWING: +20/+40/+60/+80% ladder
  4c. RUNNER: +30/+60/+100/+150/+200% ladder
  No other system fires TPs at these levels.

PRIORITY 5 — SECONDARY EXITS (mode-influenced)
  5a. Stagnation exit (peak<3%, roi<-3%, 30min)
  5b. Breakout failure (RUNNER, below resistance within 20min)
  5c. Time pressure (mode-specific limits)
  5d. Anticipatory/Contextual/Defensive (mode-adjusted thresholds)

PRIORITY 6 — LAST RESORT
  6a. Legacy AI scoring (only if nothing above triggered)
```

---

## TASK 5 — SECURITY HARDENING

### Current state
- Bubblemaps API checks top-3 clusters: ≥50% → HARD BLOCK
- 4+ clusters ≥60% combined → HARD BLOCK
- Confidence penalties for medium concentrations
- `AdvancedClusterDetector` does multi-hop funding analysis
- Sybil grid detection, fresh wallet detection, coordinated buy detection

### Gaps found
1. **Hub-spoke topology not caught:** 30+ connected wallets each holding 8-12% pass because no single cluster exceeds thresholds
2. **API failure = fail-open:** If Helius rate-limits, system applies flat -35% penalty instead of blocking
3. **Young token relaxation:** Tokens <2h old get Top10 up to 75% — too lenient
4. **No-sell clusters pass:** System only hard-blocks clusters that are actively selling. Pre-sell distribution (30 wallets, 0 sells yet) gets a penalty, not a block

### Proposed changes

**File: `pumpfun_security_gate.py`**

**A. Lower hard-block thresholds for Pump.fun tokens:**
```python
# Current:
HARD_BLOCK_TOP3 = 50  # top 3 clusters >= 50%
HARD_BLOCK_TOTAL = 60  # all clusters >= 60%

# Proposed:
HARD_BLOCK_TOP3 = 40  # top 3 clusters >= 40%
HARD_BLOCK_TOTAL = 50  # all clusters >= 50%
```

**B. Add connected-node-count check:**
If Bubblemaps returns 10+ wallets in connected clusters (regardless of individual %), apply hard block. Dense connection graphs are not organic for Pump.fun tokens.

```python
# After existing cluster analysis:
total_connected_wallets = sum(c.get('wallet_count', 0) for c in clusters if c.get('connected'))
if total_connected_wallets >= 10:
    return HARD_BLOCK, 'DENSE_CLUSTER_GRAPH'
```

**C. Tighten young token thresholds:**
```python
# Current for <2h tokens:
MAX_TOP1_YOUNG = 35  # → Proposed: 25 (same as mature)
MAX_TOP10_YOUNG = 75  # → Proposed: 65
```

**D. API failure = block instead of penalty:**
```python
# Current: if Helius fails, apply -35% confidence penalty
# Proposed: if Helius fails, apply HARD BLOCK for tokens under 1 hour old
# For tokens over 1 hour, keep -35% penalty (they've proven some longevity)
if cluster_detection_failed and token_age_hours < 1:
    return HARD_BLOCK, 'CLUSTER_API_FAILURE_YOUNG_TOKEN'
```

### CATZILLA simulation
CATZILLA had ~30 connected wallets in hub-spoke pattern. Under new rules:
- Connected wallet count: ~30 → **HARD_BLOCK** (threshold: 10)
- Result: CATZILLA never reaches AI evaluation. Loss avoided.

---

## TASK 6 — AI REASONING QUALITY (Secondary, after above)

### Changes (lower priority, implement after Tasks 1-5 are validated)

**File: `ai_prompt_templates.py`**

**A. Structured reasoning output (replace one-sentence limit):**
Change the `reasoning` field in output schema from a string to a structured object:
```json
"reasoning": {
    "mode_justification": "SWING: no breakout, mixed TF (2/4 bullish), volume steady",
    "key_levels": "Support $0.00015 (-12%), Resistance $0.00025 (+18%)",
    "risk_summary": "Weak socials but strong liquidity. R/R 1.5:1."
}
```

**B. Move mode selection rules closer to output schema** in the prompt template. GPT-4o-mini follows instructions better when they're adjacent to the output they affect.

**File: `ai_decision_agent.py`**

**C. Backend validation for mode justification:**
After parsing AI response, check that `reasoning` contains one of "RUNNER:", "SCALP:", "SWING:". If not, synthesize one from mode_signals data and append it.

**D. Confidence as calculated field:**
Since the AI consistently anchors confidence, consider making confidence a computed value:
```python
data['confidence'] = int((quality + timing) / 2)
```
This removes the AI's ability to anchor and makes confidence a direct function of the scores it does differentiate on.

---

## SUMMARY — BEFORE/AFTER COMPARISON

### BLOCKADE (peaked +118%, exited +10.4%)

| Phase | BEFORE (current system) | AFTER (proposed) |
|-------|------------------------|-------------------|
| Entry | BUY (Q=73, T=67) → SWING | BUY (Q=73, T=67) → System checks: breakout=True, vol=expanding, align=3, bearish=0, Q=73 < 75 → stays SWING (unless expert approves lowering gate to 70, then → RUNNER) |
| +20% | Universal TP fires 30% exit | Universal TP SKIPPED (mode token) → SWING TP1 fires: sell 25% |
| +40% | Peak Protection tier doesn't fire yet | SWING TP2 fires: sell 25% |
| +60% | No action | SWING TP3 fires: sell 20% |
| +80% | No action | SWING TP4 fires: sell 15% |
| Peak +118% → +41% | Peak Protection: lost 65% of peak → sells 50% | SWING: already sold 85%. Remaining 15% gets Peak Protection (50% loss from +118% = fires tier 3, sells remaining) |
| Final exit | +10.4% on full position | Estimated ~+52% blended ROI on exits across +20/+40/+60/+80 |

### CATZILLA (bought at top, exited -23.2%)

| Phase | BEFORE (current system) | AFTER (proposed) |
|-------|------------------------|-------------------|
| 01:00 | WAIT (Q=73, T=40) | WAIT → same |
| 02:00 | BUY (Q=75, T=64) — timing crossed 60 | SKIP — support_dist > 15%, near_resistance=True, no breakout → ENTRY_VALIDATION_BLOCK |
| Entry | Enters at top of pump | Never enters |
| Result | -23.2% loss | No position, $0 loss |

---

## FILES TO MODIFY

| File | Tasks | Changes |
|------|-------|---------|
| `ai_decision_agent.py` | T1, T2, T6 | Entry validation upgrade (SKIP not WAIT), system mode classifier, confidence calculation |
| `ai_data_collector.py` | T1 | Add resistance_distance_pct to mode_signals |
| `ai_exit_decision_engine.py` | T3, T4 | Already mode-aware (prior commit). Add cumulative_tp_pct check to Peak Protection |
| `layered_exit_system.py` | T3, T4 | Hybrid stop uses tp_mode thresholds; Layers 1-3 mode-adjusted; SCALP time limit; RUNNER moon bag; Regime Guard TP1 pass-through |
| `pumpfun_security_gate.py` | T5 | Lower thresholds, connected-node check, young token tightening, API failure blocking |
| `ai_prompt_templates.py` | T6 | Structured reasoning, reordered prompt |
| `token_tracking_state.py` | T3 | Add `runner_moon_bag_active` field |

---

## IMPLEMENTATION ORDER

```
Phase 1 (immediate): Tasks 1 + 2 + 5
  → Entry blocks bad trades, mode classification is enforced, security catches clusters
  → These are independent and can be done in parallel

Phase 2 (after Phase 1 validated): Tasks 3 + 4
  → Mode controls full execution pipeline, conflicts resolved
  → Requires careful testing — changes exit behavior for all positions

Phase 3 (after Phase 2 validated): Task 6
  → AI output quality improvements
  → Lower priority, less impact on trading performance
```

---

## QUESTIONS FOR EXPERT

1. **RUNNER quality gate:** Lower from 75 to 70? BLOCKADE scored 73 and would have been a perfect RUNNER. Risk: more false RUNNER signals.

2. **Entry SKIP vs WAIT:** I'm proposing SKIP (token is dropped entirely) instead of WAIT (re-evaluate later). WAIT caused CATZILLA — the re-evaluation eventually pushed timing above threshold. But SKIP means if support does form later, we miss it. Accept this tradeoff?

3. **Security: API failure = hard block for young tokens.** This is aggressive — if Helius rate-limits during a busy period, we block ALL tokens under 1 hour. Alternative: block only if other risk signals (high holder concentration) are also present. Which approach?

4. **Regime Guard vs TP1:** Letting TP1 always pass through the Regime Guard is a departure from "regime guard has absolute authority." The argument is that TP1 is risk-off (locking 25-30% of position), so blocking it only increases risk. Agree?

5. **Connected-node threshold at 10 wallets:** This catches hub-spoke patterns like CATZILLA. But legitimate tokens with engaged communities might have 10+ connected early wallets. Should we raise to 15? Or add a supply-weight check (10+ wallets connected AND holding >30% combined)?

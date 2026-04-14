# TP Mode System — Live Signal Analysis (Apr 13, 2026)

## Summary for Expert
Two signals fired in 12 hours. Both were assigned SWING mode. One was profitable (BLOCKADE, exited +10.4% after peaking at +118%), one was a loss (CATZILLA, exited -23.2%). Multiple systemic issues identified across entry, exit, and security layers.

---

## TOKEN 1: BLOCKADE ($BLOCKADE)

### Entry Signal
- Quality: 73/100 (B) | Timing: 67/100 (B) | Size: HALF
- Mode assigned: **SWING** (+20/+40/+60/+80%) | Stop: -18%
- AI reasoning: *"The token shows strong liquidity and bullish momentum, making it a favorable entry point despite weak social signals."*

### What Actually Happened
Token pumped to +118% ROI (chart shows it hit ~$1.3M MC from $312K entry — roughly +300% on MC). The system exited in fragments:
1. **TP1 at +23.5%** → UNIVERSAL +20% PARTIAL TP (30% exit) — this is the fixed floor, NOT the SWING ladder
2. **TP2 at +41.2%** → PEAK PROFIT PROTECTION (Was +96%, lost 57%) → 25% exit
3. **TP3 at +29.7%** → PEAK PROFIT PROTECTION (Was +96%, lost 69%) → 25% exit
4. **TP4 at +62.0%** → PEAK PROFIT PROTECTION (Was +118%, lost 48%) → 50% exit
5. **Final at +10.4%** → DOUBLE STRUCTURE FAILURE → full exit

### Issues Identified

#### ISSUE 1: SWING Mode Was Wrong — Should Have Been RUNNER
The token went +300% on the chart. SWING mode caps at +80%. This should have been RUNNER.

**Root cause:** The AI prompt's RUNNER criteria (`ai_prompt_templates.py` lines 77-90) require ALL of:
- `breakout_detected == true`
- `multi_tf_alignment >= 3`
- `multi_tf_bearish_count == 0`
- `volume_trend == "expanding"`

Even if the AI selected RUNNER, the backend guardrails (`ai_decision_agent.py` lines 192-199) would downgrade to SWING unless Quality >= 75 (BLOCKADE had 73). **The quality threshold of 75 killed RUNNER eligibility by just 2 points.**

**Recommendation for expert:** The RUNNER quality gate at 75 is too strict for tokens with strong momentum. Consider:
- Lowering RUNNER quality gate to 70
- OR adding a "momentum override" where very strong volume expansion + breakout can compensate for quality 70-74
- The 2-point miss (73 vs 75) on a token that went +300% shows the threshold is miscalibrated

#### ISSUE 2: NOT A SINGLE SWING TP ACTUALLY FIRED
Despite being assigned SWING mode (+20/+40/+60/+80% ladder), **zero** of the actual exits came from the SWING ladder. All exits came from:
- The **Universal +20% floor TP** (`layered_exit_system.py` line 2381) — fires BEFORE mode ladder
- The **Peak Profit Protection** (`ai_exit_decision_engine.py` lines 2546-2677) — fires on drawdowns from peak

**Root cause:** The `evaluate()` flow in `layered_exit_system.py` fires the Universal +20% TP at line 2381 BEFORE ever reaching `_evaluate_layer0_autopilot` (which contains the mode-specific thresholds). Once the Universal TP fires, it returns immediately. The token then pumped to +96% but NEVER triggered the SWING +40% TP because the Peak Profit Protection (a completely separate system in `ai_exit_decision_engine.py`) was intercepting exits at every drawdown from peak.

**This means the mode-specific SWING ladder is essentially dead code** — the Universal TP and Peak Profit Protection fire first and exhaust the position before the mode ladder ever runs.

**Recommendation for expert:**
- The Universal +20% TP should be DISABLED for mode-enabled tokens (SCALP/SWING/RUNNER have their own TP1s)
- OR the Universal TP should be merged into the mode system (SWING's +20% TP1 already covers this)
- Peak Profit Protection needs to be mode-aware: RUNNER tokens should have much wider drawdown tolerance (token went +118% → +62% which is only a 47% retracement, normal for runners)
- Peak Protection Tier 3 (50% peak lost, 25% exit) fired at +29.7% — this is premature for a SWING token with +96% peak

#### ISSUE 3: AI Reasoning Is Generic and Useless
The reasoning *"The token shows strong liquidity and bullish momentum, making it a favorable entry point despite weak social signals"* could apply to literally any token. It's a template sentence, not analysis.

**Root cause:** The prompt at line 152 says: `"reasoning": "<One sentence with specific risk/reward rationale based on the actual data>"`. One sentence is too constrained. The model produces filler because it has to compress its analysis into one sentence.

**Recommendation for expert:**
- Change to 2-3 sentences
- Require at minimum: (1) the mode justification, (2) specific price levels (support/resistance), (3) key risk factor
- Example: "SWING: Breakout above $0.00020 resistance with 2.1x volume expansion. Support at $0.00015 = 25% downside vs 40% upside to next resistance. Risk: weak socials, single whale owns 8%."

#### ISSUE 4: Bubblemap Shows Concerning Cluster Pattern
The BLOCKADE bubblemap shows a dense cluster of green nodes (center) with many connected wallets forming a hub-spoke pattern. This is characteristic of coordinated holder distribution — a single entity splitting holdings across many wallets.

**Root cause:** The Bubblemaps check (`pumpfun_security_gate.py` line 1990) only hard-blocks if **top 3 clusters >= 50%** or **4+ clusters >= 60%**. If the clusters are spread across many small wallets (each below threshold), the check only applies a confidence penalty (15-35%). With Quality 73, even a 15% penalty might not have been enough to block the buy.

**Additionally:** The Advanced Cluster Detector (`advanced_cluster_detector.py`) uses multi-hop funding traces but has a 40-second timeout. If the Helius RPC was slow, it may have fallen back to basic analysis which misses hub-spoke patterns visible on Bubblemaps.

**Recommendation for expert:**
- Add "total connected nodes" count check — if Bubblemaps shows 20+ connected nodes in a single cluster graph, that should trigger at minimum a heavy penalty
- Current thresholds are based on % of supply in top clusters, but don't account for the sheer number of linked wallets (which is what makes BLOCKADE's map alarming)

---

## TOKEN 2: CATZILLA ($CATZILLA)

### Entry Signal
- Quality: 75/100 (A) | Timing: 67/100 (B) | Size: HALF
- Mode assigned: **SWING** (+20/+40/+60/+80%) | Stop: -18%
- AI reasoning: *"The token shows strong quality signals with healthy liquidity and positive social engagement, and the entry timing is favorable with a good risk/reward ratio."*

### What Actually Happened
The chart shows the buy happened **at the very top** of an exhaustion pump, right after a vertical spike. Price immediately crashed through support. The sell at -23.2% was valid (support break exit).

### Issues Identified

#### ISSUE 5: Bought at the Absolute Top — AI Missed Exhaustion
Looking at the chart, CATZILLA had pumped from ~$60K MC to $280K MC in a near-vertical move. The bot bought at ~$189K MC right at the peak. The 5-minute candles would have shown:
- Vertical price acceleration (exhaustion pattern)
- Volume likely peaking or declining from the spike
- Price far above any established support

**Root cause:** The AI prompt's timing analysis should catch exhaustion patterns, but GPT-4o-mini gave timing 67/100 (B grade). The prompt says "entry timing is favorable" — this is objectively wrong for a token at the top of a vertical pump.

Several existing defenses should have caught this but apparently didn't:
1. **Chart Trend Pre-Filter was REMOVED** (per replit.md) — this used to block tokens with `peak_distance > 80%` or `h1_change < -40%`. It was removed because it "over-blocked legit pullback tokens." This removal may have been too aggressive.
2. **Stage 1 blow-off detection** should have caught the vertical spike
3. **The new Trade Filter** (`check_minimum_edge` in `ai_decision_agent.py`) doesn't check for vertical exhaustion patterns — it only checks for conflicting TF signals, no structure, and marginal scores

**Recommendation for expert:**
- Add exhaustion/vertical pump detection to `compute_mode_signals()`: if price is up >100% in last 2 hours AND current candle is showing bearish divergence (volume declining from peak), add a `near_exhaustion: true` flag
- The Trade Filter should check: if `near_resistance == true` AND `volume_trend == "declining"` → force SKIP or at minimum force SCALP mode
- Consider restoring a targeted version of the Chart Trend Pre-Filter that specifically catches "buy at ATH after vertical pump" without blocking pullback entries

#### ISSUE 6: Bubblemap Shows Clear Scam Pattern — Security Failed
The CATZILLA bubblemap shows massive interconnected clusters with many connected yellow nodes and clear hub-spoke topology. This is textbook coordinated distribution — far worse than BLOCKADE.

**Root cause (same as Issue 4):** The threshold-based Bubblemaps check at `pumpfun_security_gate.py` likely didn't trigger a hard block because:
1. The clusters may have been individually below the 50% top-3 threshold
2. The API may have returned incomplete data (530 errors from Bubblemaps API result in a -20% penalty, not a block)
3. The Advanced Cluster Detector may have timed out (40s limit)

The fact that CATZILLA has a Quality score of 75 suggests the security layer applied little to no penalty, meaning either:
- The Bubblemaps API didn't return accurate cluster data for this token
- OR the clusters were technically below the hard-block thresholds despite being visually obvious

**Recommendation for expert:**
- Log the actual Bubblemaps API response for every BUY signal (cluster %, wallet count, connected node count)
- Add "connected graph density" metric — CATZILLA's map shows ~30+ wallets in a connected web, which is structurally different from organic distribution
- Consider lowering the hard-block threshold from 50% to 40% for top-3 clusters (Pump.fun tokens specifically)

#### ISSUE 7: AI Reasoning Again Completely Generic
"The token shows strong quality signals with healthy liquidity and positive social engagement, and the entry timing is favorable with a good risk/reward ratio." — This says nothing specific. It doesn't mention price levels, chart patterns, or any actual data point.

Same root cause and recommendation as Issue 3.

---

## ISSUE 8: Only 2 Signals in 12 Hours — Volume Drop

The user asks whether this is market conditions or stricter filters. Based on code analysis:

**Both factors likely contributed:**

1. **New Trade Filter** (`check_minimum_edge` in `ai_decision_agent.py` added in this session) blocks:
   - Conflicting signals (bearish >= 2 + declining volume + quality < 65)
   - No structure + not expanding volume
   - Marginal scores (quality 55-59 + timing 50-54 + confidence < 60)

2. **The TP mode system itself** doesn't affect signal count — it only changes exit behavior. However, the RUNNER guardrails (quality >= 75 + timing >= 65) effectively mean most tokens can only get SWING/SCALP, which doesn't reduce signal count but does limit upside capture.

3. **Market conditions** — if Sunday/low volume period globally, fewer tokens pass the liquidity and volume thresholds

**To investigate:** Check the rejection tracker logs for how many tokens were blocked by `AI_TRADE_FILTER_*` reasons vs `AI_AGENT_SKIP` vs security blocks. This will show whether the new filter is too aggressive.

---

## Summary of All Issues for Expert

| # | Issue | Severity | File(s) | Fix Priority |
|---|-------|----------|---------|-------------|
| 1 | RUNNER quality gate 75 too strict (BLOCKADE missed by 2 pts) | HIGH | `ai_decision_agent.py` lines 192-193 | HIGH |
| 2 | SWING TP ladder never fires — Universal TP + Peak Protection intercept everything | CRITICAL | `layered_exit_system.py` lines 2381+, `ai_exit_decision_engine.py` lines 2546+ | CRITICAL |
| 3 | AI reasoning is generic boilerplate, says nothing specific | MEDIUM | `ai_prompt_templates.py` line 152 | MEDIUM |
| 4 | Bubblemaps cluster check misses hub-spoke patterns with many small wallets | HIGH | `pumpfun_security_gate.py` lines 1990-2066 | HIGH |
| 5 | No exhaustion/vertical pump detection — bought CATZILLA at ATH | HIGH | `ai_data_collector.py`, `ai_decision_agent.py` | HIGH |
| 6 | CATZILLA's obvious scam bubblemap not blocked by security | HIGH | `pumpfun_security_gate.py`, `advanced_cluster_detector.py` | HIGH |
| 7 | Same as #3 — AI reasoning quality | MEDIUM | `ai_prompt_templates.py` | MEDIUM |
| 8 | Only 2 signals in 12h — need rejection tracker analysis | LOW | Diagnostic — check logs | LOW |

## Critical Fix Priorities

### 1. CRITICAL: Mode-specific TP ladder is dead code
The Universal +20% TP fires BEFORE mode TPs. Peak Profit Protection fires INSTEAD of mode TPs. The entire SCALP/SWING/RUNNER exit system we just built is being bypassed by pre-existing exit layers.

**Fix options:**
- A) Disable Universal +20% TP for tokens with `ai_tp_mode` set (they have their own TP1)
- B) Make Peak Profit Protection mode-aware (RUNNER allows 60% drawdown from peak, SCALP allows 30%, SWING allows 40%)
- C) Change the `evaluate()` priority order: mode TPs should fire BEFORE Universal TP and Peak Protection

### 2. HIGH: Security layer missing cluster density/connectivity checks
Both tokens show alarming Bubblemaps patterns that were not blocked. The threshold-based system (top-3 cluster %) misses patterns where many small connected wallets create a web structure.

### 3. HIGH: No exhaustion detection at entry
CATZILLA buy at the top of a vertical pump is a fundamental entry timing failure. Need a `near_exhaustion` signal in `compute_mode_signals()`.

### 4. MEDIUM: RUNNER gate too strict + AI reasoning too vague
Quality 75 minimum killed RUNNER for a +300% token. AI reasoning needs specific data points, not template sentences.

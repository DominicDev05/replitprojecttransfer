# AI-Selected TP Mode System — Design Document

**Date:** April 13, 2026  
**Status:** Design → Implementation  

---

## 1. THE PROBLEM (from real trades)

Our exit system uses the same TP ladder for every token regardless of setup type. But tokens behave differently based on their chart pattern:

| Token | What Happened | What Should Have Happened |
|-------|---------------|--------------------------|
| GEM ALARM | Bought at support under bearish trendline → -40.5% | AI should recognize this as a risky bounce play → SCALP with tight -12% stop, take any profit at resistance |
| ADAMITY | Pumped +20% to resistance, we held, fell to -11% | AI should see resistance ceiling → SCALP, take profit at +15-20% near resistance |
| EDWARD | Bought far from support, no momentum → -14.1% | Better entry timing needed, but SCALP mode with tight stop would have limited loss to -12% |
| Baby Bull | Good token, legitimate loss at -15.9% | Valid loss — but SCALP stop at -12% saves 4% |
| Tortellini (prev batch) | Pumped +109%, captured +78% | RUNNER mode would let this breathe — correct behavior |

**The pattern:** Most tokens give 10-30% moves. A few give 100%+. Using the same TP ladder for both means we hold the 10-30% ones too long (they reverse) and we're only saved by the rare runner.

---

## 2. THE SOLUTION: AI-Selected TP Modes

At entry time, the AI classifies each token into one of three TP modes based on the chart setup, volume profile, and market structure.

### Mode Definitions

**SCALP** — Quick bounce / range-bound play
- The token is near support with resistance above, or in a choppy/range-bound pattern
- Expected move: 10-30%
- Strategy: Take profit fast, tight stop, don't let winners reverse into losers
- When to use: bearish higher TFs, low social momentum, near resistance ceiling, bounce off support

**SWING** — Standard trend continuation
- The token has healthy trend structure (higher lows, rising volume)
- Expected move: 20-60%
- Strategy: Balanced profit-taking at key levels, trailing stop after first TP
- When to use: mixed TF alignment, moderate momentum, clear support/resistance range

**RUNNER** — Breakout with strong multi-TF alignment
- Everything lines up: all timeframes bullish, volume expanding, holder growth
- Expected move: 60-200%+
- Strategy: Small TPs to lock in profits, let the bulk run with trailing stop
- When to use: 3+ bullish TFs, strong volume trend, high social engagement, low concentration

### TP Ladders

**SCALP:**
| Level | ROI | Sell % | Cumulative Sold |
|-------|-----|--------|-----------------|
| TP1 | +10% | 30% | 30% |
| TP2 | +20% | 40% | 70% |
| TP3 | +30% | 20% | 90% |
| Moon bag | trailing -10% from peak | 10% | 100% |
| Stop | -12% hard stop | | |

**SWING:**
| Level | ROI | Sell % | Cumulative Sold |
|-------|-----|--------|-----------------|
| TP1 | +20% | 25% | 25% |
| TP2 | +40% | 25% | 50% |
| TP3 | +60% | 20% | 70% |
| TP4 | +80% | 15% | 85% |
| Moon bag | trailing -12% from peak | 15% | 100% |
| Stop | -18% hard, trails -15% after TP1 | | |

**RUNNER:**
| Level | ROI | Sell % | Cumulative Sold |
|-------|-----|--------|-----------------|
| TP1 | +30% | 15% | 15% |
| TP2 | +60% | 15% | 30% |
| TP3 | +100% | 15% | 45% |
| TP4 | +150% | 15% | 60% |
| TP5 | +200% | 15% | 75% |
| Moon bag | trailing -10% from peak | 25% | 100% |
| Stop | -15%, breakeven after TP1, trail -10% after TP2 | | |

### Comparison to Current System

Current MODE_B (what most tokens get):
- Universal TP at +20% (30%), then +30% (20%), +55% (20%), +85% (20%), +130% (15%), +180% (100%)
- Stop: -22% with cooldown

Problems:
1. First real TP at +30% — misses the 10-20% range entirely except for the universal +20%
2. Final TP at +180% — most tokens never get there
3. Stop at -22% — too loose for scalp plays

---

## 3. HOW IT WORKS (Technical Flow)

### Step 1: AI Selects Mode (ai_prompt_templates.py)
New field in output: `"tp_mode": "SCALP" | "SWING" | "RUNNER"`

Selection criteria in prompt:
- SCALP: choppy/bearish higher TFs, low volume trend, resistance nearby (<15%), bounce setup, social weak
- SWING: mixed TFs (5m bullish, 15m neutral/bullish), moderate momentum, clear range
- RUNNER: 3+ bullish TFs, volume expanding, holder growth positive, social strong, breakout structure

### Step 2: Backend Validates (ai_decision_agent.py)
- Parse tp_mode from AI response
- Default to SWING if missing (safest middle ground)
- Score-based guardrails: RUNNER requires quality ≥ 75 AND timing ≥ 65

### Step 3: Pass Through Pipeline (start_bot.py → unified_sender.py)
- Store tp_mode in token_data
- Display in Telegram signal: "🎯 TP Mode: SCALP | +10/+20/+30%"
- Store in tracking_state for exit system

### Step 4: Exit System Uses Mode (layered_exit_system.py)
- When evaluate() runs, check token's tp_mode from tracking_state
- Select appropriate TP ladder based on mode
- Universal +20% TP replaced by mode-specific TP1
- Stop mode classification still runs independently for stop-loss behavior
- SCALP mode overrides: if stop_mode would give -22% soft stop, force -12% hard stop instead

---

## 4. CRITICAL ANALYSIS

### Why This Will Work
1. **Matches real trading behavior.** Professional traders decide the trade plan BEFORE entering. "I'm buying this bounce for 20%, or I'm riding this breakout for 100%." Our system currently decides NOTHING about the plan at entry.
2. **Data supports it.** From our trade history: most tokens give 10-30% moves. Having a SCALP mode that captures this range is mathematically superior to waiting for +30%+ TPs that never hit.
3. **Limits damage.** SCALP's -12% stop vs current -22% stop saves 10% on every failed scalp trade. With 60%+ of trades being scalp-type setups, this adds up fast.
4. **Preserves upside.** RUNNER mode keeps the wide TP ladder for genuine breakouts. The 10% moon bag on SCALP prevents total regret if a "scalp" turns into a runner.

### Potential Issues & Mitigations

**Issue 1: AI always picks the same mode**
- Risk: HIGH. GPT-4o-mini loves to default. If it picks SWING for everything, we're back to square one.
- Mitigation: Score-based guardrails (RUNNER needs quality ≥ 75), monitoring in hourly report, and the anti-anchoring rules we already added will help.
- Backup: If >70% of signals get the same mode in 24h, alert to adjust prompt.

**Issue 2: AI misclassifies a runner as SCALP**
- Risk: MEDIUM. This means we'd exit a potential +100% token at +30% (capturing 90% of position, 10% moon bag rides).
- Impact: We'd make +25% average instead of +70%+. Still profitable, but leaves money on the table.
- Mitigation: The 10% moon bag ensures we never FULLY miss a runner. If the AI's quality score is 80+, it shouldn't be picking SCALP anyway (guardrails).

**Issue 3: AI misclassifies a scalp as RUNNER**
- Risk: MEDIUM. We'd hold a dying token with -15% stop instead of exiting at -12%.
- Impact: Extra 3% loss per failed trade. Not catastrophic.
- Mitigation: The momentum decay exit (already built) catches stalling tokens regardless of mode. Hybrid stop system still fires on weakness signals.

**Issue 4: Mode interaction with existing stop_mode classification**
- Risk: LOW. The _classify_stop_mode function is reactive (based on what happens after entry). tp_mode is predictive (set at entry). They serve different purposes.
- Design: tp_mode controls TP targets, stop_mode controls stop-loss behavior. Only exception: SCALP overrides to hard -12% stop regardless of stop_mode.

### Expected Impact

**Optimistic scenario:** AI correctly classifies ~70% of tokens. SCALP captures profits on bounce plays, RUNNER lets breakouts breathe. Win rate improves from ~30% to ~50%, average win size stays similar due to moon bags.

**Conservative scenario:** AI defaults to SWING ~60% of the time. This is still better than current because SWING has tighter TPs than current MODE_B. SCALP catches 20% of trades with quick profits. Minor improvement.

**Worst case:** AI always picks one mode. We're essentially just replacing the current TP ladder with a different fixed one. No worse than current, possibly slightly better due to tighter stops.

---

## 5. IMPLEMENTATION PLAN

### Files to Modify
1. `ai_prompt_templates.py` — Add tp_mode to prompt, output format, and schema
2. `ai_decision_agent.py` — Parse and validate tp_mode, score guardrails
3. `start_bot.py` — Pass tp_mode to token_data and tracking_state
4. `unified_sender.py` — Display tp_mode in Telegram buy signal
5. `layered_exit_system.py` — New TP ladders for SCALP/SWING/RUNNER, mode-aware TP selection

### What We're NOT Changing
- Stop mode classification (_classify_stop_mode) — stays reactive
- Momentum decay exit — stays as built
- Anticipatory/contextual/defensive layers — stay as is
- Cluster detection — stays as is
- Chart analysis — stays as is (already provides the data AI needs)

---

*Ready for implementation.*

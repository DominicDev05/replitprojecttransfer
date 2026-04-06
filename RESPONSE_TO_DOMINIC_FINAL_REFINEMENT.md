# Final Refinement — Build-Ready Architecture

**Date:** April 6, 2026
**From:** System Architect
**To:** Dominic
**Subject:** RE: Final answers to your 5 questions + build-ready spec

---

Dominic,

Your understanding of the system is correct. Let me confirm it and then answer each question directly.

---

## Your Understanding — Confirmed

Yes, this is exactly right:

> This is a continuous decision system, not a static one.

The key shift from our current system:

| Current System | New System |
|:---:|:---:|
| Token appears → score it → BUY or REJECT → done | Token appears → evaluate it → BUY, WAIT, or SKIP → if WAIT, keep watching → re-evaluate when conditions change |
| One-shot decision | Ongoing relationship with the token |
| Miss the entry = miss the trade forever | Miss the entry = wait for better entry |
| Forced to decide with incomplete information | Can say "not yet" and come back |

This is how good traders actually work. They don't look at a chart once and decide forever. They watch, wait, and strike when the setup confirms.

---

## Question 1: Quality vs Timing — Should AI output them as separate fields?

**Yes. Absolutely. Non-negotiable.**

This is already in the spec I sent you. The AI returns two separate scored judgments:

```json
{
  "token_quality": {
    "score": 78,
    "grade": "B",
    "strengths": ["..."],
    "weaknesses": ["..."]
  },
  "entry_timing": {
    "score": 40,
    "grade": "C",
    "structure": "Approaching resistance with declining volume",
    "momentum": "Fading",
    "risk_reward": "unfavorable"
  },
  "decision": "WAIT"
}
```

**Why this matters so much:**

Here's a real scenario from our current system: Token has great holders, good liquidity, growing social buzz — but the price is sitting right at resistance after a 40% pump. Current system scores it high (quality IS high) and sends a BUY signal. We enter. It rejects off resistance. We lose 15%.

With separated fields, the AI would say:
- Token Quality: B (78/100) — worth trading
- Entry Timing: C (40/100) — terrible entry right now
- Decision: WAIT — come back after breakout or pullback

**The decision matrix I proposed is the core logic:**

| Quality | Timing | Decision |
|:---:|:---:|:---:|
| A/B | A/B | **BUY** |
| A/B | C | **WAIT** |
| A/B | D | **SKIP** (timing too bad, unlikely to recover) |
| C/D | Any | **SKIP** (bad token, no matter the timing) |

Notice: we never BUY a C/D quality token even with perfect timing. And we never BUY an A/B quality token with C/D timing — we WAIT instead. This single rule would have filtered out the majority of our losing trades.

---

## Question 2: WAIT System — Scope & Control

You're right to worry about this. Here are the hard limits:

### Queue Size
**Maximum 15 WAIT tokens at any time.**

Why 15:
- At $0.02 per AI call and max 3 evals per token, worst case = 15 × 3 × $0.02 = $0.90
- 15 tokens × 30-60 second price checks = negligible load
- More than 15 means we're not being selective enough — if everything looks "interesting," nothing is

When queue is full and a new WAIT arrives:
- Compare priority scores: `token_quality × 0.6 + confidence × 0.4`
- If new token's priority > lowest existing → evict lowest, add new
- If not → new token becomes SKIP (queue is full of better candidates)

### Time Expiry
**Maximum 30 minutes per WAIT token.**

Why 30 minutes:
- Memecoins move in minutes, not hours
- If a setup hasn't confirmed in 30 minutes, it's either dead or we missed it
- Our current DEFER system allows up to 3 hours — that's way too long, tokens are stale by then
- 30 minutes is long enough for a real breakout to develop, short enough to avoid watching dead tokens

### Re-Evaluation Cap
**Maximum 3 evaluations per token (1 initial + 2 re-evals).**

After evaluation 3:
- BUY → execute
- WAIT → forced to SKIP (you had 3 chances, commit or move on)
- SKIP → SKIP

**No exceptions.** This prevents WAIT → WAIT → WAIT → WAIT loops entirely.

### Minimum Spacing
**3 minutes between evaluations of the same token.**

This prevents: trigger fires → AI says WAIT → trigger fires again 30 seconds later → AI called again → repeat. Minimum 3-minute gap ensures meaningful change between evaluations.

### Summary Table

| Control | Limit | Rationale |
|---------|-------|-----------|
| Queue size | 15 max | Resource management + forces selectivity |
| Time expiry | 30 min max | Memecoins are fast; stale setups are dead |
| Re-eval cap | 3 total (1+2) | Prevents infinite loops |
| Eval spacing | 3 min minimum | Ensures meaningful change between checks |
| Auto-invalidation | Price hits invalidation level → instant remove | Don't watch broken setups |

---

## Question 3: Trigger Design — Standardized vs Free-Form

**Standardized. Not free-form.**

This is where I firmly disagree with letting the AI have creative freedom. Here's why:

**The problem with free-form triggers:**

If the AI returns: "Wait for social sentiment to shift and whale accumulation to increase while volume builds a base"

How do we monitor that? We'd need ANOTHER AI call just to check if the trigger was met. That doubles our API costs and adds latency for every check cycle (every 30-60 seconds × 15 tokens = constant AI calls just for monitoring).

**The 5 standardized trigger types:**

| Type | How We Monitor | Check Frequency | Cost |
|------|---------------|-----------------|------|
| `breakout_above` | `current_price > trigger_price` | Every 30s | Free (price feed) |
| `pullback_to` | `current_price <= trigger_price × 1.02` | Every 30s | Free |
| `volume_expansion` | `vol_5min > avg_vol × multiplier` | Every 60s | Free |
| `higher_high` | `latest_5min_close > previous_5min_high` | Every 60s | Free (candle data) |
| `consolidation_break` | `price exits 3-candle range` | Every 60s | Free |

All five are simple numeric comparisons against data we already have. No AI needed for monitoring. Cost = zero per check.

**How the AI uses them:**

The AI doesn't write code or define arbitrary conditions. It picks from the menu and fills in the parameters:

```json
"watch_details": {
  "trigger_conditions": [
    {
      "type": "breakout_above",
      "price": 0.00148,
      "volume_requirement": "2x_average",
      "description": "Clean breakout above resistance with volume confirmation"
    },
    {
      "type": "pullback_to",
      "price": 0.00120,
      "description": "Pullback to support zone for better R/R entry"
    }
  ],
  "invalidation": {
    "type": "price_below",
    "price": 0.00108,
    "description": "Break below previous swing low invalidates setup"
  }
}
```

The AI's intelligence goes into WHICH triggers to set and at WHAT levels — not into inventing new trigger types. The system's reliability comes from only monitoring things it can mechanically check.

**Fallback for edge cases:**

If the AI's reasoning suggests a trigger we can't mechanically track (e.g., "holder growth acceleration"), we default to time-based re-evaluation: check back in 5 minutes with fresh data and let the AI judge whether conditions improved. This is slightly less efficient but always works.

---

## Question 4: Relative Comparison — Final Stance

**Relative comparison should NEVER block a trade. Full stop.**

Here's my final, definitive position:

**Relative comparison can:**
- Influence position sizing (if 3 BUY signals come simultaneously, the strongest gets FULL, others get HALF/QUARTER)
- Influence queue priority (if we're at max positions, only a stronger signal can bump a weaker position... but even this is dangerous)
- Provide useful context in logging ("this was the #3 signal today out of 8")

**Relative comparison cannot:**
- Block a BUY signal ("this token is good but token X is better, so skip this one")
- Reduce confidence below the BUY threshold
- Convert a BUY to a WAIT or SKIP

**Why I'm this firm:**

Scenario: It's 3pm, the market is hot, 5 strong tokens appear within 10 minutes. If we use relative ranking to only buy the top 2, we skip 3 potentially great trades.

Opposite scenario: It's 3am, one decent token appears. It's the only candidate. Relative ranking says it's #1 out of 1 — meaningless. But absolute evaluation says it's a B+ quality with A timing. That's a real trade.

**The portfolio limit is the natural selection mechanism.** We don't need relative ranking to be selective — we have max 3-5 positions. If we're full, new signals queue up naturally. If we're empty, we take whatever passes absolute evaluation.

**One exception I'd consider (but not in v1):**

If we ever have enough data (500+ AI-evaluated trades with outcomes), we could build a meta-model that adjusts the AI's confidence threshold based on recent market conditions. If the last 20 signals had a 25% win rate, tighten the threshold from 70 to 80. If the last 20 had a 70% win rate, keep at 70 or loosen slightly. But this is a v2/v3 feature, not something we build now.

---

## Question 5: Where This Will ACTUALLY Fail in Real Trading

Not theory. Real failures I expect to see in the first 2 weeks:

---

### Failure 1: Late Entries (Most Likely)

**What will happen:** By the time we discover a token → run safety checks → collect data → call AI → get response → send signal, 5-8 seconds have passed. For a token pumping 50% in 2 minutes, we've already lost 10-20% of the move.

**Worse:** For WAIT tokens, by the time the trigger fires → we re-collect data → call AI again → get response, another 5-8 seconds pass. The breakout we were waiting for happened 10 seconds ago, and now we're buying 15% higher than the trigger price.

**Impact:** Reduced average ROI per trade. We'll buy at worse prices than a human watching the chart.

**What to do about it:**
- Accept it. We're trading QUALITY over SPEED. Missing the first 10-15% of a 150% move is fine.
- Add a staleness check: after AI says BUY, if current price is >15% higher than price in the data packet, abort and re-evaluate. Don't chase.
- For WAIT re-evaluations, pre-cache the data packet (holders, social don't change in 30 seconds — only price/volume need refreshing). This cuts re-evaluation time from 7s to 3s.

**This failure is acceptable.** We're not building a speed bot. We're building a quality bot.

---

### Failure 2: Missing Runners (Likely)

**What will happen:** A token goes from $30K MC to $300K MC in 20 minutes. It looks "too hot" at every evaluation point:
- At $50K: "Vertical pump, RSI 95, no pullback → SKIP"
- At $100K: "Already 3x from discovery, overextended → SKIP"
- At $200K: "Parabolic, will crash → SKIP"
- It reaches $2M and never came back.

The AI (and any reasonable system) will miss these "irrational" runners because they look dangerous at every point.

**Impact:** Missed big winners. These are rare but emotionally painful.

**What to do about it:**
- Accept it. Trying to catch parabolic runners = trying to catch lightning. For every 1 that goes to $2M, 20 crash from the peak. The math says SKIP is correct most of the time.
- Track "SKIP tokens that later pumped 200%+." If this happens more than 5% of the time, we need to revisit. If it's 1-2%, we're fine — that's the cost of discipline.
- Do NOT try to fix this by making the AI more aggressive. That will increase bad entries far more than it catches runners.

**This failure is the cost of discipline.** It's the right tradeoff.

---

### Failure 3: The "Looks Good, Was Distribution" Problem (Likely)

**What will happen:** Token has all the right signals: growing holders, good volume, bullish structure, clean security. AI says BUY with confidence 82. We enter. Turns out: insiders were distributing to new retail holders. The "growing holder count" was real, but the buying pressure was retail bagholders absorbing insider sells. Token dumps 40% within an hour.

**Why the AI can't catch this:** Distribution looks identical to accumulation from the data we provide. Buy volume and sell volume are both "volume." New holders buying from insiders looks the same as new holders buying from the market. Without order-flow data (which DEXes don't provide cleanly), this is invisible.

**Impact:** Some losing trades will be genuinely unpreventable with the data we have.

**What to do about it:**
- Stop-losses (Layer 5 exit system) limit the damage to -15% to -22%
- Position sizing limits exposure (QUARTER/HALF sizing for lower confidence)
- Track these specifically: when AI said "accumulation" but outcome was dump, flag the input data for pattern analysis. Over time, we might find subtle signals (e.g., holder growth rate pattern, whale sell timing) that distinguish real accumulation from distribution
- Accept that ~20-30% of trades will lose. The goal is that winners outsize losers, not that we never lose.

**This failure is structural.** It can't be fully solved — only managed through risk control.

---

### Failure 4: Overtrading in Hot Markets (Moderate Likelihood)

**What will happen:** During a market-wide pump (Solana rally, new meta), discovery volume spikes. 200+ tokens pass basic filters. AI evaluates all of them. Many score well because the entire market is strong. We send 15-20 signals in a day instead of 5-10.

**The problem:** In hot markets, EVERYTHING looks good. The AI's absolute evaluation can't distinguish between "genuinely strong in any market" and "riding the tide." When the tide turns, all 15 positions dump together.

**Impact:** Correlated losses. All positions go red simultaneously.

**What to do about it:**
- Portfolio limits (max 3-5 concurrent positions) are the primary guard
- Add a simple daily signal cap: max 10 BUY signals per day. If we hit 10, raise the confidence threshold from 70 to 85 for the rest of the day
- Track: on days with 10+ signals, what's the win rate vs days with 3-5 signals? If it's significantly worse, the cap is doing its job

---

### Failure 5: AI Confidence Miscalibration (Moderate Likelihood)

**What will happen:** The AI says "confidence 85" but wins 45% of the time. It says "confidence 65" and wins 42% of the time. The confidence scores don't actually predict outcomes — they're just the AI's self-assessment, which may not correlate with reality.

**Why this matters:** If confidence doesn't predict win rate, our position sizing (based on confidence) is random. We might go FULL size on a 40% win rate signal and QUARTER size on a 50% win rate signal.

**What to do about it:**
- This is why the learning loop (Layer 6) exists. After 50+ trades, plot win rate vs confidence bracket:
  - 90+: X% win rate
  - 80-89: Y% win rate
  - 70-79: Z% win rate
- If they're all similar → confidence is miscalibrated → either fix the prompt or use flat sizing
- If 90+ genuinely wins more → calibration is working → keep differential sizing
- We won't know until we have real data. Start with conservative sizing (HALF max) until we validate calibration.

---

## BUILD-READY SUMMARY

Here's the final architecture, confirmed and refined:

### What We're Building

| Component | File | Purpose |
|-----------|------|---------|
| AI Decision Agent | `ai_decision_agent.py` | LLM integration, prompt management, response parsing |
| Data Collector | `ai_data_collector.py` | Assembles structured JSON packet from existing data sources |
| WAIT Queue Manager | `wait_queue_manager.py` | Stores WAIT tokens, monitors 5 trigger types, manages priority/expiry |
| Decision Logger | `ai_decision_logger.py` | Logs every AI decision with full I/O for review and learning |
| Integration | `start_bot.py` modifications | Routes post-security tokens to AI instead of entry gates |

### Hard Parameters (Locked)

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| LLM Model | Claude 3.5 Sonnet (primary), Haiku (re-evals) | Best structured reasoning + cost efficiency |
| Temperature | 0 | Deterministic output |
| BUY threshold | Quality ≥ B AND Timing ≥ B (both ≥ 60) | Ensures both dimensions pass |
| WAIT threshold | Quality ≥ B AND Timing = C (40-59) | Good token, bad moment |
| SKIP threshold | Quality C/D OR Timing D | Not worth tracking |
| Max WAIT queue | 15 tokens | Resource management |
| Max wait time | 30 minutes | Memecoins are fast |
| Max evals per token | 3 (initial + 2) | Prevents loops |
| Min eval spacing | 3 minutes | Ensures meaningful change |
| Trigger types | 5 standardized | Mechanically checkable |
| Max concurrent positions | 3-5 | Portfolio risk limit |
| Daily signal cap | 10 (then raise threshold to 85) | Prevents overtrading |
| Staleness check | If price moved >15% during eval → abort | Don't chase |

### What We Keep, Replace, Remove

| Component | Action | Detail |
|-----------|--------|--------|
| Security gate | **KEEP** | Unchanged, runs before AI |
| Basic filters | **KEEP** | MC, liquidity, age, dedup |
| ChartAnalyzer | **KEEP as data provider** | Fetches candles, S/R — no decisions |
| Holder analysis | **KEEP as data provider** | Feeds holder data to AI packet |
| Social verification | **KEEP as data provider** | Feeds social data to AI packet |
| Entry gates (Stages 1-4) | **BYPASS** | AI replaces all stage logic |
| SuperAIEngine | **REPLACE** | AI agent replaces entirely |
| AdaptiveConvictionSystem | **REPLACE** | AI judges conviction directly |
| SimilarityScorer | **REPLACE** | Historical context fed to AI as data |
| PatternMatchingEngine | **REPLACE** | AI evaluates patterns directly |
| Pre-AI Timing Gate | **REMOVE** | AI handles timing judgment |
| DEDE | **REPLACE** | WAIT queue replaces DEDE |
| Watchlist Manager | **REPLACE** | WAIT queue replaces short-term watchlist |
| Exit system (all layers) | **KEEP** | Independent, working |
| Monitoring/logging | **KEEP + EXTEND** | Add AI decision logging |

### Build Order

1. **`ai_data_collector.py`** — No dependencies, uses existing modules
2. **`ai_decision_agent.py`** — Depends on data collector
3. **`wait_queue_manager.py`** — Independent, uses price feed
4. **`ai_decision_logger.py`** — Independent, uses database
5. **Integration into `start_bot.py`** — Depends on all above
6. **Shadow mode** — Parallel execution for comparison

### Timeline

| Phase | Duration | What Happens |
|-------|----------|-------------|
| Build | 5-7 days | All components built and integrated |
| Shadow mode | 3-5 days | AI runs parallel, no action, compare decisions |
| Validation | 2-3 days | Analyze shadow data, tune prompt |
| Gradual cutover | 1 week | AI handles borderline decisions first |
| Full authority | After validation | AI is primary, old system is fallback |

---

## MY HONEST FINAL TAKE

This system is the right architecture. I'm confident in saying that because:

1. **It solves the actual problem** — fragmented decision logic → unified evaluation
2. **It preserves what works** — security, data collection, exit system, infrastructure
3. **It has clear failure modes with clear mitigations** — we know where it'll break and how to handle it
4. **It's buildable with existing infrastructure** — no new APIs (except LLM), no new data sources, no architectural rewrites
5. **It degrades gracefully** — if the LLM API goes down, we can fall back to a simplified rule-based system
6. **It can learn** — every trade outcome feeds back into prompt improvement

The only thing I can't guarantee is the win rate. No one can. But I can guarantee this: the QUALITY of decisions will be fundamentally better than 30 weighted scoring systems fighting each other.

Ready to build when you are.

Best,
System Architect

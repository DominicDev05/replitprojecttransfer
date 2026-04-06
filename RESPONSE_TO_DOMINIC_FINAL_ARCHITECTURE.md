# Response to Dominic — Final Architecture Design

**Date:** April 6, 2026
**Subject:** RE: Pressure-Testing the AI Direction — Answers + Final Design

---

Dominic,

Great questions. These are exactly the things that need to be nailed down before we build anything. Let me take them one at a time.

---

## 1. Relative Strength vs Absolute Evaluation

**Short answer: Absolute first, relative as an optional amplifier. Never relative as a gate.**

Here's why:

**The problem with relative-only filtering:**

Memecoins don't move on a schedule. At 3am, the "top 20%" of tokens might all be garbage. At 2pm during a Solana rally, the top 50% might all be worth trading. Relative ranking assumes there's always a "good batch" to compare against — in reality, sometimes the whole market is dead, and sometimes everything is pumping.

Worse: a genuinely great token that appears during a hot period might rank #25 out of 100 candidates simply because 24 other tokens are also pumping. Relative filtering would skip it. Two hours later, it does 10x.

**The problem with absolute-only:**

You're right that pure absolute evaluation risks being too generous. If the AI says "this token is decent" and we buy it, we might end up taking mediocre trades when much better ones exist.

**The hybrid that actually works:**

```
Step 1: AI evaluates each token ABSOLUTELY
        → "Is this a good entry? Yes/No, confidence 0-100"
        → This catches the "objectively strong but not top-tier right now" case

Step 2: If multiple tokens pass simultaneously, RANK them
        → "We have 4 BUY signals in the last 10 minutes — which is strongest?"
        → This forces selectivity when the market is hot

Step 3: Portfolio limit enforces natural selection
        → Max 3-5 concurrent positions
        → If we're full, only a STRONGER signal can bump a weaker one
```

This way:
- A strong token at 3am doesn't get skipped because nothing else is around to compare it to
- During a hot period, we take the best 3-5 instead of all 15 that pass
- Early movers before "the real move" still get caught if they're absolutely strong enough

**Bottom line: Evaluate absolutely. Rank relatively only when you have competing signals. Never reject an absolutely strong token just because something else scores higher.**

---

## 2. "Hard Reject" Rules — The Three-Decision Model

**You're right. Binary BUY/SKIP is too crude. Three decisions is the correct design.**

Here's my thinking:

**Why binary fails in memecoins:**

You identified it exactly — ugly charts can become the biggest runners. A token dumping 40% then consolidating for 20 minutes might look terrible by any traditional TA standard. But if holders aren't selling, volume is drying up (sellers exhausted), and the social buzz is building — that's actually a DEDE setup (Deferred Entry) that has historically produced some of the best entries.

Binary BUY/SKIP forces the AI to make a permanent judgment on something that's still developing.

**The three-decision model:**

```
BUY    → Entry is good RIGHT NOW. Execute.
WATCH  → Token has potential but entry is not ready. Monitor.
SKIP   → No interest. Don't waste resources.
```

**How WATCH works in practice:**

When AI returns WATCH, the token enters a lightweight monitoring queue:
- Re-evaluated every 3-5 minutes
- Each re-evaluation gets fresh candle data
- AI sees the PREVIOUS evaluation + what changed
- After 3 re-evaluations, WATCH either upgrades to BUY or expires to SKIP

**What makes WATCH different from the current DEFER system:**

The current DEFER system uses rigid reclaim rules (need 3 of 5 signals, mandatory structure reclaim, etc.). The new WATCH system would let the AI judge whether conditions improved — using the same holistic evaluation, just with updated data.

```json
{
  "decision": "WATCH",
  "confidence": 55,
  "watch_reason": "Strong holder accumulation and social building, but price still in descending channel. Need to see breakout above $0.00145 or 2 consecutive higher closes on 5min.",
  "upgrade_triggers": ["breakout_above_resistance", "volume_expansion", "higher_low_formation"],
  "expiry": "15min"
}
```

**What about hard rejection rules?**

I'd keep exactly TWO hard reject rules that the AI cannot override:
1. **Failed security check** → absolute reject (scam/rug protection)
2. **Below minimum liquidity/MC** → absolute reject (can't exit the position)

Everything else — lower highs, choppy structure, volume divergence — becomes CONTEXT for the AI, not a gate. The AI might see lower highs and still say BUY because holder count is surging and whales are accumulating. Or it might see a "bullish" chart and say SKIP because the volume is fake.

**The point: let the AI weigh these factors. Don't pre-decide which factors are disqualifying.**

---

## 3. Token Quality vs Entry Timing — Yes, Separate Them

**This is the single most important design decision in the new system. And yes, they must be separated.**

Here's the core insight: a great token at a bad price is a bad trade. A mediocre token at a perfect price can be a great trade. These are two completely different evaluations.

**Current system's failure:**

Right now, everything is blended into one score. A token can score 70/100 on "quality" (good holders, strong social, clean security) but if you buy it at resistance, you lose 15% before it does anything. The score didn't distinguish between "good token" and "good entry."

**How to separate them:**

I'd structure the AI evaluation as TWO explicit judgments in a single call:

```json
{
  "token_quality": {
    "score": 82,
    "assessment": "Strong fundamentals — growing holder base, good liquidity ratio, organic social activity, clean security profile",
    "quality_grade": "A"
  },
  "entry_timing": {
    "score": 45,
    "assessment": "Currently at local resistance ($0.00156). Volume declining on approach. RSI 72. Wait for either: (a) clean breakout with volume, or (b) pullback to $0.00138 support",
    "timing_grade": "C",
    "better_entry": "$0.00138 (support) or breakout above $0.00160 with 2x volume"
  },
  "combined_decision": "WATCH",
  "reasoning": "Good token, bad timing. Worth monitoring for better entry."
}
```

**Decision matrix:**

| Token Quality | Entry Timing | Decision |
|:---:|:---:|:---:|
| A/B (≥70) | A/B (≥70) | BUY |
| A/B (≥70) | C/D (<70) | WATCH |
| C/D (<70) | A/B (≥70) | SKIP (bad token, even at good price) |
| C/D (<70) | C/D (<70) | SKIP |

**Why this matrix matters:**

- High quality + good timing = obvious BUY
- High quality + bad timing = WATCH (this is the case we've been missing — we either buy at bad prices or skip entirely)
- Low quality + good timing = SKIP (don't get tempted by a "perfect entry" on a bad token)
- Low quality + bad timing = obvious SKIP

**This single change would have prevented most of our "support bounce in downtrend" losses.** Those were cases of "entry timing looked okay" but "token quality was terrible" — the current system couldn't distinguish.

---

## 4. What I Would Actually Build — The Final Architecture

Here's my definitive design. Not a compromise — what I genuinely think is optimal:

---

### LAYER 0: DISCOVERY (Unchanged)
```
DexScreener/Solana Tracker → New token feed
No changes needed. Working well.
```

### LAYER 1: HARD SAFETY (Rules — Keep)
```
Security Gate:
├── Mint/Freeze authority check
├── Honeypot detection (GoPlus)
├── LP lock verification (RugCheck)
├── Holder concentration check (top 10 > 60% → block)
└── Pump.fun origin verification

Basic Sanity:
├── MC > $20K
├── Liquidity > $5K
├── Age > 15 minutes
└── Deduplication (not already active/recently closed)

These are BINARY. Pass = proceed. Fail = gone forever.
No AI involvement. No judgment needed.
```

### LAYER 2: DATA ENRICHMENT (Existing tools, repurposed)
```
For each candidate that passes Layer 1:

ChartAnalyzer.fetch_candles()
├── Last 60 x 1-minute candles (OHLCV)
├── Last 12 x 5-minute candles (OHLCV)
└── Current price vs ATH, vs 1h ago, vs 4h ago

Holder Data:
├── Total holders + growth rate (1h)
├── Top 10 holder concentration %
├── Whale movements (buys/sells last 30min)
└── Dev wallet activity

Volume Profile:
├── Current 5min volume
├── Average 5min volume (last 1h)
├── Buy/sell ratio (if available)
└── Volume trend (increasing/flat/declining)

Social Data:
├── Tweet count (24h)
├── Unique users
├── Engagement quality
└── Sentiment (positive/negative/neutral)

Historical Context:
├── 3 most similar tokens from last 48h (from DB)
├── Their outcomes (ROI %)
└── Win rate of similar profiles

ALL of this becomes a structured JSON data packet.
NO SCORING. NO DECISIONS. Just raw data.
```

### LAYER 3: AI EVALUATION (New — the core)
```
Single LLM API call per candidate.

Model: Claude 3.5 Sonnet (best at structured reasoning)
       OR GPT-4o (faster, cheaper, also strong)

Temperature: 0
Output: Forced JSON schema

System Prompt (versioned, locked):
"You are a memecoin entry analyst for Solana Pump.fun tokens.

You make TWO separate evaluations:

1. TOKEN QUALITY: Is this token worth trading at all?
   Consider: holder behavior, liquidity health, social organic-ness,
   security profile, market cap trajectory.

2. ENTRY TIMING: Is NOW the right moment to enter?
   Consider: price structure (trend, higher lows vs lower highs),
   proximity to support/resistance, volume confirmation,
   momentum (accelerating vs exhausting), risk/reward from
   current price.

Rules:
- Evaluate what you SEE, not what you hope.
- 'Ugly but accumulating' can be WATCH-worthy.
- 'Pretty but exhausting' should be SKIP.
- Separate noise from signal: small random wicks ≠ trend.
- Volume MUST confirm direction. Rising price + falling volume = suspect.
- A bounce in a downtrend is NOT a buy unless structure actually changes.
- In memecoins: speed matters. If momentum is real, it usually shows
  clearly in both price AND volume within minutes."

Output Schema:
{
  "token_quality": {
    "score": 0-100,
    "grade": "A|B|C|D",
    "strengths": ["..."],
    "weaknesses": ["..."]
  },
  "entry_timing": {
    "score": 0-100,
    "grade": "A|B|C|D",
    "current_structure": "...",
    "momentum_assessment": "...",
    "risk_reward": "favorable|neutral|unfavorable"
  },
  "decision": "BUY|WATCH|SKIP",
  "confidence": 0-100,
  "position_size": "FULL|HALF|QUARTER",
  "reasoning": "...",
  "watch_details": {
    "trigger": "...",
    "expiry_minutes": 15,
    "better_entry_price": "..."
  }
}
```

### LAYER 4: POST-AI SAFETY (Rules — simplified)
```
After AI says BUY:

├── Portfolio check: < max concurrent positions (3-5)?
├── Position sizing: map confidence → size
│   ├── 90+ confidence → FULL position
│   ├── 80-89 → HALF position
│   └── 70-79 → QUARTER position
├── Exposure check: total portfolio risk < threshold
├── Cooldown check: not re-entering recent close
└── Final dedup: still not in active positions

If AI says WATCH:
├── Add to watch queue (max 10 tokens)
├── Re-evaluate every 3-5 minutes with fresh data
├── Max 3 re-evaluations → then auto-expire
└── On upgrade to BUY → run through Layer 4

Signal sent → Telegram
```

### LAYER 5: EXIT SYSTEM (Keep current)
```
Unchanged from current architecture:
├── Kill-switches (rug, support break, drawdown)
├── Layered TP ladder
├── Trailing stops
├── Exhaustion detection
├── Moonshot detection (widen TPs)
└── Exit learning feedback

Future enhancement: AI-powered exit decisions too
(but not in v1 — solve entry first)
```

### LAYER 6: LEARNING LOOP (New)
```
Every completed trade logged:
├── Full input data packet that AI received
├── AI's decision + reasoning
├── Actual outcome (1h, 4h, 24h ROI)
├── Entry price vs final high (timing quality)
└── Exit price vs optimal exit (exit quality)

Weekly review:
├── Win rate by confidence level
├── Win rate by quality grade × timing grade
├── Most common "reasoning" in winning vs losing trades
├── Prompt adjustment if needed

This data ALSO feeds back into Layer 2:
"Here are the 3 most similar tokens from the last 48h and their outcomes"
→ AI sees real results from recent similar decisions
```

---

### Architecture Summary Diagram

```
Discovery
    │
    ▼
LAYER 1: Hard Safety (rules, binary, fast)
    │ Pass: ~30-50% of tokens
    ▼
LAYER 2: Data Enrichment (no decisions, just collection)
    │ All candidates get full data packets
    ▼
LAYER 3: AI Evaluation (single LLM call)
    │ BUY / WATCH / SKIP
    ├── BUY → Layer 4
    ├── WATCH → Monitor queue → re-evaluate → BUY or expire
    └── SKIP → done
    ▼
LAYER 4: Post-AI Safety (rules, position management)
    │
    ▼
SIGNAL → Telegram
    │
    ▼
LAYER 5: Exit System (current, unchanged)
    │
    ▼
LAYER 6: Learning Loop (feedback for prompt improvement)
```

---

## 5. Where This Will Break — Honest Failure Analysis

Here's where I think this specific design will run into trouble, ordered by likelihood:

---

### Failure Mode 1: AI Anchoring on Provided Data (HIGH likelihood)

**What happens:** The AI evaluates based on what we GIVE it. If our data collection has blind spots, the AI inherits them.

**Example:** We feed 60 x 1-minute candles. But the token's real story is visible on the 15-minute timeframe (accumulation over 2 hours that looks like noise on 1min). AI only sees noise → SKIP. Misses a big mover.

**Mitigation:** Include multiple timeframes in the data packet. 1min for micro-structure, 5min for trend, plus summary stats for 1h/4h/24h. Costs nothing extra — just more data in the prompt.

**Monitor from day 1:** Track "SKIP tokens that later pumped 100%+" — if this happens often, our data packet is missing something.

---

### Failure Mode 2: Prompt Drift Through Iteration (MEDIUM likelihood)

**What happens:** We start with a clean prompt. Token X fails, we add "watch out for X-type patterns." Token Y fails, we add another rule. After 20 iterations, the prompt becomes a list of 50 micro-rules and the AI starts contradicting itself — exactly the problem we have now, just inside a prompt instead of code.

**Mitigation:** Version the prompt strictly. Never add exceptions — only adjust the core evaluation criteria. Keep the prompt under 500 words. If it needs more than that, we're doing it wrong.

**Monitor from day 1:** Keep a prompt changelog. Track performance per prompt version. If v7 performs worse than v5, roll back.

---

### Failure Mode 3: WATCH Queue Bloat (MEDIUM likelihood)

**What happens:** AI is cautious and returns WATCH 70% of the time. Queue fills up. Re-evaluations consume API calls. Tokens that should have been BUY at first evaluation are now stale by the time they upgrade.

**Mitigation:** 
- Hard limit: max 10 tokens in WATCH queue
- Max 3 re-evaluations per token (then auto-expire)
- Track: % of WATCH tokens that actually upgrade to BUY
- If upgrade rate < 15%, the AI is too cautious → adjust prompt

**Monitor from day 1:** WATCH→BUY conversion rate. Target: 20-30%.

---

### Failure Mode 4: Speed vs Accuracy Tradeoff (MEDIUM likelihood)

**What happens:** Memecoins move fast. LLM call takes 2-3 seconds. Data collection takes 3-5 seconds. Total: 5-8 seconds from discovery to decision. In a parabolic pump, the price can move 20% in that window.

**Mitigation:**
- Use GPT-4o-mini for initial screen (faster, cheaper) → only escalate to full model for borderline cases
- Parallelize data collection (fetch candles, holders, social simultaneously)
- Cache repeated API calls (holder data doesn't change every second)
- Accept that we'll miss some 30-second pumps — those are gambling anyway

**Monitor from day 1:** Time from discovery to signal. Track price change during that window. If we're consistently buying 15%+ above discovery price, latency is a real problem.

---

### Failure Mode 5: Model Update Breaking Decisions (LOW but catastrophic)

**What happens:** OpenAI/Anthropic updates their model. Same prompt, same data → different decisions. Our calibrated win rate drops overnight.

**Mitigation:**
- Pin model version (e.g., `gpt-4o-2024-08-06`, not `gpt-4o`)
- When a new model drops, run shadow mode comparison before switching
- Keep fallback to previous model version

**Monitor from day 1:** Decision consistency score — feed the same data twice, measure if decisions match.

---

### Failure Mode 6: AI Overconfidence on Familiar Patterns (LOW-MEDIUM likelihood)

**What happens:** AI sees a pattern it "recognizes" from training data (bull flag, ascending triangle) and gives high confidence, even when the memecoin-specific context makes that pattern meaningless. LLMs were trained on traditional market TA — memecoins don't follow the same rules.

**Mitigation:**
- The system prompt explicitly addresses this: "In memecoins, classical patterns are unreliable. Focus on volume confirmation and holder behavior over geometric patterns."
- Include memecoin-specific context in every prompt (this is Pump.fun, tokens are hours old, volatility is extreme)
- Track: win rate when AI mentions "flag" or "triangle" in reasoning vs when it doesn't

**Monitor from day 1:** Correlation between AI-mentioned patterns and actual outcomes. If "bull flag" signals win at 30% while "strong accumulation" signals win at 60%, we know the AI is over-indexing on traditional TA.

---

### Summary: Day 1 Monitoring Dashboard

| Metric | Target | Red Flag |
|--------|--------|----------|
| Overall win rate (AI BUY signals) | >50% | <35% |
| WATCH → BUY conversion rate | 20-30% | <10% or >50% |
| Discovery-to-signal latency | <8 seconds | >15 seconds |
| "SKIP but later pumped 100%+" rate | <10% | >25% |
| Decision consistency (same input, same output) | >95% | <85% |
| Average confidence on winning trades | >75 | <60 |
| Average confidence on losing trades | should be lower than winners | Higher than winners = bad calibration |
| Prompt version performance | stable or improving | degrading after changes |

---

## FINAL ANSWER

**What stays rule-based:**
- Security (scam/rug detection) — binary, no judgment needed
- Basic sanity (MC, liquidity, age minimums) — binary
- Post-AI safety (position sizing, exposure limits, cooldowns) — mechanical

**What becomes AI:**
- Entry decision (is this worth trading?)
- Timing judgment (is NOW the right moment?)
- Context evaluation (momentum vs noise, trend vs chop)
- Risk/reward assessment (upside vs downside from current price)

**Where the line is drawn:**
- Rules decide: "Is this token SAFE to trade?"
- AI decides: "Is this token SMART to trade?"

Rules handle the objective. AI handles the subjective. Neither tries to do the other's job.

---

This is the cleanest architecture I can design for this problem. The complexity drops by an order of magnitude. The decision quality should improve because we're replacing 10,000 lines of conflicting rules with one coherent evaluator.

The risk is real (AI can be wrong), but the current system is also wrong — and it's wrong in ways that can't be fixed with more rules.

Let me know if you want to proceed to implementation.

Best,
System Architect

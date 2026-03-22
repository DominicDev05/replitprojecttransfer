# Solana Memecoin Discovery Bot — Full Technical Overview
**Prepared for: External Technical Reviewer**
**Project Status: Active Development | March 2026**

---

## 1. What Is This Bot?

This is an autonomous, AI-driven trading signal bot built exclusively for tokens launched on **Pump.fun** — the dominant Solana memecoin launchpad. Its job is simple in concept but extremely hard in practice:

> **Find Pump.fun tokens that are about to pump, get in early, ride the move, and get out before it collapses.**

The bot does not execute trades itself. It generates **BUY signals** delivered via Telegram, with exact entry prices, take-profit (TP) ladders, and stop-loss levels. Once a signal fires, the bot continues monitoring the position and sends **TP** and **SELL** alerts in real time.

**Target performance:**
- ~10 quality signals per day
- 100%+ upside on winning trades
- Maximum acceptable loss per trade: ~50%
- Priority is **avoiding rugs and major losses**, not chasing every pump

---

## 2. The Core Problem Space

Pump.fun launches hundreds of tokens per hour. The vast majority (>99%) are:
- Rug pulls (developer drains liquidity immediately)
- Dead on arrival (no community, no volume)
- Already-pumped tokens where entry is at the top
- Legitimate tokens in bearish technical setups

The bot's entire architecture is built around one question:

> *"Of the ~5,000 tokens launched today, which 10 are worth buying right now, at the right price, with an acceptable risk profile?"*

This requires real-time data ingestion, multi-layer filtering, technical chart analysis, AI pattern matching against historical winners, and a sophisticated exit system — all running continuously.

---

## 3. Data Sources & External APIs

The bot runs on a network of external data APIs with redundant fallbacks:

### Primary APIs
| API | Purpose |
|---|---|
| **DexScreener** | Token discovery feed, real-time price/volume, LP lock verification |
| **Helius (Solana RPC)** | On-chain wallet clustering — detects coordinated wallet groups that could rug |
| **GoPlus** | Security analysis — freeze authority, mint authority, honeypot detection |
| **RugCheck** | LP burn/lock verification, secondary security layer |
| **Solana Tracker** | Real-time market data, OHLCV candles, holder counts |
| **DexPaprika** | 5-minute OHLCV candle data for chart analysis |
| **TweetScout** | Social media signal — Twitter mentions, unique users, engagement |

### Fallback APIs
| API | Fallback For |
|---|---|
| **BirdEye** | OHLCV candles when DexPaprika fails |
| **Jupiter** | Token lists and price data |
| **SolScan** | Security verification when GoPlus is down |

Every API call is wrapped with circuit breakers, retry logic, timeout handling, and Cloudflare bypass. The system has self-healing capability — if an API fails repeatedly, it is deprioritized and the fallback is promoted automatically.

---

## 4. High-Level Architecture

```
DISCOVERY FEED (DexScreener continuous scan)
        ↓
PRE-FILTER (age, market cap, basic volume)
        ↓
4-STAGE EVALUATION PIPELINE
  Stage 1: Lifecycle Classification (what phase is this token in?)
  Stage 2: Technical Gate (is the chart structure healthy?)
  Stage 3: Security + Holder Gate (is it safe to enter?)
  Stage 4: Entry Timing Gate (is right now the right moment?)
        ↓
DUAL-PATH ANALYSIS (MOMENTUM or STRUCTURE path)
        ↓
SUPER AI ENGINE (pattern match vs. historical winners)
        ↓
CONVICTION SCORING (does this reach the confidence threshold?)
        ↓
BUY SIGNAL → Telegram → LayeredExitSystem monitors position
```

The entire system is built on **Flask + AsyncIO** with a **PostgreSQL** database. It runs continuously, processing new tokens as they are discovered, re-evaluating deferred tokens on schedule, and monitoring open positions in real time.

---

## 5. Token Discovery & Pre-Filtering

The bot continuously polls DexScreener for newly active Pump.fun tokens. Before entering the main evaluation pipeline, a token must survive a basic pre-filter:

- **Age**: Typically 0.5–24 hours old (too new = no chart history; too old = opportunity likely passed)
- **Market Cap**: $30,000 – $300,000 (too small = not real yet; too large = already pumped)
- **Minimum Volume**: Some trading activity must exist (pure zero-volume tokens are skipped immediately)
- **Not already signalled**: Re-entry cooldown prevents re-entering a token that was recently closed

Tokens that pass pre-filtering enter the 4-Stage Pipeline.

---

## 6. The 4-Stage Evaluation Pipeline (Detailed)

### Stage 1: Lifecycle Classification

**File:** `token_stage_classifier.py`

Every token on Pump.fun goes through a predictable lifecycle. Stage 1 classifies where the token is right now using 5-minute OHLCV candle data.

**The 9 lifecycle stages:**

| Stage | Meaning | Bot Action |
|---|---|---|
| `launch` | Just launched, very little history | Defer — too early |
| `shakeout` | Sharp drop shaking out weak holders | Watchlist — potential setup forming |
| `accumulation` | Low-volatility coiling — buyers building positions | STRUCTURE path |
| `pre_breakout_pressure` | Volume rising, price compressing near resistance | MOMENTUM path |
| `breakout` | Price clearing key resistance with volume | MOMENTUM path |
| `trend_continuation` | Healthy pullback within an uptrend | STRUCTURE path |
| `blow_off_top` | Parabolic spike — likely near peak | REJECT |
| `distribution` | Insiders quietly selling into retail buyers | REJECT |
| `dump_bleed_out` | Price collapsing, no recovery | REJECT |

**DEDE (Deferred Entry Decision Engine):** Tokens classified as `TOO_EARLY` or `WAITING_FOR_EXPANSION` are placed on a watchlist and re-evaluated every few minutes. The system doesn't miss them — it just waits for the right moment.

**Stage vs. Truth Mismatch:** The bot cross-checks the lifecycle stage against the "Truth Layer" (independent chart analysis). If the stage says `breakout` but the independent analysis says `DOWNTREND`, an alert is flagged — this is a sign the token may be fake-pumping.

---

### Stage 2: Technical & Pattern Gate

**Files:** `entry_gates.py`, `chart_analyzer.py`, `bullish_pattern_detector.py`

This stage performs in-depth chart analysis using 5-minute candle data. The bot calculates a comprehensive set of technical indicators and looks for specific bullish patterns.

**Chart Analyzer — 25 Sub-Factors:**
- EMA trends (8, 21, 55 period)
- RSI (14-period momentum oscillator)
- MACD crossovers
- Volume profile (spike detection vs. 20-candle average)
- ATR (Average True Range — volatility measurement)
- Support/Resistance levels (S/R)
- Higher-High / Higher-Low staircase detection
- Trendline projection (are we under a bearish diagonal?)

**Bullish Pattern Detector:**
The `BullishPatternDetector` module scans for specific chart formations that historically precede pumps:
- Bull flag (consolidation after initial pump)
- Ascending triangle (higher lows into flat resistance)
- Cup and handle
- Double bottom / W-pattern
- VPVR (Volume Profile Visible Range) accumulation

A **Pressure Score** is calculated — a composite measure of how much buying pressure is building. Low pressure = no pattern = defer.

**Key Gate Logic:**
- If no bullish pattern is detected → `ZERO_BULLISH_SIGNAL_DEFER` — entry deferred, bot waits for a directional reason
- If token is near 24h ATH → blocked (chasing a top)
- Minimum 5-minute volume: $5,000 OR ≥3% of Market Cap traded in 5 minutes

---

### Stage 3: Security + Holder Concentration Gate

**Files:** `pumpfun_security_gate.py`, `entry_gates.py` (Holder Gate section)

This is the rug-protection core. It runs four independent security checks:

#### 3a. Contract Security (GoPlus + RugCheck)
| Check | Why It Matters |
|---|---|
| **Freeze Authority** | If dev can freeze trading → instant block |
| **Mint Authority** | If dev can print unlimited tokens → instant block |
| **LP Burn/Lock** | If liquidity not locked → instant block (rug vector) |
| **Honeypot Detection** | If you can buy but not sell → instant block |

#### 3b. Holder Concentration Gate (Helius Wallet Clustering)
This is a critical layer that standard security checks miss. The bot uses Helius RPC to:
1. **Check top holder %** — if a single wallet holds >15% of supply → DEFER (insider dump risk)
2. **Check top-5 combined %** — if top 5 wallets hold >30% combined → DEFER (coordinated cluster rug)
3. **Wallet cluster analysis** — detects when multiple wallets that appear separate are actually controlled by the same entity. If risk is `high` or `critical` → DEFER
4. **API failure protection** — if Helius fails entirely and holder data is unavailable → DEFER (cannot confirm it's safe)

**Why this matters:** Many rug pulls involve coordinated wallet clusters where each wallet individually looks fine (<15%) but together they hold 60%+. This gate catches what GoPlus misses.

#### 3c. Dead Token Filter
**File:** `chart_analyzer.py`

Catches tokens that had a brief life and are now dying:
- Price dropped >70% from its all-time high
- Hourly decline rate >45%
- Volume completely dried up after initial spike
- "Pump History Killer" — if the token pumped and dumped once already, it is blocked from getting a second signal

#### 3d. Falling Knife Detection
**Files:** `entry_gates.py` (`_check_falling_knife`)

Prevents entering a token that is actively collapsing. Uses:
- EMA slope analysis (downward angle)
- Price change over last 5 candles
- Volume distribution (is volume on red candles?)
- RSI in oversold crash territory (not a bounce — an ongoing crash)
- "Anti-Falling-Knife Architecture": borderline cases get a penalty score rather than an outright block, reducing position size rather than fully rejecting

#### 3e. Social Verification (TweetScout)
Social signals are a **bonus**, not a hard gate. High engagement boosts AI confidence; low engagement triggers a size-down (smaller position), not a block.

- High social: 20+ tweets, 12+ unique users, avg engagement 400+ → +2 conviction points each
- Low social: no penalty if technicals are exceptional

---

### Stage 4: Entry Timing Gate

**Files:** `entry_gates.py`, `deferred_entry_decision_engine.py`

Final check before the AI sees the token. This gate asks: *"Even if everything above looks good, is right now actually a good entry point?"*

**Key checks:**
- **ATH Spike Top Guard** — if the token just printed a massive candle spike upward and volume is collapsing → defer (likely blow-off top forming)
- **Post-Pump Dump Gate** — if volume just dumped >50% after a pump → too late, defer
- **Projected Bearish Trendline** — the bot projects forward whether the current diagonal resistance will be overhead in the next candle period. If yes → defer until breakout
- **Pre-AI Timing Gate** — catches structural downtrend patterns that slipped through Stage 2

Tokens that fail Stage 4 get a short deferral (30 seconds to 3 minutes) and are re-evaluated. This prevents missing tokens that are simply in a temporary pullback within a valid setup.

---

## 7. MOMENTUM vs. STRUCTURE: What the Dual Path Actually Does

This is probably the most misunderstood part of the system, so it's worth being precise.

**The 4-stage gate pipeline runs identically for every token.** The same security checks, holder gates, falling knife checks, and entry timing checks fire regardless of path. There is no separate track where MOMENTUM tokens skip the security gate or STRUCTURE tokens get a different rug check. All gates are shared.

What `pipeline_path` (set in Stage 1) actually controls is **two specific behaviours inside Stage 4's confidence scoring:**

### 1. How volume is measured for scoring

| Path | Volume Measurement | Why |
|---|---|---|
| **MOMENTUM** | Last candle volume ÷ average of all prior candles | Looks for one explosive breakout candle |
| **STRUCTURE** | 5-minute rolling average volume ratio | Looks for sustained, healthy volume over time |

Both feed into the same 0–25 point volume score bucket. The difference is purely in the measurement window — a breakout needs a sharp spike, an accumulation setup needs consistent buying.

### 2. Whether the momentum fast-track applies

MOMENTUM tokens (breakout, pre_breakout_pressure) get one extra check: if price is clearly above resistance AND volume ≥1.5x average, the bot flags a `BREAKOUT_CONFIRMED`. This:
- Allows skipping the "no structure" guard (since the breakout itself IS the structure)
- Fast-tracks to a higher pattern score immediately

STRUCTURE tokens never get this skip — they must have a confirmed bullish pattern (ascending triangle, bull flag, higher-low staircase) to pass.

### What this means in practice

The dual path is a **scoring modifier**, not a fork in the pipeline. Think of it less as "two different roads" and more as "the same road, but the final scoring formula adjusts based on what type of token this is." A MOMENTUM token that has no explosive candle scores poorly on volume. A STRUCTURE token that has no pattern gets deferred. Both are correct outcomes for the wrong signal in each context.

---

## 8. The Super AI Engine & Conviction Scoring

**Files:** `super_ai_engine.py` (LOCKED — no modifications), `adaptive_conviction_system.py` (LOCKED)

This is the core decision engine. It operates in two parts:

### 8a. Historical Pattern Matching (AI Consensus)

The AI maintains a database of **500+ historical token evaluations** — wins, losses, and near-misses. When a new token arrives, the AI computes similarity scores across 5 dimensions:

| Dimension | What It Measures |
|---|---|
| Market Metrics | MC, volume, liquidity, age similarity |
| Technical Patterns | Chart structure, RSI, EMA slope |
| Social Signals | Tweet count, engagement ratio |
| Lifecycle Stage | Where in the pump cycle |
| Security Profile | Holder distribution, LP status |

The AI returns a **confidence score (0–100%)**. A BUY signal requires **≥40% AI confidence**.

The AI is continuously learning: every outcome (did this token pump after the signal? did it rug?) is fed back into the database, shifting the similarity weights over time.

### 8b. Additive Conviction Scoring (0–12 points)

On top of AI confidence, a separate conviction score is calculated:

| Signal | Points |
|---|---|
| 20+ tweets mentioning token | +2 |
| 12+ unique Twitter users | +2 |
| Average engagement >400 | +2 |
| Volume spike ≥2x 20-candle avg | +2 |
| Chart momentum positive (price slope > 0) | +2 |
| Narrative match (token theme resonates) | +1 |
| High engagement ratio (>10%) | +1 |

**Signal Tiers:**
| Score | Signal Type | Description |
|---|---|---|
| ≥75 total score | **STRONG_BUY** | High confidence, full position size |
| 60–74 | **BUY** | Good confidence, standard position |
| 50–59 | **SPECULATIVE** | Lower confidence, reduced size |
| <50 | **REJECT** | Does not pass threshold |

### 8c. Conviction-Based Position Sizing

Position size is not fixed. It scales with both conviction score and holder safety:
- STRONG_BUY + clean holders = full position (1.0x)
- BUY + borderline holders = reduced position (0.5x–0.75x)
- SPECULATIVE + no expansion trigger = minimal position (0.25x)
- Any size-down reasons stack multiplicatively

---

## 9. Exit System: Layered Architecture

**File:** `layered_exit_system.py`

Once a BUY signal fires, the bot does not set a simple stop-loss and walk away. It runs a continuous **Layered Exit System** that monitors the position using live candle data and makes dynamic decisions.

### The 4 Exit Layers

**Layer 0 — ROI Autopilot**
Hard guarantees. If price hits these exact levels, the system sells regardless of all other factors:
- TP1, TP2, TP3, TP4, TP5 (5-level take-profit ladder)
- Hard stop-loss floor

**Layer 1 — Anticipatory Exit**
Sells into strength before peak. Triggers at ROI ≥80% if momentum is stalling:
- Volume declining on up-candles
- RSI divergence (price making new high but RSI isn't)
- "ZOO-Guard" — prevents holding too long in consolidation zones

**Layer 2 — Contextual Exit**
Structural weakness detection at ROI ≥30%:
- Market structure breaking (lower-high printed)
- Volume distribution turning bearish
- Trendline breach with no recovery

**Layer 3 — Defensive / Hybrid Stop-Loss**
Three modes, context-aware:

| Mode | When Active | Behaviour |
|---|---|---|
| **Mode A (Hard Stop)** | Weak/low-conviction tokens | Exit immediately at -15% |
| **Mode B (Soft Stop)** | Healthy volatile tokens | 15-minute cooldown at -15%, hard exit only at -22% |
| **Mode C (Trailing Stop)** | After TP1 fires | Stop moves to breakeven; after TP2, trails at -10% from peak |

### The 40/40/20 Position Bucket System

Every position is divided into three virtual buckets:

| Bucket | Size | Strategy |
|---|---|---|
| **Risk-Off** | 40% | Sell at TP1/TP2 — lock in profit early |
| **Trend-Follow** | 40% | Hold until structural exit or TP3/TP4 |
| **Moon Bag** | 20% | Hold for potential 5–10x, only exits at TP5 or hard stop |

### 5-TP Ladder with tp_fires_count Guard

The bot tracks exactly how many TPs have fired. The `tp_fires_count` guard prevents:
- Selling the same bucket twice
- Re-triggering TPs during pullbacks
- Selling the moon bag before the trend-follow bucket

### Dynamic TP Allocation

TP levels are not fixed percentages. They are calculated dynamically based on the **momentum score** at entry:
- High momentum entry → wider TP spacing (room to run)
- Low momentum entry → tighter TP spacing (take profit quickly)

### 1-Touch Trendline Memory

If the price touches a bearish trendline once and bounces, the bot remembers. If it touches again and fails to bounce, the exit logic is triggered proactively — before a full breakdown.

### Regime Guard Authority Layer

Top-level authority. Can override all other exit logic to enforce a 100% sell for "defensive exits":
- LP removal detected mid-trade
- Wallet cluster suddenly dumps
- Unusual on-chain activity suggesting coordinated exit

**Critical rule:** Once monitoring starts, the bot NEVER silently stops. Every position must send a TP or SELL signal before monitoring ends. There are no silent position drops.

---

## 10. The Watchlist & Defer Audit System

### Watchlist System

Tokens that are interesting but not ready yet are placed on a watchlist. The watchlist enables:
- **Continuous re-evaluation** every few minutes without re-discovering the token
- **Stage progression tracking** — a token that starts in `accumulation` gets re-checked when it might be entering `breakout`
- **Bypass of some strict discovery filters** — watchlisted tokens are prioritized in the pipeline

### Defer Audit System

**File:** `defer_audit_system.py`

Every deferred token is logged in detail to PostgreSQL. The audit log captures:
- Why it was deferred (exact reason code)
- Token price, MCap, age at defer time
- Full chart data snapshot
- "Truth Layer" independent analysis (trend, patterns, support levels, quality score)

After a deferral, the system checks whether the token subsequently pumped ("Winner Missed") or continued declining ("Defer Was Correct"). This data feeds back into the AI learning loop.

**Defer Alert Format (sent to Telegram admin channel):**

Every defer now sends a rich Telegram alert showing:
1. Primary defer reason (e.g., HOLDER_DATA_UNAVAILABLE)
2. **ALL CONCERNS** — a compiled list of every secondary issue found:
   - Trend (bot assessment + independent Truth Layer)
   - Pattern check result (confirmed or none found)
   - Expansion flags (price never broke out of range)
   - Accumulated scoring penalties
   - Setup quality score
   - Stage vs. trend contradictions
3. Full token context (MCap, price, age, volume, S/R level)
4. Bot analysis vs. Truth Layer comparison
5. DexScreener link

---

## 11. The "Truth Layer" — Independent Validation

The Truth Layer is a fully independent chart analysis system that runs *in parallel with* the main bot analysis. It uses the same raw candle data but applies its own independent algorithms.

Its output is used to **validate** the bot's conclusions:
- If bot says BULLISH but Truth Layer says DOWNTREND → mismatch flag
- If both agree → higher confidence
- Truth Layer HL Score (how many confirmed higher lows), Support proximity, Pattern quality, and Setup quality score (0–100) all feed into the defer alert and AI confidence

The Truth Layer is particularly useful for identifying cases where the bot is being fooled by a brief price spike within an overall downtrend.

---

## 12. Current Known Issues & Active Solutions

### Issue 1: Over-Aggressive Deferrals (Primary Current Problem)

**What happens:** The bot defers too many tokens that subsequently pump. The HOLDER gate, Dead Token Filter, and Falling Knife gate are each well-intentioned individually, but their combined effect is sometimes too conservative.

**Root causes identified:**
- `dt_volume_spike_bypass` flag was persisting across token evaluations (sticky state bug) → **Fixed in Task #20**
- `fk_borderline_penalty` was accumulating across re-evaluations instead of resetting → **Fixed in Task #20**
- Volume ratio baseline required fewer than 21 candles, causing noisy momentum bypass triggers → **Fixed in Task #20**

**Current fix approach:** Each gate now resets its flags and penalties at the start of every fresh evaluation. The volume ratio baseline strictly requires 21+ candles of history.

### Issue 2: Holder Data Unavailability (Helius API)

**What happens:** Helius RPC (used for wallet cluster detection) sometimes fails or times out. When this happens, the holder data fields read as 0/0/unknown. Since the bot cannot verify whether supply is concentrated, it defers the token for safety.

**Problem:** This is correct from a safety standpoint, but if Helius is unreliable for extended periods, many valid tokens get deferred unnecessarily.

**Current mitigation:** The `HOLDER_DATA_UNAVAILABLE` defer is flagged with `defer_recheck=True`, meaning the token re-enters the queue for re-evaluation after a few minutes, giving Helius time to recover.

**Future direction:** Consider a fallback to SolScan holder data when Helius is down.

### Issue 3: "No Bullish Pattern" Deferrals on Valid Setups

**What happens:** The `ZERO_BULLISH_SIGNAL_DEFER` gate blocks tokens that have no confirmed directional reason to buy. This is correct in principle but sometimes fires on tokens that are in early accumulation where patterns haven't fully formed yet.

**Current approach:** The bot now allows these tokens through with a 0.25x position size-down (size_down_reasons: NO_EXPANSION_TRIGGER) instead of a full defer, so the AI can still evaluate them while the human reviewer gets a reduced-size signal.

### Issue 4: API Rate Limiting & Cloudflare Blocks

**What happens:** DexScreener, GoPlus, and other APIs periodically block requests or enforce rate limits, especially during high-traffic market events.

**Current mitigation:**
- Exponential backoff with jitter on all API calls
- Circuit breaker: if an API fails 5 consecutive times, it is suspended for 60 seconds
- Cloudflare-resistant request headers and timing patterns
- Multi-tier fallback chain: primary → secondary → cached last-known-good data

### Issue 5: False Positive Rug Detection

**What happens:** Sometimes the bot flags a legitimate token as a rug risk due to wallet cluster false positives (e.g., a large market maker wallet is flagged as insider).

**Current mitigation:**
- Graduated penalty system: high cluster risk = defer, not reject. Deferred tokens are re-checked.
- Cluster risk must be `high` or `critical` to trigger defer — `medium` is accepted with a conviction penalty

---

## 13. Database & Persistence

**PostgreSQL** is used for all persistent storage:

| Table | Contents |
|---|---|
| `signals` | All BUY signals generated, with entry price and timestamp |
| `token_performance` | Outcome tracking — what happened after each signal |
| `defer_audit_log` | Every deferred token with full snapshot and subsequent outcome |
| `ai_learning_patterns` | Historical pattern database used for similarity matching |
| `hourly_metrics` | Hourly performance stats — signals fired, win rate, avg ROI |
| `rejection_reasons` | Per-gate rejection counters for performance analysis |

The hourly metrics system runs on a scheduler (`berlin_hourly_scheduler.py`) and generates performance reports showing which gates are blocking the most tokens and whether those blocks are justified (by tracking subsequent outcomes).

---

## 14. Signal Delivery

All signals are delivered via **Telegram Bot API** to a private channel. Signal format:

```
🚀 BUY SIGNAL — $TOKENNAME
━━━━━━━━━━━━━━━━━━━━━━
CA: <contract_address>
Price: $0.000XXXX
MCap: $XX,XXX

📊 Signal Tier: STRONG_BUY
Conviction: 9.5/12
AI Confidence: 67%

🎯 Take-Profit Levels:
  TP1: +30% → sell 20%
  TP2: +60% → sell 20%
  TP3: +100% → sell 20%
  TP4: +175% → sell 20%
  TP5: +300% → sell 20% (moon bag)

🛡️ Stop-Loss: -15% (Mode B — Soft Stop)
🔗 DexScreener: <link>
```

The bot then sends real-time update messages as TPs fire or a SELL is triggered.

---

## 15. Code Architecture Overview

```
main.py                          — Flask app entry point
app.py                           — App factory, DB init
models.py                        — SQLAlchemy DB models

start_bot.py                     — Main bot loop, token discovery, queue management
entry_gates.py                   — The 4-stage gate pipeline (7,000 lines)
token_stage_classifier.py        — Stage 1: lifecycle classification
chart_analyzer.py                — Technical indicators, 25 sub-factors
bullish_pattern_detector.py      — Pattern detection (flag, triangle, W-bottom, etc.)
structure_gate.py                — Structure quality validation
continuation_gate.py             — Late-stage pump filtering

super_ai_engine.py               — [LOCKED] Core AI pattern matching engine
adaptive_conviction_system.py    — [LOCKED] Conviction scoring
buy_signal_ai_learning.py        — [LOCKED] AI feedback loop

layered_exit_system.py           — Exit management (4 layers, 5-TP ladder)
ai_exit_decision_engine.py       — AI-driven exit decisions
confluence_exit_scorer.py        — Multi-factor exit confidence scoring

defer_audit_system.py            — Defer logging, Truth Layer, outcome tracking
watchlist_manager.py             — Watchlist CRUD and re-evaluation scheduling

pumpfun_security_gate.py         — GoPlus + RugCheck security checks
social_verification.py           — TweetScout social signal assessment

berlin_hourly_scheduler.py       — Hourly reporting and metrics
hourly_metrics_db.py             — Metrics persistence

api_fallback_manager.py          — API health monitoring + fallback routing
cloudflare_resistant_api.py      — Cloudflare bypass logic
```

**3 files are permanently locked** (`super_ai_engine.py`, `adaptive_conviction_system.py`, `buy_signal_ai_learning.py`) — these contain the core AI that is actively learning from production data and must not be disturbed.

---

## 16. Summary: What Does a Token Need to Get a BUY Signal?

1. **Age & size** in the right range (0.5–24h old, $30K–$300K MCap)
2. **Pass Stage 1** — not in a dump, blow-off top, or distribution phase
3. **Pass Security** — no freeze authority, no unchecked mint, LP locked, no high-risk wallet clusters
4. **Pass Holder Gate** — top holder <15%, top-5 combined <30%, cluster risk not high/critical
5. **Pass Technical Gate** — at least one confirmed bullish pattern OR strong volume expansion
6. **Not be a falling knife** — price must not be in active collapse
7. **Not be a dead token** — must not have already pumped and dumped in its lifetime
8. **Pass entry timing** — not right at ATH, not post-pump dump, no overhead bearish trendline
9. **Reach AI confidence ≥40%** — must match historical winner profiles in the database
10. **Score ≥50 total (SPECULATIVE) or ≥60 (BUY) or ≥75 (STRONG_BUY)**

Tokens that fail individual gates may be **deferred** (re-evaluated in minutes) or **rejected** (dropped entirely). Deferred tokens get a full Telegram audit alert so the human reviewer can see exactly why the bot hesitated and track whether it was right to do so.

---

*This document reflects the system state as of March 2026. The bot is in active development with continuous improvements to gate logic, AI training data, and exit precision.*

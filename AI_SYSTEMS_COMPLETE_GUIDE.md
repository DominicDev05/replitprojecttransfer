# Complete Guide to All AI Systems in the Solana Memecoin Discovery Bot

**Last Updated:** April 6, 2026
**Purpose:** Full documentation of every AI system, agent, analyzer, scorer, and decision engine in the codebase — what it does, how it works, what inputs/outputs it uses, and where it sits in the pipeline.

---

## TABLE OF CONTENTS

1. [Pipeline Overview — How All AI Systems Connect](#1-pipeline-overview)
2. [Layer 1: The Brain (Core Entry Decision Systems)](#2-layer-1-the-brain)
3. [Layer 2: Pattern & Structure Analysis](#3-layer-2-pattern--structure-analysis)
4. [Layer 3: Scoring & Pattern Matching](#4-layer-3-scoring--pattern-matching)
5. [Layer 4: Exit Intelligence](#5-layer-4-exit-intelligence)
6. [Layer 5: Pre-Entry Filters & Gatekeepers](#6-layer-5-pre-entry-filters--gatekeepers)
7. [Layer 6: Machine Learning & Experimental Systems](#7-layer-6-machine-learning--experimental)
8. [Layer 7: Learning & Self-Improvement Systems](#8-layer-7-learning--self-improvement)
9. [Layer 8: Risk Analysis & Classification](#9-layer-8-risk-analysis--classification)
10. [Locked Files (Do Not Modify)](#10-locked-files)
11. [System Interaction Map](#11-system-interaction-map)

---

## 1. PIPELINE OVERVIEW

```
Token Discovery (DexScreener API)
        │
        ▼
Security Gate (pumpfun_security_gate.py)
  ├── GoPlus API check
  ├── On-Chain Authority Inspector
  ├── Holder Concentration Analyzer
  └── Holder Density Analysis
        │
        ▼
Entry Gates Pipeline (entry_gates.py)
  ├── Stage 1: Momentum / Lifecycle (token_stage_classifier.py)
  ├── Stage 2: Structure / Pattern (bullish_pattern_detector.py + structure score)
  ├── Stage 3: Binary Entry Timing Filter
  └── Stage 4: Final Scoring + Decision
        │
        ▼
Pre-AI Timing Gate (entry_gates.py → pre_ai_timing_gate)
        │
        ▼
SuperAI Engine (super_ai_engine.py) ◄── THE MAIN AI BRAIN
  ├── Uses: AdaptiveConvictionSystem
  ├── Uses: SimilarityScorer
  ├── Uses: PatternMatchingEngine
  ├── Uses: BuySignalAILearning
  └── Uses: AIConfidenceAnalyzer
        │
        ▼
Micro-Exhaustion Check (micro_exhaustion_detector.py)
        │
        ▼
Signal Sent → Telegram
        │
        ▼
Position Monitoring Begins
  ├── AIExitDecisionEngine
  ├── Layered Exit System (4 layers)
  ├── ConfluenceExitScorer
  ├── ExhaustionDetector
  ├── MoonshotDetector
  └── ExitStrategyAILearning (feedback loop)
```

---

## 2. LAYER 1: THE BRAIN (Core Entry Decision Systems)

These are the three most important AI systems. They make the final BUY/REJECT/LEARNING decision.

---

### 2.1 SuperAIEngine
**File:** `super_ai_engine.py` (LOCKED — do not modify)
**Class:** `SuperAIEngine`
**Method:** `analyze_token(token_data) → dict`

**What it does:**
The SuperAI Engine is the unified intelligence system that makes the final trading decision. It replaces older fragmented scoring systems with a single engine that combines historical pattern matching, technical analysis, social sentiment, and security risk.

**How it works:**
1. Extracts features from token_data: market cap, liquidity, social scores, age, volume, tweet counts
2. Applies "Social as Bonus" logic — strong social gives a boost, weak social is neutral (not a rejection)
3. Runs liquidity and pattern matching via `_find_similar_patterns()` against historical database
4. Integrates pipeline data from BullishPatternDetector (breakouts, support bounces) if available
5. Applies security and risk deductions
6. Validates against AdaptiveConvictionSystem
7. Generates human-readable reasoning for every decision

**Decisions it makes:**
| Decision | Condition | What Happens |
|----------|-----------|-------------|
| BUY | Confidence >= 40% AND conviction >= 9 | Signal sent to Telegram |
| REJECT | Confidence < 40% OR conviction too low | Token rejected |
| LEARNING | Passes basic security but doesn't meet BUY criteria | Data collected, no trade |

**BUY sub-categories:**
- SNIPER: Confidence >= 80% (highest quality)
- HIGH_CONVICTION: Confidence >= 70%
- EARLY_ENTRY: Confidence >= 40% but < 70%

**Inputs used:**
- Market metrics: market_cap, liquidity, volume_24h, volume_5min
- Social metrics: social_score, tweet_count, unique_users, social_boost
- Technical data: entry_type (BREAKOUT/SUPPORT/TREND), confirmed_pattern, pattern_confidence, pressure_score, ignition_score, RSI, trend_direction
- Security data: risk_score, lp_lock_pct, holder_concentration, cluster_detection_failed
- Temporal data: age_hours
- Historical context: patterns from entry_chart_patterns and token_performance database tables

**Output:**
```python
{
    'signal_type': 'BUY' | 'REJECT' | 'LEARNING',
    'confidence': 0-100,
    'conviction_score': 0-15,
    'category': 'SNIPER' | 'HIGH_CONVICTION' | 'EARLY_ENTRY' | ...,
    'ai_reasoning': 'Human-readable explanation...',
    'chart_pattern_analysis': {...},
    'pattern_match_count': int,
    'historical_win_rate': float
}
```

---

### 2.2 AdaptiveConvictionSystem
**File:** `adaptive_conviction_system.py` (LOCKED — do not modify)
**Class:** `AdaptiveConvictionSystem`
**Method:** `enhanced_conviction_scoring(token_data) → dict`

**What it does:**
A machine learning-driven scoring engine that evaluates confidence levels for trading signals. It dynamically adjusts its scoring logic and entry thresholds based on real-time performance data from the production database. Follows a "Golden Rule" — never uses static JSON snapshots, always queries live data.

**How conviction scores are computed:**

The system uses an Enhanced Weighted Confidence Model producing a 0-100 score.

**Step 1: Five Weighted Pillars (88% of score)**

| Pillar | Weight | How It's Calculated |
|--------|--------|-------------------|
| Historical ROI | 40% | Queries DB for similar tokens (by market cap) from last 30 days. Scores based on win rate + avg ROI bonus/penalty |
| Security Score | 18% | Starts at 100 if verified, subtracts penalties for security issues and high holder concentration (>30%) |
| Support/Resistance | 18% | Chart patterns, trend direction (strong_bullish → death_spiral), lifecycle stages |
| Liquidity Factors | 12% | Liquidity-to-MC ratio (ideal 20-40%), LP lock percentage bonus |
| Social Factors | 12% | Tweet activity, unique user counts, social sentiment/boosts |

**Step 2: ML Adjustment (±10 points)**
- ML confidence > 70% AND predicted ROI > 20% → +10 points
- Predicted ROI < -10% → -10 points

**Step 3: Legacy Conversion**
- 0-100 confidence score divided by 6.67 = legacy 0-15 conviction score
- Example: 60% confidence = conviction 9

**Key behavior:**
- Queries production database every time (ExitSignal table, last 30 days)
- Adapts weights based on recent success/failure rates
- If performance is excellent → lowers thresholds to catch more opportunities
- If performance is poor → raises thresholds to be more selective

---

### 2.3 BuySignalAILearning
**File:** `buy_signal_ai_learning.py` (LOCKED — do not modify)
**Class:** `BuySignalAILearning`

**What it does:**
A self-evolving feedback system that records every trade outcome, analyzes why trades succeeded or failed, and adjusts future decision-making parameters. Focused specifically on "Sustainable ROI" — tokens maintaining 30%+ gains for 2-3+ hours with proper security.

**How it learns:**

1. **Outcome Recording:** Captures detailed data for every buy signal — entry market cap, liquidity, social scores, chart momentum, final ROI

2. **3-Tier Pattern Matching:**
   - Failures: ROI < 0% (patterns to avoid)
   - Low Performers: 0-60% ROI (discouraged patterns)
   - Successful: 60%+ ROI (target patterns)

3. **Conviction Adjustments:** Tracks success rate and avg ROI per conviction score (0-20). Good performers get a boost (up to 1.5x), bad performers get a penalty (0.7x)

4. **Self-Assessment:** Every 5 outcomes, runs `perform_self_assessment` to check win rate and avg ROI. Generates "Self-Critique" if performance falls below targets (win rate < 40%)

5. **Post-Exit Learning:** Checks what happened AFTER selling. If token continued rising ("sold too early"), boosts that buy pattern's learning ROI

**How it influences future decisions:**
- `get_ai_adjusted_conviction_score()` modifies base conviction using learned adjustment factors
- Golden Rules: token MUST match at least one historical "Successful" pattern, and successful matches must outweigh failures
- If declining performance detected → automatically becomes more conservative

**Data stored:** `ai_learning/buy_outcomes.json`, `conviction_adjustments.json`

---

## 3. LAYER 2: PATTERN & STRUCTURE ANALYSIS

These systems analyze chart data and price structure to identify bullish setups.

---

### 3.1 ChartAnalyzer
**File:** `chart_analyzer.py`
**Class:** `ChartAnalyzer`
**Methods:** `analyze_token_chart(address)`, `analyze_token_trend(address)`

**What it does:**
The primary data provider and trend analyzer. Fetches and processes OHLCV price history from multiple API sources.

**Key functions:**
- Fetches 1-minute and 5-minute candle data from DexPaprika (primary), Birdeye (fallback), DexScreener (fallback)
- Computes technical indicators: RSI, volatility, price momentum
- Identifies macro trends: bullish, bearish, neutral
- Detects support/resistance price levels and accumulation zones
- Classifies lifecycle stage to prevent buying during "death spirals"
- Computes diagonal analysis (ascending/descending trendlines)
- Detects emerging bearish trendlines (2-point projection system)

**Output:** Dictionary containing candle_data, trend_direction, support/resistance levels, RSI, volume_ratio, diagonal_analysis, lifecycle_stage, and more.

---

### 3.2 BullishPatternDetector
**File:** `bullish_pattern_detector.py`
**Class:** `BullishPatternDetector`
**Method:** `detect_patterns(candle_data, token_data)`

**What it does:**
Detects specific bullish geometric patterns in 1-minute candle data to confirm entry signals.

**Patterns detected (with weights):**

| Pattern | Weight | Reliability |
|---------|--------|------------|
| Ascending Triangle | 25 | High |
| Bull Flag | 25 | High |
| Staircase (HH+HL) | 20 | Moderate |
| Flat Base | 18 | Moderate |
| Falling Wedge | 15 | Moderate |
| Liquidity Sweep Reversal | 15 | Moderate |
| Double Bottom | 12 | Lower |
| Symmetrical Triangle | 10 | Lower |

**Universal pre-validation (all patterns):**
1. Data sufficiency: >= 20 candles required
2. Noise filter: avg wick/body ratio <= 1.5 (raised to 2.0 when volume > 3% of MC)
3. Trend context: ascending_triangle/bull_flag blocked in confirmed downtrend
4. Compression: ascending_triangle/symmetrical_triangle must show narrowing range (< 60% ratio)

**Pressure Score (0-100):**

| Component | Max Points |
|-----------|-----------|
| Higher Lows | 25 |
| Compression | 20 |
| Volume Trend | 20 |
| Wick Rejections | 20 |
| Failed Breakdowns | 15 |

**Output:** confirmed_pattern, pattern_confidence, pattern_stage, pressure_score

---

### 3.3 ProjectedStructureDetector
**File:** `projected_structure_detector.py`
**Class:** `ProjectedStructureDetector`

**What it does:**
A predictive "wait-and-see" system that identifies FORMING bearish trends BEFORE they are fully confirmed.

**How it works:**
- Looks for just 2 lower-highs and projects where a 3rd touch point (diagonal resistance) would be
- If current price is approaching this projected line from below (within 10%), recommends DEFERRING the trade
- Prevents buying right before a rejection at a bearish trendline

**Key insight:** Traditional pattern detection requires 3+ touches to confirm a trendline. This system acts on just 2 touches with projection, catching bearish setups earlier.

---

### 3.4 CandlestickPatternDetector
**File:** `candlestick_pattern_detector.py`
**Class:** `CandlestickPatternDetector`

**What it does:**
Analyzes individual and small groups of candles (1-3 candles) for immediate reversal or continuation signals.

**Patterns detected:**
- Single candle: Doji, Hammer, Shooting Star
- Two candle: Engulfing (bullish/bearish), Harami
- Three candle: Morning Star, Evening Star, Three White Soldiers, Three Black Crows
- Fallback: Trend-based detection (Explosive Pump, V-Bottom Reversal)

---

### 3.5 TechnicalPatternAnalyzer
**File:** `technical_pattern_analyzer.py`
**Class:** `TechnicalPatternAnalyzer`

**What it does:**
An all-in-one technical analysis suite that aggregates several methods into a unified report.

**Features:**
- Support/Resistance clustering: groups nearby price touches into Strong or Moderate zones
- Fibonacci retracement: calculates levels for potential bounce points (0.236, 0.382, 0.5, 0.618, 0.786)
- Wedge detection: uses linear regression to find converging trendlines (rising/falling)
- Position analysis: evaluates where current price sits relative to all detected levels

---

## 4. LAYER 3: SCORING & PATTERN MATCHING

These systems compare tokens against historical data to calculate scores and probabilities.

---

### 4.1 SimilarityScorer
**File:** `similarity_scorer.py`
**Class:** `SimilarityScorer`

**What it does:**
High-precision comparison between new tokens and historical tokens (winners or losers) across 27 sub-factors.

**Scoring categories (5 groups):**

| Category | Weight | Sub-factors |
|----------|--------|------------|
| Technical Patterns | 30% | Candlestick patterns, chart formations (double bottoms, flags), trend direction, RSI signals, Fibonacci levels, price velocity (h1/h6) |
| Market Metrics | 20% | Market cap (6%), liquidity ratio (5%), 24h volume (4%), DEX pair counts (3%) |
| Lifecycle/Timing | 20% | Token age, lifecycle stage, distance from support/resistance |
| Social Metrics | 15% | Social scores, tweet volume, influencer presence |
| Security Profile | 15% | Holder concentration, LP lock status, whale activity |

**Match requirements:**
- Total similarity score >= 50
- At least 3 category matches
- Must have BOTH a "market" match AND a "technical" match

---

### 4.2 PatternMatchingEngine
**File:** `pattern_matching_engine.py`
**Class:** `PatternMatchingEngine`

**What it does:**
Matches tokens against a set of "Success Patterns" derived from analysis of 37 successful historical buy signals.

**Scoring (Success Probability 0-100%):**

| Factor | Weight | Best Range |
|--------|--------|-----------|
| Market Cap Alignment | 50% | $165K - $400K sweet spot |
| Conviction Score | 25% | >= 8 |
| Age Timing | 15% | 2-12 hours old |
| Social/Volume | 10% | Social >= 70, Volume >= $300K |

**Classifications:**
| Probability | Priority Level |
|-------------|---------------|
| >= 90% | IMMEDIATE_BUY |
| 70-89% | HIGH_PRIORITY |
| 50-69% | MONITOR |
| < 50% | REJECT |

---

### 4.3 AIConfidenceAnalyzer
**File:** `ai_confidence_analyzer.py`
**Class:** `AIConfidenceAnalyzer`
**Method:** `analyze_token_confidence(token_data)`

**What it does:**
Focuses on Sustainable ROI prediction. Identifies similar historical winners/losers to predict profitability. Specifically penalizes "pump-and-dump" characteristics.

**Scoring mechanism:**
1. **Base Confidence:** Derived from win rate of similar past tokens (e.g., 80% winners → base confidence 85%)
2. **Pattern Adjustments:** Bonus/penalty based on learned correlations
3. **Risk Adjustments:** Penalties for extreme market caps, low liquidity ratios, being too new (< 2 hours)
4. **Sustainable ROI Penalty (up to -60%):** Major deductions for rug-pull risks:
   - Missing liquidity locks: -30%
   - Mintable contracts: -25%
   - High holder concentration: variable
   - Suspicious volume manipulation: variable

---

## 5. LAYER 4: EXIT INTELLIGENCE

These systems decide when and how to sell positions.

---

### 5.1 AIExitDecisionEngine
**File:** `ai_exit_decision_engine.py`
**Class:** `AIExitDecisionEngine`

**What it does:**
The main orchestrator for exit decisions. Runs high-priority kill-switches before moving to layered AI analysis.

**Kill-switches (highest priority):**
| Switch | Condition | Action |
|--------|-----------|--------|
| Rug Kill-Switch | Liquidity drops to zero | Immediate 100% exit |
| Support Break Kill-Switch | Price falls 12%+ below locked support | Force exit |
| Hard Drawdown Guard | Token drops >20% from ATH ROI (after 60+ min hold or 50%+ ROI reached) | Force exit |

**ExitAIPrecheck:** Before buying, evaluates if token's liquidity and volume profile would allow a clean exit later.

---

### 5.2 Layered Exit System
**File:** `layered_exit_system.py`

**What it does:**
Expert-approved 4-layer exit strategy system.

**Layer 0 — ROI Autopilot (Take-Profit Ladder):**
- Uses a 5-TP ladder: e.g., 30%, 55%, 85%, 130%, 180% for Mode B tokens
- Dynamic allocation: uses a Momentum Score to decide HOW MUCH to sell at each rung
- Weakening trend = sell more; strong trend = sell less

**Layer 1 — Anticipatory Exit ("Sell Into Strength"):**
- Triggers partial TPs at high ROI (>= 80%) when exhaustion signals appear
- Detects: RSI flattening, velocity decay (e.g., +200% on hour but only +10% in last 5 min)

**Layer 2 — Contextual Exit (Structure Weakening):**
- Sells when market structure weakens at ROI >= 30%
- Detects: failing to make Higher Highs, breaking diagonal trendline

**Layer 3 — Defensive Exit (Hybrid Stop-Loss):**
- Mode A (Hard Stop): -15% for weak tokens
- Mode B (Soft Stop): 15-minute cooldown at -15%, only exits if hits -22% or fails support reclaim
- Mode C (Trailing): After TP1 → stop moves to breakeven; after TP2 → trails at -10% from peak

---

### 5.3 ConfluenceExitScorer
**File:** `confluence_exit_scorer.py`
**Class:** `ConfluenceExitScorer`

**What it does:**
Calculates a Confluence Score (0-100) by weighing multiple TA signals to time exits.

**Scoring components:**

| Signal | Max Points |
|--------|-----------|
| RSI Divergence (price HH + RSI LH) | 20 |
| Trendline/Support Breaks | 20 |
| Fibonacci Proximity (1.272, 1.618, 2.618) | 15 |
| Volume Exhaustion (declining during rally) | 15 |
| Candlestick Reversal Patterns | 15 |
| Hold Override (bullish pattern forming) | -30 (penalty to REDUCE exit urgency) |

---

### 5.4 ExitStrategyAILearning
**File:** `exit_strategy_ai_learning.py`
**Class:** `ExitStrategyAILearning`

**What it does:**
Records every exit outcome to improve future exit timing.

**What it learns:**
- **Opportunity Missed:** Tracks how much ROI was "left on the table" if token rose after selling
- **Premature Exit Detection:** If token gains > 50% more after a TP, flags as "premature" and adjusts future thresholds higher
- **Pattern Recognition:** Clusters tokens by Market Cap and Liquidity to learn that "10M MC tokens" can be held longer than "50K MC tokens"

---

### 5.5 ExhaustionDetector
**File:** `exhaustion_detector.py`
**Class:** `ExhaustionDetector`

**What it does:**
Identifies pump exhaustion to trigger earlier Take-Profit exits.

**Detection methods:**
- Volume Divergence: price rising but volume declining (weak buying pressure)
- RSI Divergence: price makes higher highs but RSI makes lower highs
- Double Divergence: both volume AND RSI diverge — high-alert signal for imminent dump

---

### 5.6 MoonshotDetector
**File:** `moonshot_detector.py`
**Class:** `MoonshotDetector`

**What it does:**
Distinguishes normal 2x pumps from massive "10x-100x moonshot" outliers.

**How it detects moonshots:**
- Buyback Depth: large buy walls forming after -30% dips
- Volume Acceleration: increasing rates (5m > 1h > 24h) rather than single spikes
- Momentum Persistence: V-shaped recovery speed from crashes
- When confirmed: automatically widens TP targets (e.g., TP3 shifts from 1.5x to 8x)

---

## 6. LAYER 5: PRE-ENTRY FILTERS & GATEKEEPERS

These systems run between entry gate scoring and the final AI decision.

---

### 6.1 MicroExhaustionDetector
**File:** `micro_exhaustion_detector.py`
**Class:** `MicroExhaustionDetector`

**What it does:**
Prevents buying at the exact peak of a pump ("top-buying" prevention).

**Detection methods:**
- Volume Exhaustion: volume spike followed by immediate decay
- Velocity Inflection: price acceleration slowing even if trend still "bullish"
- Peak Proximity: token within < 2% of All-Time High
- Prospective focus: predicts if token is ABOUT to peak, not just "overextended"

**Where it sits:** Runs AFTER SuperAI returns BUY, BEFORE signal is sent. Can downgrade BUY → LEARNING.

---

### 6.2 IntelligentDecisionEngine
**File:** `intelligent_decision_engine.py`
**Class:** `IntelligentDecisionEngine`

**What it does:**
Advanced pre-buy decision system that analyzes multi-source data.

**Features:**
- Calculates Success Probability (0-100) for each token
- Uses ML model (stored in `data/decision_model.pkl`) to predict 24-hour price movement
- Dynamically adjusts feature weights based on historical performance
- Integrates with TokenPatternAnalyzer for profile comparison

---

### 6.3 AIFinalAnalysisStage
**File:** `ai_final_analysis_stage.py`
**Class:** `AIFinalAnalysisStage`

**What it does:**
Final "Go/No-Go" filter sitting after conviction scoring but before Telegram delivery.

**How it works:**
- Runs technical chart analysis: support/resistance, momentum, volume-to-MC ratio
- Uses cosine similarity (numpy) to compare current token against historical signal database
- Enforces 60% confidence threshold (6.0/10) to minimize bad entries
- Generates human-readable reasoning for acceptance/rejection

---

### 6.4 AIAnalysisIntegrator
**File:** `integrate_ai_analysis.py`
**Class:** `AIAnalysisIntegrator`

**What it does:**
Orchestrator/middleware that bridges the main pipeline with AIFinalAnalysisStage.

**Functions:**
- Wraps token data with AI insights after conviction scoring
- Generates the "AI-VERIFIED SIGNAL" Telegram message template
- Logs every AI analysis attempt for tracking

---

### 6.5 DeferredEntryDecisionEngine (DEDE)
**File:** `deferred_entry_decision_engine.py`
**Class:** `DeferredEntryDecisionEngine`

**What it does:**
Quality-gates tokens that were previously deferred (delayed) rather than immediately bought. Tokens must "earn their entry" by showing structural reclaim.

**Hard Invalidators (immediately expire token):**
- Liquidity drops > 40%
- Holders drop > 15%
- Market cap crashes > 50%

**Reclaim Signals (need 3 of 5 to upgrade to BUY):**
1. Structure Reclaim (MANDATORY): 2+ candles closing above local resistance
2. Volume Expansion: 50%+ increase
3. Compression → Expansion: coil followed by breakout
4. Strength vs Low: price > 15% above post-dump low
5. Time Patience: minimum 3-minute wait

---

## 7. LAYER 6: MACHINE LEARNING & EXPERIMENTAL

---

### 7.1 ml_risk_manager (ACTIVE)
**File:** `ml_risk_manager.py`

**What it does:**
Risk assessment system that learns from `signal_performance/` JSON files and production database. Provides `predict_signal_performance` and `analyze_chart_risk`.

**Status:** ACTIVELY USED — integrated into AdaptiveConvictionSystem as part of the Weighted Confidence Model. Helps adjust conviction scores based on real-time risk.

---

### 7.2 DQNAgent (Experimental)
**File:** `reinforcement_learning_agent.py`
**Class:** `DQNAgent`

**What it does:**
Deep Q-Network reinforcement learning agent. Can take actions: BUY, HOLD, SELL_PARTIAL, SELL_ALL.

**Features:**
- Uses contextual features: pump speed, whale involvement, social score
- Trained via `EnvironmentReplay` against historical data

**Status:** EXPERIMENTAL — integrated via `rl_integration.py` at 40% weight as "enhanced insights," but SuperAI Engine's pattern matching takes priority for live buy signals.

---

### 7.3 ml_target_predictor (Inactive)
**File:** `ml_target_predictor.py`

**What it does:**
Uses Gradient Boosting / Random Forest to predict specific market cap targets (Min/Max) based on initial liquidity, volume, social metrics.

**Status:** INACTIVE — no active imports in core trading logic. Standalone utility.

---

### 7.4 ml_model (Legacy)
**File:** `ml_model.py`

**What it does:**
Legacy ML module using scikit-learn Random Forest. Defines three models: target_model, confidence_model, risk_model.

**Status:** LEGACY — still imported in `telegram_client.py` and `token_tracker_fixed.py` but largely superseded by SuperAIEngine and AdaptiveConvictionSystem.

---

### 7.5 RL Training System
**File:** `rl_training_system.py`

**What it does:**
Orchestration layer for RL agent training. Handles loading historical data, training, and evaluating win rates.

**Status:** ACTIVE in integration/testing — wrapped by `rl_integration.py`, provides support data but not primary execution.

---

## 8. LAYER 7: LEARNING & SELF-IMPROVEMENT SYSTEMS

These systems learn from past trades to improve future performance.

---

### 8.1 AILearningSystem (Base)
**File:** `ai_learning_system.py`
**Class:** `AILearningSystem`

**What it does:**
Fundamental learning component that correlates signal attributes with ROI performance.

**How it learns:**
- Categorizes tokens into "patterns" by market cap, liquidity ratio, age, volume
- Calculates avg_roi per pattern; >= 3 samples + high ROI (>30%) → conviction +1
- Tracks conviction calibration: if score "8" historically has < 30% success → auto-reduces

**Data stored:** `ai_learning/performance_history.json`, `pattern_weights.json`, `conviction_performance.json`

---

### 8.2 EnhancedAILearning
**File:** `enhanced_ai_learning_system.py`
**Class:** `EnhancedAILearning` (extends AILearningSystem)

**What it does:**
Learns from what the bot REJECTED, not just what it bought.

**How it learns:**
- Rejection Analysis: uses comprehensive_tracker to find "False Negatives" — tokens rejected but later profitable
- Filter Auto-Tuning: if a filter has < 60% effectiveness → recommends relaxing
- Override Logic: dynamically overrides rejections if token matches historically profitable patterns

**Data stored:** `comprehensive_learning_data.json` — decision matrix, filter effectiveness, recommended adjustments

---

### 8.3 LearningAI
**File:** `learning_ai_system.py`
**Class:** `LearningAI`

**What it does:**
K-Nearest Neighbors approach — acts as a "smart trader" by comparing new tokens to recent Winners and Losers.

**How it learns:**
- Loads last 48 hours of trading data
- Categorizes: Winners (ROI >= 30%), Losers (ROI <= -20%)
- For new tokens: calculates similarity score (0-1) based on MC, Liquidity, Age, Volume, Conviction
- Approves tokens more similar to winners than losers

**Data source:** `roi_tracking/latest_roi.json`

---

### 8.4 CompleteAILearning
**File:** `ai_learning_complete.py`
**Class:** `CompleteAILearning`

**What it does:**
Offline batch analysis tool for periodic deep-dives into performance data.

**How it works:**
- Groups all signals into 5 categories: Big Winners (50%+), Winners, Breakeven, Losers, Big Losers
- Extracts average attributes per group to identify "Winning Patterns"
- Generates actionable recommendations like "RAISE AI threshold to 7.1" or "INCREASE minimum age filter"

**Data stored:** `ai_learning/complete_analysis_[TIMESTAMP].json`

---

### Summary Table: Learning Systems

| System | Learning Method | Data Source | Output |
|--------|---------------|-------------|--------|
| AILearningSystem | Pattern weight correlation | ai_learning/*.json | Conviction adjustments |
| EnhancedAILearning | Rejection/missed opportunity feedback | comprehensive_rejection_data | Filter auto-tuning & overrides |
| LearningAI | K-NN similarity (Winners vs Losers) | latest_roi.json | Buy/Sell recommendations |
| CompleteAILearning | Batch group analysis | latest_roi.json | Strategic filter recommendations |

---

## 9. LAYER 8: RISK ANALYSIS & CLASSIFICATION

---

### 9.1 MultiFactorRiskAnalyzer
**File:** `multi_factor_risk_analysis.py`
**Class:** `MultiFactorRiskAnalyzer`

**What it does:**
Replaces rigid yes/no rules with a weighted Risk Score (0-10).

**Risk factors:**
- High conviction scores (seen as higher risk if too extreme)
- Low liquidity-to-MC ratios (< 15%)
- Suspicious pump patterns (new token + extreme volume)
- Artificial social signals (high score but low tweet count)

**Outcomes:**
| Risk Score | Category | Action |
|-----------|----------|--------|
| Low | SNIPER | High confidence entry |
| Medium | EARLY_ENTRY | Lower position size |
| >= 6 | REJECT | Block entry |

---

### 9.2 TokenStageClassifier
**File:** `token_stage_classifier.py`
**Function:** `classify_token_stage(token_data, candle_data)`

**What it does:**
Classifies tokens into 1 of 9 lifecycle stages to route through the correct pipeline path.

**Stages:**
| Stage | Category | Pipeline Path |
|-------|----------|--------------|
| Launch | Bullish | MOMENTUM |
| Shakeout | Bullish | STRUCTURE |
| Accumulation | Bullish | STRUCTURE |
| Pre-breakout Pressure | Bullish | MOMENTUM |
| Breakout | Bullish | MOMENTUM |
| Trend Continuation | Bullish | MOMENTUM |
| Blow-off Top | Bearish | DEFER/REJECT |
| Distribution | Bearish | DEFER/REJECT |
| Dump/Bleed-out | Bearish | REJECT |

---

### 9.3 Other Analysis Files

| File | Class | Purpose |
|------|-------|---------|
| `token_analyzer.py` | TokenAnalyzer | General token analysis and data aggregation |
| `memecoin_analyzer.py` | MemeTokenAnalyzer | Memecoin-specific analysis and filtering |
| `token_pattern_analyzer.py` | TokenPatternAnalyzer | Historical pattern profile comparison |
| `tweetscout_trend_analyzer.py` | TweetScoutTrendAnalyzer | Social media trend detection |
| `market_correlation_detector.py` | MarketCorrelationDetector | Cross-market correlation analysis |
| `enhanced_volume_analysis.py` | EnhancedVolumeAnalyzer | Advanced volume pattern analysis |
| `pump_fun_winner_analyzer.py` | PumpFunWinnerAnalyzer | Pump.fun winning token analysis |
| `recovery_potential_scorer.py` | RecoveryPotentialScorer | Post-dip recovery probability scoring |
| `exit_learning_analyzer.py` | ExitLearningAnalyzer | Exit strategy performance analysis |
| `exit_performance_analyzer.py` | ExitPerformanceAnalyzer | Historical exit outcome evaluation |
| `dip_classifier.py` | DipClassifier | Classifies dips as NORMAL vs FAILURE (needs 2+ failure signals) |
| `context_classifier.py` | ContextClassifier | Market context classification |
| `continuation_gate.py` | ContinuationGate | Trend continuation verification |
| `ai_rejection_logger.py` | — | Logs AI rejections for analysis |
| `ai_sustainable_roi_educator.py` | — | Teaches the AI about sustainable ROI targets |
| `user_success_criteria_evaluator.py` | — | Aligns AI goals with user trading preferences |

---

## 10. LOCKED FILES (DO NOT MODIFY)

These three files are explicitly locked and should NEVER be modified without explicit user approval:

| File | System | Why It's Locked |
|------|--------|----------------|
| `super_ai_engine.py` | SuperAIEngine | Core AI brain — working correctly |
| `adaptive_conviction_system.py` | AdaptiveConvictionSystem | Conviction scoring — working correctly |
| `buy_signal_ai_learning.py` | BuySignalAILearning | AI learning feedback — working correctly |

---

## 11. SYSTEM INTERACTION MAP

```
┌─────────────────────────────────────────────────────────────┐
│                    ENTRY PIPELINE                            │
│                                                              │
│  Discovery → Security → Entry Gates (Stages 1-4)            │
│                              │                               │
│                    ┌─────────┴─────────┐                     │
│                    │  ChartAnalyzer     │                     │
│                    │  BullishPatternDet │                     │
│                    │  ProjectedStructDet│                     │
│                    │  TokenStageClassif │                     │
│                    │  CandlestickDet    │                     │
│                    └─────────┬─────────┘                     │
│                              │                               │
│              Pre-AI Timing Gate                              │
│                              │                               │
│                    ┌─────────▼─────────┐                     │
│                    │   SuperAIEngine    │ ◄── THE BRAIN       │
│                    │  ┌───────────────┐ │                     │
│                    │  │ AdaptiveConv  │ │                     │
│                    │  │ SimilarityScor│ │                     │
│                    │  │ PatternMatch  │ │                     │
│                    │  │ AIConfidence  │ │                     │
│                    │  │ BuySignalAI   │ │                     │
│                    │  │ ml_risk_mgr   │ │                     │
│                    │  └───────────────┘ │                     │
│                    └─────────┬─────────┘                     │
│                              │                               │
│              MicroExhaustionDetector                         │
│                              │                               │
│                     SIGNAL SENT                              │
└──────────────────────┬───────────────────────────────────────┘
                       │
┌──────────────────────▼───────────────────────────────────────┐
│                    EXIT PIPELINE                              │
│                                                              │
│  ┌──────────────────────┐  ┌────────────────────────┐        │
│  │ AIExitDecisionEngine │  │ Layered Exit System    │        │
│  │  Kill-Switches       │  │  L0: ROI Autopilot     │        │
│  │  Support Break       │  │  L1: Anticipatory      │        │
│  │  Drawdown Guard      │  │  L2: Contextual        │        │
│  └──────────┬───────────┘  │  L3: Defensive/Stop    │        │
│             │              └────────────┬───────────┘        │
│             │                           │                    │
│  ┌──────────▼───────────────────────────▼─────────┐          │
│  │ ConfluenceExitScorer + ExhaustionDetector       │          │
│  │ MoonshotDetector (widens TPs if moonshot)       │          │
│  └──────────┬──────────────────────────────────────┘          │
│             │                                                │
│    EXIT SIGNAL SENT → ExitStrategyAILearning (feedback)      │
│                     → BuySignalAILearning (feedback)         │
└──────────────────────────────────────────────────────────────┘
```

---

*This document covers all AI systems found in the codebase as of April 6, 2026. Total: 30+ AI/analysis systems across 8 functional layers.*

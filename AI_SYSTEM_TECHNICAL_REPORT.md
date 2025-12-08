# Solana Memecoin AI Trading System - Technical Report
**Date:** December 8, 2025  
**Purpose:** Comprehensive technical documentation for expert review  
**Version:** 2.0 (21 Sub-Factor Similarity System)

---

## Table of Contents
1. [System Overview](#1-system-overview)
2. [AI Signal Generation Pipeline](#2-ai-signal-generation-pipeline)
3. [Similarity Scoring System (21 Sub-Factors)](#3-similarity-scoring-system-21-sub-factors)
4. [Triple-Gate BUY Requirements](#4-triple-gate-buy-requirements)
5. [Conviction Scoring System](#5-conviction-scoring-system)
6. [AI Learning System](#6-ai-learning-system)
7. [Exit Decision System](#7-exit-decision-system)
8. [Database Schema & Data Persistence](#8-database-schema--data-persistence)
9. [Data Flow Diagrams](#9-data-flow-diagrams)
10. [Potential Issues & Recommendations](#10-potential-issues--recommendations)

---

## 1. System Overview

### Architecture
The system is an autonomous memecoin trading bot for Pump.fun tokens that:
- Discovers tokens via DexScreener API
- Runs 3-layer security verification (liquidity, cluster, authority checks)
- Uses AI to score tokens with 5-category similarity matching (21 sub-factors)
- Generates BUY/LEARNING signals based on triple-gate requirements
- Monitors positions and generates intelligent exit signals

### Core Modules
| Module | Purpose |
|--------|---------|
| `similarity_scorer.py` | 21 sub-factor pattern matching against historical tokens |
| `super_ai_engine.py` | Main AI decision engine, confidence calculation |
| `adaptive_conviction_system.py` | ML-enhanced conviction scoring |
| `buy_signal_ai_learning.py` | Outcome recording and learning feedback loop |
| `unified_sender.py` | Signal persistence and Telegram delivery |
| `pumpfun_security_gate.py` | 3-layer security verification |
| `models.py` | Database models for persistence |

---

## 2. AI Signal Generation Pipeline

### Token Flow: Discovery → Signal

```
DexScreener API
      ↓
Token Discovery (polling every 30s)
      ↓
Hard Filters (market cap, liquidity, age)
      ↓
Security Gate (3-layer verification)
      ↓
Volume/Chart Filters
      ↓
Social Verification (bonus system)
      ↓
Super AI Analysis
      ↓
Similarity Matching (21 sub-factors)
      ↓
Triple-Gate Decision
      ↓
Signal: BUY | LEARNING | REJECT
```

### Super AI Engine Analysis (`super_ai_engine.py`)

The main `analyze_token()` method calculates confidence:

```python
def analyze_token(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
    # Base confidence starts at 50% (neutral)
    confidence = 50.0
    
    # === SOCIAL AS BONUS (Dec 5, 2025) ===
    # Social data is a BONUS, not a rejection gate
    if social_available and social_boost > 0:
        confidence += social_boost  # +5% to +15%
    
    # === LIQUIDITY SAFETY (0-15%) ===
    if liq_ratio > 0.5:
        confidence += 15  # Excellent liquidity
    elif liq_ratio > 0.3:
        confidence += 10  # Good liquidity
    elif liq_ratio < 0.1:
        confidence -= 12  # Low liquidity risk
    
    # === HISTORICAL PATTERN MATCH (0-25%) ===
    pattern_result = self._find_similar_patterns(token_data)
    if matched_count >= 5 and win_rate >= 0.6:
        confidence += 25  # Strong historical backing
    elif matched_count >= 5 and win_rate >= 0.4:
        confidence += 10  # Moderate backing
    # No penalty if insufficient data - routes to LEARNING
    
    # === CHART PATTERN ANALYSIS (0-20%) ===
    if pattern_signal == 'bullish' and pattern_confidence >= 0.7:
        confidence += 20
    elif pattern_signal == 'bearish' and pattern_confidence >= 0.7:
        confidence -= 20
    
    # === TRENDING/ACCELERATION (0-10%) ===
    if trending_acceleration >= 3.0:
        confidence += 10
    
    # === SECURITY RISKS (0-30%) ===
    if risk_score <= -5:
        confidence -= 30  # Critical security risks
    
    # === PENALTY CAP: Max -40% total ===
    if total_penalties > 40:
        confidence += (total_penalties - 40)
    
    # Final confidence: 0-100%
    return max(0, min(100, confidence))
```

### Signal Type Decision Logic

```python
# INSUFFICIENT DATA BYPASS (Critical for learning)
if pattern_result['matched_count'] < 5:
    signal_type = "LEARNING"
    # Purpose: Build pattern database for future predictions
    return immediately  # Don't let other logic overwrite

# CONVICTION REQUIREMENT (≥9 for BUY)
conviction_score, conviction_details = conviction_system.enhanced_conviction_scoring(token_data)
if conviction_failed:
    conviction_score = 0  # Force LEARNING/REJECT

# SIGNAL TYPE DETERMINATION
if final_confidence >= 65 and conviction_score >= 9 and pattern_gate_passed:
    signal_type = "BUY"
elif final_confidence >= 50:
    signal_type = "LEARNING"
else:
    signal_type = "REJECT"
```

---

## 3. Similarity Scoring System (21 Sub-Factors)

### Category Weights

```python
WEIGHTS = {
    'market': 25,      # 4 sub-factors
    'technical': 30,   # 6 sub-factors
    'social': 20,      # 4 sub-factors
    'lifecycle': 15,   # 4 sub-factors
    'security': 10     # 3 sub-factors
}
# Total: 100%
```

### Sub-Factor Breakdown (21 Total)

#### Market Category (25%)
| Sub-Factor | Weight | Matching Rule |
|------------|--------|---------------|
| `market_cap` | 10% | Ratio within 0.65x-1.75x (-35% to +75%) |
| `liquidity_ratio` | 8% | Difference ≤15% |
| `volume` | 4% | Ratio within 3x |
| `vol_mc_ratio` | 3% | Ratio within 0.5x-1.5x |

```python
def _calculate_market_similarity(self, new_token, historical):
    # Market Cap (10%)
    mc_ratio = new_mc / hist_mc
    if 0.65 <= mc_ratio <= 1.75:  # -35% to +75%
        if mc_ratio >= 1.0:
            closeness = 1 - ((mc_ratio - 1.0) / 0.75)
        else:
            closeness = 1 - ((1.0 - mc_ratio) / 0.35)
        mc_score = 10 * max(0, closeness)
        score += mc_score
```

#### Technical Category (30%)
| Sub-Factor | Weight | Matching Rule |
|------------|--------|---------------|
| `candlestick` | 8% | Exact pattern match or family match (4%) |
| `chart_formation` | 4% | Formation match or family match (2%) |
| `trend` | 8% | Direction match (bullish/bearish/neutral) |
| `entry_position` | 5% | Position match (at_support/at_resistance/mid_range) |
| `rsi_signal` | 3% | Signal match (overbought/oversold/neutral) |
| `fibonacci` | 2% | Level within ±0.1 |

```python
def _calculate_technical_similarity(self, new_token, historical):
    # Candlestick Pattern (8%)
    new_pattern = chart_patterns.get('primary_pattern')
    hist_pattern = historical.get('candlestick_pattern')
    
    if new_pattern.lower() == hist_pattern.lower():
        score += 8  # Exact match
        details['candlestick'] = {'match': True, 'pattern': new_pattern, 'score': 8}
    else:
        # Partial match for pattern families
        pattern_family_score = self._get_pattern_family_score(new_pattern, hist_pattern)
        if pattern_family_score > 0:
            score += min(pattern_family_score, 4)  # Cap at 4 points
```

#### Pattern Family Matching
```python
bullish_patterns = {'hammer', 'inverted_hammer', 'bullish_engulfing', 
                    'morning_star', 'three_white_soldiers', 'doji'}

bearish_patterns = {'shooting_star', 'bearish_engulfing', 'evening_star',
                    'three_black_crows', 'gravestone_doji', 'hanging_man'}

def _get_pattern_family_score(pattern1, pattern2):
    # If both in same family (bullish/bearish), return 4 points
    p1_bullish = any(bp in p1 for bp in bullish_patterns)
    p2_bullish = any(bp in p2 for bp in bullish_patterns)
    if p1_bullish and p2_bullish:
        return 4
    # ... similar for bearish
    return 0
```

#### Social Category (20%)
| Sub-Factor | Weight | Matching Rule |
|------------|--------|---------------|
| `social_score` | 8% | Difference ≤15 points |
| `tweets` | 6% | Count ratio ≥0.7 (within 30%) |
| `users` | 4% | Count ratio ≥0.7 (within 30%) |
| `influencer_presence` | 2% | Bracket match (none/some/many) |

```python
def _calculate_social_similarity(self, new_token, historical):
    # Influencer Presence (2%) - Compare brackets
    def get_influencer_bracket(count):
        if count is None or count == 0:
            return 'none'
        elif count <= 3:
            return 'some'
        else:
            return 'many'
    
    new_bracket = get_influencer_bracket(new_influencers)
    hist_bracket = get_influencer_bracket(hist_influencers)
    
    if new_bracket == hist_bracket:
        score += 2
    elif (new_bracket in ['none', 'some'] and hist_bracket in ['none', 'some']):
        score += 1  # Adjacent brackets - partial match
```

#### Lifecycle Category (15%)
| Sub-Factor | Weight | Matching Rule |
|------------|--------|---------------|
| `token_age` | 6% | Difference ≤6 hours |
| `lifecycle_stage` | 5% | Stage match (birth/growth/maturity/peak/decline) |
| `peak_distance_pct` | 2% | Difference ≤15% |
| `distance_from_support_pct` | 2% | Difference ≤20% |

```python
def _calculate_lifecycle_similarity(self, new_token, historical):
    # Token Age (6%)
    new_age = new_token.get('age_hours', 0)
    hist_age = historical.get('age_hours', 0)
    
    age_diff = abs(new_age - hist_age)
    if age_diff <= 6:  # Within 6 hours
        closeness = 1 - (age_diff / 6)
        age_score = 6 * closeness
        score += age_score
```

#### Security Category (10%)
| Sub-Factor | Weight | Matching Rule |
|------------|--------|---------------|
| `holder_concentration` | 4% | Tier match (low/medium/high) |
| `lp_lock_status` | 4% | Status match (locked/unlocked) |
| `wallet_cluster_risk` | 2% | Risk level match (none/low/medium/high) |

```python
def _calculate_security_similarity(self, new_token, historical):
    # Holder Concentration (4%) - Compare tiers
    def get_holder_tier(concentration):
        if concentration is None:
            return 'unknown'
        elif concentration <= 0.15:
            return 'low'
        elif concentration <= 0.35:
            return 'medium'
        else:
            return 'high'
    
    new_tier = get_holder_tier(new_concentration)
    hist_tier = get_holder_tier(hist_concentration)
    
    if new_tier == hist_tier:
        score += 4
    elif (new_tier in ['low', 'medium'] and hist_tier in ['low', 'medium']):
        score += 2  # Adjacent tiers
```

### Similarity Aggregation & Pattern Stats

```python
def find_similar_tokens(self, new_token, historical_tokens) -> Dict[str, Any]:
    similar_tokens = []
    
    for hist_token in historical_tokens:
        result = self.calculate_similarity(new_token, hist_token)
        if result.is_similar:  # Score ≥50, ≥3 categories, has technical+market
            similar_tokens.append({
                'token': hist_token,
                'similarity': result
            })
    
    # Aggregate sub-factor details for AI learning
    subfactor_keys = {
        'market': ['market_cap', 'liquidity_ratio', 'volume', 'vol_mc_ratio'],
        'technical': ['candlestick', 'chart_formation', 'trend', 'entry_position', 'rsi_signal', 'fibonacci'],
        'social': ['social_score', 'tweets', 'users', 'influencer_presence'],
        'lifecycle': ['token_age', 'lifecycle_stage', 'peak_distance_pct', 'distance_from_support_pct'],
        'security': ['holder_concentration', 'lp_lock_status', 'wallet_cluster_risk']
    }
    
    # Build detail_matrix with avg_score, match_count, match_rate per sub-factor
    detail_matrix = {}
    for category, subfactors in subfactor_keys.items():
        detail_matrix[category] = {}
        for sf in subfactors:
            scores = [...]  # Collect from all similar tokens
            detail_matrix[category][sf] = {
                'avg_score': sum(scores) / len(scores) if scores else 0,
                'match_count': len([s for s in scores if s > 0]),
                'match_rate': len([s for s in scores if s > 0]) / len(similar_tokens)
            }
    
    # Track pattern_stats for candlestick/formation win rates
    pattern_stats = {
        'candlestick_patterns': {},  # {pattern_name: {count, win_count, win_rate}}
        'chart_formations': {}       # {formation_name: {count, win_count, win_rate}}
    }
```

---

## 4. Triple-Gate BUY Requirements

For a token to receive a **BUY** signal, ALL THREE gates must pass:

### Gate 1: Confidence Gate (≥65%)
```python
final_confidence >= 65
```

### Gate 2: Conviction Gate (≥9 points)
```python
conviction_score >= 9
```

### Gate 3: Pattern Gate (≥5 matches with ≥60% win rate)
```python
pattern_match_count >= 5 AND historical_win_rate >= 0.60

# CRITICAL FIX Dec 8, 2025:
# learning_mode_from_patterns check forces LEARNING when pattern gate fails
if not pattern_gate_passed:
    signal_type = "LEARNING"  # Override even if confidence/conviction pass
```

### Signal Type Summary

| Condition | Signal Type |
|-----------|-------------|
| Confidence ≥65% AND Conviction ≥9 AND Pattern Gate Pass | **BUY** |
| Confidence 50-64% OR Pattern Gate Fail (but above 50%) | **LEARNING** |
| Confidence <50% | **REJECT** |
| Pattern Matches <5 (any confidence) | **LEARNING** (data collection) |

---

## 5. Conviction Scoring System

### Base Conviction Calculation (`decision_maker.py`)

The conviction score is calculated using multiple factors:

```python
# V2 Dual-Mode Decision System
base_conviction = 0

# Social metrics (0-4 points)
if social_score >= 75:
    base_conviction += 4
elif social_score >= 50:
    base_conviction += 2

# Liquidity quality (0-3 points)
if liquidity_ratio > 0.5:
    base_conviction += 3
elif liquidity_ratio > 0.3:
    base_conviction += 2

# Chart patterns (0-4 points)
if chart_signal == 'bullish' and chart_confidence > 0.7:
    base_conviction += 4

# Volume strength (0-2 points)
if volume_mc_ratio > 2:
    base_conviction += 2

# Age factor (0-2 points)
if 1 < age_hours < 24:
    base_conviction += 2  # Sweet spot age
```

### ML-Enhanced Conviction (`adaptive_conviction_system.py`)

```python
def enhanced_conviction_scoring(self, token_data) -> Tuple[int, Dict]:
    # Get ML prediction
    ml_prediction = ml_risk_manager.predict_signal_performance(token_data)
    
    # Get base conviction from V2 system
    base_conviction = decision_maker.make_dual_mode_decision(token_data)
    
    # ML-based adjustments
    ml_adjustment = 0
    if ml_confidence > 0.7:  # High confidence predictions
        if predicted_roi > 20:
            ml_adjustment += 2
        elif predicted_roi > 10:
            ml_adjustment += 1
        elif predicted_roi < -10:
            ml_adjustment -= 2
    
    # Risk level adjustments
    if ml_risk_level == 0:  # Low risk
        ml_adjustment += 1
    elif ml_risk_level == 2:  # High risk
        ml_adjustment -= 1
    
    enhanced_conviction = base_conviction + ml_adjustment
    return max(0, min(15, enhanced_conviction))
```

### Conviction Breakdown Persistence

The conviction breakdown is saved to the database for AI learning:

```python
conviction_breakdown = {
    'base_conviction': base_conviction,
    'enhanced_conviction': enhanced_conviction,
    'ml_adjustment': ml_adjustment,
    'ml_prediction': {
        'predicted_roi_24h': predicted_roi,
        'risk_level': ml_risk_level,
        'ml_confidence': ml_confidence
    },
    'adaptive_weights': {
        'social_metrics': 1.0,
        'market_conditions': 1.0,
        'chart_patterns': 1.0,
        'liquidity_factors': 1.0,
        'timing_factors': 1.0
    }
}
```

---

## 6. AI Learning System

### Learning Data Flow

```
Signal Sent (BUY/LEARNING)
      ↓
Database Persistence (SignalHistory)
   └── similarity_breakdown (JSON)
   └── conviction_breakdown (JSON)
      ↓
Position Monitoring
      ↓
Exit Signal (TP/SELL/RUG)
      ↓
Outcome Recording (TokenPerformance)
   └── final_roi
   └── max_roi
   └── outcome_category (WIN/LOSS/BREAKEVEN)
      ↓
Learning Model Update
      ↓
Future Predictions Improved
```

### Outcome Recording (`buy_signal_ai_learning.py`)

```python
def record_buy_signal_outcome(self, token_data, final_roi, max_roi, hours_held, conviction_score, exit_reason):
    # Evaluate sustainable ROI
    sustainable_assessment = self._evaluate_sustainable_roi(token_data, roi_data)
    
    # SIMPLE PROFITABILITY LOGIC
    if final_roi >= 60:
        is_profitable = True  # Meets target!
        reason = f"Successful (meets target): {final_roi:.1f}% ROI"
    elif final_roi >= 10:
        is_profitable = True  # Still profitable, below target
        reason = f"Profitable but below target: {final_roi:.1f}%"
    elif final_roi <= -20:
        is_profitable = False
        is_clear_failure = True
        reason = f"Clear loss: {final_roi:.1f}%"
    
    # Check worst drawdown (even profitable tokens that hit -50% are failures)
    if worst_drawdown < -50:
        is_profitable = False
        is_clear_failure = True
        reason = f"Hit stop loss ({worst_drawdown:.1f}% worst drawdown)"
    
    # Store outcome
    outcome = {
        'token_address': token_data.get("address"),
        'final_roi': final_roi,
        'max_roi': max_roi,
        'was_profitable': is_profitable,
        'is_sustainable': is_sustainable_success,
        'clear_failure': is_clear_failure
    }
    
    # Update learning models
    self._update_learning_models(outcome)
```

### Learning Model Updates

```python
def _update_learning_models(self, outcome):
    conviction_score = outcome["conviction_score"]
    learning_roi = outcome.get("learning_roi", outcome["final_roi"])
    
    # Track per-conviction-score statistics
    if conviction_score not in self.conviction_adjustments:
        self.conviction_adjustments[conviction_score] = {
            "total_signals": 0,
            "profitable_signals": 0,
            "total_roi": 0,
            "max_roi_seen": 0,
            "ten_x_count": 0,
            "avg_roi": 0,
            "success_rate": 0,
            "adjustment_factor": 1.0
        }
    
    adj = self.conviction_adjustments[conviction_score]
    adj["total_signals"] += 1
    adj["total_roi"] += learning_roi
    
    if outcome["was_profitable"]:
        adj["profitable_signals"] += 1
    
    # Calculate adjustment factor
    adj["avg_roi"] = adj["total_roi"] / adj["total_signals"]
    adj["success_rate"] = adj["profitable_signals"] / adj["total_signals"]
    
    if adj["total_signals"] >= 3:
        if adj["ten_x_count"] >= 1 and adj["avg_roi"] > 50:
            adj["adjustment_factor"] = 1.5  # Boost
        elif adj["success_rate"] > 0.7 and adj["avg_roi"] > 20:
            adj["adjustment_factor"] = 1.2  # Moderate boost
        elif adj["success_rate"] < 0.3 or adj["avg_roi"] < -30:
            adj["adjustment_factor"] = 0.7  # Penalize
```

### 3-Tier Pattern Matching

```python
def calculate_three_tier_pattern_matching(self, token_data):
    """
    Analyzes token similarity to 3 tiers:
    - FAILURES (ROI < 0%): Patterns to avoid
    - LOW_PERFORMERS (0-60% ROI): Below target
    - SUCCESSFUL (60%+ ROI): TARGET PATTERNS
    
    GOLDEN RULES:
    1. MUST match at least 1 SUCCESSFUL pattern
    2. Successful matches MUST outweigh failure matches
    """
    
    failures = load_json("failures.json")
    normal = load_json("normal_outcomes.json")
    successful = load_json("successful_outcomes.json")
    
    # Calculate similarity to each tier
    failure_matches = self._match_to_tier(token_data, failures)
    normal_matches = self._match_to_tier(token_data, normal)
    success_matches = self._match_to_tier(token_data, successful)
    
    # Apply golden rules
    if success_matches == 0:
        return {'eligible_for_buy': False, 'reason': 'No successful pattern matches'}
    
    if success_matches <= (failure_matches + normal_matches):
        return {'eligible_for_buy': False, 'reason': 'More failure/normal matches than success'}
    
    return {'eligible_for_buy': True, 'success_match_ratio': success_matches / total_matches}
```

---

## 7. Exit Decision System

### Exit AI Components
| File | Purpose |
|------|---------|
| `ai_exit_decision_engine.py` | Main exit decision logic |
| `exit_score_composer.py` | Composable exit scoring |
| `dynamic_exit_threshold.py` | Adaptive thresholds |
| `exit_strategy_ai_learning.py` | Exit strategy optimization |
| `exit_outcome_tracker.py` | Post-exit tracking |

### 4-Tier Take-Profit System

```python
# TP targets based on conviction score
if conviction_score >= 9:  # High conviction
    tp_targets = {
        'tp1': 2.0,   # 100% (2x)
        'tp2': 3.5,   # 250% (3.5x)
        'tp3': 5.0,   # 400% (5x)
        'tp4': 10.0   # 900% (10x)
    }
else:  # Lower conviction
    tp_targets = {
        'tp1': 1.5,   # 50% (1.5x)
        'tp2': 2.0,   # 100% (2x)
        'tp3': 3.0,   # 200% (3x)
        'tp4': 5.0    # 400% (5x)
    }
```

### Exit Decision Logic

The exit system uses multiple signals:

1. **Take-Profit Hits**: When price reaches TP targets
2. **Drawdown Protection**: Hard stop at -50%
3. **AI Reversal Detection**: Multi-timeframe reversal signals
4. **Exhaustion Detection**: Momentum exhaustion scoring
5. **Rug Pull Detection**: Sudden liquidity removal

---

## 8. Database Schema & Data Persistence

### Core Tables

#### `SignalHistory` - Entry Signals
```python
class SignalHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), nullable=False, index=True)
    token_name = db.Column(db.String(200))
    token_symbol = db.Column(db.String(50))
    
    # Signal details
    signal_type = db.Column(db.String(50))  # BUY, LEARNING, TP_1, TP_2, SELL
    signal_timestamp = db.Column(db.DateTime)
    
    # Metrics at signal
    price_at_signal = db.Column(db.Float)
    market_cap_at_signal = db.Column(db.Float)
    
    # Dual-gate scoring
    conviction_score = db.Column(db.Integer)
    ai_confidence = db.Column(db.Float)
    
    # Similarity matching (Dec 6, 2025)
    similarity_score = db.Column(db.Float)
    similarity_category_matches = db.Column(db.Integer)
    pattern_match_count = db.Column(db.Integer)
    historical_win_rate = db.Column(db.Float)
    
    # AI Learning Persistence (Dec 7, 2025)
    similarity_breakdown = db.Column(db.Text)  # JSON
    conviction_breakdown = db.Column(db.Text)  # JSON
    
    # Monitoring state
    monitoring_active = db.Column(db.Boolean, default=True)
    monitoring_session_id = db.Column(db.String(64), index=True)
```

#### `TokenPerformance` - Outcome Tracking
```python
class TokenPerformance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), unique=True)
    token_name = db.Column(db.String(200))
    
    # Entry metrics (captured at signal)
    entry_market_cap = db.Column(db.Float)
    entry_liquidity = db.Column(db.Float)
    entry_price = db.Column(db.Float)
    entry_social_score = db.Column(db.Float)
    entry_age_hours = db.Column(db.Float)
    
    # Conviction at entry
    conviction_score = db.Column(db.Integer)
    signal_category = db.Column(db.String(50))
    
    # Exit metrics
    exit1_roi_pct = db.Column(db.Float)
    exit2_roi_pct = db.Column(db.Float)
    exit3_roi_pct = db.Column(db.Float)
    total_roi_pct = db.Column(db.Float)
    max_roi_pct = db.Column(db.Float)
    
    # Outcome
    outcome_category = db.Column(db.String(20))  # WIN, LOSS, BREAKEVEN
    total_time_held_hours = db.Column(db.Float)
    
    # AI Learning (Dec 8, 2025)
    similarity_breakdown = db.Column(db.Text)  # JSON with detail_matrix
    conviction_breakdown = db.Column(db.Text)  # JSON with factors
```

#### `MonitoringSession` - Active Position Tracking
```python
class MonitoringSession(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    
    monitoring_session_id = db.Column(db.String(64), unique=True)
    token_address = db.Column(db.String(64))
    
    # Entry details
    entry_price = db.Column(db.Float)
    entry_market_cap = db.Column(db.Float)
    entry_timestamp = db.Column(db.DateTime)
    
    # State
    monitoring_active = db.Column(db.Boolean, default=True)
    tp_count = db.Column(db.Integer, default=0)
    
    # TP targets
    tp1_target = db.Column(db.Float)
    tp2_target = db.Column(db.Float)
    tp3_target = db.Column(db.Float)
    tp4_target = db.Column(db.Float)
    
    # ATH tracking
    all_time_high_roi = db.Column(db.Float)
    highest_roi_seen = db.Column(db.Float)
```

### Data Persistence Flow

```python
# In unified_sender.py
def _record_signal_to_database(token_data, signal_type, monitoring_session_id, super_ai_result):
    # Extract similarity breakdown
    raw_breakdown = super_ai_result.get('similarity_breakdown')
    if isinstance(raw_breakdown, dict):
        similarity_breakdown = json.dumps(raw_breakdown)
    
    # Extract conviction breakdown
    raw_conviction = super_ai_result.get('conviction_breakdown')
    if isinstance(raw_conviction, dict):
        conviction_breakdown = json.dumps(raw_conviction)
    
    signal_record = SignalHistory(
        token_address=token_address,
        similarity_breakdown=similarity_breakdown,
        conviction_breakdown=conviction_breakdown,
        pattern_match_count=pattern_match_count,
        historical_win_rate=historical_win_rate,
        # ... other fields
    )
    db.session.add(signal_record)
    db.session.commit()
```

---

## 9. Data Flow Diagrams

### Entry Signal Flow

```
Token Data
    ↓
SuperAIEngine.analyze_token()
    ├── _find_similar_patterns()
    │       ├── SimilarityScorer.find_similar_tokens()
    │       │       ├── calculate_similarity() [per historical token]
    │       │       │       ├── _calculate_market_similarity()
    │       │       │       ├── _calculate_technical_similarity()
    │       │       │       ├── _calculate_social_similarity()
    │       │       │       ├── _calculate_lifecycle_similarity()
    │       │       │       └── _calculate_security_similarity()
    │       │       └── aggregate detail_matrix + pattern_stats
    │       └── calculate win_rate from similar tokens
    ├── _analyze_chart_patterns()
    └── confidence calculation
    ↓
AdaptiveConvictionSystem.enhanced_conviction_scoring()
    ├── IntelligentDecisionMaker.make_dual_mode_decision()
    └── ML risk predictions
    ↓
Triple-Gate Decision
    ├── Confidence ≥65%?
    ├── Conviction ≥9?
    └── Pattern Gate Pass?
    ↓
Signal: BUY | LEARNING | REJECT
    ↓
_record_signal_to_database()
    ├── SignalHistory record
    └── similarity_breakdown (JSON)
```

### Exit Signal Flow

```
MonitoringSession (active)
    ↓
Price Check Loop (every 30s)
    ↓
Exit Decision Engine
    ├── Check TP targets
    ├── Check drawdown (-50% stop)
    ├── AI reversal detection
    └── Rug pull detection
    ↓
Exit Signal: TP_1 | TP_2 | TP_3 | TP_4 | SELL
    ↓
Record to ExitSignal table
    ↓
Update TokenPerformance
    ├── Calculate final ROI
    ├── Determine outcome_category
    └── Copy similarity_breakdown from entry
    ↓
BuySignalAILearning.record_buy_signal_outcome()
    ↓
Update conviction_adjustments
```

### Learning Feedback Loop

```
TokenPerformance (with outcome)
    ↓
SuperAIEngine._load_all_historical_data()
    ├── Query TokenPerformance with ROI data
    └── Query SignalHistory as fallback
    ↓
Historical tokens now include:
    - entry metrics
    - chart patterns
    - final_roi / max_roi
    - was_profitable flag
    ↓
SimilarityScorer.find_similar_tokens()
    ↓
New token compared against outcomes
    ↓
Win rate calculated from similar tokens
    ↓
Pattern Gate decision informed by historical performance
```

---

## 10. Potential Issues & Recommendations

### Issue 1: Similarity Breakdown Data Integrity

**Problem:** The `similarity_breakdown` is saved at entry time, but when copying to `TokenPerformance` at exit, the system uses fallback matching that could link to wrong entry signals.

```python
# Current fallback logic (risky)
if monitoring_session_id:
    entry_signal = query.filter(monitoring_session_id=monitoring_session_id).first()
else:
    # Fallback: time window matching only when exactly 1 entry signal exists
    entry_signal = query.filter(token_address=token_address, 
                                signal_type.in_(['BUY', 'LEARNING']),
                                time_window).first()
```

**Risk:** Multi-cycle tokens (same token signaled multiple times) could contaminate the learning data by linking wrong entry breakdowns to exit outcomes.

**Recommendation:** Always require `monitoring_session_id` for linking. If missing, leave breakdowns null rather than guessing.

---

### Issue 2: Pattern Stats Aggregation

**Problem:** The `pattern_stats` aggregation in `find_similar_tokens()` expects `candlestick` and `chart_formation` detail objects to have `new_pattern`/`new_formation` keys, but if data is missing, this could cause KeyErrors.

```python
# Current code (may fail)
pattern_name = details.get('technical', {}).get('candlestick', {}).get('new_pattern')
if pattern_name:
    # ... aggregate
```

**Risk:** Tokens with incomplete chart pattern data could break aggregation.

**Recommendation:** Add defensive checks:
```python
candlestick_details = details.get('technical', {}).get('candlestick', {})
if isinstance(candlestick_details, dict):
    pattern_name = candlestick_details.get('new_pattern') or candlestick_details.get('pattern')
```

---

### Issue 3: Security Key Name Changes

**Problem:** Security similarity keys were renamed (`lp_lock` → `lp_lock_status`, `cluster_risk` → `wallet_cluster_risk`), but downstream consumers may still expect old names.

**Affected Areas:**
- Analytics modules reading historical data
- Dashboard displays
- AI learning queries

**Recommendation:** Audit all consumers of `similarity_breakdown` JSON and update to new key names, or add backward-compatible aliases.

---

### Issue 4: Learning Mode Bypass May Reduce Data Quality

**Problem:** The "INSUFFICIENT DATA BYPASS" sends tokens as LEARNING even with very low confidence:

```python
if pattern_result['matched_count'] < 5:
    signal_type = "LEARNING"  # Bypass confidence check!
```

**Risk:** Very low-quality tokens (10-20% confidence) are collected as LEARNING signals, potentially polluting the pattern database with noise.

**Recommendation:** Add minimum confidence floor for LEARNING signals:
```python
if pattern_result['matched_count'] < 5 and final_confidence >= 35:
    signal_type = "LEARNING"
elif pattern_result['matched_count'] < 5 and final_confidence < 35:
    signal_type = "REJECT"  # Too low quality for data collection
```

---

### Issue 5: Conviction System Error Handling

**Problem:** If the conviction system fails, conviction is set to 0, which blocks BUY signals but allows LEARNING signals to proceed without conviction data:

```python
except Exception as e:
    conviction_failed = True
    conviction_score = 0
    # Token proceeds as LEARNING without conviction_breakdown
```

**Risk:** LEARNING signals without conviction breakdowns create incomplete records for AI learning.

**Recommendation:** Ensure `conviction_breakdown` is always populated with at least an error state:
```python
conviction_breakdown = {'error': str(e), 'base_conviction': 0}
```

---

### Issue 6: Win Rate Calculation from Mixed Data Sources

**Problem:** Historical data is loaded from multiple sources with different data quality:

```python
# PRIMARY: token_performance (has ROI data)
# SECONDARY: signal_history (may lack ROI data)
```

Win rate calculation assumes all historical tokens have outcome data, but signal_history records may have `final_roi = 0` or `None`.

**Risk:** Win rate could be artificially lowered by including incomplete records.

**Recommendation:** Filter historical data to only include records with definitive outcomes:
```python
historical_tokens = [t for t in all_tokens if t.get('final_roi') is not None and t.get('final_roi') != 0]
```

---

### Issue 7: Partial Credit Scoring Inflation

**Problem:** When data is missing, the system gives "partial credit" which could inflate similarity scores:

```python
# If no chart pattern data - give partial credit
score += 4
details['candlestick'] = {'match': 'no_data', 'score': 4}
```

**Risk:** Tokens with less data appear MORE similar than they actually are.

**Recommendation:** Track "data completeness" separately and apply penalty for missing data rather than giving credit:
```python
if not new_pattern or not hist_pattern:
    score += 0  # No credit for missing data
    data_completeness_penalty = 2  # Track separately
```

---

### Issue 8: No Decay Factor for Historical Patterns

**Problem:** Historical patterns from 30 days ago are weighted equally to patterns from yesterday. Market conditions change rapidly.

**Recommendation:** Add recency weighting:
```python
days_ago = (now - historical_token['timestamp']).days
recency_weight = max(0.5, 1.0 - (days_ago * 0.02))  # 2% decay per day, min 50%
adjusted_score = similarity_score * recency_weight
```

---

### Issue 9: Category Match Threshold May Be Too Low

**Problem:** A "category match" requires only 50% of category weight:

```python
CATEGORY_MATCH_THRESHOLD = 0.5  # 50% of category weight = category match
# Example: Technical (30%) needs only 15 points to "match"
```

**Risk:** Weak matches within a category count as full category matches.

**Recommendation:** Consider raising threshold to 60% or adding weighted category matching.

---

### Issue 10: Missing Validation in Sub-Factor Aggregation

**Problem:** Sub-factor aggregation doesn't validate that all 21 sub-factors are actually present in the detail_matrix:

```python
subfactor_keys = {...}  # 21 keys defined
# But no validation that all 21 were actually calculated
```

**Recommendation:** Add validation:
```python
expected_subfactors = 21
actual_subfactors = sum(len(v) for v in detail_matrix.values())
if actual_subfactors < expected_subfactors:
    logger.warning(f"Only {actual_subfactors}/21 sub-factors populated")
```

---

## Appendix: Code References

### File Locations
| Component | File |
|-----------|------|
| Similarity Scoring | `similarity_scorer.py` |
| AI Engine | `super_ai_engine.py` |
| Conviction System | `adaptive_conviction_system.py` |
| AI Learning | `buy_signal_ai_learning.py` |
| Signal Persistence | `unified_sender.py` |
| Database Models | `models.py` |
| Security Gate | `pumpfun_security_gate.py` |
| Exit Decisions | `ai_exit_decision_engine.py` |
| Chart Analysis | `chart_analyzer.py` |

### Key Functions
| Function | Location | Purpose |
|----------|----------|---------|
| `analyze_token()` | super_ai_engine.py | Main AI analysis |
| `calculate_similarity()` | similarity_scorer.py | Token comparison |
| `find_similar_tokens()` | similarity_scorer.py | Pattern matching |
| `enhanced_conviction_scoring()` | adaptive_conviction_system.py | ML conviction |
| `record_buy_signal_outcome()` | buy_signal_ai_learning.py | Outcome learning |
| `_record_signal_to_database()` | unified_sender.py | Signal persistence |

---

**End of Technical Report**

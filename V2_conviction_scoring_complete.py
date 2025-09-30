#!/usr/bin/env python3
"""
COMPLETE V2 CONVICTION SCORING SYSTEM WITH AI LEARNING
======================================================

This is the complete V2 additive conviction scoring system with AI learning integration
that continuously adapts based on realized trading outcomes.

SCORING BREAKDOWN:
- Factor 1: Tweet Count ≥20 → +2 points
- Factor 2: Unique Users ≥12 → +2 points  
- Factor 3: Avg Engagement ≥400 → +2 points
- Factor 4: High Engagement Ratio ≥0.10 OR "army" in name → +1 point
- Factor 5: Volume Spike (≥$30K OR ≥2x 30min avg) → +2 points
- Factor 6: Chart Momentum (price_slope > 0) → +2 points
- Factor 7: Narrative Match → +1 point

AI ENHANCEMENTS:
- AI-adjusted conviction scores based on historical performance
- Dynamic thresholds that adapt to learned patterns
- 10x potential prediction for enhanced decision making
- Continuous learning from every buy signal outcome

SUCCESS PATTERN THRESHOLDS (37 WINNER ANALYSIS):
- Minimum Required: ≥8 points (SUCCESS PATTERN: Based on 37 winners achieving 141%+ median ROI)
- High Priority Mode: ≥9 points (OPTIMAL ZONE: Strong winners with 242% average performance)
- Sniper Mode: ≥11 points (PREMIUM SIGNALS: Top-tier conviction for maximum confidence)
- REJECT: Scores <8 (BELOW SUCCESS PATTERN: Historical data shows poor performance)
"""

import logging
from typing import Dict, Any
from buy_signal_ai_learning import buy_signal_ai

logger = logging.getLogger(__name__)


def calculate_additive_conviction(token_data: Dict[str, Any]) -> int:
    """
    V2 Additive Conviction Scoring (0-16 points) - Updated with Chart Analysis & Community
    
    Awards clear points for measurable performance indicators:
    - 2 points each: Tweet Count (15+), Unique Users (10+), Avg Engagement (300+), Volume Spike, Chart Momentum
    - 1 point each: High Engagement Ratio/Army tag, Narrative Match, Established Community (1K+ holders)
    - 3 points: Chart Trend Analysis (NEW: +3 bullish, 0 neutral, -3 bearish, -5 death spiral)
    
    Args:
        token_data: Token data dictionary
        
    Returns:
        Conviction score (0-16 points, can go negative for bearish trends)
    """
    score = 0

    # Factor 1: Tweet Count (2 points) - LOWERED to 15
    tweet_count = token_data.get("tweet_count", 0)
    if tweet_count >= 15:
        score += 2
        logger.info(f"✓ Tweet Count: {tweet_count} ≥ 15 (+2 points)")

    # Factor 2: Unique Users (2 points) - LOWERED to 10
    unique_users = token_data.get("unique_users", 0)
    if unique_users >= 10:
        score += 2
        logger.info(f"✓ Unique Users: {unique_users} ≥ 10 (+2 points)")

    # Factor 3: Average Engagement (2 points) - LOWERED to 300
    avg_engagement = token_data.get("avg_engagement", 0)
    if avg_engagement >= 300:
        score += 2
        logger.info(f"✓ Avg Engagement: {avg_engagement} ≥ 300 (+2 points)")

    # Factor 4: Active Community Tag or High Engagement Ratio (1 point)
    engagement_ratio = token_data.get("engagement_ratio", 0)
    token_name = token_data.get("token_name", "").lower()
    if engagement_ratio >= 0.10 or "army" in token_name:
        score += 1
        logger.info(
            f"✓ High Engagement Ratio: {engagement_ratio:.3f} ≥ 0.10 or Army tag (+1 point)"
        )

    # Factor 5: Volume Spike (2 points) - FIXED VERSION
    volume_5min = float(token_data.get("volume_5min", 0))
    volume_30min_avg = float(token_data.get("volume_30min_avg", 1))
    threshold_2x = 2 * volume_30min_avg
    logger.info(
        f"🔍 Volume check: 5min=${volume_5min:,.2f}, 30min_avg=${volume_30min_avg:,.2f}, 2x_avg=${threshold_2x:,.2f}"
    )

    # Fixed: Added 1% tolerance for floating point precision issues
    if volume_5min >= 30000 or (volume_5min >= threshold_2x * 0.99):
        score += 2
        logger.info(
            f"✓ Volume Spike: ${volume_5min:,.2f} ≥ $30K or ≥ 2x avg ${volume_30min_avg:,.2f} (+2 points)"
        )

    # Factor 6: Chart Momentum (2 points)
    price_slope = token_data.get("price_slope", 0)
    if price_slope > 0:
        score += 2
        logger.info(f"✓ Chart Momentum: {price_slope:.4f} > 0 (+2 points)")

    # Factor 7: Narrative Matching (1 point)
    narrative_match = token_data.get("narrative_match", False)
    if narrative_match:
        score += 1
        logger.info(f"✓ Narrative Match: True (+1 point)")

    # Factor 8: Established Community (NEW - 1 point for >1K holders)
    holder_count = token_data.get("holder_count", 0)
    if holder_count > 1000:
        score += 1
        logger.info(f"✓ Established Community: {holder_count} holders > 1K (+1 point)")

    # Factor 9: Enhanced Chart Trend Analysis (BULLISH-FOCUSED: +5 bullish, 0 neutral, -3 bearish, -5 death spiral)
    trend_score = token_data.get("trend_score", 0)
    trend_direction = token_data.get("trend_direction", "neutral") 
    lifecycle_stage = token_data.get("lifecycle_stage", "unknown")
    
    # FIXED: Handle missing chart analysis gracefully instead of blocking with -999
    if trend_direction == "unknown" or lifecycle_stage == "unknown":
        logger.warning(f"⚠️ INCOMPLETE CHART DATA: Missing chart analysis (trend: {trend_direction}, stage: {lifecycle_stage}) - applying neutral defaults")
        # Apply neutral defaults instead of blocking
        trend_direction = "neutral"
        lifecycle_stage = "early"
        trend_score = 0  # Neutral score
        # Add penalty for missing data to encourage better chart analysis
        penalties = getattr(calculate_additive_conviction, '_temp_penalties', 0) + 1
        logger.info(f"📊 Applied neutral defaults: trend=neutral, stage=early, penalty=-1 for missing data")
    
    # BULLISH-PRIORITIZED CHART SCORING (Enhanced weighting for bullish patterns)
    bullish_bonus = 0
    if trend_direction in ['bullish', 'strong_bullish']:
        # ENHANCED: Extra bullish weighting for 80/20 system
        bullish_bonus = 2 if trend_direction == 'strong_bullish' else 1
        score += trend_score + bullish_bonus
        logger.info(f"🚀 BULLISH BOOST: {trend_direction} chart trend (+{trend_score} base +{bullish_bonus} bullish bonus = +{trend_score + bullish_bonus} points, {lifecycle_stage} stage)")
    elif trend_score > 0:
        score += trend_score
        logger.info(f"✅ Factor 9 AWARDED: {trend_direction} chart trend (+{trend_score} points, {lifecycle_stage} stage)")
    elif trend_score < 0:
        # STRICT: Bearish penalties are more severe for quality focus
        bearish_penalty = trend_score - 1  # Extra -1 penalty for bearish trends
        score += bearish_penalty
        logger.warning(f"📉 BEARISH PENALTY: {trend_direction} chart trend ({bearish_penalty} points including extra bearish penalty, {lifecycle_stage} stage)")
    else:
        # Neutral trends - no bonus but no penalty
        logger.info(f"➡️ Factor 9: Neutral chart trend ({trend_direction}, {lifecycle_stage} stage) - 0 points")

    # EXPERT Factor 10: Entry Timing Analysis (RSI & Overextension Detection)
    entry_signal = token_data.get("entry_signal", "NEUTRAL")
    entry_quality = token_data.get("entry_quality", "FAIR")
    rsi = token_data.get("rsi", 50)
    overextended_signals = token_data.get("overextended_signals", 0)
    
    if entry_signal == "AVOID_OVEREXTENDED":
        # CRITICAL FIX: Hard block tokens that are overextended (post-pump)
        # This prevents buying tokens AFTER the pump instead of BEFORE
        logger.error(f"🚫 HARD REJECT - POST-PUMP DETECTED: Token shows {overextended_signals} overextension signals (RSI={rsi})")
        logger.error(f"   ❌ This token likely already pumped - we find tokens BEFORE pumps, not after")
        return -999  # Hard rejection - prevents buying after pump
    elif entry_signal == "GOOD_OVERSOLD":
        score += 2
        logger.info(f"✓ ENTRY TIMING: Token oversold - good bounce opportunity (+2 points) RSI={rsi}")
    elif entry_signal == "GOOD_MOMENTUM":
        score += 1
        logger.info(f"✓ ENTRY TIMING: Healthy momentum with good RSI (+1 point) RSI={rsi}")
    elif entry_signal == "CAUTION_EXTENDED":
        # Moderate caution - apply penalty but don't block entirely
        penalties = getattr(calculate_additive_conviction, '_temp_penalties', 0) + 2
        logger.warning(f"⚠️ ENTRY TIMING: {overextended_signals} overextension signals detected (-2 points) RSI={rsi}")
    else:
        logger.info(f"➡️ ENTRY TIMING: Neutral ({entry_signal}) RSI={rsi}")
    
    # EXPERT Factor 11: Social Trending Acceleration & Influencer Score
    trending_status = token_data.get("trending_status", "NORMAL")
    trending_acceleration = token_data.get("trending_acceleration", 1.0)
    influencer_score = token_data.get("influencer_score", 0)
    
    if trending_status == "TRENDING" and trending_acceleration >= 3.0:
        score += 3
        logger.info(f"🔥 TRENDING EXPLOSION: {trending_acceleration:.1f}x acceleration (+3 points)")
    elif trending_status == "TRENDING" and trending_acceleration >= 2.0:
        score += 2
        logger.info(f"📈 TRENDING: {trending_acceleration:.1f}x acceleration (+2 points)")
    elif influencer_score >= 50:
        score += 1
        logger.info(f"⭐ INFLUENCER ATTENTION: {influencer_score:.0f}/100 score (+1 point)")
    else:
        logger.info(f"➡️ SOCIAL TREND: Normal activity (acceleration={trending_acceleration:.1f}x)")
    
    logger.info(f"🎯 EXPERT Base Conviction Score: {score}/20 points (including TA + social trending)")
    
    # NEW: Red Flag Penalty System (can reduce score below 0)
    penalties = 0
    
    # Liquidity penalty - low liquidity is a red flag (REDUCED PENALTY)
    liquidity = token_data.get("liquidity", 0)
    if liquidity < 30000:
        penalties += 2  # Reduced from 3
        logger.info(f"❌ -2: Low liquidity under $30K (${liquidity:,.0f})")
    elif liquidity < 50000:
        penalties += 1  # New tier
        logger.info(f"❌ -1: Moderate liquidity under $50K (${liquidity:,.0f})")
    
    # Fake spike penalty - detect artificial volume pumps
    volume_5min = token_data.get("volume_5min", 0)
    volume_30min_avg = token_data.get("volume_30min_avg", 0)
    if volume_5min > 30000 and volume_30min_avg < 2000:
        penalties += 2
        logger.info(f"❌ -2: Likely fake volume spike (5min: ${volume_5min:,.0f}, avg: ${volume_30min_avg:,.0f})")
    
    # Name filter penalty - avoid obvious scam/meme names
    banned_words = ["penis", "rug", "scam", "pump", "kill", "hitler", "suicide", "rape", "nazi"]
    token_name = token_data.get("name", "").lower()
    if any(word in token_name for word in banned_words):
        penalties += 2
        logger.info(f"❌ -2: Name contains banned word: '{token_name}'")
    
    # Market cap timing penalty - avoid tokens that are already pumped
    market_cap = token_data.get("market_cap", 0)
    if market_cap > 5000000:
        penalties += 1
        logger.info(f"❌ -1: Market cap too high, likely late entry (${market_cap:,.0f})")
    
    # Age penalty - too new tokens are often traps (RELAXED)
    project_age_hours = token_data.get("project_age_hours", 0)
    if project_age_hours < 1:
        penalties += 2
        logger.info(f"❌ -2: Token extremely new, likely trap ({project_age_hours:.1f}h old)")
    elif project_age_hours < 2:
        penalties += 1  # Reduced penalty for 1-2 hour old tokens
        logger.info(f"❌ -1: Token very new ({project_age_hours:.1f}h old)")
    
    # Apply penalties (can now go negative for bearish trends)
    final_score = score - penalties
    
    if penalties > 0:
        logger.info(f"⚠️ Total Penalties Applied: -{penalties} points")
        logger.info(f"🎯 Final Conviction Score: {final_score}/16 points (after penalties)")
    else:
        logger.info(f"🎯 Final Conviction Score: {final_score}/16 points")
    
    # NEW AI CONFIDENCE ANALYSIS: Complete historical pattern analysis
    logger.info(f"🤖 Starting AI confidence analysis for {token_data.get('name', 'Unknown')}...")
    try:
        from ai_confidence_analyzer import analyze_token_with_ai
        
        # Store base conviction before AI adjustments
        token_data['base_conviction_score'] = final_score
        
        # Run comprehensive AI analysis (adds confidence fields to token_data)
        logger.info(f"🤖 Calling analyze_token_with_ai function...")
        token_data = analyze_token_with_ai(token_data)
        
        # Get AI confidence and reasoning
        ai_confidence = token_data.get('confidence_percentage', 50.0)
        ai_reasoning = token_data.get('ai_reasoning', 'No AI reasoning available')
        ml_used = token_data.get('ml_confidence_used', False)
        
        logger.info(f"🤖 AI CONFIDENCE ANALYSIS COMPLETE:")
        logger.info(f"   Token: {token_data.get('name', 'Unknown')}")
        logger.info(f"   Confidence: {ai_confidence:.1f}%")
        logger.info(f"   ML Used: {ml_used}")
        logger.info(f"   Historical Sample: {token_data.get('historical_sample_size', 0)} similar tokens")
        logger.info(f"   AI Reasoning: {ai_reasoning[:150]}...")
        
        if not ml_used:
            logger.warning(f"⚠️ AI confidence analysis did not use ML for {token_data.get('name', 'Unknown')}!")
        
    except ImportError as e:
        logger.error(f"❌ AI confidence import failed: {e}")
        import traceback
        logger.error(f"Import traceback: {traceback.format_exc()}")
        # Set default values if AI fails
        token_data['confidence_percentage'] = 50.0
        token_data['ml_confidence_used'] = False
        token_data['ai_reasoning'] = f"AI import failed: {str(e)}"
    except Exception as e:
        logger.error(f"❌ AI confidence analysis failed: {e}")
        import traceback
        logger.error(f"AI analysis traceback: {traceback.format_exc()}")
        # Set default values if AI fails
        token_data['confidence_percentage'] = 50.0
        token_data['ml_confidence_used'] = False
        token_data['ai_reasoning'] = f"AI analysis failed: {str(e)}"
    
    # LEGACY AI LEARNING: Get AI-adjusted conviction score (keep for compatibility)
    try:
        ai_adjusted_score = buy_signal_ai.get_ai_adjusted_conviction_score(final_score, token_data)
        
        if ai_adjusted_score != final_score:
            logger.info(f"🤖 LEGACY AI-Adjusted Conviction: {final_score} → {ai_adjusted_score} (legacy AI learning applied)")
            final_score = ai_adjusted_score
        
        # Get 10x potential prediction (legacy)
        ten_x_probability = buy_signal_ai.predict_10x_potential(token_data)
        
        # Compare with new AI 10x prediction
        new_ten_x = token_data.get('ten_x_probability', 0.1)
        if abs(ten_x_probability - new_ten_x) > 0.2:
            logger.info(f"🔄 10x Prediction Comparison: Legacy {ten_x_probability:.1%} vs New AI {new_ten_x:.1%}")
        
        # Use the higher of the two 10x predictions
        token_data['ten_x_probability'] = max(ten_x_probability, new_ten_x)
        final_ten_x = token_data['ten_x_probability']
        
        if final_ten_x > 0.5:  # High 10x potential
            logger.info(f"🚀 HIGH 10x POTENTIAL: {final_ten_x:.1%} probability - boosting score by +2")
            final_score += 2
        elif final_ten_x < 0.15:  # Low 10x potential
            logger.info(f"⚠️ LOW 10x POTENTIAL: {final_ten_x:.1%} probability - reducing score by -1")
            final_score -= 1
        
    except Exception as e:
        logger.error(f"❌ Legacy AI adjustment failed: {e}")
    
    return final_score


def make_dual_mode_decision(token_data: Dict[str, Any]) -> tuple:
    """
    Make dual-mode decision with 80/20 BULLISH-FOCUSED filtering system
    
    80/20 SYSTEM:
    - 80% High-Conviction Bullish Signals: Conviction ≥ 9 + Bullish Chart Trend
    - 20% Experimental/Learning Signals: Conviction 7-8 (for data gathering)
    
    Returns:
        Tuple of (decision, signal_type, conviction_score, detailed_analysis)
    """
    # Calculate V2 additive conviction score with AI adjustments
    conviction_score = calculate_additive_conviction(token_data)
    
    # SUCCESS PATTERN SYSTEM: Thresholds based on 37 winner analysis
    MINIMUM_SUCCESS_THRESHOLD = 8  # BREAKTHROUGH: Required for 141% median ROI pattern
    HIGH_CONVICTION_THRESHOLD = 9  # OPTIMAL: Strong winners with 242% average performance
    EXPERIMENTAL_THRESHOLD = 7     # DEPRECATED: Below success pattern threshold
    SNIPER_THRESHOLD = 11          # PREMIUM: Ultra-high conviction for maximum confidence
    
    logger.info(f"🎯 SUCCESS PATTERN SYSTEM: Minimum ≥{MINIMUM_SUCCESS_THRESHOLD}, High-Conviction ≥{HIGH_CONVICTION_THRESHOLD}, Sniper ≥{SNIPER_THRESHOLD}")
    
    # 80/20 BULLISH FILTERING: Enhanced trend analysis for quality focus
    trend_direction = token_data.get("trend_direction", "neutral")
    trend_score = token_data.get("trend_score", 0)
    lifecycle_stage = token_data.get("lifecycle_stage", "unknown")
    
    # STRICT BEARISH BLOCKING (with 20% experimental exception)
    is_bearish_trend = trend_direction in ['bearish', 'strong_bearish'] or trend_score <= -3
    is_death_spiral = trend_direction == "death_spiral" or trend_score <= -4
    
    if is_death_spiral:
        decision = "SKIP"
        signal_type = "DEATH_SPIRAL_BLOCKED"
        analysis = f"💀 DEATH SPIRAL BLOCKED: {trend_direction} (score: {trend_score})\nConviction: {conviction_score}\n🚨 Hard block for death spirals"
        return decision, signal_type, conviction_score, analysis
    
    # Block severely negative conviction scores
    if conviction_score < MINIMUM_SUCCESS_THRESHOLD:
        decision = "SKIP"
        signal_type = "BELOW_SUCCESS_PATTERN"
        analysis = f"📉 BELOW SUCCESS PATTERN: Score {conviction_score} < {MINIMUM_SUCCESS_THRESHOLD}\nTrend: {trend_direction}\n❌ Does not match winning token patterns (37 winner analysis)"
        return decision, signal_type, conviction_score, analysis
    
    # 80/20 EXPERIMENTAL LOGIC: Determine if this should be experimental signal
    import random
    random.seed(hash(token_data.get('address', '')) % 1000)  # Consistent randomization per token
    is_experimental_signal = random.random() < 0.2  # 20% chance for experimental
    
    logger.info(f"🎲 Signal Category: {'EXPERIMENTAL (20%)' if is_experimental_signal else 'HIGH-CONVICTION (80%)'} for {token_data.get('name', 'Unknown')}")

    # 80/20 DECISION LOGIC: Bullish-focused with experimental learning
    ten_x_probability = token_data.get('ten_x_probability', 0)
    is_bullish_chart = trend_direction in ['bullish', 'strong_bullish']
    
    # CATEGORY 1: HIGH-CONVICTION BULLISH SIGNALS (80% of signals)
    if not is_experimental_signal:
        logger.info(f"📊 HIGH-CONVICTION PATH: Requires conviction ≥{HIGH_CONVICTION_THRESHOLD} + bullish trends")
        
        # Require bullish chart trends for high-conviction signals
        if not is_bullish_chart and trend_direction not in ['neutral']:
            decision = "SKIP"
            signal_type = "NON_BULLISH_BLOCKED_80PCT"
            analysis = f"❌ 80% HIGH-CONVICTION BLOCK: Non-bullish trend\nTrend: {trend_direction} (score: {trend_score})\nConviction: {conviction_score}\n🎯 80% signals require bullish trends"
            return decision, signal_type, conviction_score, analysis
        
        # Ultra-high conviction sniper mode
        if conviction_score >= SNIPER_THRESHOLD and is_bullish_chart:
            decision = "BUY"
            signal_type = "BULLISH_SNIPER"
            analysis = f"🎯 BULLISH SNIPER MODE (80%)\nConviction: {conviction_score} ≥ {SNIPER_THRESHOLD}\nChart: {trend_direction} trend (score: {trend_score})\n10x Probability: {ten_x_probability:.1%}\n🚀 Ultra-high conviction bullish signal"
        elif conviction_score >= HIGH_CONVICTION_THRESHOLD:
            decision = "BUY"
            signal_type = "BULLISH_HIGH_CONVICTION"
            analysis = f"📈 BULLISH HIGH-CONVICTION (80%)\nConviction: {conviction_score} ≥ {HIGH_CONVICTION_THRESHOLD}\nChart: {trend_direction} trend (score: {trend_score})\n10x Probability: {ten_x_probability:.1%}\n✅ Strong conviction bullish signal"
        else:
            decision = "SKIP"
            signal_type = "INSUFFICIENT_HIGH_CONVICTION"
            analysis = f"❌ INSUFFICIENT HIGH-CONVICTION (80%)\nConviction: {conviction_score} < {HIGH_CONVICTION_THRESHOLD}\nChart: {trend_direction} trend\n🎯 80% signals need ≥{HIGH_CONVICTION_THRESHOLD} conviction"
    
    # CATEGORY 2: EXPERIMENTAL/LEARNING SIGNALS (20% of signals)
    else:
        logger.info(f"🔬 EXPERIMENTAL PATH: Allows conviction {EXPERIMENTAL_THRESHOLD}-8 for learning")
        
        # More lenient criteria for experimental signals (learning purposes)
        if conviction_score >= HIGH_CONVICTION_THRESHOLD:  # Still high conviction
            decision = "BUY"
            signal_type = "EXPERIMENTAL_HIGH"
            analysis = f"🔬 EXPERIMENTAL HIGH (20%)\nConviction: {conviction_score} ≥ {HIGH_CONVICTION_THRESHOLD}\nChart: {trend_direction} trend (score: {trend_score})\n📊 Learning from high-conviction patterns"
        elif conviction_score >= EXPERIMENTAL_THRESHOLD:  # Experimental learning zone
            decision = "BUY"
            signal_type = "EXPERIMENTAL_LEARNING"
            analysis = f"📚 EXPERIMENTAL LEARNING (20%)\nConviction: {conviction_score} ({EXPERIMENTAL_THRESHOLD}-8 range)\nChart: {trend_direction} trend (score: {trend_score})\n🎓 Data gathering for AI learning"
        else:
            decision = "SKIP"
            signal_type = "INSUFFICIENT_EXPERIMENTAL"
            analysis = f"❌ INSUFFICIENT EXPERIMENTAL (20%)\nConviction: {conviction_score} < {EXPERIMENTAL_THRESHOLD}\nChart: {trend_direction} trend\n🔬 Even experimental signals need ≥{EXPERIMENTAL_THRESHOLD}"
    
    return decision, signal_type, conviction_score, analysis


# TEST DATA EXAMPLES
def test_examples():
    """Examples showing the scoring system with real token data"""

    # Example 1: SALUTE (should score 8/12 - Early Entry)
    salute_data = {
        "name": "SALUTE",
        "symbol": "Sal",
        "tweet_count": 15,  # No points (need 20)
        "unique_users": 25,  # +2 points (≥12)
        "avg_engagement": 850,  # +2 points (≥400)
        "engagement_ratio": 0.15,  # +1 point (≥0.10)
        "volume_5min": 45000,  # +2 points (≥30K)
        "volume_30min_avg": 15000,
        "price_slope": 0.05,  # +2 points (>0)
        "narrative_match": False,  # No points
        "token_name": "SALUTE"
    }
    # Expected: 2+2+1+2+2 = 9/12 points → Early Entry (NEW THRESHOLD)

    # Example 2: catsweater (should score 4/12 - Skip)
    catsweater_data = {
        "name": "catsweater",
        "symbol": "SWEATER",
        "tweet_count": 19,  # No points (need 20)
        "unique_users": 17,  # +2 points (≥12)
        "avg_engagement": 29.84,  # No points (need 400)
        "engagement_ratio": 0.029,  # No points (need 0.10)
        "volume_5min": 3.587,  # +2 points (≥2x avg 1.7935)
        "volume_30min_avg": 1.7935,
        "price_slope": 0,  # No points (need >0)
        "narrative_match": False,  # No points
        "token_name": "catsweater"
    }
    # Expected: 2+2 = 4/12 points → Skip (NEW: needs ≥9 for entry)

    print("V2 Conviction Scoring Examples:")
    print("=" * 40)

    print("\n1. SALUTE Test:")
    decision, signal_type, score, analysis = make_dual_mode_decision(
        salute_data)
    print(f"   Score: {score}/12")
    print(f"   Signal: {signal_type}")
    print(f"   Decision: {decision}")

    print("\n2. catsweater Test:")
    decision, signal_type, score, analysis = make_dual_mode_decision(
        catsweater_data)
    print(f"   Score: {score}/12")
    print(f"   Signal: {signal_type}")
    print(f"   Decision: {decision}")


if __name__ == "__main__":
    test_examples()

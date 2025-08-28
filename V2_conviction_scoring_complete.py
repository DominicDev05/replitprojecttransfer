#!/usr/bin/env python3
"""
COMPLETE V2 CONVICTION SCORING SYSTEM
=====================================

This is the complete V2 additive conviction scoring system that awards clear points
for measurable performance indicators. Total possible score: 12 points.

SCORING BREAKDOWN:
- Factor 1: Tweet Count ≥20 → +2 points
- Factor 2: Unique Users ≥12 → +2 points  
- Factor 3: Avg Engagement ≥400 → +2 points
- Factor 4: High Engagement Ratio ≥0.10 OR "army" in name → +1 point
- Factor 5: Volume Spike (≥$30K OR ≥2x 30min avg) → +2 points
- Factor 6: Chart Momentum (price_slope > 0) → +2 points
- Factor 7: Narrative Match → +1 point

SIGNAL THRESHOLDS:
- Early Entry Mode: ≥6 points
- Sniper Mode: ≥10 points

RECENT FIXES:
- Fixed volume spike floating point precision issue
- Added 1% tolerance for volume comparisons
- Corrected display formatting (shows X/12 instead of X/100)
"""

import logging
from typing import Dict, Any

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

    # Factor 9: Chart Trend Analysis (up to 3 points, can be negative)
    trend_score = token_data.get("trend_score", 0)
    trend_direction = token_data.get("trend_direction", "neutral")
    lifecycle_stage = token_data.get("lifecycle_stage", "unknown")
    
    if trend_score != 0:
        score += trend_score
        if trend_score > 0:
            logger.info(f"✅ Factor 8 AWARDED: {trend_direction} chart trend (+{trend_score} points, {lifecycle_stage} stage)")
        else:
            logger.warning(f"⚠️ Factor 8 PENALTY: {trend_direction} chart trend ({trend_score} points, {lifecycle_stage} stage)")
    else:
        logger.info(f"➡️ Factor 8: Neutral chart trend ({trend_direction}, {lifecycle_stage} stage)")

    logger.info(f"🎯 Base Conviction Score: {score}/15 points (including chart analysis)")
    
    # NEW: Red Flag Penalty System (can reduce score below 0)
    penalties = 0
    
    # Liquidity penalty - low liquidity is a major red flag
    liquidity = token_data.get("liquidity", 0)
    if liquidity < 50000:
        penalties += 3
        logger.info(f"❌ -3: Low liquidity under $50K (${liquidity:,.0f})")
    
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
    
    # Age penalty - too new tokens are often traps
    project_age_hours = token_data.get("project_age_hours", 0)
    if project_age_hours < 2:
        penalties += 2
        logger.info(f"❌ -2: Token too new, likely trap ({project_age_hours:.1f}h old)")
    
    # Apply penalties (can now go negative for bearish trends)
    final_score = score - penalties
    
    if penalties > 0:
        logger.info(f"⚠️ Total Penalties Applied: -{penalties} points")
        logger.info(f"🎯 Final Conviction Score: {final_score}/15 points (after penalties)")
    else:
        logger.info(f"🎯 Final Conviction Score: {final_score}/15 points")
    
    return final_score


def make_dual_mode_decision(token_data: Dict[str, Any]) -> tuple:
    """
    Make dual-mode decision based on V2 conviction scoring with chart analysis
    
    Returns:
        Tuple of (decision, signal_type, conviction_score, detailed_analysis)
    """
    # Calculate V2 additive conviction score (0-15 points with chart analysis)
    conviction_score = calculate_additive_conviction(token_data)
    
    # Check for death spiral or extreme bearish patterns first
    trend_direction = token_data.get("trend_direction", "neutral")
    trend_score = token_data.get("trend_score", 0)
    
    # Hard block for death spirals regardless of social metrics
    if trend_direction == "death_spiral" or trend_score <= -4:
        decision = "SKIP"
        signal_type = "DEATH_SPIRAL_BLOCKED"
        analysis = f"🚨 BLOCKED: Death spiral pattern detected\nTrend: {trend_direction} (score: {trend_score})\nConviction: {conviction_score}/15\nChart analysis prevents signal"
        return decision, signal_type, conviction_score, analysis
    
    # Block negative conviction scores (bearish trends override social signals)
    if conviction_score < 0:
        decision = "SKIP"
        signal_type = "BEARISH_BLOCKED"
        analysis = f"📉 BLOCKED: Bearish trend detected\nScore: {conviction_score}/15 (negative)\nTrend: {trend_direction}\nChart analysis prevents signal"
        return decision, signal_type, conviction_score, analysis

    # Updated thresholds for 16-point scale with chart analysis
    # SNIPER: 12/16 (75%) - Ultra-high conviction with bullish chart  
    # EARLY_ENTRY: 9/16 (56%) - Strong conviction with neutral+ chart
    if conviction_score >= 12:
        decision = "BUY"
        signal_type = "SNIPER"
        analysis = f"🎯 Sniper Mode Triggered\nScore: {conviction_score}/16 points\nChart: {trend_direction} trend\nUltra-high conviction with strong chart confirmation"
    elif conviction_score >= 9:
        decision = "BUY"
        signal_type = "EARLY_ENTRY"
        analysis = f"⚡ Early Entry Mode\nScore: {conviction_score}/16 points\nChart: {trend_direction} trend\nStrong conviction with chart support"
    else:
        decision = "SKIP"
        signal_type = "INSUFFICIENT_CONVICTION"
        analysis = f"❌ Insufficient Conviction\nScore: {conviction_score}/16 points\nChart: {trend_direction} trend\nNeed ≥9 for early entry, ≥12 for sniper"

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

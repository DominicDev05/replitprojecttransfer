#!/usr/bin/env python3
"""
Dynamic Signal Generator

Generates personalized market cap targets and signal analysis text
based on actual token characteristics, eliminating templates.
"""

import logging
from typing import Dict, Any, Tuple, List

logger = logging.getLogger("dynamic_signal_generator")

class DynamicSignalGenerator:
    """Generates dynamic, personalized trading signals"""
    
    def __init__(self):
        self.logger = logging.getLogger("dynamic_signal_generator")
    
    def calculate_dynamic_targets(self, token_data: Dict[str, Any]) -> Tuple[float, float, str]:
        """
        Calculate dynamic market cap targets based on token characteristics
        
        Args:
            token_data: Token data dictionary
            
        Returns:
            Tuple of (min_multiplier, max_multiplier, reasoning)
        """
        market_cap = float(token_data.get('market_cap', 0))
        liquidity = float(token_data.get('liquidity', 0))
        social_score = float(token_data.get('social_score', 0))
        age_hours = float(token_data.get('age_hours', 24))
        volume_5min = float(token_data.get('volume_5min', 0))
        risk_level = int(float(token_data.get('risk_level', 3)))
        
        # Base multipliers start conservatively
        min_mult = 2.0
        max_mult = 4.0
        reasons = []
        
        # === LIQUIDITY-BASED ADJUSTMENTS ===
        liquidity_ratio = liquidity / market_cap if market_cap > 0 else 0
        
        if liquidity_ratio >= 0.8:  # Very high liquidity
            min_mult += 1.5
            max_mult += 3.0
            reasons.append(f"Excellent liquidity depth ({liquidity_ratio:.1%} ratio)")
        elif liquidity_ratio >= 0.5:  # Good liquidity
            min_mult += 1.0
            max_mult += 2.0
            reasons.append(f"Strong liquidity backing ({liquidity_ratio:.1%} ratio)")
        elif liquidity_ratio >= 0.3:  # Decent liquidity
            min_mult += 0.5
            max_mult += 1.0
            reasons.append(f"Adequate liquidity support ({liquidity_ratio:.1%} ratio)")
        elif liquidity_ratio < 0.2:  # Low liquidity - reduce targets
            min_mult -= 0.5
            max_mult -= 1.0
            reasons.append(f"Limited liquidity ({liquidity_ratio:.1%} ratio) - conservative targets")
        
        # === AGE-BASED MOMENTUM ADJUSTMENTS ===
        if age_hours < 1:  # Ultra fresh
            min_mult += 2.0
            max_mult += 5.0
            reasons.append(f"Ultra-fresh launch ({int(age_hours * 60)}min old) - maximum momentum potential")
        elif age_hours < 3:  # Very fresh
            min_mult += 1.5
            max_mult += 3.5
            reasons.append(f"Early discovery window ({age_hours:.1f}h old) - high momentum phase")
        elif age_hours < 6:  # Fresh
            min_mult += 1.0
            max_mult += 2.0
            reasons.append(f"Fresh token ({age_hours:.1f}h old) - building momentum")
        elif age_hours < 24:  # Established
            min_mult += 0.5
            max_mult += 1.0
            reasons.append(f"Stabilizing phase ({age_hours:.1f}h old) - trend confirmation")
        else:  # Mature - reduce targets
            min_mult -= 0.5
            max_mult -= 1.0
            reasons.append(f"Mature token ({int(age_hours/24)}d old) - steady growth pattern")
        
        # === SOCIAL MOMENTUM ADJUSTMENTS ===
        if social_score >= 80:
            min_mult += 1.5
            max_mult += 3.0
            reasons.append(f"Viral social momentum (Score: {social_score}/100)")
        elif social_score >= 60:
            min_mult += 1.0
            max_mult += 2.0
            reasons.append(f"Strong social traction (Score: {social_score}/100)")
        elif social_score >= 40:
            min_mult += 0.5
            max_mult += 1.0
            reasons.append(f"Growing social presence (Score: {social_score}/100)")
        elif social_score < 30:
            min_mult -= 0.5
            max_mult -= 1.0
            reasons.append(f"Limited social activity (Score: {social_score}/100)")
        
        # === VOLUME-BASED TRADING ACTIVITY ===
        volume_mc_ratio = volume_5min / market_cap if market_cap > 0 else 0
        
        if volume_mc_ratio >= 0.3:  # Extremely high volume
            min_mult += 1.0
            max_mult += 2.5
            reasons.append(f"Explosive trading volume ({volume_mc_ratio:.1%} of MC in 5min)")
        elif volume_mc_ratio >= 0.15:  # High volume
            min_mult += 0.5
            max_mult += 1.5
            reasons.append(f"High trading activity ({volume_mc_ratio:.1%} volume ratio)")
        elif volume_mc_ratio >= 0.05:  # Normal volume
            reasons.append(f"Healthy trading activity ({volume_mc_ratio:.1%} volume ratio)")
        elif volume_mc_ratio < 0.02:  # Low volume - reduce targets
            min_mult -= 0.5
            max_mult -= 1.0
            reasons.append(f"Lower volume activity ({volume_mc_ratio:.1%} ratio) - slower price discovery")
        
        # === RISK ADJUSTMENTS ===
        if risk_level <= 2:  # Very safe
            min_mult += 0.5
            max_mult += 1.0
            reasons.append(f"Premium security profile (Risk: {risk_level}/10)")
        elif risk_level >= 7:  # High risk - reduce targets
            min_mult -= 1.0
            max_mult -= 2.0
            reasons.append(f"Elevated risk profile (Risk: {risk_level}/10) - reduced targets")
        
        # === MARKET CAP SIZE ADJUSTMENTS ===
        if market_cap < 100000:  # Very small cap
            min_mult += 1.0
            max_mult += 3.0
            reasons.append(f"Micro-cap potential (${market_cap//1000}K) - maximum upside")
        elif market_cap > 500000:  # Larger cap - reduce targets
            min_mult -= 1.0
            max_mult -= 2.0
            reasons.append(f"Mid-cap stability (${market_cap//1000}K) - steady growth expected")
        
        # Ensure reasonable bounds
        min_mult = max(1.5, min(15.0, min_mult))
        max_mult = max(min_mult * 1.5, min(25.0, max_mult))
        
        # Generate reasoning summary
        top_reasons = reasons[:3]  # Use top 3 most relevant factors
        reasoning = " • ".join(top_reasons)
        
        self.logger.info(f"Dynamic targets for {token_data.get('symbol', 'UNKNOWN')}: "
                        f"{min_mult:.1f}x - {max_mult:.1f}x (based on: {reasoning})")
        
        return min_mult, max_mult, reasoning
    
    def generate_personalized_analysis(self, token_data: Dict[str, Any]) -> List[str]:
        """
        Generate personalized signal analysis based on actual token data
        
        Args:
            token_data: Token data dictionary
            
        Returns:
            List of personalized analysis points
        """
        analysis_points = []
        
        # Extract key metrics
        market_cap = float(token_data.get('market_cap', 0))
        liquidity = float(token_data.get('liquidity', 0))
        volume_5min = float(token_data.get('volume_5min', 0))
        volume_24h = float(token_data.get('volume_24h', 0))
        age_hours = float(token_data.get('age_hours', 24))
        social_score = float(token_data.get('social_score', 0))
        tweet_count = int(float(token_data.get('tweet_count', 0)))
        unique_users = int(float(token_data.get('unique_users', 0)))
        avg_engagement = float(token_data.get('avg_engagement', 0))
        risk_level = int(float(token_data.get('risk_level', 3)))
        
        # Get social and security data
        social_data = token_data.get('social', {})
        security_data = token_data.get('security', {})
        chart_data = token_data.get('chart_analysis', {})
        
        # === TIMING & DISCOVERY ANALYSIS ===
        if age_hours < 0.5:
            minutes = int(age_hours * 60)
            analysis_points.append(f"STEALTH LAUNCH: Only {minutes} minutes old - maximum alpha opportunity")
        elif age_hours < 2:
            analysis_points.append(f"EARLY BIRD: {age_hours:.1f}h old with fresh momentum building")
        elif age_hours < 6:
            analysis_points.append(f"PRIME ENTRY: {age_hours:.1f}h age hits sweet spot for accumulation")
        elif age_hours < 24:
            analysis_points.append(f"TREND FORMATION: {age_hours:.1f}h maturity showing sustained interest")
        else:
            days = int(age_hours / 24)
            analysis_points.append(f"PROVEN SURVIVOR: {days} day track record demonstrates staying power")
        
        # === SOCIAL MOMENTUM ANALYSIS ===
        if tweet_count >= 100 and avg_engagement >= 500:
            analysis_points.append(f"VIRAL EXPLOSION: {tweet_count}+ tweets averaging {avg_engagement:.0f} engagement each")
        elif tweet_count >= 50 and unique_users >= 20:
            analysis_points.append(f"GROWING BUZZ: {tweet_count} tweets from {unique_users} users - community forming")
        elif tweet_count >= 20:
            analysis_points.append(f"SOCIAL TRACTION: {tweet_count} mentions across {unique_users} accounts")
        elif social_score >= 70:
            analysis_points.append(f"QUALITY ENGAGEMENT: High social score ({social_score}/100) with organic community")
        else:
            analysis_points.append(f"UNDER-THE-RADAR: Limited social activity - potential for discovery pump")
        
        # === TRADING ACTIVITY ANALYSIS ===
        volume_ratio = volume_5min / market_cap if market_cap > 0 else 0
        if volume_ratio >= 0.2:
            analysis_points.append(f"EXPLOSIVE VOLUME: {volume_ratio:.1%} of market cap traded in 5 minutes")
        elif volume_ratio >= 0.1:
            analysis_points.append(f"HIGH ACTIVITY: {volume_ratio:.1%} volume ratio signals strong interest")
        elif volume_24h > market_cap * 2:
            daily_ratio = volume_24h / market_cap
            analysis_points.append(f"SUSTAINED TRADING: {daily_ratio:.1f}x daily volume demonstrates liquidity")
        elif volume_5min > 10000:
            analysis_points.append(f"STEADY FLOW: ${volume_5min//1000}K recent volume with consistent buyers")
        else:
            analysis_points.append(f"ACCUMULATION PHASE: Lower volume ideal for position building")
        
        # === LIQUIDITY & SECURITY ANALYSIS ===
        liquidity_ratio = liquidity / market_cap if market_cap > 0 else 0
        if liquidity_ratio >= 0.8 and risk_level <= 3:
            analysis_points.append(f"FORTRESS SETUP: {liquidity_ratio:.1%} liquidity ratio with low risk profile")
        elif liquidity >= 100000:
            analysis_points.append(f"SOLID FOUNDATION: ${liquidity//1000}K liquidity supports larger position sizes")
        elif liquidity >= 50000:
            analysis_points.append(f"ADEQUATE BACKING: ${liquidity//1000}K liquidity for medium-sized trades")
        else:
            analysis_points.append(f"NIMBLE PLAY: ${liquidity//1000}K liquidity requires careful position sizing")
        
        # === CHART PATTERN ANALYSIS ===
        chart_trend = chart_data.get('trend_direction', 'unknown')
        chart_stage = chart_data.get('stage', 'unknown')
        chart_score = chart_data.get('trend_score', 0)
        
        if chart_trend == 'bullish' and chart_score >= 3:
            analysis_points.append(f"BULLISH BREAKOUT: Technical analysis shows strong upward momentum")
        elif chart_trend == 'bullish':
            analysis_points.append(f"POSITIVE TECHNICALS: Chart pattern favors upward movement")
        elif chart_stage == 'growth':
            analysis_points.append(f"GROWTH PHASE: Token entering expansion stage with momentum building")
        elif chart_stage == 'birth':
            analysis_points.append(f"BIRTH STAGE: Fresh chart ready for initial price discovery")
        
        # === MARKET POSITIONING ===
        if market_cap < 100000:
            analysis_points.append(f"MICRO-CAP GEM: ${market_cap//1000}K valuation offers maximum upside potential")
        elif market_cap < 300000:
            analysis_points.append(f"SMALL-CAP OPPORTUNITY: ${market_cap//1000}K size in prime growth zone")
        else:
            analysis_points.append(f"MID-CAP STABILITY: ${market_cap//1000}K valuation with reduced volatility risk")
        
        # Return top 4 most relevant points for clean formatting
        return analysis_points[:4]
    
    def generate_entry_strategy(self, token_data: Dict[str, Any], min_mult: float, max_mult: float) -> Dict[str, Any]:
        """
        Generate personalized entry strategy based on token characteristics
        
        Args:
            token_data: Token data dictionary
            min_mult: Minimum target multiplier
            max_mult: Maximum target multiplier
            
        Returns:
            Dictionary with strategy details
        """
        volume_5min = float(token_data.get('volume_5min', 0))
        market_cap = float(token_data.get('market_cap', 0))
        liquidity = float(token_data.get('liquidity', 0))
        risk_level = int(float(token_data.get('risk_level', 3)))
        age_hours = float(token_data.get('age_hours', 24))
        
        volume_ratio = volume_5min / market_cap if market_cap > 0 else 0
        
        # Determine strategy type based on characteristics
        if min_mult >= 8 and max_mult >= 15:
            strategy_type = "Aggressive Moon Shot"
            position_size = "2-5% portfolio"
            time_horizon = "1-3 days"
        elif min_mult >= 5 and max_mult >= 10:
            strategy_type = "High Growth"
            position_size = "3-7% portfolio"
            time_horizon = "2-7 days"
        elif min_mult >= 3 and max_mult >= 6:
            strategy_type = "Steady Growth"
            position_size = "5-10% portfolio"
            time_horizon = "3-14 days"
        else:
            strategy_type = "Conservative"
            position_size = "1-3% portfolio"
            time_horizon = "5-21 days"
        
        # Entry timing based on volume
        if volume_ratio >= 0.15:
            entry_timing = "IMMEDIATE - High volume confirms strong interest"
        elif volume_ratio >= 0.05:
            entry_timing = "QUICK - Good volume supports immediate entry"
        else:
            entry_timing = "PATIENT - DCA over 15-30 minutes on volume spikes"
        
        # Stop loss based on risk and volatility
        if risk_level <= 2 and liquidity >= 100000:
            stop_loss = "10%"
        elif risk_level <= 4:
            stop_loss = "15%"
        else:
            stop_loss = "20%"
        
        # Take profit levels
        tp1 = f"{min_mult:.0f}x"
        tp2 = f"{(min_mult + max_mult) / 2:.0f}x"
        tp3 = f"{max_mult:.0f}x"
        
        return {
            'strategy_type': strategy_type,
            'position_size': position_size,
            'time_horizon': time_horizon,
            'entry_timing': entry_timing,
            'stop_loss': stop_loss,
            'take_profits': [tp1, tp2, tp3]
        }

def test_dynamic_generator():
    """Test the dynamic signal generator"""
    generator = DynamicSignalGenerator()
    
    # Test token data
    test_token = {
        'symbol': 'TEST',
        'name': 'Test Token',
        'market_cap': 180000,
        'liquidity': 85000,
        'volume_5min': 25000,
        'volume_24h': 450000,
        'age_hours': 3.2,
        'social_score': 72,
        'tweet_count': 45,
        'unique_users': 18,
        'avg_engagement': 350,
        'risk_level': 3,
        'chart_analysis': {
            'trend_direction': 'bullish',
            'stage': 'growth',
            'trend_score': 4
        }
    }
    
    # Test dynamic targets
    min_mult, max_mult, reasoning = generator.calculate_dynamic_targets(test_token)
    print(f"Dynamic Targets: {min_mult:.1f}x - {max_mult:.1f}x")
    print(f"Reasoning: {reasoning}")
    
    # Test personalized analysis
    analysis = generator.generate_personalized_analysis(test_token)
    print("\nPersonalized Analysis:")
    for i, point in enumerate(analysis, 1):
        print(f"{i}. {point}")
    
    # Test entry strategy
    strategy = generator.generate_entry_strategy(test_token, min_mult, max_mult)
    print(f"\nEntry Strategy: {strategy}")

if __name__ == "__main__":
    test_dynamic_generator()
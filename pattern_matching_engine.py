#!/usr/bin/env python3
"""
PATTERN MATCHING ENGINE
======================

This module implements the pattern matching system based on analysis of 37 successful buy signals.
It scores new tokens against proven winner patterns and prioritizes high-similarity matches.

SUCCESS PATTERN DATA:
- Market Cap Sweet Spot: $165,452 - $400,216 (51.4% of winners)
- Median ROI Target: 141% (2.4x multiplier) 
- Average ROI: 242% (3.4x multiplier)
- Success Threshold: 60% minimum ROI

SCORING ALGORITHM:
- 90-100%: Immediate buy (matches top winner patterns)
- 70-89%: High priority (strong winner indicators) 
- 50-69%: Monitor (potential opportunity)
- <50%: Reject (poor historical performance)
"""

import json
import logging
from typing import Dict, List, Any, Tuple
import statistics

logger = logging.getLogger(__name__)

class PatternMatchingEngine:
    """
    Engine for scoring new tokens against successful winner patterns
    """
    
    def __init__(self):
        """Initialize with success patterns from 37 winner analysis"""
        # Load success patterns data
        try:
            with open('success_patterns_data.json', 'r') as f:
                self.patterns = json.load(f)
        except:
            logger.warning("Success patterns data not found, using hardcoded values")
            self.patterns = {
                'market_cap_optimal': {'min': 165452, 'max': 400216, 'median': 239746},
                'roi_targets': {'median': 141, 'mean': 242, 'max': 1262},
                'total_successful_signals': 37
            }
        
        # Load successful signals for detailed pattern matching
        try:
            with open('successful_signals_for_patterns.json', 'r') as f:
                self.successful_signals = json.load(f)
        except:
            logger.warning("Successful signals data not found")
            self.successful_signals = []
        
        logger.info(f"Pattern Matching Engine initialized with {len(self.successful_signals)} winner patterns")
    
    def calculate_success_probability(self, token_data: Dict[str, Any]) -> float:
        """
        Calculate success probability based on similarity to 37 winner patterns
        
        Args:
            token_data: Token data dictionary
            
        Returns:
            Success probability (0-100%)
        """
        score = 0
        max_score = 100
        
        # Market Cap Alignment (50% weight)
        market_cap = token_data.get('market_cap', 0)
        if market_cap > 0:
            optimal_min = self.patterns['market_cap_optimal']['min'] 
            optimal_max = self.patterns['market_cap_optimal']['max']
            median_mc = self.patterns['market_cap_optimal']['median']
            
            if optimal_min <= market_cap <= optimal_max:
                # Perfect range match
                score += 50
                logger.info(f"✓ Market Cap Perfect Match: ${market_cap:,.0f} in optimal range ${optimal_min:,.0f}-${optimal_max:,.0f} (+50)")
            elif market_cap <= median_mc * 1.5 and market_cap >= median_mc * 0.5:
                # Acceptable range (within 50% of median)
                proximity = 1 - abs(market_cap - median_mc) / median_mc
                mc_score = int(30 * proximity)
                score += mc_score
                logger.info(f"✓ Market Cap Acceptable: ${market_cap:,.0f} near median ${median_mc:,.0f} (+{mc_score})")
            else:
                logger.info(f"❌ Market Cap Outside Pattern: ${market_cap:,.0f} not in success range")
        
        # Conviction Score Pattern (25% weight)
        conviction_score = token_data.get('conviction_score', 0)
        if conviction_score >= 8:
            if conviction_score >= 11:
                score += 25
                logger.info(f"✓ Conviction Perfect: {conviction_score} ≥ 11 (premium tier) (+25)")
            elif conviction_score >= 9:
                score += 20
                logger.info(f"✓ Conviction High: {conviction_score} ≥ 9 (high tier) (+20)")
            else:
                score += 15
                logger.info(f"✓ Conviction Minimum: {conviction_score} ≥ 8 (success threshold) (+15)")
        else:
            logger.info(f"❌ Conviction Below Pattern: {conviction_score} < 8 (success threshold)")
        
        # Age Timing Pattern (15% weight) 
        age_hours = token_data.get('age_hours', 0)
        if 2 <= age_hours <= 12:
            score += 15
            logger.info(f"✓ Age Perfect: {age_hours}h in optimal 2-12h window (+15)")
        elif 1 <= age_hours <= 24:
            score += 10
            logger.info(f"✓ Age Good: {age_hours}h in acceptable 1-24h window (+10)")
        else:
            logger.info(f"❌ Age Outside Pattern: {age_hours}h not in success window")
        
        # Social/Volume Pattern (10% weight)
        social_score = token_data.get('social_score', 0)
        volume_24h = token_data.get('volume_24h', 0)
        
        social_points = 0
        if social_score >= 70:
            social_points += 5
            logger.info(f"✓ Social Strong: {social_score} ≥ 70 (+5)")
        elif social_score >= 50:
            social_points += 3
            logger.info(f"✓ Social Moderate: {social_score} ≥ 50 (+3)")
        
        if volume_24h >= 300000:
            social_points += 5
            logger.info(f"✓ Volume Good: ${volume_24h:,.0f} ≥ $300K (+5)")
        
        score += min(social_points, 10)  # Cap at 10 points
        
        final_probability = min(score, max_score)
        logger.info(f"🎯 FINAL SUCCESS PROBABILITY: {final_probability}% (based on 37 winner patterns)")
        
        return final_probability
    
    def get_similar_winners(self, token_data: Dict[str, Any], top_n: int = 5) -> List[Dict[str, Any]]:
        """
        Find similar successful tokens for comparison
        
        Args:
            token_data: Token data dictionary
            top_n: Number of similar winners to return
            
        Returns:
            List of similar successful tokens with similarity scores
        """
        if not self.successful_signals:
            return []
        
        token_mc = token_data.get('market_cap', 0)
        token_conviction = token_data.get('conviction_score', 0)
        
        similarities = []
        
        for winner in self.successful_signals:
            winner_mc = winner.get('entry_mc', 0)
            winner_conviction = winner.get('conviction_score', 0)
            winner_roi = winner.get('max_roi_pct', 0)
            
            # Calculate similarity score
            similarity = 0
            
            # Market cap similarity (60% weight)
            if token_mc > 0 and winner_mc > 0:
                mc_ratio = min(token_mc, winner_mc) / max(token_mc, winner_mc)
                similarity += mc_ratio * 0.6
            
            # Conviction similarity (40% weight)
            if token_conviction > 0 and winner_conviction > 0:
                conv_diff = abs(token_conviction - winner_conviction)
                conv_similarity = max(0, 1 - conv_diff / 10)  # Normalize to 0-1
                similarity += conv_similarity * 0.4
            
            similarities.append({
                'winner_data': winner,
                'similarity': similarity,
                'winner_roi': winner_roi,
                'winner_symbol': winner.get('symbol', 'Unknown')
            })
        
        # Sort by similarity and return top N
        similarities.sort(key=lambda x: x['similarity'], reverse=True)
        return similarities[:top_n]
    
    def classify_signal_priority(self, success_probability: float) -> Tuple[str, str]:
        """
        Classify signal based on success probability
        
        Args:
            success_probability: Success probability (0-100%)
            
        Returns:
            Tuple of (priority_level, description)
        """
        if success_probability >= 90:
            return "IMMEDIATE_BUY", "🚨 IMMEDIATE BUY: Matches top winner patterns"
        elif success_probability >= 70:
            return "HIGH_PRIORITY", "⚡ HIGH PRIORITY: Strong winner indicators"
        elif success_probability >= 50:
            return "MONITOR", "🔍 MONITOR: Potential opportunity"
        else:
            return "REJECT", "❌ REJECT: Poor pattern match"
    
    def generate_pattern_analysis(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate comprehensive pattern analysis for a token
        
        Args:
            token_data: Token data dictionary
            
        Returns:
            Complete pattern analysis dictionary
        """
        success_probability = self.calculate_success_probability(token_data)
        priority_level, priority_desc = self.classify_signal_priority(success_probability)
        similar_winners = self.get_similar_winners(token_data)
        
        analysis = {
            'success_probability': success_probability,
            'priority_level': priority_level,
            'priority_description': priority_desc,
            'pattern_match_quality': 'excellent' if success_probability >= 90 else 
                                   'good' if success_probability >= 70 else
                                   'moderate' if success_probability >= 50 else 'poor',
            'similar_winners': similar_winners,
            'expected_roi_range': self.estimate_roi_potential(success_probability),
            'recommendation': self.generate_recommendation(success_probability, token_data)
        }
        
        logger.info(f"📊 Pattern Analysis Complete: {priority_level} ({success_probability}% match)")
        return analysis
    
    def estimate_roi_potential(self, success_probability: float) -> Dict[str, float]:
        """
        Estimate ROI potential based on success probability and winner patterns
        
        Args:
            success_probability: Success probability (0-100%)
            
        Returns:
            Dictionary with ROI estimates
        """
        base_roi = self.patterns['roi_targets']
        
        if success_probability >= 90:
            return {
                'min_roi': base_roi['median'],  # 141%
                'expected_roi': base_roi['mean'],  # 242%
                'max_roi': base_roi['max'] * 0.8  # 80% of best performer
            }
        elif success_probability >= 70:
            return {
                'min_roi': base_roi['median'] * 0.8,  # ~113%
                'expected_roi': base_roi['median'],  # 141%
                'max_roi': base_roi['mean']  # 242%
            }
        elif success_probability >= 50:
            return {
                'min_roi': 60,  # Minimum acceptable
                'expected_roi': base_roi['median'] * 0.6,  # ~85%
                'max_roi': base_roi['median']  # 141%
            }
        else:
            return {
                'min_roi': 0,
                'expected_roi': 30,
                'max_roi': 60
            }
    
    def generate_recommendation(self, success_probability: float, token_data: Dict[str, Any]) -> str:
        """
        Generate actionable recommendation based on pattern analysis
        
        Args:
            success_probability: Success probability (0-100%)
            token_data: Token data dictionary
            
        Returns:
            Detailed recommendation string
        """
        market_cap = token_data.get('market_cap', 0)
        conviction = token_data.get('conviction_score', 0)
        age_hours = token_data.get('age_hours', 0)
        
        if success_probability >= 90:
            return f"🚨 IMMEDIATE ACTION: This token matches top winner patterns with {success_probability}% similarity. Market cap ${market_cap:,.0f} is in the optimal range, conviction {conviction} exceeds success threshold. Based on 37 winner analysis, expect 141-242% ROI potential."
        
        elif success_probability >= 70:
            return f"⚡ HIGH PRIORITY: Strong pattern match ({success_probability}%) with good success indicators. Monitor closely for entry opportunity. Expected ROI range: 113-241%."
        
        elif success_probability >= 50:
            return f"🔍 MONITOR CLOSELY: Moderate pattern match ({success_probability}%). Consider for diversification but not primary signal. Expected ROI: 60-141%."
        
        else:
            reasons = []
            if market_cap < 165452 or market_cap > 400216:
                reasons.append(f"market cap ${market_cap:,.0f} outside success range")
            if conviction < 8:
                reasons.append(f"conviction {conviction} below success threshold")
            if age_hours > 12 or age_hours < 2:
                reasons.append(f"age {age_hours}h outside optimal window")
            
            return f"❌ AVOID: Poor pattern match ({success_probability}%). Reasons: {', '.join(reasons)}. Historical data shows low success probability."


# Global pattern engine instance
pattern_engine = PatternMatchingEngine()

def analyze_token_patterns(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convenience function for pattern analysis
    
    Args:
        token_data: Token data dictionary
        
    Returns:
        Complete pattern analysis
    """
    return pattern_engine.generate_pattern_analysis(token_data)
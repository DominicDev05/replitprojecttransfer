"""
Enhanced Pattern Similarity Scoring System (Dec 9, 2025)

This module provides precision similarity matching between tokens using
ALL 25 sub-factors across 5 weighted categories for maximum AI learning precision.

Categories (100% total weight, rebalanced Dec 14, 2025):
1. Market Metrics (20%): Market cap, liquidity ratio, volume, vol_mc_ratio, dex_pair_count
2. Technical Patterns (30%): Candlestick, chart_formation, trend, entry_position, rsi_signal, fibonacci, price_velocity_h1, price_velocity_h6, trend_sub
3. Social Metrics (15%): Social score, tweets, users, influencer_presence
4. Lifecycle/Timing (20%): Age, lifecycle stage, peak_distance, distance_from_support, distance_from_resistance, lifecycle_sub
5. Security Profile (15%): Holder concentration, LP lock, wallet_cluster_risk, whale_activity_tier

27 Sub-Factors (Dec 14, 2025 - includes lifecycle_sub and trend_sub for AI learning):
- Market (5): market_cap, liquidity_ratio, volume, vol_mc_ratio, dex_pair_count
- Technical (9): candlestick(5%), chart_formation(4%), trend(5%), entry_position(4%), rsi_signal(3%), fibonacci(2%), velocity_h1(2.5%), velocity_h6(1.5%), trend_sub(3%)
- Social (4): social_score, tweets, users, influencer_presence
- Lifecycle (6): token_age, lifecycle_stage, peak_distance_pct, distance_from_support_pct, distance_from_resistance_pct, lifecycle_sub
- Security (4): holder_concentration, lp_lock_status, wallet_cluster_risk, whale_activity_tier

Matching rules:
- Similarity score >= 50 required
- At least 3 category matches required
- At least 1 technical + 1 market match required
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger('similarity_scorer')


@dataclass
class SimilarityResult:
    """Result of similarity comparison between two tokens"""
    total_score: float  # 0-100 composite score
    category_matches: int  # 0-5 number of categories matched
    is_similar: bool  # True if meets thresholds
    breakdown: Dict[str, float]  # Score per category
    matched_categories: List[str]  # List of matched category names
    details: Dict[str, Any]  # Detailed match information
    has_market: bool = False  # 🔥 FIX Dec 11, 2025: Added missing attribute
    has_technical: bool = False  # 🔥 FIX Dec 11, 2025: Added missing attribute


class SimilarityScorer:
    """
    Calculates similarity between tokens using 5-category weighted scoring.
    """
    
    # Category weights (must sum to 100)
    # 🆕 Dec 9, 2025: Rebalanced for 25 sub-factors
    WEIGHTS = {
        'market': 20,      # 5 sub-factors: mc, liq_ratio, vol, vol_mc, dex_pair_count
        'technical': 30,   # 8 sub-factors: candlestick, formation, trend, entry, rsi, fib, velocity_h1, velocity_h6
        'social': 15,      # 4 sub-factors: social_score, tweets, users, influencer
        'lifecycle': 20,   # 5 sub-factors: age, stage, peak_dist, support_dist, resistance_dist
        'security': 15     # 4 sub-factors: holder_conc, lp_lock, cluster_risk, whale_tier
    }
    
    # Thresholds for a "match"
    MIN_TOTAL_SCORE = 50  # Minimum composite score to be considered similar
    MIN_CATEGORY_MATCHES = 3  # Minimum categories that must match
    CATEGORY_MATCH_THRESHOLD = 0.5  # 50% of category weight = category match
    
    def __init__(self):
        self.logger = logging.getLogger('similarity_scorer')
    
    def calculate_similarity(
        self,
        new_token: Dict[str, Any],
        historical_token: Dict[str, Any]
    ) -> SimilarityResult:
        """
        Calculate similarity between a new token and a historical token.
        
        Args:
            new_token: Current token data
            historical_token: Historical token from database
            
        Returns:
            SimilarityResult with scores and match details
        """
        breakdown = {}
        matched_categories = []
        details = {}
        
        # Calculate each category
        market_score, market_details = self._calculate_market_similarity(new_token, historical_token)
        breakdown['market'] = market_score
        details['market'] = market_details
        if market_score >= self.WEIGHTS['market'] * self.CATEGORY_MATCH_THRESHOLD:
            matched_categories.append('market')
        
        technical_score, technical_details = self._calculate_technical_similarity(new_token, historical_token)
        breakdown['technical'] = technical_score
        details['technical'] = technical_details
        if technical_score >= self.WEIGHTS['technical'] * self.CATEGORY_MATCH_THRESHOLD:
            matched_categories.append('technical')
        
        social_score, social_details = self._calculate_social_similarity(new_token, historical_token)
        breakdown['social'] = social_score
        details['social'] = social_details
        if social_score >= self.WEIGHTS['social'] * self.CATEGORY_MATCH_THRESHOLD:
            matched_categories.append('social')
        
        lifecycle_score, lifecycle_details = self._calculate_lifecycle_similarity(new_token, historical_token)
        breakdown['lifecycle'] = lifecycle_score
        details['lifecycle'] = lifecycle_details
        if lifecycle_score >= self.WEIGHTS['lifecycle'] * self.CATEGORY_MATCH_THRESHOLD:
            matched_categories.append('lifecycle')
        
        security_score, security_details = self._calculate_security_similarity(new_token, historical_token)
        breakdown['security'] = security_score
        details['security'] = security_details
        if security_score >= self.WEIGHTS['security'] * self.CATEGORY_MATCH_THRESHOLD:
            matched_categories.append('security')
        
        # Calculate total score
        total_score = sum(breakdown.values())
        category_matches = len(matched_categories)
        
        # Check if truly similar (must meet ALL criteria)
        has_technical = 'technical' in matched_categories
        has_market = 'market' in matched_categories
        is_similar = (
            total_score >= self.MIN_TOTAL_SCORE and
            category_matches >= self.MIN_CATEGORY_MATCHES and
            has_technical and has_market
        )
        
        return SimilarityResult(
            total_score=round(total_score, 1),
            category_matches=category_matches,
            is_similar=is_similar,
            breakdown=breakdown,
            matched_categories=matched_categories,
            details=details,
            has_market=has_market,  # 🔥 FIX Dec 11, 2025: Include in result
            has_technical=has_technical  # 🔥 FIX Dec 11, 2025: Include in result
        )
    
    def _calculate_market_similarity(
        self,
        new_token: Dict[str, Any],
        historical: Dict[str, Any]
    ) -> Tuple[float, Dict[str, Any]]:
        """
        Market Metrics Similarity (20% weight) - 5 sub-factors
        🆕 Dec 9, 2025: Rebalanced for 25 sub-factor system
        - Market cap within 2x range: 6%
        - Liquidity ratio within ±15%: 5%
        - 24h Volume within 3x: 4%
        - Volume/MC ratio within ±50%: 2%
        - DEX pair count within ±1: 3%
        """
        score = 0
        details = {}
        
        # Market Cap (6%)
        new_mc = new_token.get('market_cap') or new_token.get('entry_market_cap', 0)
        hist_mc = historical.get('market_cap') or historical.get('entry_market_cap', 0)
        
        if new_mc > 0 and hist_mc > 0:
            mc_ratio = new_mc / hist_mc
            if 0.65 <= mc_ratio <= 1.75:
                if mc_ratio >= 1.0:
                    closeness = 1 - ((mc_ratio - 1.0) / 0.75)
                else:
                    closeness = 1 - ((1.0 - mc_ratio) / 0.35)
                mc_score = 6 * max(0, closeness)
                score += mc_score
                details['market_cap'] = {'match': True, 'ratio': round(mc_ratio, 3), 'new_mc': new_mc, 'hist_mc': hist_mc, 'score': round(mc_score, 2)}
            else:
                details['market_cap'] = {'match': False, 'ratio': round(mc_ratio, 3), 'new_mc': new_mc, 'hist_mc': hist_mc, 'score': 0}
        else:
            # 🔥 Dec 10, 2025: Give partial credit for missing market cap data
            # This enables matching during data collection phase when historical data is sparse
            score += 4
            details['market_cap'] = {'match': 'no_data', 'score': 4}
        
        # Liquidity Ratio (5%)
        new_liq = new_token.get('liquidity') or new_token.get('entry_liquidity', 0)
        hist_liq = historical.get('liquidity') or historical.get('entry_liquidity', 0)
        
        if new_mc > 0 and hist_mc > 0 and new_liq > 0 and hist_liq > 0:
            new_liq_ratio = (new_liq / new_mc) * 100
            hist_liq_ratio = (hist_liq / hist_mc) * 100
            liq_diff = abs(new_liq_ratio - hist_liq_ratio)
            
            if liq_diff <= 15:
                closeness = 1 - (liq_diff / 15)
                liq_score = 5 * closeness
                score += liq_score
                details['liquidity_ratio'] = {'match': True, 'diff': liq_diff, 'score': liq_score}
            else:
                details['liquidity_ratio'] = {'match': False, 'diff': liq_diff, 'score': 0}
        else:
            # 🔥 Dec 10, 2025: Partial credit for missing liquidity data
            score += 3
            details['liquidity_ratio'] = {'match': 'no_data', 'reason': 'missing_data', 'score': 3}
        
        # 24h Volume (4%)
        new_vol = new_token.get('volume_24h') or new_token.get('entry_volume_24h', 0)
        hist_vol = historical.get('volume_24h') or historical.get('entry_volume_24h', 0)
        
        if new_vol > 0 and hist_vol > 0:
            vol_ratio = max(new_vol, hist_vol) / min(new_vol, hist_vol)
            if vol_ratio <= 3.0:
                closeness = 1 - ((vol_ratio - 1) / 2)
                vol_score = 4 * max(0, closeness)
                score += vol_score
                details['volume'] = {'match': True, 'ratio': vol_ratio, 'score': vol_score}
            else:
                details['volume'] = {'match': False, 'ratio': vol_ratio, 'score': 0}
        else:
            # 🔥 Dec 10, 2025: Partial credit for missing volume data
            score += 2.5
            details['volume'] = {'match': 'no_data', 'reason': 'missing_data', 'score': 2.5}
        
        # Volume/MC Ratio (2%)
        if new_mc > 0 and hist_mc > 0 and new_vol > 0 and hist_vol > 0:
            new_vol_mc = new_vol / new_mc
            hist_vol_mc = hist_vol / hist_mc
            if hist_vol_mc > 0:
                vol_mc_ratio = new_vol_mc / hist_vol_mc
                if 0.5 <= vol_mc_ratio <= 1.5:
                    closeness = 1 - abs(1 - vol_mc_ratio)
                    vol_mc_score = 2 * closeness
                    score += vol_mc_score
                    details['vol_mc_ratio'] = {'match': True, 'ratio': vol_mc_ratio, 'score': vol_mc_score}
                else:
                    details['vol_mc_ratio'] = {'match': False, 'ratio': vol_mc_ratio, 'score': 0}
        else:
            # 🔥 Dec 10, 2025: Partial credit for missing vol/mc data
            score += 1.5
            details['vol_mc_ratio'] = {'match': 'no_data', 'reason': 'missing_data', 'score': 1.5}
        
        # 🆕 Dec 9, 2025: DEX Pair Count (3%) - More pairs = more liquidity routes
        new_pair_count = new_token.get('dex_pair_count', 1) or 1
        hist_pair_count = historical.get('dex_pair_count', 1) or 1
        
        pair_diff = abs(new_pair_count - hist_pair_count)
        if pair_diff <= 1:
            score += 3
            details['dex_pair_count'] = {'match': True, 'diff': pair_diff, 'new_count': new_pair_count, 'hist_count': hist_pair_count, 'score': 3}
        elif pair_diff <= 3:
            score += 1.5
            details['dex_pair_count'] = {'match': 'partial', 'diff': pair_diff, 'new_count': new_pair_count, 'hist_count': hist_pair_count, 'score': 1.5}
        else:
            details['dex_pair_count'] = {'match': False, 'diff': pair_diff, 'new_count': new_pair_count, 'hist_count': hist_pair_count, 'score': 0}
        
        return score, details
    
    def _calculate_technical_similarity(
        self,
        new_token: Dict[str, Any],
        historical: Dict[str, Any]
    ) -> Tuple[float, Dict[str, Any]]:
        """
        Technical Pattern Similarity (30% weight) - 9 sub-factors
        🆕 Dec 9, 2025: Rebalanced to include price velocity
        🔥 Dec 10, 2025: Increased no_data credits to ensure category can match when historical lacks tech data
        🆕 Dec 14, 2025: Added trend_sub (3%) for AI learning of explosive vs consolidating patterns
        - Candlestick pattern exact match: 5%
        - Chart formation match: 4%
        - Trend direction exact match: 5%
        - Support/resistance position match: 4%
        - RSI signal match: 3%
        - Fibonacci level within ±0.1: 2%
        - Price velocity h1: 2.5%
        - Price velocity h6: 1.5%
        - Trend sub (granular): 3% (NO credit for missing data)
        Total: 5+4+5+4+3+2+2.5+1.5+3 = 30%
        
        Note: When historical data lacks technical fields, we give ~57% partial credit
        (3.5+2.5+3.5+2.5+2+1+1.5+1+0 = 17.5 out of 30) to ensure the category can 
        still be "matched" (threshold is 50%). trend_sub gets 0 credit to force real AI learning.
        """
        score = 0
        details = {}
        
        # Get chart pattern data from new token
        chart_patterns = new_token.get('chart_patterns', {})
        
        # Candlestick Pattern (5%) - Reduced from 6% to make room for trend_sub
        # 🔥 Dec 10, 2025: Increased no_data credit from 3 to 3.5 to help category match
        new_pattern = chart_patterns.get('primary_pattern') or new_token.get('candlestick_pattern', '')
        hist_pattern = historical.get('candlestick_pattern') or historical.get('entry_candlestick_pattern', '')
        
        if new_pattern and hist_pattern and new_pattern.lower() == hist_pattern.lower():
            score += 5
            details['candlestick'] = {'match': True, 'pattern': new_pattern, 'new_pattern': new_pattern, 'hist_pattern': hist_pattern, 'score': 5}
        elif new_pattern and hist_pattern:
            pattern_family_score = self._get_pattern_family_score(new_pattern, hist_pattern)
            if pattern_family_score > 0:
                score += min(pattern_family_score, 2.5)
                details['candlestick'] = {'match': 'partial', 'new_pattern': new_pattern, 'hist_pattern': hist_pattern, 'score': min(pattern_family_score, 2.5)}
            else:
                details['candlestick'] = {'match': False, 'new_pattern': new_pattern, 'hist_pattern': hist_pattern, 'score': 0}
        else:
            score += 3.5  # no_data credit
            details['candlestick'] = {'match': 'no_data', 'new_pattern': new_pattern or 'unknown', 'hist_pattern': hist_pattern or 'unknown', 'score': 3.5}
        
        # Chart Formation (4%) - NEW Dec 8, 2025
        # Formations: double_bottom, double_top, ascending_triangle, descending_triangle, 
        # head_shoulders, inverse_head_shoulders, flag, pennant, wedge
        new_formation = chart_patterns.get('chart_formation') or new_token.get('chart_formation', '')
        hist_formation = historical.get('chart_formation') or historical.get('entry_chart_formation', '')
        
        if new_formation and hist_formation and new_formation.lower() == hist_formation.lower():
            score += 4
            details['chart_formation'] = {'match': True, 'formation': new_formation, 'new_formation': new_formation, 'hist_formation': hist_formation, 'score': 4}
        elif new_formation and hist_formation:
            # Partial match for formation families (bullish vs bearish)
            formation_family_score = self._get_formation_family_score(new_formation, hist_formation)
            if formation_family_score > 0:
                score += formation_family_score
                details['chart_formation'] = {'match': 'partial', 'new_formation': new_formation, 'hist_formation': hist_formation, 'score': formation_family_score}
            else:
                details['chart_formation'] = {'match': False, 'new_formation': new_formation, 'hist_formation': hist_formation, 'score': 0}
        else:
            # Missing formation data - give increased partial credit
            score += 2.5  # Increased from 2 to 2.5
            details['chart_formation'] = {'match': 'no_data', 'new_formation': new_formation or 'none', 'hist_formation': hist_formation or 'none', 'score': 2.5}
        
        # Trend Direction (5%) - Reduced from 6% to make room for trend_sub
        new_trend = chart_patterns.get('primary_signal') or new_token.get('trend_direction', '')
        hist_trend = historical.get('trend_direction') or historical.get('trend_direction_at_entry', '')
        
        if new_trend and hist_trend:
            new_trend_lower = new_trend.lower()
            hist_trend_lower = hist_trend.lower()
            
            if new_trend_lower == hist_trend_lower:
                score += 5
                details['trend'] = {'match': True, 'trend': new_trend, 'score': 5}
            elif (new_trend_lower in ['bullish', 'uptrend'] and hist_trend_lower in ['bullish', 'uptrend']) or \
                 (new_trend_lower in ['bearish', 'downtrend'] and hist_trend_lower in ['bearish', 'downtrend']):
                score += 3
                details['trend'] = {'match': 'partial', 'new': new_trend, 'hist': hist_trend, 'score': 3}
            else:
                details['trend'] = {'match': False, 'new': new_trend, 'hist': hist_trend, 'score': 0}
        else:
            score += 3.5  # no_data credit
            details['trend'] = {'match': 'no_data', 'score': 3.5}
        
        # Support/Resistance Position (4%)
        new_position = new_token.get('entry_position', '')
        hist_position = historical.get('entry_position', '')
        
        if new_position and hist_position and new_position.lower() == hist_position.lower():
            score += 4
            details['entry_position'] = {'match': True, 'position': new_position, 'score': 4}
        elif not new_position or not hist_position:
            score += 2.5  # Increased from 2 to 2.5
            details['entry_position'] = {'match': 'no_data', 'score': 2.5}
        else:
            details['entry_position'] = {'match': False, 'new': new_position, 'hist': hist_position, 'score': 0}
        
        # RSI Signal (3%)
        new_rsi = new_token.get('rsi_signal', '')
        hist_rsi = historical.get('rsi_signal') or historical.get('entry_rsi_signal', '')
        
        if new_rsi and hist_rsi and new_rsi.lower() == hist_rsi.lower():
            score += 3
            details['rsi_signal'] = {'match': True, 'signal': new_rsi, 'score': 3}
        elif not new_rsi or not hist_rsi:
            # Missing RSI data - give partial credit
            score += 2  # Keep at 2
            details['rsi_signal'] = {'match': 'no_data', 'score': 2}
        else:
            details['rsi_signal'] = {'match': False, 'new': new_rsi, 'hist': hist_rsi, 'score': 0}
        
        # Fibonacci Level (2%)
        new_fib = new_token.get('fibonacci_level', 0)
        hist_fib = historical.get('fibonacci_retracement', 0)
        
        if new_fib and hist_fib:
            fib_diff = abs(new_fib - hist_fib)
            if fib_diff <= 0.1:
                closeness = 1 - (fib_diff / 0.1)
                fib_score = 2 * closeness
                score += fib_score
                details['fibonacci'] = {'match': True, 'diff': fib_diff, 'score': fib_score}
            else:
                details['fibonacci'] = {'match': False, 'diff': fib_diff, 'score': 0}
        else:
            score += 1  # No data partial credit for fib
            details['fibonacci'] = {'match': 'no_data', 'score': 1}
        
        # 🆕 Dec 9, 2025: Price Velocity h1 (2.5%) - Momentum indicator - Reduced from 3%
        new_velocity_h1 = new_token.get('price_velocity_h1', 0) or 0
        hist_velocity_h1 = historical.get('price_velocity_h1', 0) or 0
        
        if new_velocity_h1 > 0 and hist_velocity_h1 > 0:
            velocity_diff = abs(new_velocity_h1 - hist_velocity_h1)
            max_velocity = max(new_velocity_h1, hist_velocity_h1)
            velocity_ratio = velocity_diff / max_velocity if max_velocity > 0 else 1
            
            if velocity_ratio <= 0.3:  # Within 30% of each other
                closeness = 1 - (velocity_ratio / 0.3)
                velocity_score = 2.5 * closeness
                score += velocity_score
                details['price_velocity_h1'] = {'match': True, 'diff_pct': velocity_ratio * 100, 'new': new_velocity_h1, 'hist': hist_velocity_h1, 'score': velocity_score}
            else:
                details['price_velocity_h1'] = {'match': False, 'diff_pct': velocity_ratio * 100, 'new': new_velocity_h1, 'hist': hist_velocity_h1, 'score': 0}
        else:
            score += 1.5  # no_data credit
            details['price_velocity_h1'] = {'match': 'no_data', 'score': 1.5}
        
        # 🆕 Dec 9, 2025: Price Velocity h6 (1.5%) - Longer-term momentum - Reduced from 2%
        new_velocity_h6 = new_token.get('price_velocity_h6', 0) or 0
        hist_velocity_h6 = historical.get('price_velocity_h6', 0) or 0
        
        if new_velocity_h6 > 0 and hist_velocity_h6 > 0:
            velocity_diff = abs(new_velocity_h6 - hist_velocity_h6)
            max_velocity = max(new_velocity_h6, hist_velocity_h6)
            velocity_ratio = velocity_diff / max_velocity if max_velocity > 0 else 1
            
            if velocity_ratio <= 0.3:
                closeness = 1 - (velocity_ratio / 0.3)
                velocity_score = 1.5 * closeness
                score += velocity_score
                details['price_velocity_h6'] = {'match': True, 'diff_pct': velocity_ratio * 100, 'new': new_velocity_h6, 'hist': hist_velocity_h6, 'score': velocity_score}
            else:
                details['price_velocity_h6'] = {'match': False, 'diff_pct': velocity_ratio * 100, 'new': new_velocity_h6, 'hist': hist_velocity_h6, 'score': 0}
        else:
            score += 1  # no_data credit
            details['price_velocity_h6'] = {'match': 'no_data', 'score': 1}
        
        # 🆕 Dec 14, 2025: Trend Sub (3%) - Granular trend classification for AI learning
        # Values: explosive, strong, consolidating, weak, declining
        # Enables natural learning: explosive entries with poor ROI → lower win rate → avoid
        new_trend_sub = new_token.get('trend_sub', '') or ''
        hist_trend_sub = historical.get('trend_sub', '') or ''
        
        if new_trend_sub and hist_trend_sub:
            new_trend_sub_lower = new_trend_sub.lower()
            hist_trend_sub_lower = hist_trend_sub.lower()
            
            if new_trend_sub_lower == hist_trend_sub_lower:
                # Exact match - full credit
                score += 3
                details['trend_sub'] = {'match': True, 'new': new_trend_sub, 'hist': hist_trend_sub, 'score': 3}
            else:
                # Partial matching for similar trend intensities
                # Group 1: explosive, strong (high momentum)
                # Group 2: consolidating (stable)
                # Group 3: weak, declining (low momentum)
                high_momentum = {'explosive', 'strong'}
                stable = {'consolidating', 'stable', 'ranging'}
                low_momentum = {'weak', 'declining', 'bearish'}
                
                in_same_group = (
                    (new_trend_sub_lower in high_momentum and hist_trend_sub_lower in high_momentum) or
                    (new_trend_sub_lower in stable and hist_trend_sub_lower in stable) or
                    (new_trend_sub_lower in low_momentum and hist_trend_sub_lower in low_momentum)
                )
                
                if in_same_group:
                    score += 1.5  # Same group partial credit
                    details['trend_sub'] = {'match': 'partial', 'new': new_trend_sub, 'hist': hist_trend_sub, 'score': 1.5}
                else:
                    # NO credit for different trend groups - force real matching
                    details['trend_sub'] = {'match': False, 'new': new_trend_sub, 'hist': hist_trend_sub, 'score': 0}
        else:
            # NO credit for missing data - force real matching
            details['trend_sub'] = {'match': 'no_data', 'new': new_trend_sub or 'unknown', 'hist': hist_trend_sub or 'unknown', 'score': 0}
        
        # 🔥 Dec 14, 2025: Total no_data credits = 3.5+2.5+3.5+2.5+2+1+1.5+1+0 = 17.5 out of 30 = 58%
        # trend_sub gets 0 no_data credit to force real matching for AI learning
        # This ensures technical category can match even when historical data lacks tech fields
        
        return score, details
    
    def _get_pattern_family_score(self, pattern1: str, pattern2: str) -> float:
        """
        Get partial score if patterns are in the same family.
        Returns 4 for same family, 0 for different families.
        """
        if not pattern1 or not pattern2:
            return 0
        
        p1 = pattern1.lower()
        p2 = pattern2.lower()
        
        # Define pattern families
        bullish_patterns = {'hammer', 'inverted_hammer', 'bullish_engulfing', 'engulfing_bullish', 'morning_star', 
                          'three_white_soldiers', 'piercing', 'doji', 'dragonfly_doji',
                          'strong_uptrend', 'uptrend', 'v_bottom_reversal', 'explosive_pump'}
        
        bearish_patterns = {'shooting_star', 'bearish_engulfing', 'engulfing_bearish', 'evening_star', 
                          'three_black_crows', 'gravestone_doji', 'hanging_man',
                          'strong_downtrend', 'downtrend', 'catastrophic_dump', 'v_top_reversal'}
        
        neutral_patterns = {'doji', 'spinning_top', 'consolidation', 'pullback', 'minor_pullback'}
        
        # Check if both in same family
        p1_bullish = any(bp in p1 for bp in bullish_patterns)
        p2_bullish = any(bp in p2 for bp in bullish_patterns)
        
        p1_bearish = any(bp in p1 for bp in bearish_patterns)
        p2_bearish = any(bp in p2 for bp in bearish_patterns)
        
        if p1_bullish and p2_bullish:
            return 4
        elif p1_bearish and p2_bearish:
            return 4
        
        return 0
    
    def _get_formation_family_score(self, formation1: str, formation2: str) -> float:
        """
        Get partial score if chart formations are in the same family.
        Returns 2 for same family (bullish/bearish), 0 for different families.
        """
        if not formation1 or not formation2:
            return 0
        
        f1 = formation1.lower()
        f2 = formation2.lower()
        
        # Define formation families
        bullish_formations = {'double_bottom', 'ascending_triangle', 'inverse_head_shoulders', 
                             'flag', 'pennant', 'wedge_bullish', 'cup_and_handle'}
        
        bearish_formations = {'double_top', 'descending_triangle', 'head_shoulders', 
                             'head_and_shoulders', 'wedge_bearish', 'rising_wedge'}
        
        # Check if both in same family
        f1_bullish = any(bf in f1 for bf in bullish_formations)
        f2_bullish = any(bf in f2 for bf in bullish_formations)
        
        f1_bearish = any(bf in f1 for bf in bearish_formations)
        f2_bearish = any(bf in f2 for bf in bearish_formations)
        
        if f1_bullish and f2_bullish:
            return 2
        elif f1_bearish and f2_bearish:
            return 2
        
        return 0
    
    def _calculate_social_similarity(
        self,
        new_token: Dict[str, Any],
        historical: Dict[str, Any]
    ) -> Tuple[float, Dict[str, Any]]:
        """
        Social Metrics Similarity (15% weight) - 4 sub-factors
        🆕 Dec 9, 2025: Reduced from 20% to 15%
        - Social score within ±15 points: 6%
        - Tweet count within ±30%: 4%
        - Unique users within ±30%: 3%
        - Influencer presence same bracket: 2%
        """
        score = 0
        details = {}
        
        # Social Score (6%)
        new_social = new_token.get('social_score') or new_token.get('entry_social_score', 0)
        hist_social = historical.get('social_score') or historical.get('entry_social_score', 0)
        
        if new_social is not None and hist_social is not None:
            social_diff = abs(new_social - hist_social)
            if social_diff <= 15:
                closeness = 1 - (social_diff / 15)
                social_score_pts = 6 * closeness
                score += social_score_pts
                details['social_score'] = {'match': True, 'diff': social_diff, 'score': social_score_pts}
            else:
                details['social_score'] = {'match': False, 'diff': social_diff, 'score': 0}
        else:
            score += 3
            details['social_score'] = {'match': 'no_data', 'score': 3}
        
        # Tweet Count (4%)
        new_tweets = new_token.get('tweet_count') or new_token.get('entry_tweet_count', 0)
        hist_tweets = historical.get('tweet_count') or historical.get('entry_tweet_count', 0)
        
        if new_tweets and hist_tweets:
            max_tweets = max(new_tweets, hist_tweets)
            min_tweets = min(new_tweets, hist_tweets)
            tweet_ratio = min_tweets / max_tweets if max_tweets > 0 else 0
            
            if tweet_ratio >= 0.7:
                closeness = (tweet_ratio - 0.7) / 0.3
                tweet_score = 4 * closeness
                score += tweet_score
                details['tweets'] = {'match': True, 'ratio': tweet_ratio, 'score': tweet_score}
            else:
                details['tweets'] = {'match': False, 'ratio': tweet_ratio, 'score': 0}
        else:
            score += 2
            details['tweets'] = {'match': 'no_data', 'score': 2}
        
        # Unique Users (3%)
        new_users = new_token.get('unique_users') or new_token.get('entry_unique_users', 0)
        hist_users = historical.get('unique_users') or historical.get('entry_unique_users', 0)
        
        if new_users and hist_users:
            max_users = max(new_users, hist_users)
            min_users = min(new_users, hist_users)
            user_ratio = min_users / max_users if max_users > 0 else 0
            
            if user_ratio >= 0.7:
                closeness = (user_ratio - 0.7) / 0.3
                user_score = 3 * closeness
                score += user_score
                details['users'] = {'match': True, 'ratio': user_ratio, 'score': user_score}
            else:
                details['users'] = {'match': False, 'ratio': user_ratio, 'score': 0}
        else:
            score += 1.5
            details['users'] = {'match': 'no_data', 'score': 1.5}
        
        # Influencer Presence (2%) - Compare brackets: none, some, many
        new_influencers = new_token.get('influencer_count', 0) or new_token.get('entry_influencer_count', 0) or 0
        hist_influencers = historical.get('influencer_count', 0) or historical.get('entry_influencer_count', 0) or 0
        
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
            details['influencer_presence'] = {'match': True, 'bracket': new_bracket, 'new_count': new_influencers, 'hist_count': hist_influencers, 'score': 2}
        elif (new_bracket in ['none', 'some'] and hist_bracket in ['none', 'some']):
            # Adjacent brackets - partial match
            score += 1
            details['influencer_presence'] = {'match': 'partial', 'new_bracket': new_bracket, 'hist_bracket': hist_bracket, 'score': 1}
        else:
            details['influencer_presence'] = {'match': False, 'new_bracket': new_bracket, 'hist_bracket': hist_bracket, 'score': 0}
        
        return score, details
    
    def _calculate_lifecycle_similarity(
        self,
        new_token: Dict[str, Any],
        historical: Dict[str, Any]
    ) -> Tuple[float, Dict[str, Any]]:
        """
        Lifecycle/Timing Similarity (20% weight) - 6 sub-factors
        🔥 Dec 14, 2025: Added lifecycle_sub for natural AI learning
        - Token age within ±6 hours: 4%
        - Lifecycle stage exact match: 3%
        - Lifecycle sub (at_ath/at_support etc) match: 4%  ← NEW for AI learning
        - Peak distance within ±15%: 3%
        - Distance from support within ±20%: 3%
        - Distance from resistance within ±20%: 3%
        
        🎯 AI LEARNING: lifecycle_sub enables natural pattern learning:
        - at_ath entries → match with historical at_ath (poor ROI) → lower win rate → avoid
        - at_support entries → match with historical at_support (better ROI) → higher win rate → favor
        """
        score = 0
        details = {}
        
        # Token Age (4%) - Reduced from 5% to make room for lifecycle_sub
        new_age = new_token.get('age_hours') or new_token.get('entry_age_hours', 0)
        hist_age = historical.get('age_hours') or historical.get('entry_age_hours', 0)
        
        if new_age is not None and hist_age is not None and new_age > 0 and hist_age > 0:
            age_diff = abs(new_age - hist_age)
            if age_diff <= 6:
                closeness = 1 - (age_diff / 6)
                age_score = 4 * closeness
                score += age_score
                details['token_age'] = {'match': True, 'diff_hours': age_diff, 'new_age': new_age, 'hist_age': hist_age, 'score': age_score}
            else:
                details['token_age'] = {'match': False, 'diff_hours': age_diff, 'new_age': new_age, 'hist_age': hist_age, 'score': 0}
        else:
            score += 1  # 🔥 Reduced partial credit to prevent auto-match
            details['token_age'] = {'match': 'no_data', 'score': 1}
        
        # Lifecycle Stage (3%)
        new_stage = new_token.get('lifecycle_stage', '')
        hist_stage = historical.get('lifecycle_stage_at_entry', '') or historical.get('lifecycle_stage', '')
        
        if new_stage and hist_stage and new_stage.lower() == hist_stage.lower():
            score += 3
            details['lifecycle_stage'] = {'match': True, 'stage': new_stage, 'score': 3}
        elif not new_stage or not hist_stage:
            score += 0.5  # 🔥 Reduced partial credit
            details['lifecycle_stage'] = {'match': 'no_data', 'score': 0.5}
        else:
            details['lifecycle_stage'] = {'match': False, 'new': new_stage, 'hist': hist_stage, 'score': 0}
        
        # 🔥 NEW Dec 14, 2025: Lifecycle Sub (4%) - CRITICAL for AI learning
        # This enables natural learning: at_ath entries with poor historical ROI get matched together
        # Values: at_ath, near_ath, mid_decline, significant_decline, deep_decline
        new_lifecycle_sub = new_token.get('lifecycle_sub', '')
        hist_lifecycle_sub = historical.get('lifecycle_sub', '')
        
        if new_lifecycle_sub and hist_lifecycle_sub and new_lifecycle_sub.lower() == hist_lifecycle_sub.lower():
            score += 4  # Exact match - enables ROI correlation learning
            details['lifecycle_sub'] = {'match': True, 'sub': new_lifecycle_sub, 'score': 4}
        elif not new_lifecycle_sub or not hist_lifecycle_sub:
            score += 0  # 🔥 NO credit when data missing - forces real matching
            details['lifecycle_sub'] = {'match': 'no_data', 'score': 0}
        else:
            # Check for similar categories (at_ath/near_ath are similar, deep_decline/significant_decline are similar)
            ath_group = ['at_ath', 'near_ath']
            decline_group = ['mid_decline', 'significant_decline', 'deep_decline']
            
            new_lower = new_lifecycle_sub.lower()
            hist_lower = hist_lifecycle_sub.lower()
            
            if (new_lower in ath_group and hist_lower in ath_group) or \
               (new_lower in decline_group and hist_lower in decline_group):
                score += 2  # Partial match - same group
                details['lifecycle_sub'] = {'match': 'partial', 'new': new_lifecycle_sub, 'hist': hist_lifecycle_sub, 'score': 2}
            else:
                details['lifecycle_sub'] = {'match': False, 'new': new_lifecycle_sub, 'hist': hist_lifecycle_sub, 'score': 0}
        
        # Peak Distance (3%)
        new_peak = new_token.get('peak_distance_pct', 0)
        hist_peak = historical.get('peak_distance_pct', 0)
        
        if new_peak is not None and hist_peak is not None and (new_peak > 0 or hist_peak > 0):
            peak_diff = abs((new_peak or 0) - (hist_peak or 0))
            if peak_diff <= 15:
                closeness = 1 - (peak_diff / 15)
                peak_score = 3 * closeness
                score += peak_score
                details['peak_distance_pct'] = {'match': True, 'diff': peak_diff, 'new_peak': new_peak, 'hist_peak': hist_peak, 'score': peak_score}
            else:
                details['peak_distance_pct'] = {'match': False, 'diff': peak_diff, 'new_peak': new_peak, 'hist_peak': hist_peak, 'score': 0}
        else:
            score += 1  # 🔥 Reduced partial credit
            details['peak_distance_pct'] = {'match': 'no_data', 'score': 1}
        
        # Distance from Support (3%)
        new_dist_support = new_token.get('distance_from_support_pct', 0)
        hist_dist_support = historical.get('distance_from_support_pct', 0)
        
        if new_dist_support is not None and hist_dist_support is not None and (new_dist_support > 0 or hist_dist_support > 0):
            dist_diff = abs((new_dist_support or 0) - (hist_dist_support or 0))
            if dist_diff <= 20:
                closeness = 1 - (dist_diff / 20)
                dist_score = 3 * closeness
                score += dist_score
                details['distance_from_support_pct'] = {'match': True, 'diff': dist_diff, 'new_dist': new_dist_support, 'hist_dist': hist_dist_support, 'score': dist_score}
            else:
                details['distance_from_support_pct'] = {'match': False, 'diff': dist_diff, 'new_dist': new_dist_support, 'hist_dist': hist_dist_support, 'score': 0}
        else:
            score += 1  # 🔥 Reduced partial credit
            details['distance_from_support_pct'] = {'match': 'no_data', 'score': 1}
        
        # Distance from Resistance (3%)
        new_dist_resistance = new_token.get('distance_from_resistance_pct', 0)
        hist_dist_resistance = historical.get('distance_from_resistance_pct', 0)
        
        if new_dist_resistance is not None and hist_dist_resistance is not None and (new_dist_resistance > 0 or hist_dist_resistance > 0):
            dist_diff = abs((new_dist_resistance or 0) - (hist_dist_resistance or 0))
            if dist_diff <= 20:
                closeness = 1 - (dist_diff / 20)
                dist_score = 3 * closeness
                score += dist_score
                details['distance_from_resistance_pct'] = {'match': True, 'diff': dist_diff, 'new_dist': new_dist_resistance, 'hist_dist': hist_dist_resistance, 'score': dist_score}
            else:
                details['distance_from_resistance_pct'] = {'match': False, 'diff': dist_diff, 'new_dist': new_dist_resistance, 'hist_dist': hist_dist_resistance, 'score': 0}
        else:
            score += 1  # 🔥 Reduced partial credit
            details['distance_from_resistance_pct'] = {'match': 'no_data', 'score': 1}
        
        return score, details
    
    def _calculate_security_similarity(
        self,
        new_token: Dict[str, Any],
        historical: Dict[str, Any]
    ) -> Tuple[float, Dict[str, Any]]:
        """
        Security Profile Similarity (15% weight) - 4 sub-factors
        🆕 Dec 9, 2025: Increased from 10% to 15%, removed duplicates
        - Holder concentration same tier: 5%
        - LP lock status match: 4%
        - Wallet cluster risk match: 3%
        - Whale activity tier match: 3%
        """
        score = 0
        details = {}
        
        # Holder Concentration Tier (5%)
        new_concentration = new_token.get('holder_concentration', 0) or new_token.get('top_holder_pct', 0)
        hist_concentration = historical.get('holder_concentration', 0) or historical.get('top_holder_pct', 0)
        
        def get_concentration_tier(pct):
            if pct is None or pct == 0:
                return 'unknown'
            elif pct <= 25:
                return 'low'
            elif pct <= 50:
                return 'medium'
            else:
                return 'high'
        
        new_tier = get_concentration_tier(new_concentration)
        hist_tier = get_concentration_tier(hist_concentration)
        
        if new_tier == hist_tier and new_tier != 'unknown':
            score += 5
            details['holder_concentration'] = {'match': True, 'tier': new_tier, 'new_pct': new_concentration, 'hist_pct': hist_concentration, 'score': 5}
        elif new_tier == 'unknown' or hist_tier == 'unknown':
            score += 2.5
            details['holder_concentration'] = {'match': 'no_data', 'new_tier': new_tier, 'hist_tier': hist_tier, 'score': 2.5}
        else:
            details['holder_concentration'] = {'match': False, 'new_tier': new_tier, 'hist_tier': hist_tier, 'new_pct': new_concentration, 'hist_pct': hist_concentration, 'score': 0}
        
        # LP Lock Status (4%)
        new_lp_locked = new_token.get('lp_locked', True)
        hist_lp_locked = historical.get('lp_locked', True)
        
        if new_lp_locked == hist_lp_locked:
            score += 4
            details['lp_lock_status'] = {'match': True, 'status': 'locked' if new_lp_locked else 'unlocked', 'score': 4}
        else:
            details['lp_lock_status'] = {'match': False, 'new_status': 'locked' if new_lp_locked else 'unlocked', 
                                         'hist_status': 'locked' if hist_lp_locked else 'unlocked', 'score': 0}
        
        # Wallet Cluster Risk (3%)
        new_cluster_risk = new_token.get('cluster_risk', 'none') or 'none'
        hist_cluster_risk = historical.get('cluster_risk', 'none') or 'none'
        
        if new_cluster_risk == hist_cluster_risk:
            score += 3
            details['wallet_cluster_risk'] = {'match': True, 'risk': new_cluster_risk, 'score': 3}
        else:
            if new_cluster_risk in ['none', 'low'] and hist_cluster_risk in ['none', 'low']:
                score += 1.5
                details['wallet_cluster_risk'] = {'match': 'partial', 'new_risk': new_cluster_risk, 'hist_risk': hist_cluster_risk, 'score': 1.5}
            else:
                details['wallet_cluster_risk'] = {'match': False, 'new_risk': new_cluster_risk, 'hist_risk': hist_cluster_risk, 'score': 0}
        
        # Whale Activity Tier (3%) - Critical for understanding large holder behavior
        new_whale_tier = new_token.get('whale_activity_tier', 'neutral') or 'neutral'
        hist_whale_tier = historical.get('whale_activity_tier', 'neutral') or 'neutral'
        
        if new_whale_tier == hist_whale_tier:
            score += 3
            details['whale_activity_tier'] = {'match': True, 'tier': new_whale_tier, 'score': 3}
        elif new_whale_tier == 'neutral' or hist_whale_tier == 'neutral':
            score += 1.5
            details['whale_activity_tier'] = {'match': 'no_data', 'new_tier': new_whale_tier, 'hist_tier': hist_whale_tier, 'score': 1.5}
        else:
            details['whale_activity_tier'] = {'match': False, 'new_tier': new_whale_tier, 'hist_tier': hist_whale_tier, 'score': 0}
        
        return score, details
    
    def find_similar_tokens(
        self,
        new_token: Dict[str, Any],
        historical_tokens: List[Dict[str, Any]],
        min_matches: int = 5
    ) -> Dict[str, Any]:
        """
        Find truly similar tokens from historical database using WINNER-BIASED matching.
        
        🆕 Dec 11, 2025: WINNER-BIASED PATTERN MATCHING
        - Splits historical tokens into PROFITABLE and EXPLORATORY pools
        - Tracks matches from each pool separately
        - Uses Bayesian-weighted win rate: (profitable*3+2)/(profitable*3+exploratory+4)
        - Routes signals based on winner match count, not just overall win rate
        
        Args:
            new_token: Current token data
            historical_tokens: List of historical tokens from database
            min_matches: Minimum number of similar matches required
            
        Returns:
            Dict with similar tokens, win rate, and match statistics
        """
        similar_tokens = []
        all_scores = []
        
        token_name = new_token.get('name', 'Unknown')
        
        # 🆕 Dec 11, 2025: WINNER-BIASED MATCHING - Split historical tokens into pools FIRST
        def is_profitable(token: Dict[str, Any]) -> bool:
            """Check if historical token was profitable"""
            was_profitable = token.get('was_profitable', False)
            final_roi = token.get('final_roi', 0) or 0
            total_roi = token.get('total_roi_pct', 0) or 0
            return was_profitable or final_roi > 0 or total_roi > 0
        
        profitable_pool = [t for t in historical_tokens if is_profitable(t)]
        exploratory_pool = [t for t in historical_tokens if not is_profitable(t)]
        
        logger.info(f"🔍 [WINNER-BIASED] Starting analysis for {token_name}")
        logger.info(f"   Historical pool: {len(profitable_pool)} profitable + {len(exploratory_pool)} exploratory = {len(historical_tokens)} total")
        
        near_miss_count = 0
        best_near_miss = None
        best_near_miss_score = 0
        
        profitable_matches = []
        exploratory_matches = []
        
        for hist_token in historical_tokens:
            result = self.calculate_similarity(new_token, hist_token)
            all_scores.append(result.total_score)
            
            if result.is_similar:
                match_entry = {
                    'token': hist_token,
                    'similarity': result
                }
                similar_tokens.append(match_entry)
                
                if is_profitable(hist_token):
                    profitable_matches.append(match_entry)
                else:
                    exploratory_matches.append(match_entry)
            elif result.total_score >= 40:
                near_miss_count += 1
                if result.total_score > best_near_miss_score:
                    best_near_miss = {
                        'token_name': hist_token.get('token_name', 'Unknown'),
                        'score': result.total_score,
                        'category_matches': result.category_matches,
                        'has_market': result.has_market,
                        'has_technical': result.has_technical,
                        'reason': f'score={result.total_score:.1f}, cats={result.category_matches}, market={result.has_market}, tech={result.has_technical}'
                    }
                    best_near_miss_score = result.total_score
        
        if near_miss_count > 0 and len(similar_tokens) == 0:
            logger.warning(f"⚠️ [SimilarityScorer] {token_name}: 0 matches but {near_miss_count} near-misses found!")
            if best_near_miss:
                logger.warning(f"   Best near-miss: {best_near_miss['token_name']} - {best_near_miss['reason']}")
        
        profitable_match_count = len(profitable_matches)
        exploratory_match_count = len(exploratory_matches)
        total_match_count = len(similar_tokens)
        
        if total_match_count > 0:
            raw_win_rate = profitable_match_count / total_match_count
            weighted_win_rate = (profitable_match_count * 3 + 2) / (profitable_match_count * 3 + exploratory_match_count + 4)
        else:
            raw_win_rate = 0
            weighted_win_rate = 0
        
        logger.info(f"📊 [WINNER-BIASED] Match results:")
        logger.info(f"   Profitable matches: {profitable_match_count}")
        logger.info(f"   Exploratory matches: {exploratory_match_count}")
        logger.info(f"   Raw win rate: {raw_win_rate:.1%}")
        logger.info(f"   Weighted win rate: {weighted_win_rate:.1%}")
        
        apply_penalty = False
        learning_mode = False
        
        if total_match_count == 0:
            signal_routing = 'LEARNING'
            routing_reason = 'No historical analogs - collecting data for new pattern'
            learning_mode = True
            logger.info(f"🆕 [NOVEL PATTERN] {token_name}: No similar historical tokens → LEARNING to collect data")
        elif total_match_count < min_matches:
            signal_routing = 'LEARNING'
            routing_reason = f'Insufficient data ({total_match_count}/{min_matches} matches) - collecting more'
            learning_mode = True
            logger.info(f"📚 [INSUFFICIENT DATA] {token_name}: Only {total_match_count} matches → LEARNING")
        elif profitable_match_count == 0 and exploratory_match_count > 0:
            signal_routing = 'LEARNING'
            routing_reason = f'Similar to losing patterns (0 winners, {exploratory_match_count} losers)'
            learning_mode = True
            logger.warning(f"⚠️ [LOSER PATTERN] {token_name}: Matches {exploratory_match_count} losers, 0 winners → LEARNING")
        elif profitable_match_count > 0 and profitable_match_count < 2:
            # 🔧 FIX Dec 18, 2025: Reduced from 3 to 2 winners needed
            signal_routing = 'LEARNING'
            routing_reason = f'Building winner profile ({profitable_match_count} winners, need 2+)'
            learning_mode = True
            logger.info(f"📈 [BUILDING PROFILE] {token_name}: {profitable_match_count} winner matches (need 2+) → LEARNING")
        elif profitable_match_count >= 2 and weighted_win_rate >= 0.60:
            # 🔧 FIX Dec 26, 2025: Raised from 45% to 60% WR for stricter signal quality
            signal_routing = 'BUY_CANDIDATE'
            routing_reason = f'Strong winner match: {profitable_match_count} winners ({weighted_win_rate:.0%} weighted win rate)'
            learning_mode = False
            logger.info(f"✅ [BUY CANDIDATE] {token_name}: {profitable_match_count} winner matches, {weighted_win_rate:.0%} weighted WR → BUY")
        elif profitable_match_count >= 2 and weighted_win_rate >= 0.45:
            # 🆕 Dec 26, 2025: 45-59% win rate = LEARNING (was BUY before)
            signal_routing = 'LEARNING'
            routing_reason = f'Moderate win rate ({weighted_win_rate:.0%} < 60% required for BUY)'
            learning_mode = True
            logger.info(f"📊 [MODERATE WR] {token_name}: {weighted_win_rate:.0%} win rate < 60% threshold → LEARNING")
        else:
            signal_routing = 'LEARNING'
            routing_reason = f'Moderate pattern ({profitable_match_count} winners, {weighted_win_rate:.0%} weighted WR)'
            learning_mode = True
            logger.info(f"📊 [MODERATE] {token_name}: {profitable_match_count} winners but {weighted_win_rate:.0%} WR → LEARNING")
        
        avg_score = sum(all_scores) / len(all_scores) if all_scores else 0
        
        # Calculate average category matches from similar tokens
        avg_category_matches = 0
        avg_breakdown = {}  # 🆕 Dec 7, 2025: Per-category score averages for AI learning
        if similar_tokens:
            # 🔥 FIX Dec 8, 2025: Guard against missing similarity or category_matches
            total_categories = sum(
                getattr(m.get('similarity'), 'category_matches', 0) or 0 
                for m in similar_tokens
            )
            avg_category_matches = total_categories / len(similar_tokens)
            
            # 🆕 Dec 7, 2025: Calculate average per-category scores for AI learning
            category_totals = {'market': 0, 'technical': 0, 'social': 0, 'lifecycle': 0, 'security': 0}
            matched_category_counts = {'market': 0, 'technical': 0, 'social': 0, 'lifecycle': 0, 'security': 0}
            
            # 🆕 Dec 8, 2025: Aggregate sub-factor details for full AI learning
            # Define all sub-factors per category (must match keys in _calculate_*_similarity methods)
            # 🔥 UPDATED Dec 9, 2025: Expanded to 25 sub-factors - Added 3 new indicators
            # market(5) + technical(7) + social(4) + lifecycle(5) + security(4) = 25 total
            # NEW: dex_pair_count (market), price_velocity (technical), whale_activity_tier (security)
            subfactor_keys = {
                'market': ['market_cap', 'liquidity_ratio', 'volume', 'vol_mc_ratio', 'dex_pair_count'],
                'technical': ['candlestick', 'chart_formation', 'trend', 'entry_position', 'rsi_signal', 'fibonacci', 'price_velocity'],
                'social': ['social_score', 'tweets', 'users', 'influencer_presence'],
                'lifecycle': ['token_age', 'lifecycle_stage', 'peak_distance_pct', 'distance_from_support_pct', 'distance_from_resistance_pct'],
                'security': ['holder_concentration', 'lp_lock_status', 'wallet_cluster_risk', 'whale_activity_tier']
            }
            
            # Initialize sub-factor aggregation
            subfactor_totals = {}
            subfactor_match_counts = {}
            for cat, subfactors in subfactor_keys.items():
                subfactor_totals[cat] = {sf: 0.0 for sf in subfactors}
                subfactor_match_counts[cat] = {sf: 0 for sf in subfactors}
            
            # 🆕 Dec 8, 2025: Track pattern statistics for AI learning
            # This tracks which specific candlestick patterns and chart formations appear in similar winning/losing tokens
            pattern_stats = {
                'candlestick_patterns': {},  # {pattern_name: {count, win_count, win_rate}}
                'chart_formations': {}  # {formation_name: {count, win_count, win_rate}}
            }
            
            for m in similar_tokens:
                # 🔥 FIX Dec 8, 2025: Guard against matches missing breakdown/matched_categories
                sim = m.get('similarity')
                if sim is None:
                    continue
                breakdown = getattr(sim, 'breakdown', None) or {}
                matched_cats = getattr(sim, 'matched_categories', None) or []
                details = getattr(sim, 'details', None) or {}
                
                for cat in category_totals:
                    category_totals[cat] += breakdown.get(cat, 0)
                for cat in matched_cats:
                    if cat in matched_category_counts:
                        matched_category_counts[cat] += 1
                
                # 🆕 Dec 8, 2025: Aggregate sub-factor details
                token_roi = m['token'].get('total_roi_pct', 0) or 0
                is_winner = token_roi > 0
                
                for cat, cat_details in details.items():
                    if cat not in subfactor_keys:
                        continue
                    if not isinstance(cat_details, dict):
                        continue
                    for sf, sf_data in cat_details.items():
                        if sf not in subfactor_totals.get(cat, {}):
                            continue
                        if isinstance(sf_data, dict):
                            # Extract score and match status
                            sf_score = sf_data.get('score', 0) or 0
                            sf_matched = sf_data.get('match', False)
                            subfactor_totals[cat][sf] += sf_score
                            if sf_matched and sf_matched != False and sf_matched != 'no_data':
                                subfactor_match_counts[cat][sf] += 1
                            
                            # 🆕 Dec 8, 2025: Track specific pattern names for pattern_stats
                            if sf == 'candlestick':
                                pattern_name = sf_data.get('hist_pattern') or sf_data.get('pattern', '')
                                if pattern_name and pattern_name != 'unknown':
                                    if pattern_name not in pattern_stats['candlestick_patterns']:
                                        pattern_stats['candlestick_patterns'][pattern_name] = {'count': 0, 'win_count': 0}
                                    pattern_stats['candlestick_patterns'][pattern_name]['count'] += 1
                                    if is_winner:
                                        pattern_stats['candlestick_patterns'][pattern_name]['win_count'] += 1
                            
                            elif sf == 'chart_formation':
                                formation_name = sf_data.get('hist_formation') or sf_data.get('formation', '')
                                if formation_name and formation_name != 'none':
                                    if formation_name not in pattern_stats['chart_formations']:
                                        pattern_stats['chart_formations'][formation_name] = {'count': 0, 'win_count': 0}
                                    pattern_stats['chart_formations'][formation_name]['count'] += 1
                                    if is_winner:
                                        pattern_stats['chart_formations'][formation_name]['win_count'] += 1
            
            num_similar = len(similar_tokens)
            
            # 🆕 Dec 8, 2025: Build detail_matrix with average scores and match rates per sub-factor
            detail_matrix = {}
            for cat, subfactors in subfactor_keys.items():
                detail_matrix[cat] = {}
                for sf in subfactors:
                    avg_score = round(subfactor_totals[cat][sf] / num_similar, 2) if num_similar > 0 else 0
                    match_count = subfactor_match_counts[cat][sf]
                    match_rate = round(match_count / num_similar * 100, 1) if num_similar > 0 else 0
                    detail_matrix[cat][sf] = {
                        'avg_score': avg_score,
                        'match_count': match_count,
                        'match_rate': match_rate
                    }
            
            # 🆕 Dec 8, 2025: Calculate win rates for pattern_stats
            for pattern_name, stats in pattern_stats['candlestick_patterns'].items():
                if stats['count'] > 0:
                    stats['win_rate'] = round(stats['win_count'] / stats['count'] * 100, 1)
                else:
                    stats['win_rate'] = 0
            
            for formation_name, stats in pattern_stats['chart_formations'].items():
                if stats['count'] > 0:
                    stats['win_rate'] = round(stats['win_count'] / stats['count'] * 100, 1)
                else:
                    stats['win_rate'] = 0
            
            avg_breakdown = {
                'market': round(category_totals['market'] / num_similar, 1),
                'technical': round(category_totals['technical'] / num_similar, 1),
                'social': round(category_totals['social'] / num_similar, 1),
                'lifecycle': round(category_totals['lifecycle'] / num_similar, 1),
                'security': round(category_totals['security'] / num_similar, 1),
                'matched_category_counts': matched_category_counts,
                'num_similar_tokens': num_similar,
                'detail_matrix': detail_matrix,  # 🆕 Dec 8, 2025: Full sub-factor breakdown for AI learning
                'pattern_stats': pattern_stats  # 🆕 Dec 8, 2025: Pattern-level win rate tracking
            }
            logger.info(f"📊 [BREAKDOWN] Avg per category: M={avg_breakdown['market']:.1f} T={avg_breakdown['technical']:.1f} S={avg_breakdown['social']:.1f} L={avg_breakdown['lifecycle']:.1f} Sec={avg_breakdown['security']:.1f}")
            logger.info(f"📊 [DETAIL_MATRIX] Sub-factors captured: {sum(len(v) for v in detail_matrix.values())} indicators across 5 categories")
            logger.info(f"📊 [PATTERN_STATS] Candlestick patterns: {len(pattern_stats['candlestick_patterns'])}, Chart formations: {len(pattern_stats['chart_formations'])}")
        
        # Log comprehensive results
        logger.info(f"📊 [SimilarityScorer] Results for {token_name}:")
        logger.info(f"   Similar tokens found: {total_match_count}/{len(historical_tokens)}")
        logger.info(f"   Profitable matches: {profitable_match_count}, Exploratory: {exploratory_match_count}")
        logger.info(f"   Raw win rate: {raw_win_rate:.1%}, Weighted: {weighted_win_rate:.1%}")
        logger.info(f"   Signal routing: {signal_routing}")
        logger.info(f"   Reason: {routing_reason}")
        
        # Log top 3 matches for debugging
        if similar_tokens:
            logger.info(f"   Top similar matches:")
            for i, match in enumerate(similar_tokens[:3], 1):
                t = match['token']
                s = match['similarity']
                roi = t.get('total_roi_pct', t.get('final_roi', 0)) or 0
                is_winner = "✅" if roi > 0 else "❌"
                logger.info(f"     #{i}: {t.get('token_name', 'Unknown')} | Score: {s.total_score:.0f} | ROI: {roi:+.1f}% {is_winner}")
        
        return {
            'similar_count': total_match_count,
            'total_compared': len(historical_tokens),
            'win_rate': weighted_win_rate,
            'raw_win_rate': raw_win_rate,
            'profitable_match_count': profitable_match_count,
            'exploratory_match_count': exploratory_match_count,
            'profitable_pool_size': len(profitable_pool),
            'exploratory_pool_size': len(exploratory_pool),
            'avg_score': avg_score,
            'avg_category_matches': avg_category_matches,
            'avg_breakdown': avg_breakdown,
            'signal_routing': signal_routing,
            'routing_reason': routing_reason,
            'apply_penalty': apply_penalty,
            'learning_mode': learning_mode,
            'similar_tokens': similar_tokens[:10]
        }


# Singleton instance
similarity_scorer = SimilarityScorer()


def find_similar_patterns(
    new_token: Dict[str, Any],
    historical_tokens: List[Dict[str, Any]]
) -> Dict[str, Any]:
    """
    Convenience function for finding similar patterns.
    
    This replaces the old loose matching in super_ai_engine.
    """
    return similarity_scorer.find_similar_tokens(new_token, historical_tokens)

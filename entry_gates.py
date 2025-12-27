"""
Entry Gates - Pre-SuperAI filtering for smart entries

Dec 26, 2025 - Created to prevent bad buy signals

These gates are applied BEFORE SuperAI analysis to filter out tokens that:
1. Have already pumped (near 24h ATH)
2. Have insufficient volume (low activity)
3. Have poor historical win rates
4. Are in bearish technical setups (descending resistance)

Gate failures are logged but don't prevent LEARNING signals - 
they only block actual BUY signals to avoid bad entries.
"""

import logging
from typing import Dict, Any, Tuple, List

logger = logging.getLogger("entry_gates")

# Gate Configuration
GATE_CONFIG = {
    # ATH Proximity Gate: Block if price is within X% of 24h ATH
    'ath_proximity_threshold_pct': 25.0,  # Don't enter if within 25% of ATH
    
    # Minimum Volume Gate
    'min_volume_5min_usd': 5000,  # Minimum $5K 5min volume
    'min_volume_mc_ratio_pct': 3.0,  # OR at least 3% of MC traded in 5min
    
    # Win Rate Gate
    'min_weighted_win_rate_pct': 60.0,  # Minimum 60% weighted win rate
    
    # Diagonal Resistance Gate
    'max_diagonal_pressure': -0.3,  # Block if diagonal pressure below this (bearish)
    'block_descending_resistance': True,  # Block when descending resistance detected
    
    # Technical Structure Gate (Dec 27, 2025)
    # Require visible technical structure (support OR trendline) before allowing entry
    # Tokens with no structure look like pump-and-dumps: went up for no reason, will crash for no reason
    'require_technical_structure': True,  # Require at least support OR trendline
    'min_support_touches': 1,  # Minimum number of support level touches to consider valid
}


class EntryGates:
    """
    Smart entry filtering system
    
    Applies technical and quality gates BEFORE SuperAI analysis
    to prevent entering tokens that are likely to fail.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or GATE_CONFIG
        logger.info("🚪 Entry Gates initialized with smart entry filtering")
    
    def evaluate(self, token_data: Dict[str, Any], 
                 chart_data: Dict[str, Any] = None,
                 pattern_match_data: Dict[str, Any] = None) -> Tuple[bool, List[str]]:
        """
        Evaluate all entry gates for a token
        
        Args:
            token_data: Token information including price, volume, market cap
            chart_data: Chart analysis results (support/resistance, trendlines)
            pattern_match_data: Historical pattern matching results (win rates)
            
        Returns:
            Tuple of (passed: bool, rejection_reasons: List[str])
            If passed=False, rejection_reasons explains why
        """
        rejection_reasons = []
        token_name = token_data.get('name', 'Unknown')
        
        logger.info(f"🚪 Evaluating entry gates for {token_name}...")
        
        # Gate 1: ATH Proximity Check
        ath_result = self._check_ath_proximity(token_data, chart_data)
        if not ath_result[0]:
            rejection_reasons.append(ath_result[1])
        
        # Gate 2: Minimum Volume Check
        volume_result = self._check_minimum_volume(token_data)
        if not volume_result[0]:
            rejection_reasons.append(volume_result[1])
        
        # Gate 3: Win Rate Check - DISABLED (handled by similarity_scorer.py instead)
        # The weighted win rate is calculated inside SuperAI/similarity_scorer, so we
        # enforce the 60% minimum there rather than duplicating the calculation here
        # win_rate_result = self._check_win_rate(pattern_match_data)
        # if not win_rate_result[0]:
        #     rejection_reasons.append(win_rate_result[1])
        
        # Gate 4: Technical Setup Check (Diagonal Resistance)
        technical_result = self._check_technical_setup(token_data, chart_data)
        if not technical_result[0]:
            rejection_reasons.append(technical_result[1])
        
        # Gate 5: Technical Structure Required (Dec 27, 2025)
        # Tokens with no support/trendlines look like pump-and-dumps
        structure_result = self._check_technical_structure(token_data, chart_data)
        if not structure_result[0]:
            rejection_reasons.append(structure_result[1])
        
        # Determine final result
        passed = len(rejection_reasons) == 0
        
        if passed:
            logger.info(f"✅ All entry gates PASSED for {token_name}")
        else:
            logger.warning(f"🚫 Entry gates FAILED for {token_name}: {', '.join(rejection_reasons)}")
        
        return passed, rejection_reasons
    
    def _check_ath_proximity(self, token_data: Dict[str, Any], 
                              chart_data: Dict[str, Any] = None) -> Tuple[bool, str]:
        """
        Gate 1: ATH Proximity Check
        
        Don't enter if price is within X% of 24h ATH (already pumped)
        """
        threshold = self.config['ath_proximity_threshold_pct']
        
        # Try to get ATH data from chart_data or token_data
        current_price = token_data.get('current_price', 0)
        
        # Get 24h high from various sources
        ath_24h = (
            chart_data.get('ath_24h', 0) if chart_data else 0 or
            token_data.get('price_24h_high', 0) or
            token_data.get('ath_price', 0) or
            token_data.get('high_24h', 0)
        )
        
        # Also check peak_distance_pct if available (already calculated)
        peak_distance = chart_data.get('peak_distance_pct', 100) if chart_data else 100
        
        if current_price <= 0:
            logger.debug(f"   ATH Gate: No price data, SKIPPING")
            return True, ""  # Skip if no price data
        
        if ath_24h > 0:
            # Calculate how far from ATH
            distance_from_ath_pct = ((ath_24h - current_price) / ath_24h) * 100
            
            if distance_from_ath_pct < threshold:
                reason = f"ATH_PROXIMITY: Only {distance_from_ath_pct:.1f}% below 24h ATH (need >{threshold:.0f}%)"
                logger.warning(f"   🚫 {reason}")
                return False, reason
            else:
                logger.info(f"   ✅ ATH Gate: {distance_from_ath_pct:.1f}% below ATH (threshold: {threshold:.0f}%)")
                return True, ""
        
        # Fallback: Use peak_distance_pct if available
        if peak_distance < threshold:
            reason = f"ATH_PROXIMITY: Peak distance {peak_distance:.1f}% too close (need >{threshold:.0f}%)"
            logger.warning(f"   🚫 {reason}")
            return False, reason
        
        logger.debug(f"   ATH Gate: No ATH data, PASSING (be lenient)")
        return True, ""  # No ATH data - be lenient
    
    def _check_minimum_volume(self, token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Gate 2: Minimum Volume Check
        
        Require either:
        - $5K+ in 5-minute volume, OR
        - 3%+ of market cap traded in 5 minutes
        """
        min_volume = self.config['min_volume_5min_usd']
        min_ratio = self.config['min_volume_mc_ratio_pct']
        
        volume_5min = token_data.get('volume_5min', 0) or token_data.get('vol_5min', 0) or 0
        market_cap = token_data.get('market_cap', 0) or 0
        
        # Check absolute volume
        if volume_5min >= min_volume:
            logger.info(f"   ✅ Volume Gate: ${volume_5min:,.0f} (≥${min_volume:,.0f})")
            return True, ""
        
        # Check volume/MC ratio
        if market_cap > 0:
            volume_ratio = (volume_5min / market_cap) * 100
            if volume_ratio >= min_ratio:
                logger.info(f"   ✅ Volume Gate: {volume_ratio:.1f}% of MC (≥{min_ratio:.1f}%)")
                return True, ""
            
            reason = f"LOW_VOLUME: ${volume_5min:,.0f} 5min vol ({volume_ratio:.1f}% of MC) - need ${min_volume:,.0f} or {min_ratio:.1f}%"
            logger.warning(f"   🚫 {reason}")
            return False, reason
        
        # Volume too low and can't check ratio
        if volume_5min < min_volume:
            reason = f"LOW_VOLUME: ${volume_5min:,.0f} 5min vol (need ${min_volume:,.0f})"
            logger.warning(f"   🚫 {reason}")
            return False, reason
        
        return True, ""
    
    def _check_win_rate(self, pattern_match_data: Dict[str, Any] = None) -> Tuple[bool, str]:
        """
        Gate 3: Win Rate Check
        
        Require 60%+ weighted win rate from historical pattern matching
        """
        min_win_rate = self.config['min_weighted_win_rate_pct']
        
        if not pattern_match_data:
            logger.debug(f"   Win Rate Gate: No pattern data, PASSING")
            return True, ""  # No pattern data - let SuperAI decide
        
        # Get weighted win rate
        weighted_win_rate = (
            pattern_match_data.get('weighted_win_rate', 0) or
            pattern_match_data.get('win_rate', 0) or
            pattern_match_data.get('weighted_wr', 0) or 0
        )
        
        # Convert to percentage if needed
        if weighted_win_rate <= 1.0:
            weighted_win_rate *= 100
        
        if weighted_win_rate < min_win_rate:
            reason = f"LOW_WIN_RATE: {weighted_win_rate:.0f}% weighted WR (need ≥{min_win_rate:.0f}%)"
            logger.warning(f"   🚫 {reason}")
            return False, reason
        
        logger.info(f"   ✅ Win Rate Gate: {weighted_win_rate:.0f}% (≥{min_win_rate:.0f}%)")
        return True, ""
    
    def _check_technical_setup(self, token_data: Dict[str, Any],
                                chart_data: Dict[str, Any] = None) -> Tuple[bool, str]:
        """
        Gate 4: Technical Setup Check
        
        Block entries with bearish technical setups:
        - Descending resistance pressing down
        - Strong bearish diagonal pressure
        - Price at/near resistance (not support)
        """
        # Check diagonal pressure (from our new trendline detection)
        diagonal_pressure = (
            (chart_data.get('diagonal_pressure', 0) if chart_data else 0) or
            token_data.get('diagonal_pressure', 0) or 0
        )
        
        max_pressure = self.config['max_diagonal_pressure']
        
        if diagonal_pressure < max_pressure:
            reason = f"BEARISH_DIAGONAL: Diagonal pressure {diagonal_pressure:.2f} (threshold: {max_pressure:.2f})"
            logger.warning(f"   🚫 {reason}")
            return False, reason
        
        # Check for descending resistance detection
        if self.config['block_descending_resistance']:
            descending_resistance = (
                (chart_data.get('descending_resistance') if chart_data else None) or
                token_data.get('descending_resistance')
            )
            
            if descending_resistance:
                # Only block if close to resistance
                distance_to_resistance = descending_resistance.get('distance_pct', 100)
                if distance_to_resistance <= 10:  # Within 10% of descending resistance
                    reason = f"DESCENDING_RESISTANCE: {distance_to_resistance:.1f}% to descending resistance line"
                    logger.warning(f"   🚫 {reason}")
                    return False, reason
        
        # Check support/resistance proximity
        resistance_proximity = (
            (chart_data.get('resistance_proximity', 'unknown') if chart_data else 'unknown') or
            token_data.get('resistance_proximity', 'unknown')
        )
        support_proximity = (
            (chart_data.get('support_proximity', 'unknown') if chart_data else 'unknown') or
            token_data.get('support_proximity', 'unknown')
        )
        
        # Bad: At resistance, far from support
        if resistance_proximity in ['near', 'at_resistance'] and support_proximity in ['far', 'unknown']:
            reason = f"BAD_SETUP: Near resistance ({resistance_proximity}), far from support ({support_proximity})"
            logger.warning(f"   🚫 {reason}")
            return False, reason
        
        # Good: Near support (bullish bounce potential)
        if support_proximity in ['near', 'at_support']:
            logger.info(f"   ✅ Technical Gate: Near support (good entry)")
        else:
            logger.info(f"   ✅ Technical Gate: Acceptable setup")
        
        return True, ""
    
    def _check_technical_structure(self, token_data: Dict[str, Any],
                                    chart_data: Dict[str, Any] = None) -> Tuple[bool, str]:
        """
        Gate 5: Technical Structure Required (Dec 27, 2025)
        
        Tokens need at least ONE of:
        - Visible support level (price has bounced there before)
        - Visible ascending trendline (uptrend structure)
        - Visible horizontal consolidation pattern
        
        Tokens with NO structure = pure pump, no reason to hold, will crash randomly.
        Examples of structureless tokens: Mochi, Bean, Candy, SAFU
        
        This is different from Gate 4 which blocks bearish setups.
        This gate requires PRESENCE of structure, not absence of bearish.
        """
        if not self.config.get('require_technical_structure', True):
            return True, ""
        
        has_support = False
        has_trendline = False
        has_pattern = False
        
        # Check for support levels
        support_levels = (
            (chart_data.get('support_levels') if chart_data else None) or
            token_data.get('support_levels') or []
        )
        support_proximity = (
            (chart_data.get('support_proximity', 'unknown') if chart_data else 'unknown') or
            token_data.get('support_proximity', 'unknown')
        )
        
        if support_levels and len(support_levels) >= self.config.get('min_support_touches', 1):
            has_support = True
        elif support_proximity in ['near', 'at_support']:
            has_support = True  # Proximity indicates support exists
        
        # Check for ascending trendline
        ascending_support = (
            (chart_data.get('ascending_support') if chart_data else None) or
            token_data.get('ascending_support') or False
        )
        diagonal_pressure = (
            (chart_data.get('diagonal_pressure', 0) if chart_data else 0) or
            token_data.get('diagonal_pressure', 0)
        )
        
        # Ascending trendline = bullish structure
        if ascending_support or diagonal_pressure > 0.3:
            has_trendline = True
        
        # Check for chart patterns (triangle, channel, consolidation)
        patterns = (
            (chart_data.get('patterns') if chart_data else None) or
            token_data.get('chart_patterns') or []
        )
        pattern_detected = (
            (chart_data.get('pattern_detected') if chart_data else None) or
            token_data.get('pattern_detected')
        )
        
        if patterns or pattern_detected:
            has_pattern = True
        
        # Need at least ONE form of structure
        if has_support or has_trendline or has_pattern:
            structure_type = []
            if has_support:
                structure_type.append("support")
            if has_trendline:
                structure_type.append("trendline")
            if has_pattern:
                structure_type.append("pattern")
            
            logger.info(f"   ✅ Structure Gate: Has {', '.join(structure_type)}")
            return True, ""
        
        # No structure detected - this looks like a pure pump
        reason = "NO_STRUCTURE: No support/trendline/pattern detected (pump-and-dump risk)"
        logger.warning(f"   🚫 {reason}")
        return False, reason


# Singleton instance
entry_gates = EntryGates()


def evaluate_entry(token_data: Dict[str, Any],
                   chart_data: Dict[str, Any] = None,
                   pattern_match_data: Dict[str, Any] = None) -> Tuple[bool, List[str]]:
    """
    Convenience function to evaluate entry gates
    
    Returns:
        Tuple of (passed: bool, rejection_reasons: List[str])
    """
    return entry_gates.evaluate(token_data, chart_data, pattern_match_data)

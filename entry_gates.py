"""
Entry Gates - Pre-SuperAI filtering for smart entries

Dec 26, 2025 - Created to prevent bad buy signals

These gates are applied BEFORE SuperAI analysis to filter out tokens that:
1. Have already pumped (near 24h ATH)
2. Have insufficient volume (low activity)
3. Have poor historical win rates
4. Are in bearish technical setups (descending resistance)

🔥 Jan 3, 2026 CRITICAL FIX: Gate enforcement now applies to ALL signals
Previously: Gate failures only blocked BUY signals, LEARNING signals bypassed gates
Now: "Hard block" gates (RSI, Wyckoff, Continuation) block ALL signals including LEARNING

Hard blocks (block ALL signals):
- RSI_DATA_UNAVAILABLE, RSI_OVERBOUGHT
- WYCKOFF_BLOCK, WYCKOFF_ERROR
- CONTINUATION_NO_DATA, CONTINUATION_BLOCK, CONTINUATION_ERROR
- NO_STRUCTURE, PURE_PUMP (Jan 4, 2026 fix - was soft block, now HARD)

Soft blocks (only downgrade BUY → LEARNING):
- ATH proximity, low volume
- Wyckoff score 26-50 (weak but not blocking)
"""

import logging
from typing import Dict, Any, Tuple, List, Optional

logger = logging.getLogger("entry_gates")

try:
    from logging_utils import log_entry_summary, log_rejection_to_db
    LOGGING_UTILS_AVAILABLE = True
    logger.info("✅ [ENTRY_GATES] log_rejection_to_db imported successfully")
except ImportError as e:
    LOGGING_UTILS_AVAILABLE = False
    log_rejection_to_db = None
    logger.warning(f"⚠️ [ENTRY_GATES] Failed to import log_rejection_to_db: {e}")

try:
    from structure_gate import structure_gate, StructureQuality
    STRUCTURE_GATE_AVAILABLE = True
except ImportError:
    STRUCTURE_GATE_AVAILABLE = False
    logger.warning("⚠️ structure_gate not available - Wyckoff-lite detection disabled")

try:
    from continuation_gate import continuation_gate, ContinuationDecision
    CONTINUATION_GATE_AVAILABLE = True
except ImportError:
    CONTINUATION_GATE_AVAILABLE = False
    logger.warning("⚠️ continuation_gate not available - Late-stage pump filtering disabled")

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
    # 🔥 Dec 29, 2025: Strengthened support validation (was 1 touch = too weak)
    'min_support_touches': 2,  # Minimum number of support level touches (2 = tested)
    'require_sharp_bounce': True,  # Prefer sharp bounces over slow hovers
    'detect_pure_pumps': True,  # Flag tokens with no pullback as high risk
    
    # 🔥 Wyckoff-Lite Structure Gate (Dec 29, 2025) - NEW
    # Deep analysis of price structure to detect pure pump-and-dumps
    # Uses consolidation ratio, pump speed, support touches, base width
    'enable_wyckoff_gate': True,  # Enable Wyckoff-lite structure analysis
    'wyckoff_block_threshold': 25,  # Score 0-25 = block (pure pump-dump)
    'wyckoff_learning_only_threshold': 50,  # Score 26-50 = learning only, no BUY
    
    # 🆕 RSI Overbought Gate (Jan 1, 2026) - CRITICAL for pump-dump detection
    # Block entry when RSI > 80 (extremely overbought = high dump risk)
    # For memecoins, RSI > 80 is the threshold (not 70) due to volatility
    'enable_rsi_gate': True,  # Enable RSI overbought check
    'rsi_overbought_threshold': 80,  # Block if RSI > 80
    
    # 🆕 Continuation Probability Gate (Jan 3, 2026)
    # Block late-stage pump entries with no reset structure
    # Only activates after detecting a significant recent pump
    'enable_continuation_gate': True,  # Enable late-stage pump filtering
    
    # 🆕 Pump Speed Gate (Jan 7, 2026) - HARD BLOCK
    # Block tokens that pumped too fast recently (likely pump & dump in progress)
    # User requirement: No entries after vertical pumps with no consolidation
    'enable_pump_speed_gate': True,  # Enable pump speed detection
    'pump_speed_20min_threshold_pct': 80.0,  # Block if +80% in <20 min
    'pump_speed_40min_threshold_pct': 120.0,  # Block if +120% in <40 min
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
                 pattern_match_data: Dict[str, Any] = None) -> Tuple[bool, List[str], bool]:
        """
        Evaluate all entry gates for a token
        
        Args:
            token_data: Token information including price, volume, market cap
            chart_data: Chart analysis results (support/resistance, trendlines)
            pattern_match_data: Historical pattern matching results (win rates)
            
        Returns:
            Tuple of (passed: bool, rejection_reasons: List[str], is_hard_block: bool)
            - passed=False means at least one gate failed
            - rejection_reasons explains why
            - is_hard_block=True means NO signal should be sent (not even LEARNING)
            
        🔥 Jan 3, 2026: Added is_hard_block to enforce gates on ALL signals
        Hard block gates: RSI, Wyckoff, Continuation (safety-critical)
        Soft block gates: ATH, Volume, Technical structure (can still collect LEARNING data)
        """
        rejection_reasons = []
        hard_block_reasons = []  # 🔥 NEW: Track which rejections are hard blocks
        token_name = token_data.get('name', 'Unknown')
        
        logger.info(f"🚪 Evaluating entry gates for {token_name}...")
        
        # Gate 1: ATH Proximity Check (SOFT - can still learn from near-ATH tokens)
        ath_result = self._check_ath_proximity(token_data, chart_data)
        if not ath_result[0]:
            rejection_reasons.append(ath_result[1])
            # SOFT block - learning allowed
        
        # Gate 2: Minimum Volume Check (SOFT - low volume doesn't mean rug)
        volume_result = self._check_minimum_volume(token_data)
        if not volume_result[0]:
            rejection_reasons.append(volume_result[1])
            # SOFT block - learning allowed
        
        # Gate 3: Win Rate Check - DISABLED (handled by similarity_scorer.py instead)
        # The weighted win rate is calculated inside SuperAI/similarity_scorer, so we
        # enforce the 60% minimum there rather than duplicating the calculation here
        # win_rate_result = self._check_win_rate(pattern_match_data)
        # if not win_rate_result[0]:
        #     rejection_reasons.append(win_rate_result[1])
        
        # Gate 4: Technical Setup Check (SOFT - diagonal resistance is a warning)
        technical_result = self._check_technical_setup(token_data, chart_data)
        if not technical_result[0]:
            rejection_reasons.append(technical_result[1])
            # SOFT block - learning allowed
        
        # Gate 5: Technical Structure Required (🔥 HARD BLOCK - no structure = pump-and-dump risk)
        # Jan 4, 2026 FIX: Changed from SOFT to HARD block after niggerfish incident
        # Token with NO_STRUCTURE passed as LEARNING, got monitored, and crashed -90%
        structure_result = self._check_technical_structure(token_data, chart_data)
        if not structure_result[0]:
            # 🔥 Guard against None reason (architect review fix)
            structure_reason = structure_result[1] or ''
            if structure_reason:
                rejection_reasons.append(structure_reason)
            # 🔥 HARD block - Structure gate failure blocks ALL signals (NO_STRUCTURE or PURE_PUMP)
            if 'NO_STRUCTURE' in structure_reason or 'PURE_PUMP' in structure_reason:
                hard_block_reasons.append(structure_reason)
                logger.warning(f"   🛑 HARD BLOCK (Structure): {token_name} - No signal will be sent")
        
        # Gate 6: Wyckoff-Lite Structure Gate (🔥 HARD BLOCK - pump-dump detection is critical)
        candle_data = token_data.get('candle_data') or (chart_data.get('candle_data') if chart_data else None)
        wyckoff_result = self._check_wyckoff_structure(candle_data, token_data)
        if not wyckoff_result[0]:
            rejection_reasons.append(wyckoff_result[1])
            # 🔥 HARD block - Wyckoff gate failure blocks ALL signals
            if 'WYCKOFF_BLOCK' in wyckoff_result[1] or 'WYCKOFF_ERROR' in wyckoff_result[1]:
                hard_block_reasons.append(wyckoff_result[1])
                logger.warning(f"   🛑 HARD BLOCK (Wyckoff): {token_name} - No signal will be sent")
        
        # Gate 7: RSI Overbought Gate (🔥 HARD BLOCK - overbought = high dump risk)
        rsi_result = self._check_rsi_overbought(chart_data, token_data)
        if not rsi_result[0]:
            rejection_reasons.append(rsi_result[1])
            # 🔥 HARD block - RSI gate failure blocks ALL signals
            hard_block_reasons.append(rsi_result[1])
            logger.warning(f"   🛑 HARD BLOCK (RSI): {token_name} - No signal will be sent")
        
        # Gate 8: Continuation Probability Gate (🔥 HARD BLOCK - late pump = high loss risk)
        continuation_result = self._check_continuation_probability(candle_data, token_data)
        if not continuation_result[0]:
            rejection_reasons.append(continuation_result[1])
            # 🔥 HARD block - Continuation gate failure blocks ALL signals
            hard_block_reasons.append(continuation_result[1])
            logger.warning(f"   🛑 HARD BLOCK (Continuation): {token_name} - No signal will be sent")
        
        # Gate 9: Pump Speed Gate (🔥 HARD BLOCK - vertical pump = dump imminent)
        pump_speed_result = self._check_pump_speed(candle_data, token_data, chart_data)
        if not pump_speed_result[0]:
            rejection_reasons.append(pump_speed_result[1])
            # 🔥 HARD block - Pump speed gate failure blocks ALL signals
            hard_block_reasons.append(pump_speed_result[1])
            logger.warning(f"   🛑 HARD BLOCK (Pump Speed): {token_name} - No signal will be sent")
        
        # Determine final result
        passed = len(rejection_reasons) == 0
        is_hard_block = len(hard_block_reasons) > 0  # 🔥 NEW: True if any hard block
        
        # Store hard block info in token_data for downstream use
        token_data['entry_gate_hard_block'] = is_hard_block
        token_data['entry_gate_hard_block_reasons'] = hard_block_reasons
        
        # 🔥 UNIFIED LOGGING: Single summary log line for easy debugging
        # Format: [TOKEN | ENTRY | SUMMARY | RESULT]
        all_gates = ['ATH', 'VOLUME', 'TECHNICAL', 'STRUCTURE', 'WYCKOFF', 'RSI', 'CONTINUATION', 'PUMP_SPEED']
        passed_gates = [g for g in all_gates if not any(g in r.upper() for r in rejection_reasons)]
        failed_gates = [r.split(':')[0] for r in rejection_reasons if r not in hard_block_reasons]
        
        # 🔥 UNIFIED DECISION LOGGING (Jan 7, 2026)
        # Use DecisionLogger for consistent, queryable output
        try:
            from decision_logger import DecisionLogger
            if passed:
                DecisionLogger.entry_gate_pass(
                    token_id=token_name,
                    gate_name="SUMMARY",
                    reason=f"All gates passed ({len(passed_gates)} gates)",
                    details={'gates': ', '.join(passed_gates[:4])}
                )
            elif is_hard_block:
                DecisionLogger.entry_gate_block(
                    token_id=token_name,
                    gate_name="SUMMARY",
                    reason='; '.join(hard_block_reasons)[:100],
                    details={'hard_blocks': len(hard_block_reasons)}
                )
            else:
                # Soft fail = LEARNING signal
                DecisionLogger.log_decision(
                    token_id=token_name,
                    stage="ENTRY | SUMMARY",
                    decision="📚 LEARNING",
                    reason=f"Soft fails: {'; '.join(rejection_reasons)[:80]}"
                )
        except ImportError:
            pass
        
        # Also log via original methods for backwards compatibility
        if LOGGING_UTILS_AVAILABLE:
            log_entry_summary(
                token_ticker=token_name,
                result="PASS" if passed else ("BLOCK" if is_hard_block else "LEARNING"),
                passed_gates=passed_gates,
                failed_gates=failed_gates,
                hard_blocks=[r.split(':')[0] for r in hard_block_reasons],
                details={
                    'market_cap': token_data.get('market_cap', 0),
                    'volume_5min': token_data.get('volume_5min', 0),
                    'rsi': chart_data.get('indicators', {}).get('rsi', 0) if chart_data else 0
                }
            )
        else:
            # Fallback to original logging
            if passed:
                logger.info(f"[{token_name} | ENTRY | SUMMARY | ✅ PASS]")
                logger.info(f"   ✅ Passed: {', '.join(passed_gates)}")
            elif is_hard_block:
                logger.warning(f"[{token_name} | ENTRY | SUMMARY | ❌ BLOCK]")
                logger.warning(f"   🛑 Hard blocks: {', '.join(hard_block_reasons)}")
            else:
                logger.info(f"[{token_name} | ENTRY | SUMMARY | 📚 LEARNING]")
                logger.info(f"   ⚠️ Soft fails: {', '.join(rejection_reasons)}")
        
        # 🔥 Log ALL entry gate rejections to database for analysis
        # (Both hard blocks AND soft failures that prevent entry)
        if not passed and log_rejection_to_db:
            token_address = token_data.get('address', token_data.get('token_address', ''))
            market_cap = token_data.get('market_cap', 0)
            
            if is_hard_block:
                combined_reason = '[HARD BLOCK] ' + '; '.join(hard_block_reasons)
            else:
                combined_reason = '[SOFT FAIL] ' + '; '.join(rejection_reasons)
            
            try:
                logger.info(f"📝 [REJECTION] Attempting to log: {token_name} | {combined_reason[:60]}...")
                result = log_rejection_to_db(
                    token_address=token_address,
                    token_ticker=token_name,
                    rejection_stage='ENTRY_GATES',
                    rejection_reason=combined_reason,
                    market_cap=market_cap
                )
                if result:
                    logger.info(f"✅ [REJECTION] Saved to DB: {token_name}")
                else:
                    logger.warning(f"⚠️ [REJECTION] log_rejection_to_db returned False for {token_name}")
            except Exception as e:
                logger.error(f"❌ [REJECTION] Exception: {token_name} - {e}")
        
        return passed, rejection_reasons, is_hard_block
    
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
        ENHANCED Dec 29, 2025: Comprehensive support validation
        
        Tokens need at least ONE of:
        - Visible support level with 2+ touches (price has bounced there at least twice)
        - Visible ascending trendline (uptrend structure)
        - Visible horizontal consolidation pattern
        
        Additional checks:
        - Pure vertical pump detection (no pullback = dangerous)
        - Support quality validation (2+ touches minimum)
        
        Tokens with NO structure = pure pump, no reason to hold, will crash randomly.
        Examples of structureless tokens: Mochi, Bean, Candy, SAFU, EXARION
        """
        if not self.config.get('require_technical_structure', True):
            return True, ""
        
        has_support = False
        has_trendline = False
        has_pattern = False
        support_quality = "none"  # none, weak (1 touch), strong (2+ touches)
        
        # 🔥 Dec 29, 2025: Enhanced support level validation
        min_touches = self.config.get('min_support_touches', 2)
        
        # Extract support data from chart or token data
        support_levels = (
            (chart_data.get('support_levels') if chart_data else None) or
            token_data.get('support_levels') or []
        )
        support_proximity = (
            (chart_data.get('support_proximity', 'unknown') if chart_data else 'unknown') or
            token_data.get('support_proximity', 'unknown')
        )
        
        # 🔥 Dec 29, 2025: Fix support touches calculation
        # support_touches comes directly from chart_analyzer (counts price bounces at primary support)
        # support_levels is a list of support zones - each zone may have its own touch metadata
        support_touches = (
            (chart_data.get('support_touches', 0) if chart_data else 0) or
            token_data.get('support_touches', 0)
        )
        
        # Calculate actual touches:
        # 1. If support_touches is directly available, use it (from chart_analyzer)
        # 2. Else if support_levels has touch metadata, use MAX (require at least one level with 2+ touches)
        # 3. Else conservatively count 1 touch (not accurate but safe)
        # 🔥 Dec 29, 2025 FIX: Use MAX not SUM - we need at least ONE level tested 2+ times
        actual_touches = support_touches
        if not actual_touches and support_levels:
            # Check if support_levels contains touch metadata
            if isinstance(support_levels, list) and len(support_levels) > 0:
                if isinstance(support_levels[0], dict) and 'touches' in support_levels[0]:
                    # Each level has touch count - use MAX (not sum)
                    # Rationale: We need at least ONE support level that was tested multiple times
                    # Two levels with 1 touch each doesn't mean 2 touches - it means 2 untested levels
                    actual_touches = max(level.get('touches', 0) for level in support_levels)
                    logger.info(f"   📊 Support: Best level has {actual_touches} touches (from {len(support_levels)} levels)")
                else:
                    # No touch metadata - count 1 touch (conservative)
                    actual_touches = 1
                    logger.warning(f"   ⚠️ Support: No touch metadata, treating as 1-touch (unverified)")
        
        # Validate support quality
        if actual_touches >= min_touches:
            has_support = True
            support_quality = "strong"
            logger.info(f"   📊 Support: {actual_touches} touches detected (minimum: {min_touches})")
        elif actual_touches == 1:
            # Only 1 touch - weak support but might accept with other structure
            support_quality = "weak"
            logger.info(f"   ⚠️ Support: Only 1 touch (weak, need {min_touches}+)")
        elif support_proximity in ['near', 'at_support']:
            # Proximity indicates support exists but we don't know touch count
            # Accept cautiously
            support_quality = "weak"
            logger.info(f"   ⚠️ Support: Near support level (proximity-based, touch count unknown)")
        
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
            logger.info(f"   📈 Ascending trendline detected (pressure: {diagonal_pressure:.2f})")
        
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
            logger.info(f"   📐 Chart pattern detected: {pattern_detected or patterns}")
        
        # 🔥 Dec 29, 2025: Detect pure vertical pump (no pullback)
        if self.config.get('detect_pure_pumps', True):
            price_data = chart_data or token_data
            
            # Check if token has any pullback/consolidation
            has_pullback = False
            
            # Look for negative price changes (pullbacks) in recent history
            m5_change = abs(float(price_data.get('priceChange', {}).get('m5', 0) or 0))
            h1_change = float(price_data.get('priceChange', {}).get('h1', 0) or 0)
            h6_change = float(price_data.get('priceChange', {}).get('h6', 0) or 0)
            h24_change = float(price_data.get('priceChange', {}).get('h24', 0) or 0)
            
            # ATH drop check - if price has pulled back from ATH, that's structure
            ath_roi = float(token_data.get('ath_roi', 0) or price_data.get('ath_roi', 0) or 0)
            current_roi = float(token_data.get('current_roi', 0) or price_data.get('current_roi', 0) or 0)
            
            if ath_roi > 0 and current_roi < ath_roi * 0.8:
                has_pullback = True  # Price has pulled back from ATH
            elif h1_change < -5 or h6_change < -10:
                has_pullback = True  # Has had a healthy pullback
            
            # Pure vertical pump = all timeframes positive, no pullback
            if h1_change > 30 and h6_change > 50 and not has_pullback:
                if not has_support and not has_trendline and not has_pattern:
                    reason = "PURE_PUMP: Vertical rise with no pullback or structure (extreme crash risk)"
                    logger.warning(f"   🚫 {reason}")
                    logger.warning(f"      1h: +{h1_change:.0f}%, 6h: +{h6_change:.0f}%, no pullback")
                    return False, reason
        
        # Decision logic:
        # Strong structure (2+ touch support or trendline or pattern) = PASS
        # Weak structure only (1 touch support) = PASS with warning
        # No structure = BLOCK
        
        if has_support or has_trendline or has_pattern:
            structure_type = []
            if has_support:
                structure_type.append(f"support({support_quality})")
            if has_trendline:
                structure_type.append("trendline")
            if has_pattern:
                structure_type.append("pattern")
            
            logger.info(f"   ✅ Structure Gate: Has {', '.join(structure_type)}")
            return True, ""
        
        # Weak support only (1 touch) - allow but warn
        if support_quality == "weak":
            logger.warning(f"   ⚠️ Structure Gate: WEAK structure only (1 touch support)")
            logger.warning(f"      Allowing entry but support is untested - higher risk")
            return True, ""
        
        # No structure detected - this looks like a pure pump
        reason = "NO_STRUCTURE: No support/trendline/pattern detected (pump-and-dump risk)"
        logger.warning(f"   🚫 {reason}")
        return False, reason
    
    def _check_wyckoff_structure(self, candle_data: Optional[List[Dict[str, Any]]],
                                  token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Gate 6: Wyckoff-Lite Structure Gate (Dec 29, 2025)
        
        Deep candle-level analysis to detect pure pump-and-dump patterns.
        Uses the structure_gate module for detailed analysis of:
        - Consolidation ratio (sideways time vs total)
        - Pump speed (% gain per minute)
        - Support touches (price testing levels)
        - Base width (candles of consolidation)
        
        Score Interpretation:
        - 0-25: Pure pump-dump → BLOCK
        - 26-50: Weak structure → LEARNING only
        - 51-75: Moderate structure → Normal processing
        - 76-100: Strong structure → Priority signal
        """
        if not self.config.get('enable_wyckoff_gate', True):
            return True, ""
        
        if not STRUCTURE_GATE_AVAILABLE:
            logger.debug("   ⚠️ Wyckoff gate: structure_gate module not available")
            return True, ""  # Skip if not available
        
        # 🆕 Jan 2, 2026: FAIL-CLOSED - Block when candle data unavailable
        # Without candle data, we cannot assess structure/pump-dump risk, so we BLOCK
        if not candle_data or len(candle_data) < 5:
            token_name = token_data.get('name', 'Unknown')
            reason = "WYCKOFF_NO_DATA: Cannot assess structure without candle data - BLOCKED for safety"
            logger.warning(f"   🚫 Wyckoff Gate [{token_name}]: {reason}")
            token_data['wyckoff_blocked_no_data'] = True
            token_data['wyckoff_score'] = None
            token_data['wyckoff_quality'] = None
            return False, reason
        
        token_name = token_data.get('name', 'Unknown')
        
        try:
            # Run structure analysis
            result = structure_gate.analyze_structure(candle_data)
            
            block_threshold = self.config.get('wyckoff_block_threshold', 25)
            learning_threshold = self.config.get('wyckoff_learning_only_threshold', 50)
            
            # 🆕 Jan 1, 2026: ALWAYS store structure data in token_data for AI learning
            # This must happen BEFORE any return statements
            token_data['wyckoff_score'] = result.score
            token_data['wyckoff_quality'] = result.quality.value
            token_data['wyckoff_consolidation_ratio'] = result.consolidation_ratio
            token_data['wyckoff_pump_speed'] = result.pump_speed_pct_per_min
            token_data['wyckoff_base_candles'] = result.base_width_candles
            token_data['wyckoff_support_touches'] = result.support_touches
            token_data['wyckoff_has_base'] = result.has_base
            
            # Log the analysis
            logger.info(f"   🏗️ Wyckoff Gate [{token_name}]: Score={result.score:.0f}/100, "
                       f"Quality={result.quality.value}, Consolidation={result.consolidation_ratio:.0%}, "
                       f"PumpSpeed={result.pump_speed_pct_per_min:.0f}%/min, Base={result.base_width_candles} candles")
            
            # Decision based on score
            if result.is_blocked or result.score < block_threshold:
                reason = f"WYCKOFF_BLOCK: {result.block_reason or result.reasoning}"
                logger.warning(f"   🚫 {reason}")
                token_data['wyckoff_blocked'] = True
                return False, reason
            
            if result.score < learning_threshold:
                # Don't block, but warn - this will be downgraded to LEARNING
                logger.warning(f"   ⚠️ Wyckoff Gate: Weak structure (score={result.score:.0f}) - LEARNING only recommended")
                # Store the flag in token_data for downstream use
                token_data['wyckoff_learning_only'] = True
                token_data['wyckoff_blocked'] = False
                return True, ""  # Pass but flagged
            
            # Good structure
            logger.info(f"   ✅ Wyckoff Gate: {result.quality.value} (score={result.score:.0f})")
            token_data['wyckoff_blocked'] = False
            return True, ""
            
        except Exception as e:
            # 🔥 PHASE 3B FIX (Jan 3, 2026): FAIL-CLOSED on Wyckoff gate errors
            logger.error(f"   ❌ Wyckoff gate error: {e}")
            logger.warning(f"   🚫 FAIL-CLOSED: Blocking entry due to Wyckoff gate error")
            token_data['wyckoff_blocked'] = True
            token_data['wyckoff_error'] = str(e)
            return False, f"WYCKOFF_ERROR: Gate failed - blocking for safety: {e}"
    
    def _check_rsi_overbought(self, chart_data: Optional[Dict[str, Any]],
                               token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Gate 7: RSI Overbought Gate (Jan 1, 2026) - CRITICAL
        
        Block entry when RSI > 80 (extremely overbought).
        For memecoins, RSI > 80 is the threshold (not 70) due to volatility.
        
        RSI > 80 = Token is EXTREMELY overbought and likely to dump
        This catches pump-and-dumps at their peak before the crash.
        
        FAIL-SAFE: If RSI data is unavailable, we PASS (don't block) but log warning.
        
        Returns:
            Tuple of (passed: bool, rejection_reason: str)
        """
        if not self.config.get('enable_rsi_gate', True):
            return True, ""
        
        token_name = token_data.get('name', 'Unknown')
        threshold = self.config.get('rsi_overbought_threshold', 80)
        
        # Get RSI from chart_data or token_data (multiple sources for reliability)
        rsi = None
        if chart_data:
            rsi = chart_data.get('rsi')
            if rsi is None and chart_data.get('indicators'):
                rsi = chart_data.get('indicators', {}).get('rsi')
        
        # Fallback to token_data if chart_data doesn't have it
        if rsi is None:
            rsi = token_data.get('rsi') or token_data.get('entry_rsi')
        
        # 🔥 PHASE 3A FIX (Jan 3, 2026): Treat RSI=50.0 as suspicious default value
        # Expert diagnosis: chart_analyzer was returning 50.0 when data unavailable
        # This masked the fail-closed behavior. Now we treat exact 50.0 as "no real data"
        if rsi == 50.0:
            logger.warning(f"   ⚠️ RSI Gate [{token_name}]: RSI=50.0 exactly - likely default value, treating as unavailable")
            rsi = None
        
        # 🆕 Jan 2, 2026: FAIL-CLOSED - Block when RSI data unavailable
        # Without RSI data, we cannot assess overbought risk, so we BLOCK
        if rsi is None:
            reason = "RSI_DATA_UNAVAILABLE: Cannot assess overbought risk without RSI data - BLOCKED for safety"
            logger.warning(f"   🚫 RSI Gate [{token_name}]: {reason}")
            token_data['entry_rsi'] = None
            token_data['entry_rsi_overbought'] = None
            token_data['rsi_gate_blocked_no_data'] = True
            return False, reason
        
        # Store RSI in token_data for AI learning
        token_data['entry_rsi'] = rsi
        
        # Log RSI value for visibility (INFO level for production)
        if rsi > threshold:
            # BLOCK - extremely overbought
            reason = f"RSI_OVERBOUGHT: RSI {rsi:.1f} > {threshold} (extremely overbought, high dump risk)"
            logger.warning(f"   🚫 RSI Gate [{token_name}]: {reason}")
            token_data['entry_rsi_overbought'] = True
            return False, reason
        elif rsi > 70:
            # WARNING but pass - overbought but not extreme
            logger.warning(f"   ⚠️ RSI Gate [{token_name}]: RSI={rsi:.1f} (overbought warning, threshold={threshold})")
            token_data['entry_rsi_overbought'] = False
            return True, ""
        else:
            # HEALTHY RSI
            logger.info(f"   ✅ RSI Gate [{token_name}]: RSI={rsi:.1f} (healthy)")
            token_data['entry_rsi_overbought'] = False
            return True, ""
    
    def _check_continuation_probability(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """
        Gate 8: Continuation Probability Gate (Jan 3, 2026) - NEW
        
        Block late-stage pump entries with no reset structure.
        Only activates after detecting a significant recent pump.
        
        Logic:
        - No pump detected → ALLOW (early entry)
        - Pump + reset structure → ALLOW (continuation potential)
        - Pump + no reset → BLOCK (late-stage, high risk)
        
        Reset signals: higher_low, base, volume_reset, reclaim
        
        Returns:
            Tuple of (passed: bool, rejection_reason: str)
        """
        if not self.config.get('enable_continuation_gate', True):
            return True, ""
        
        if not CONTINUATION_GATE_AVAILABLE:
            logger.debug("   Continuation Gate: Module not available, SKIPPING")
            return True, ""
        
        token_name = token_data.get('name', 'Unknown')
        
        # Check if we have candle data
        if not candle_data or len(candle_data) < 10:
            # FAIL-CLOSED: Block if no candle data
            reason = "CONTINUATION_NO_DATA: Cannot assess pump/reset structure without candle data - BLOCKED for safety"
            logger.warning(f"   🚫 Continuation Gate [{token_name}]: {reason}")
            token_data['continuation_gate_blocked_no_data'] = True
            return False, reason
        
        try:
            # Run continuation analysis
            current_price = token_data.get('current_price', 0)
            result = continuation_gate.evaluate(candle_data, current_price)
            
            # Store result in token_data for AI learning
            token_data['continuation_result'] = {
                'decision': result.decision.value,
                'is_blocked': result.is_blocked,
                'pump_detected': result.pump_detected,
                'pump_size_pct': result.pump_size_pct,
                'volatility_multiple': result.volatility_multiple,
                'has_higher_low': result.has_higher_low,
                'has_base': result.has_base,
                'has_volume_reset': result.has_volume_reset,
                'has_reclaim': result.has_reclaim,
                'reset_signals_count': result.reset_signals_count,
            }
            
            if result.is_blocked:
                logger.warning(f"   🚫 Continuation Gate [{token_name}]: {result.block_reason}")
                return False, result.block_reason
            
            # Log success with details
            if result.pump_detected:
                logger.info(f"   ✅ Continuation Gate [{token_name}]: Pump +{result.pump_size_pct:.1f}% with reset signals ({result.reset_signals_count})")
            else:
                logger.info(f"   ✅ Continuation Gate [{token_name}]: No significant pump detected (early entry)")
            
            return True, ""
            
        except Exception as e:
            # FAIL-CLOSED on errors
            logger.error(f"   ❌ Continuation gate error: {e}")
            reason = f"CONTINUATION_ERROR: Gate failed - blocking for safety: {e}"
            logger.warning(f"   🚫 Continuation Gate [{token_name}]: {reason}")
            token_data['continuation_gate_error'] = str(e)
            return False, reason
    
    def _check_pump_speed(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """
        Gate 9: Pump Speed Gate (Jan 7, 2026) - HARD BLOCK
        
        Block tokens that have pumped too fast recently (vertical pump = dump imminent).
        This catches pump-and-dump schemes by detecting unsustainable price increases.
        
        Thresholds:
        - +80% in <20 min → BLOCK (too fast, likely to dump)
        - +120% in <40 min → BLOCK (unsustainable pump)
        
        If either threshold is exceeded, we BLOCK - no exceptions.
        
        FAIL-OPEN: If candle data is unavailable, we allow entry (handled by other gates).
        
        Returns:
            Tuple of (passed: bool, rejection_reason: str)
        """
        if not self.config.get('enable_pump_speed_gate', True):
            return True, ""
        
        token_name = token_data.get('name', 'Unknown')
        threshold_20min = self.config.get('pump_speed_20min_threshold_pct', 80.0)
        threshold_40min = self.config.get('pump_speed_40min_threshold_pct', 120.0)
        
        # Check if we have candle data
        if not candle_data or len(candle_data) < 5:
            # FAIL-OPEN: Allow entry if no candle data (other gates handle this)
            logger.debug(f"   Pump Speed Gate [{token_name}]: No candle data, SKIPPING")
            return True, ""
        
        try:
            # Calculate price changes over different windows
            # Candles are typically 1-minute, so we need 20 and 40 candles
            current_price = token_data.get('current_price', 0)
            
            # Get prices from candle history
            # We look backwards in time: candle_data[-1] is most recent
            if current_price <= 0:
                # Try to get from most recent candle
                current_price = float(candle_data[-1].get('close', 0))
            
            if current_price <= 0:
                logger.debug(f"   Pump Speed Gate [{token_name}]: No price data, SKIPPING")
                return True, ""
            
            # Calculate 20-minute pump (look back 20 candles)
            pump_20min_pct = 0.0
            if len(candle_data) >= 20:
                price_20min_ago = float(candle_data[-20].get('close', 0) or candle_data[-20].get('open', 0))
                if price_20min_ago > 0:
                    pump_20min_pct = ((current_price - price_20min_ago) / price_20min_ago) * 100
            
            # Calculate 40-minute pump (look back 40 candles)
            pump_40min_pct = 0.0
            if len(candle_data) >= 40:
                price_40min_ago = float(candle_data[-40].get('close', 0) or candle_data[-40].get('open', 0))
                if price_40min_ago > 0:
                    pump_40min_pct = ((current_price - price_40min_ago) / price_40min_ago) * 100
            
            # Also check Wyckoff pump speed if available (more accurate)
            wyckoff_pump_speed = token_data.get('wyckoff_pump_speed', 0)
            
            # Store data for AI learning
            token_data['pump_speed_20min_pct'] = pump_20min_pct
            token_data['pump_speed_40min_pct'] = pump_40min_pct
            
            # Log the analysis
            logger.info(f"   🚀 Pump Speed Gate [{token_name}]: 20min={pump_20min_pct:+.1f}%, 40min={pump_40min_pct:+.1f}%")
            
            # Check 20-minute threshold (stricter)
            if pump_20min_pct >= threshold_20min:
                reason = f"PUMP_SPEED_20MIN: +{pump_20min_pct:.1f}% in 20min (threshold: +{threshold_20min:.0f}%) - vertical pump detected"
                logger.warning(f"   🚫 [PUMP_SPEED_GATE | BLOCK] {token_name}: {reason}")
                token_data['pump_speed_blocked'] = True
                token_data['pump_speed_block_reason'] = '20min_threshold'
                return False, reason
            
            # Check 40-minute threshold
            if pump_40min_pct >= threshold_40min:
                reason = f"PUMP_SPEED_40MIN: +{pump_40min_pct:.1f}% in 40min (threshold: +{threshold_40min:.0f}%) - unsustainable pump"
                logger.warning(f"   🚫 [PUMP_SPEED_GATE | BLOCK] {token_name}: {reason}")
                token_data['pump_speed_blocked'] = True
                token_data['pump_speed_block_reason'] = '40min_threshold'
                return False, reason
            
            # PASSED - pump speed within acceptable range
            logger.info(f"   ✅ [PUMP_SPEED_GATE | PASS] {token_name}: Pump speed acceptable")
            token_data['pump_speed_blocked'] = False
            return True, ""
            
        except Exception as e:
            # FAIL-OPEN on errors (other gates provide redundant coverage)
            logger.error(f"   ❌ Pump Speed gate error: {e}")
            logger.debug(f"   Pump Speed Gate [{token_name}]: Error occurred, ALLOWING (fail-open)")
            return True, ""


# Singleton instance
entry_gates = EntryGates()


def evaluate_entry(token_data: Dict[str, Any],
                   chart_data: Dict[str, Any] = None,
                   pattern_match_data: Dict[str, Any] = None) -> Tuple[bool, List[str], bool]:
    """
    Convenience function to evaluate entry gates
    
    Returns:
        Tuple of (passed: bool, rejection_reasons: List[str], is_hard_block: bool)
        
    🔥 Jan 3, 2026: Added is_hard_block return value
    - If is_hard_block=True, NO signal should be sent (not even LEARNING)
    - Hard blocks: RSI, Wyckoff, Continuation gate failures
    """
    return entry_gates.evaluate(token_data, chart_data, pattern_match_data)

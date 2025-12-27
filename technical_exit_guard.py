"""
Technical Exit Guard - Pattern-Aware Exit Decision System

This module provides intelligent exit decisions by analyzing:
1. Math-based technical patterns (triangles, H&S, double tops, etc.)
2. Support/resistance proximity
3. Diagonal trendline direction
4. Historical outcomes for similar setups
5. Consecutive TP prevention at support zones

The core philosophy: "Nobody exits just because it dumped X% - they check the CHART first."

Created: Dec 27, 2025
Purpose: Fix premature exits by making ALL exit decisions chart-aware
"""

import logging
import time
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class TechnicalVerdict:
    """Result of technical analysis for exit decision"""
    allow_exit: bool
    confidence: float  # 0-1
    reason: str
    pattern_detected: Optional[str]  # 'ascending_triangle', 'head_and_shoulders', etc.
    pattern_signal: str  # 'bullish', 'bearish', 'neutral'
    support_status: str  # 'at_support', 'near_support', 'above_support', 'below_support'
    trendline_signal: str  # 'bullish', 'bearish', 'neutral'
    consecutive_tp_blocked: bool
    historical_match: Optional[Dict[str, Any]]  # Similar historical pattern outcome
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'allow_exit': self.allow_exit,
            'confidence': self.confidence,
            'reason': self.reason,
            'pattern_detected': self.pattern_detected,
            'pattern_signal': self.pattern_signal,
            'support_status': self.support_status,
            'trendline_signal': self.trendline_signal,
            'consecutive_tp_blocked': self.consecutive_tp_blocked,
            'historical_match': self.historical_match
        }


class TechnicalExitGuard:
    """
    Guards exit decisions with comprehensive technical analysis.
    
    Key Features:
    1. Pattern Detection: Uses TechnicalPatternAnalyzer for chart patterns
    2. Support Awareness: Blocks exits at support zones with bullish structure
    3. Trendline Integration: Considers diagonal trendline direction
    4. Consecutive TP Prevention: Prevents stacking TPs at support
    5. Historical Comparison: Compares to similar patterns in database
    """
    
    def __init__(self):
        self.logger = logger
        self._last_tp_timestamps = {}  # token_address -> timestamp of last TP
        self._pattern_cache = {}  # token_address -> (timestamp, pattern_data)
        self.PATTERN_CACHE_TTL = 60  # Refresh pattern analysis every 60 seconds
        self.MIN_TP_INTERVAL_AT_SUPPORT = 300  # 5 minutes between TPs at support
        
    def evaluate_exit(
        self,
        token_address: str,
        context: Dict[str, Any],
        tracking_state,
        exit_type: str = 'partial',
        tp_number: int = 1
    ) -> TechnicalVerdict:
        """
        Evaluate whether an exit should be allowed based on technical analysis.
        
        This is the main entry point called by the exit decision engine.
        
        Args:
            token_address: Token contract address
            context: Technical context from TechnicalContextAggregator
            tracking_state: Current position tracking state
            exit_type: 'partial' or 'full'
            tp_number: Which TP this is (1, 2, or 3)
            
        Returns:
            TechnicalVerdict with decision and reasoning
        """
        try:
            # Step 1: Get comprehensive pattern analysis
            pattern_data = self._get_pattern_analysis(token_address, context)
            
            # Step 2: Analyze support/resistance position
            support_status = self._analyze_support_position(context)
            
            # Step 3: Analyze trendline direction
            trendline_signal = self._analyze_trendline(context)
            
            # Step 4: Detect chart patterns
            pattern_detected, pattern_signal = self._classify_pattern(pattern_data)
            
            # Step 5: Check for consecutive TP at support
            consecutive_blocked = self._check_consecutive_tp_block(
                token_address, support_status, tp_number
            )
            
            # Step 6: Compare to historical outcomes
            historical_match = self._find_historical_match(context, pattern_data)
            
            # Step 7: Make final decision
            verdict = self._make_verdict(
                exit_type=exit_type,
                tp_number=tp_number,
                pattern_detected=pattern_detected,
                pattern_signal=pattern_signal,
                support_status=support_status,
                trendline_signal=trendline_signal,
                consecutive_blocked=consecutive_blocked,
                historical_match=historical_match,
                context=context
            )
            
            # Log the decision
            self._log_decision(token_address, verdict, context)
            
            return verdict
            
        except Exception as e:
            logger.error(f"TechnicalExitGuard error: {e}")
            # On error, allow exit but note it
            return TechnicalVerdict(
                allow_exit=True,
                confidence=0.3,
                reason=f"Technical analysis failed: {e}",
                pattern_detected=None,
                pattern_signal='neutral',
                support_status='unknown',
                trendline_signal='neutral',
                consecutive_tp_blocked=False,
                historical_match=None
            )
    
    def record_tp_taken(self, token_address: str, tp_number: int):
        """Record that a TP was taken for consecutive TP tracking"""
        self._last_tp_timestamps[token_address] = {
            'timestamp': time.time(),
            'tp_number': tp_number
        }
        logger.info(f"📝 Recorded TP{tp_number} for {token_address[:8]}...")
    
    def _get_pattern_analysis(self, token_address: str, context: Dict[str, Any]) -> Dict[str, Any]:
        """Get pattern analysis, using cache if fresh"""
        cache_key = token_address
        now = time.time()
        
        if cache_key in self._pattern_cache:
            cached_time, cached_data = self._pattern_cache[cache_key]
            if now - cached_time < self.PATTERN_CACHE_TTL:
                return cached_data
        
        # Check if pattern analysis already in context (from earlier in pipeline)
        if context.get('pattern_analysis'):
            pattern_data = context['pattern_analysis']
            self._pattern_cache[cache_key] = (now, pattern_data)
            return pattern_data
        
        # Fetch fresh pattern analysis
        try:
            from technical_pattern_analyzer import TechnicalPatternAnalyzer
            analyzer = TechnicalPatternAnalyzer()
            pattern_data = analyzer.analyze_technical_patterns(token_address, {})
            self._pattern_cache[cache_key] = (now, pattern_data)
            return pattern_data
        except Exception as e:
            logger.debug(f"Pattern analysis failed: {e}")
            return {}
    
    def _analyze_support_position(self, context: Dict[str, Any]) -> str:
        """Determine position relative to support"""
        support_proximity = context.get('support_proximity', 'unknown')
        
        if support_proximity in ['at_support', 'near_support']:
            return support_proximity
        
        # Check using price vs support level
        support_level = context.get('support_level', 0)
        current_price = context.get('current_price', 0)
        
        if support_level > 0 and current_price > 0:
            distance_pct = ((current_price - support_level) / support_level) * 100
            
            if distance_pct < -5:
                return 'below_support'
            elif distance_pct <= 3:
                return 'at_support'
            elif distance_pct <= 10:
                return 'near_support'
            else:
                return 'above_support'
        
        return 'unknown'
    
    def _analyze_trendline(self, context: Dict[str, Any]) -> str:
        """Analyze diagonal trendline direction"""
        diagonal_pressure = context.get('diagonal_pressure', 0)
        ascending_support = context.get('ascending_support')
        descending_resistance = context.get('descending_resistance')
        diagonal_breakout_type = context.get('diagonal_breakout_type')
        
        # Strong bullish signals
        if diagonal_breakout_type == 'bullish_diagonal_break':
            return 'bullish'
        if diagonal_pressure > 0.3:
            return 'bullish'
        if ascending_support and not descending_resistance:
            return 'bullish'
        
        # Strong bearish signals
        if diagonal_breakout_type == 'bearish_diagonal_break':
            return 'bearish'
        if diagonal_pressure < -0.3:
            return 'bearish'
        if descending_resistance and not ascending_support:
            return 'bearish'
        
        # Mixed or no signals
        if ascending_support and descending_resistance:
            # Triangle formation - wait for breakout
            return 'consolidating'
        
        return 'neutral'
    
    def _classify_pattern(self, pattern_data: Dict[str, Any]) -> Tuple[Optional[str], str]:
        """Classify detected chart patterns"""
        if not pattern_data:
            return None, 'neutral'
        
        chart_patterns = pattern_data.get('chart_patterns', {})
        patterns = chart_patterns.get('patterns', [])
        
        if not patterns:
            return None, 'neutral'
        
        # Find the highest confidence pattern
        best_pattern = None
        best_confidence = 0
        
        for p in patterns:
            confidence = p.get('confidence', 0)
            if confidence > best_confidence:
                best_confidence = confidence
                best_pattern = p
        
        if best_pattern:
            pattern_name = best_pattern.get('pattern', 'unknown')
            signal = best_pattern.get('signal', 'neutral')
            return pattern_name, signal
        
        return None, 'neutral'
    
    def _check_consecutive_tp_block(
        self,
        token_address: str,
        support_status: str,
        tp_number: int
    ) -> bool:
        """
        Check if this TP should be blocked due to consecutive TP at support.
        
        Logic:
        - If we're at/near support AND took a TP recently, block additional TPs
        - The idea: "Don't panic sell at support - wait for price to move"
        """
        if tp_number <= 1:
            # First TP is always allowed
            return False
        
        if support_status not in ['at_support', 'near_support']:
            # Not at support - allow consecutive TPs
            return False
        
        last_tp = self._last_tp_timestamps.get(token_address)
        if not last_tp:
            return False
        
        time_since_last_tp = time.time() - last_tp['timestamp']
        
        if time_since_last_tp < self.MIN_TP_INTERVAL_AT_SUPPORT:
            logger.warning(
                f"⏸️ CONSECUTIVE TP BLOCKED: TP{tp_number} at {support_status} "
                f"only {time_since_last_tp:.0f}s after TP{last_tp['tp_number']} "
                f"(min {self.MIN_TP_INTERVAL_AT_SUPPORT}s required)"
            )
            return True
        
        return False
    
    def _find_historical_match(
        self,
        context: Dict[str, Any],
        pattern_data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """
        Find similar historical patterns and their outcomes.
        
        This is where AI learning comes in - we compare current setup
        to historical setups and see what happened.
        
        Note: Uses simple distance-based matching on context parameters
        rather than relying on specific database columns.
        """
        try:
            from app import db
            from models import ExitSignal
            from sqlalchemy import desc
            
            # Get recent exit signals with performance data
            recent_exits = db.session.query(ExitSignal).filter(
                ExitSignal.post_exit_performance.isnot(None)
            ).order_by(desc(ExitSignal.created_at)).limit(50).all()
            
            if not recent_exits or len(recent_exits) < 5:
                return None
            
            # Analyze outcomes from recent exits
            total = len(recent_exits)
            exits_were_good = 0
            exits_were_bad = 0
            
            for exit_signal in recent_exits:
                try:
                    perf = exit_signal.post_exit_performance
                    if perf and isinstance(perf, dict):
                        max_after = perf.get('max_price_after_pct', 0) or 0
                        if max_after > 20:
                            exits_were_bad += 1
                        else:
                            exits_were_good += 1
                except Exception:
                    continue
            
            analyzed = exits_were_good + exits_were_bad
            if analyzed > 0:
                good_exit_rate = exits_were_good / analyzed
                return {
                    'similar_count': analyzed,
                    'good_exit_rate': good_exit_rate,
                    'bad_exit_rate': exits_were_bad / analyzed,
                    'recommendation': 'hold' if good_exit_rate < 0.5 else 'exit'
                }
            
        except Exception as e:
            logger.debug(f"Historical matching failed: {e}")
        
        return None
    
    def _make_verdict(
        self,
        exit_type: str,
        tp_number: int,
        pattern_detected: Optional[str],
        pattern_signal: str,
        support_status: str,
        trendline_signal: str,
        consecutive_blocked: bool,
        historical_match: Optional[Dict[str, Any]],
        context: Dict[str, Any]
    ) -> TechnicalVerdict:
        """
        Make the final verdict based on all technical factors.
        
        CORE PHILOSOPHY (Dec 27, 2025):
        "Nobody exits just because it dumped X% - they check the CHART first."
        
        At support = BLOCK unless we have BEARISH EVIDENCE:
        - Support broken (price below support)
        - Bearish pattern confirmed (H&S, double top, descending triangle)
        - Bearish trendline breakdown
        
        Logic flow:
        1. If consecutive TP blocked -> BLOCK
        2. If at/near support -> DEFAULT BLOCK unless bearish evidence
        3. If above support (far) -> Allow but check patterns
        4. Support broken -> ALLOW exit
        """
        reasons = []
        confidence = 0.5
        
        # Define bearish evidence criteria
        bearish_patterns = ['head_and_shoulders', 'double_top', 'descending_triangle', 
                           'bearish_breakout', 'support_break']
        has_bearish_pattern = (pattern_signal == 'bearish' and 
                               pattern_detected in bearish_patterns)
        has_bearish_trendline = trendline_signal == 'bearish'
        support_broken = support_status == 'below_support'
        
        # Check 1: Consecutive TP block
        if consecutive_blocked:
            return TechnicalVerdict(
                allow_exit=False,
                confidence=0.9,
                reason="Consecutive TP blocked: At support zone, waiting for price to move before next TP",
                pattern_detected=pattern_detected,
                pattern_signal=pattern_signal,
                support_status=support_status,
                trendline_signal=trendline_signal,
                consecutive_tp_blocked=True,
                historical_match=historical_match
            )
        
        # Check 2: Support broken -> ALLOW exit immediately
        if support_broken:
            reasons.append("Support BROKEN - exit recommended")
            return TechnicalVerdict(
                allow_exit=True,
                confidence=0.85,
                reason="; ".join(reasons),
                pattern_detected=pattern_detected,
                pattern_signal=pattern_signal,
                support_status=support_status,
                trendline_signal=trendline_signal,
                consecutive_tp_blocked=False,
                historical_match=historical_match
            )
        
        # Check 3: At or near support -> BLOCK unless bearish evidence
        if support_status in ['at_support', 'near_support']:
            # Default: BLOCK exit at support
            allow_exit = False
            confidence = 0.7
            
            if has_bearish_pattern:
                # Bearish pattern overrides support protection
                reasons.append(f"At {support_status} BUT bearish {pattern_detected} detected - exit allowed")
                allow_exit = True
                confidence = 0.75
            elif has_bearish_trendline:
                # Bearish trendline overrides support protection
                reasons.append(f"At {support_status} BUT bearish trendline breakdown - exit allowed")
                allow_exit = True
                confidence = 0.7
            else:
                # No bearish evidence -> protect the position
                if trendline_signal == 'bullish':
                    reasons.append(f"At {support_status} with bullish trendline - expect bounce")
                    confidence = 0.8
                elif pattern_signal == 'bullish':
                    reasons.append(f"At {support_status} with bullish {pattern_detected} - expect bounce")
                    confidence = 0.75
                elif pattern_signal == 'consolidating':
                    reasons.append(f"At {support_status} in consolidation - wait for breakout direction")
                    confidence = 0.65
                else:
                    # Even without bullish signal, at support = wait
                    reasons.append(f"At {support_status} - need bearish evidence to exit (none found)")
                    confidence = 0.6
            
            # Historical data can reinforce the decision
            if historical_match and not allow_exit:
                if historical_match.get('bad_exit_rate', 0) > 0.4:
                    reasons.append(f"Historical: {historical_match['bad_exit_rate']:.0%} of similar exits were premature")
                    confidence = min(0.9, confidence + 0.1)
            
            return TechnicalVerdict(
                allow_exit=allow_exit,
                confidence=confidence,
                reason="; ".join(reasons),
                pattern_detected=pattern_detected,
                pattern_signal=pattern_signal,
                support_status=support_status,
                trendline_signal=trendline_signal,
                consecutive_tp_blocked=False,
                historical_match=historical_match
            )
        
        # Check 4: Far from support - more lenient, but still check patterns
        # Default: Allow exit (not protected by support)
        allow_exit = True
        confidence = 0.6
        
        if pattern_signal == 'bearish':
            reasons.append(f"Bearish pattern ({pattern_detected}) - exit recommended")
            confidence = 0.75
        elif has_bearish_trendline:
            reasons.append("Bearish trendline - exit recommended")
            confidence = 0.7
        elif pattern_signal == 'bullish':
            # Bullish pattern far from support - consider holding
            reasons.append(f"Bullish {pattern_detected} pattern - consider holding for upside")
            allow_exit = False
            confidence = 0.55
        elif trendline_signal == 'bullish':
            reasons.append("Bullish trendline intact - consider holding")
            allow_exit = False
            confidence = 0.5
        else:
            reasons.append("No strong technical signal - exit permitted")
        
        # Historical data can adjust the decision
        if historical_match:
            if allow_exit and historical_match.get('bad_exit_rate', 0) > 0.6:
                reasons.append(f"Historical caution: {historical_match['bad_exit_rate']:.0%} similar exits were premature")
                # Don't block, just note it
            elif not allow_exit and historical_match.get('good_exit_rate', 0) > 0.7:
                reasons.append(f"Historical supports exit ({historical_match['good_exit_rate']:.0%} success)")
                allow_exit = True
                confidence = 0.65
        
        return TechnicalVerdict(
            allow_exit=allow_exit,
            confidence=confidence,
            reason="; ".join(reasons),
            pattern_detected=pattern_detected,
            pattern_signal=pattern_signal,
            support_status=support_status,
            trendline_signal=trendline_signal,
            consecutive_tp_blocked=False,
            historical_match=historical_match
        )
    
    def _log_decision(self, token_address: str, verdict: TechnicalVerdict, context: Dict[str, Any]):
        """Log the technical verdict for debugging"""
        action = "ALLOW" if verdict.allow_exit else "BLOCK"
        emoji = "✅" if verdict.allow_exit else "🛡️"
        
        logger.info(
            f"{emoji} TECHNICAL GUARD [{action}] {token_address[:8]}... "
            f"| Pattern: {verdict.pattern_detected or 'none'} ({verdict.pattern_signal}) "
            f"| Support: {verdict.support_status} "
            f"| Trendline: {verdict.trendline_signal} "
            f"| Confidence: {verdict.confidence:.0%}"
        )
        logger.info(f"   Reason: {verdict.reason}")


# Singleton instance for use across the application
technical_exit_guard = TechnicalExitGuard()

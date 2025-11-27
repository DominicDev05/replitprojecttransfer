"""
TP Scheduler - Context-Aware Take Profit Sequencing

This module implements momentum-based TP triggers WITHOUT hard thresholds.
Each TP waits for NEW bearish signals or momentum shifts before firing.

Philosophy: No fixed ROI targets, no time gates - just chart context.
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime
from context_classifier import ContextClassifier

logger = logging.getLogger(__name__)


class TPScheduler:
    """
    Context-driven TP scheduler that prevents cascade exits
    
    Key principle: Each TP requires NEW bearish signal or context shift.
    This prevents all 3 TPs from firing at once during normal volatility.
    """
    
    def __init__(self):
        """Initialize TP scheduler with context classifier"""
        self.classifier = ContextClassifier()
    
    def should_fire_tp1(self, context: Dict[str, Any], tracking_state) -> bool:
        """
        TP1: First profit-taking - AI ALREADY DECIDED, we just validate & track
        
        Philosophy (Nov 26, 2025 - DeepSwap/Voxense/Pepe Fix):
        - If we're here, the AI Exit Engine already decided "partial exit"
        - TPScheduler should NOT second-guess AI decisions with thresholds
        - TPScheduler only: validates prerequisites, tracks context for learning
        
        Returns: (should_fire, reason)
        """
        # Check prerequisites
        in_profit = tracking_state.current_roi_pct > 0
        no_tps_yet = tracking_state.tp_signals_count == 0
        
        if not in_profit:
            return False
        
        if not no_tps_yet:
            return False
        
        # 🔥 AI ALREADY APPROVED EXIT - TRUST THE AI (Nov 26, 2025)
        # The AI Exit Engine (with Danger Index, support detection, etc.) made the decision
        # We should NOT block it with arbitrary thresholds - that's what caused DeepSwap to miss 100%!
        ai_exit_confidence = context.get('ai_exit_confidence', 0)
        
        # Log the decision for learning
        logger.info(f"🎯 TP1 APPROVED: AI decided partial exit (confidence={ai_exit_confidence:.0%})")
        logger.info(f"   ROI: {tracking_state.current_roi_pct:.1f}% | Trusting AI decision")
        
        # Track context for future learning (but don't block!)
        tracking_state.context_at_tp1 = context.copy()
        tracking_state.bearishness_at_tp1 = self.classifier._calculate_bearishness_score(context).score if hasattr(self.classifier, '_calculate_bearishness_score') else 0
        tracking_state.highest_price_since_tp1 = context.get('price', tracking_state.current_price)
        tracking_state.price_at_tp1 = context.get('price', tracking_state.current_price)
        tracking_state.last_tp_time = context.get('timestamp', datetime.now().timestamp())
        tracking_state.entry_volume_profile = tracking_state.entry_volume_profile or context.get('volume_profile', 'moderate')
        tracking_state.ai_confidence_at_tp1 = ai_exit_confidence
        
        # Check for notable conditions (for logging/learning only)
        support_break = self._check_support_break(context, tracking_state)
        if support_break:
            logger.info(f"   📊 Context: Support break detected")
            tracking_state.tp1_had_support_break = True
        
        chart_bearish = self.classifier._is_bearish(context)
        if chart_bearish:
            logger.info(f"   📊 Context: Chart turned bearish")
            tracking_state.tp1_had_bearish_chart = True
        
        # 🔥 ALWAYS RETURN TRUE - AI MADE THE DECISION (Nov 26, 2025)
        # If we got past prerequisites (in_profit, no_tps_yet), trust the AI
        return True
    
    def should_fire_tp2(self, context: Dict[str, Any], tracking_state) -> bool:
        """
        TP2: Additional profit-taking - AI ALREADY DECIDED, we just validate & track
        
        Philosophy (Nov 26, 2025 - DeepSwap/Voxense/Pepe Fix):
        - If we're here, the AI Exit Engine already decided "partial exit" for TP2
        - TPScheduler should NOT second-guess AI decisions with thresholds
        - TPScheduler only: validates prerequisites, tracks context for learning
        
        🔥 Nov 27, 2025 - Pnut Fix:
        - TP signals ONLY fire when ROI > 0 (you can't "take profit" on a loss!)
        - Negative ROI exits go through SELL path, not TP path
        
        Returns: (should_fire, reason)
        """
        # Check prerequisites
        only_tp1_taken = tracking_state.tp_signals_count == 1
        in_profit = tracking_state.current_roi_pct > 0  # 🔥 FIX: Must be in profit for TP!
        
        if not only_tp1_taken:
            return False
        
        if not in_profit:
            logger.warning(f"⚠️ TP2 BLOCKED: ROI is negative ({tracking_state.current_roi_pct:.1f}%) - use SELL path instead")
            return False
        
        # 🔥 AI ALREADY APPROVED TP2 - TRUST THE AI (Nov 26, 2025)
        ai_exit_confidence = context.get('ai_exit_confidence', 0)
        
        # Log the decision for learning
        logger.info(f"🎯 TP2 APPROVED: AI decided partial exit (confidence={ai_exit_confidence:.0%})")
        logger.info(f"   ROI: {tracking_state.current_roi_pct:.1f}% | Trusting AI decision")
        
        # Track context for future learning
        tracking_state.context_at_tp2 = context.copy()
        tracking_state.highest_price_since_tp2 = context.get('price', tracking_state.current_price)
        tracking_state.last_tp_time = context.get('timestamp', datetime.now().timestamp())
        tracking_state.ai_confidence_at_tp2 = ai_exit_confidence
        
        # Check for notable conditions (for logging/learning only)
        support_break = self._check_support_break(context, tracking_state)
        if support_break:
            logger.info(f"   📊 Context: Support break detected")
            tracking_state.tp2_had_support_break = True
        
        bearishness_now = self.classifier._calculate_bearishness_score(context)
        bearishness_at_tp1 = getattr(tracking_state, 'bearishness_at_tp1', 0)
        if bearishness_now.score > (bearishness_at_tp1 + 2):
            logger.info(f"   📊 Context: Increased bearishness ({bearishness_at_tp1} → {bearishness_now.score})")
            tracking_state.tp2_had_increased_bearishness = True
        
        # 🔥 ALWAYS RETURN TRUE - AI MADE THE DECISION (Nov 26, 2025)
        return True
    
    def should_fire_tp3(self, context: Dict[str, Any], tracking_state) -> bool:
        """
        TP3: Final exit - AI ALREADY DECIDED, we just validate & track
        
        Philosophy (Nov 26, 2025 - DeepSwap/Voxense/Pepe Fix):
        - If we're here, the AI Exit Engine already decided "partial exit" for TP3 (final)
        - TPScheduler should NOT second-guess AI decisions
        - TPScheduler only: validates prerequisites, tracks context for learning
        
        🔥 Nov 27, 2025 - Pnut Fix:
        - TP signals ONLY fire when ROI > 0 (you can't "take profit" on a loss!)
        - Negative ROI exits go through SELL path, not TP path
        
        Returns: (should_fire, reason)
        """
        # Check prerequisites
        two_tps_taken = tracking_state.tp_signals_count == 2
        in_profit = tracking_state.current_roi_pct > 0  # 🔥 FIX: Must be in profit for TP!
        
        if not two_tps_taken:
            return False
        
        if not in_profit:
            logger.warning(f"⚠️ TP3 BLOCKED: ROI is negative ({tracking_state.current_roi_pct:.1f}%) - use SELL path instead")
            return False
        
        # 🔥 AI ALREADY APPROVED TP3 - TRUST THE AI (Nov 26, 2025)
        ai_exit_confidence = context.get('ai_exit_confidence', 0)
        
        # Log the decision for learning
        logger.info(f"🎯 TP3 APPROVED (FINAL): AI decided partial exit (confidence={ai_exit_confidence:.0%})")
        logger.info(f"   ROI: {tracking_state.current_roi_pct:.1f}% | This is the final TP")
        
        # Track context for future learning
        tracking_state.context_at_tp3 = context.copy()
        tracking_state.ai_confidence_at_tp3 = ai_exit_confidence
        
        # Check for notable conditions (for logging/learning only)
        very_bearish = self.classifier._is_very_bearish(context)
        if very_bearish:
            logger.info(f"   📊 Context: Very bearish chart")
            tracking_state.tp3_had_very_bearish = True
        
        activity_dropping = self.classifier._is_activity_dropping(context, tracking_state)
        if activity_dropping:
            logger.info(f"   📊 Context: Activity dropping (exhaustion)")
            tracking_state.tp3_had_activity_drop = True
        
        # 🔥 ALWAYS RETURN TRUE - AI MADE THE DECISION (Nov 26, 2025)
        return True
    
    def _check_support_break(self, context: Dict[str, Any], tracking_state) -> bool:
        """
        Check if price has broken below a key support level
        
        Support break detection (Nov 26, 2025 - Voxense/Pepe Fix):
        - Uses chart_result.support from ChartAnalyzer if available
        - Falls back to tracking state's recorded support levels
        - Requires confirmation: price must be 5%+ below support
        
        User insight: "Should sell at support, but not immediately - 
        wait to see if it reverses"
        
        Returns: True if support break confirmed
        """
        try:
            current_price = context.get('price', tracking_state.current_price)
            current_mc = context.get('market_cap', tracking_state.current_market_cap)
            
            # Get support level from chart analysis if available
            chart_result = context.get('chart_result', {})
            support_level = None
            
            # Check multiple sources for support data
            if chart_result:
                # ChartAnalyzer provides support in price or market cap
                support_level = chart_result.get('support_price') or chart_result.get('support_level')
                if not support_level and 'support' in chart_result:
                    support_level = chart_result.get('support')
            
            # Fallback to tracking state's recorded support
            if not support_level:
                support_level = getattr(tracking_state, 'identified_support_level', None)
            
            # If no support data, calculate approximate support from ATH
            if not support_level and tracking_state.ath_market_cap > 0:
                # Support often forms at 40-50% of ATH
                support_level = tracking_state.ath_market_cap * 0.45
            
            if not support_level or support_level <= 0:
                return False
            
            # Check if price/MC is significantly below support (5%+ = confirmed break)
            # Use market cap for comparison since that's more reliable
            comparison_value = current_mc if current_mc > 0 else current_price
            
            if comparison_value <= 0:
                return False
            
            percent_below_support = ((support_level - comparison_value) / support_level) * 100
            
            # Require 5%+ below support for confirmation
            # User's insight: "not directly when support gets hit, because sometimes price reverses"
            support_broken = percent_below_support >= 5
            
            if support_broken:
                logger.warning(f"🔻 SUPPORT BREAK DETECTED: {percent_below_support:.1f}% below support level")
                logger.warning(f"   Support: ${support_level/1000:.0f}K | Current: ${comparison_value/1000:.0f}K")
                
                # Record the break for future reference
                tracking_state.support_break_detected = True
                tracking_state.support_break_percent = percent_below_support
                tracking_state.support_level_at_break = support_level
                
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"❌ Support break check error: {e}")
            return False
    
    def check_rug_override(self, context: Dict[str, Any], tracking_state) -> bool:
        """
        Check for severe rug signals that override all context logic
        
        Immediate cascade exit if:
        - Dump >45% in <5 min (extreme volatility)
        - Liquidity drain >30% (actual rug attempt)
        
        Returns: True if immediate cascade exit required
        """
        # Check severe dump
        dump_from_ath_pct = context.get('dump_from_ath_pct', 0)
        time_since_ath = context.get('time_since_ath_minutes', 999)
        
        severe_dump = (dump_from_ath_pct > 45) and (time_since_ath < 5)
        
        # Check liquidity drain
        liquidity = context.get('liquidity', 0)
        entry_liquidity = tracking_state.entry_liquidity
        
        liquidity_drop_pct = 0
        if entry_liquidity > 0:
            liquidity_drop_pct = ((entry_liquidity - liquidity) / entry_liquidity) * 100
        
        liquidity_drain = liquidity_drop_pct > 30
        
        if severe_dump:
            logger.error(f"🚨 RUG OVERRIDE: Severe dump {dump_from_ath_pct:.1f}% in {time_since_ath:.1f}min - CASCADE EXIT")
            return True
        
        if liquidity_drain:
            logger.error(f"🚨 RUG OVERRIDE: Liquidity drain {liquidity_drop_pct:.1f}% - CASCADE EXIT")
            return True
        
        return False
    
    def get_tp_decision(self, context: Dict[str, Any], tracking_state) -> Dict[str, Any]:
        """
        Main entry point: Evaluate which TP (if any) should fire
        
        Returns dict with:
        - should_fire: bool
        - tp_level: 1, 2, 3, or None
        - reason: str
        - override: bool (rug detected)
        """
        # First check rug override
        if self.check_rug_override(context, tracking_state):
            return {
                'should_fire': True,
                'tp_level': 'CASCADE',  # Fire all remaining TPs
                'reason': 'Severe rug detected - immediate exit',
                'override': True
            }
        
        # Check TP1 (Nov 26, 2025: AI-approved exits, no blocking)
        if self.should_fire_tp1(context, tracking_state):
            return {
                'should_fire': True,
                'tp_level': 1,
                'reason': 'AI approved TP1 - first profit-taking',
                'override': False
            }
        
        # Check TP2
        if self.should_fire_tp2(context, tracking_state):
            return {
                'should_fire': True,
                'tp_level': 2,
                'reason': 'AI approved TP2 - additional profit-taking',
                'override': False
            }
        
        # Check TP3
        if self.should_fire_tp3(context, tracking_state):
            return {
                'should_fire': True,
                'tp_level': 3,
                'reason': 'AI approved TP3 - final exit',
                'override': False
            }
        
        # Prerequisites not met (not in profit, wrong TP stage, etc.)
        return {
            'should_fire': False,
            'tp_level': None,
            'reason': 'Prerequisites not met (not in profit or wrong TP stage)',
            'override': False
        }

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
        TP1: First profit-taking when chart turns bearish
        
        Requirements:
        - Must be in profit (any amount)
        - Chart shows bearish signals
        - No TPs taken yet
        
        Returns: (should_fire, reason)
        """
        # Check prerequisites
        in_profit = tracking_state.current_roi_pct > 0
        no_tps_yet = tracking_state.tp_signals_count == 0
        
        if not in_profit:
            return False
        
        if not no_tps_yet:
            return False
        
        # Check chart sentiment
        chart_bearish = self.classifier._is_bearish(context)
        
        if chart_bearish and in_profit:
            # Calculate bearishness for future comparison
            bearishness = self.classifier._calculate_bearishness_score(context)
            
            logger.info(f"🎯 TP1 TRIGGER: Chart turned bearish (score={bearishness.score}, signals={bearishness.signals})")
            logger.info(f"   ROI: {tracking_state.current_roi_pct:.1f}% | Price: ${context.get('market_cap', 0)/1000:.0f}K")
            
            # Save context snapshot for TP2 comparison
            tracking_state.context_at_tp1 = context.copy()
            tracking_state.bearishness_at_tp1 = bearishness.score
            tracking_state.highest_price_since_tp1 = context.get('price', tracking_state.current_price)
            tracking_state.price_at_tp1 = context.get('price', tracking_state.current_price)
            tracking_state.last_tp_time = context.get('timestamp', datetime.now().timestamp())
            tracking_state.entry_volume_profile = tracking_state.entry_volume_profile or context.get('volume_profile', 'moderate')
            
            return True
        
        return False
    
    def should_fire_tp2(self, context: Dict[str, Any], tracking_state) -> bool:
        """
        TP2: Additional profit-taking when conditions change
        
        Requirements (ONE of these):
        - Option A: Chart is MORE bearish than at TP1
        - Option B: New high with reversal risk detected
        - Option C: Bullish recovery confirmed (take partial on strength)
        
        Returns: (should_fire, reason)
        """
        # Check prerequisites
        only_tp1_taken = tracking_state.tp_signals_count == 1
        
        if not only_tp1_taken:
            return False
        
        # Ensure we have TP1 context
        if not hasattr(tracking_state, 'context_at_tp1') or not tracking_state.context_at_tp1:
            logger.warning("⚠️ TP2 check but no TP1 context saved - skipping")
            return False
        
        # OPTION A: Increased bearishness
        bearishness_now = self.classifier._calculate_bearishness_score(context)
        bearishness_at_tp1 = getattr(tracking_state, 'bearishness_at_tp1', 0)
        
        bearishness_increased = bearishness_now.score > (bearishness_at_tp1 + 2)  # Significantly more bearish
        
        if bearishness_increased:
            logger.info(f"🎯 TP2 TRIGGER (Increased Bearishness): {bearishness_at_tp1} → {bearishness_now.score}")
            logger.info(f"   New bearish signals: {bearishness_now.signals}")
            
            # Save context for TP3
            tracking_state.context_at_tp2 = context.copy()
            tracking_state.highest_price_since_tp2 = context.get('price', tracking_state.current_price)
            tracking_state.last_tp_time = context.get('timestamp', datetime.now().timestamp())
            
            return True
        
        # OPTION B: New high with reversal risk
        current_price = context.get('price', tracking_state.current_price)
        highest_since_tp1 = getattr(tracking_state, 'highest_price_since_tp1', tracking_state.price_at_tp1)
        
        # Update highest price tracking
        if current_price > highest_since_tp1:
            tracking_state.highest_price_since_tp1 = current_price
        
        new_high = current_price > highest_since_tp1
        has_reversal = self.classifier._has_reversal_risk(context, tracking_state)
        
        if new_high and has_reversal:
            logger.info(f"🎯 TP2 TRIGGER (New High Reversal): Price ${current_price:.6f} (new high) with reversal signals")
            
            # Save context for TP3
            tracking_state.context_at_tp2 = context.copy()
            tracking_state.highest_price_since_tp2 = current_price
            tracking_state.last_tp_time = context.get('timestamp', datetime.now().timestamp())
            
            return True
        
        # OPTION C: Bullish recovery (take partial on strength)
        chart_bullish = self.classifier._is_bullish(context)
        meaningful_recovery = current_price > (tracking_state.price_at_tp1 * 1.05)  # 5% above TP1 price
        
        if chart_bullish and meaningful_recovery:
            logger.info(f"🎯 TP2 TRIGGER (Bullish Recovery): Chart bullish + {((current_price/tracking_state.price_at_tp1 - 1) * 100):.1f}% recovery")
            
            # Save context for TP3
            tracking_state.context_at_tp2 = context.copy()
            tracking_state.highest_price_since_tp2 = current_price
            tracking_state.last_tp_time = context.get('timestamp', datetime.now().timestamp())
            
            return True
        
        return False
    
    def should_fire_tp3(self, context: Dict[str, Any], tracking_state) -> bool:
        """
        TP3: Final exit when momentum exhausted
        
        Requirements (ONE of these):
        - Very bearish conditions
        - Activity clearly dropping (exhaustion)
        - Stagnation (no new momentum for extended period)
        
        Returns: (should_fire, reason)
        """
        # Check prerequisites
        two_tps_taken = tracking_state.tp_signals_count == 2
        
        if not two_tps_taken:
            return False
        
        # OPTION A: Very bearish
        very_bearish = self.classifier._is_very_bearish(context)
        
        if very_bearish:
            bearishness = self.classifier._calculate_bearishness_score(context)
            logger.info(f"🎯 TP3 TRIGGER (Very Bearish): Score={bearishness.score}, signals={bearishness.signals}")
            return True
        
        # OPTION B: Activity dropping
        activity_dropping = self.classifier._is_activity_dropping(context, tracking_state)
        
        if activity_dropping:
            logger.info(f"🎯 TP3 TRIGGER (Activity Dropping): Momentum exhaustion detected")
            return True
        
        # OPTION C: Stagnation
        stagnant = self.classifier._is_stagnant(context, tracking_state)
        
        if stagnant:
            logger.info(f"🎯 TP3 TRIGGER (Stagnation): Extended consolidation without new momentum")
            return True
        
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
        
        # Check TP1
        if self.should_fire_tp1(context, tracking_state):
            return {
                'should_fire': True,
                'tp_level': 1,
                'reason': 'Chart turned bearish - first profit-taking',
                'override': False
            }
        
        # Check TP2
        if self.should_fire_tp2(context, tracking_state):
            return {
                'should_fire': True,
                'tp_level': 2,
                'reason': 'Context shift detected - additional profit-taking',
                'override': False
            }
        
        # Check TP3
        if self.should_fire_tp3(context, tracking_state):
            return {
                'should_fire': True,
                'tp_level': 3,
                'reason': 'Momentum exhausted - final exit',
                'override': False
            }
        
        # No TP trigger
        return {
            'should_fire': False,
            'tp_level': None,
            'reason': 'Chart still bullish or neutral - continue monitoring',
            'override': False
        }

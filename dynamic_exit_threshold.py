"""
Dynamic Exit Threshold Calculator

Instead of using a fixed 0.40 gap requirement between exit_score and HOLD score,
this calculates an adaptive threshold based on:
1. Current ROI (higher ROI = lower threshold, easier to exit)
2. Time in position (longer time = lower threshold)
3. TP count (more TPs fired = lower threshold for next TP)

This allows earlier exits during strong pumps and prevents missing peaks.
"""

import logging
from typing import Dict, Any
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class DynamicExitThreshold:
    """
    Calculates adaptive exit thresholds based on position context
    """
    
    def __init__(self):
        """Initialize dynamic threshold calculator"""
        # Phase 1 Redesign (Nov 20): LEARNED base threshold from 368 exit performance
        # REMOVED: Fixed 0.40 base threshold
        # NOW: Data-driven threshold optimized based on historical exit outcomes
        try:
            from adaptive_thresholds import adaptive_thresholds
            self.base_threshold = adaptive_thresholds.get_exit_threshold()
            logger.info(f"📊 Using LEARNED base threshold: {self.base_threshold:.2f} (from 368 exits)")
        except Exception as e:
            logger.error(f"❌ Failed to load learned threshold: {e} - using default 0.40")
            self.base_threshold = 0.40
        
        # ROI-based adjustments
        # FIX (Nov 24, 2025): Added NEGATIVE ROI tiers to prevent blocking exits when losing money
        # Root cause: bel token hit -15.8% ROI, AI wanted to exit (0.910 score) but threshold
        # was 0.55, blocking exit → continued to -42% loss
        # Philosophy: NEGATIVE ROI = Make exits EASIER to protect capital
        self.roi_thresholds = {
            100: 0.05,   # At 100%+ ROI, only need 0.05 gap (very easy to exit)
            75: 0.10,    # At 75% ROI, need 0.10 gap
            50: 0.15,    # At 50% ROI, need 0.15 gap
            25: 0.25,    # At 25% ROI, need 0.25 gap
            10: 0.35,    # At 10% ROI, need 0.35 gap
            0: 0.40,     # 0-10% ROI, need full 0.40 gap (conservative)
            -10: 0.30,   # 🔥 NEGATIVE: -10 to 0% → easier exit (protect capital)
            -25: 0.20,   # 🔥 NEGATIVE: -25 to -10% → much easier exit (stop bleeding)
            -40: 0.10    # 🔥 NEGATIVE: Below -40% → very easy exit (damage control)
        }
        
        # Time-based adjustments (reduce threshold as position ages)
        self.time_decay_start = 30  # Start reducing after 30 minutes
        self.time_decay_rate = 0.05  # Reduce by 0.05 per hour
        self.min_threshold = 0.05   # Never go below 0.05
        
    def calculate_threshold(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate dynamic exit threshold based on position context
        
        Args:
            context: Position context containing:
                - current_roi: Current ROI percentage
                - time_in_position_minutes: Minutes since entry
                - tp_signals_sent: Number of TPs already sent
                - position_age_hours: Hours since entry
                - exit_score: (optional) AI exit confidence score 0-1.0
                
        Returns:
            {
                'threshold': float,  # Final adaptive threshold
                'base_threshold': float,  # Starting threshold
                'roi_adjustment': float,  # Adjustment from ROI
                'time_adjustment': float,  # Adjustment from time
                'tp_adjustment': float,  # Adjustment from TP count
                'ai_confidence_override': bool,  # Whether AI confidence override triggered
                'reasoning': str  # Explanation of threshold
            }
        """
        try:
            # Extract context
            current_roi = context.get('current_roi', 0)
            time_in_position_minutes = context.get('time_in_position_minutes', 0)
            tp_count = context.get('tp_signals_sent', 0)
            exit_score = context.get('exit_score', None)
            
            # Start with base threshold
            threshold = self.base_threshold
            roi_adjustment = 0.0
            time_adjustment = 0.0
            tp_adjustment = 0.0
            ai_confidence_override = False
            
            # 🔥 CRITICAL FIX (Nov 24, 2025): HIGH AI CONFIDENCE OVERRIDE
            # Root Cause: bel token had exit_score=0.94 (AI 94% confident to exit!)
            # but threshold=0.55 blocked it → token dumped from +200% to -42% ROI
            # Solution: When AI is VERY confident, trust it and use low threshold
            if exit_score is not None:
                if exit_score >= 0.85:
                    threshold = 0.10
                    ai_confidence_override = True
                    logger.info(f"🚨 AI CONFIDENCE OVERRIDE: exit_score={exit_score:.2f} ≥ 0.85 → threshold=0.10 (TRUST AI!)")
                elif exit_score >= 0.75:
                    threshold = 0.20
                    ai_confidence_override = True
                    logger.info(f"🎯 AI CONFIDENCE OVERRIDE: exit_score={exit_score:.2f} ≥ 0.75 → threshold=0.20 (trust AI)")
            
            # Only apply normal ROI/time/TP logic if AI confidence didn't override
            if not ai_confidence_override:
                # 1. ROI-Based Adjustment (primary factor)
                roi_threshold = self._get_roi_threshold(current_roi)
                roi_adjustment = roi_threshold - self.base_threshold
                threshold = roi_threshold
            
                # 2. Time-Based Adjustment (reduce threshold as position ages)
                if time_in_position_minutes > self.time_decay_start:
                    hours_aged = time_in_position_minutes / 60.0
                    time_reduction = (hours_aged - 0.5) * self.time_decay_rate  # Start at 30 min
                    time_reduction = max(0, time_reduction)  # Don't increase threshold
                    time_adjustment = -time_reduction
                    threshold -= time_reduction
                
                # 3. TP Count Adjustment (easier to exit after each TP)
                if tp_count > 0:
                    # Reduce threshold by 0.05 for each TP sent (taking profits de-risks position)
                    tp_reduction = tp_count * 0.05
                    tp_adjustment = -tp_reduction
                    threshold -= tp_reduction
                
                # 4. Enforce minimum threshold
                threshold = max(self.min_threshold, threshold)
            
            # Build reasoning
            reasoning = self._build_reasoning(
                current_roi, time_in_position_minutes, tp_count,
                threshold, roi_adjustment, time_adjustment, tp_adjustment,
                ai_confidence_override, exit_score
            )
            
            result = {
                'threshold': threshold,
                'base_threshold': self.base_threshold,
                'roi_adjustment': roi_adjustment,
                'time_adjustment': time_adjustment,
                'tp_adjustment': tp_adjustment,
                'ai_confidence_override': ai_confidence_override,
                'reasoning': reasoning,
                'roi_pct': current_roi,
                'time_in_position_minutes': time_in_position_minutes,
                'tp_count': tp_count
            }
            
            logger.info(f"📊 Dynamic Threshold: {threshold:.2f} (ROI={current_roi:.1f}%, "
                       f"time={time_in_position_minutes:.0f}m, TPs={tp_count})")
            logger.debug(f"   Adjustments: ROI={roi_adjustment:+.2f}, Time={time_adjustment:+.2f}, TP={tp_adjustment:+.2f}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error calculating dynamic threshold: {e}")
            return {
                'threshold': self.base_threshold,
                'base_threshold': self.base_threshold,
                'roi_adjustment': 0.0,
                'time_adjustment': 0.0,
                'tp_adjustment': 0.0,
                'ai_confidence_override': False,
                'reasoning': f"Using base threshold {self.base_threshold} (calculation error)",
                'roi_pct': 0.0,
                'time_in_position_minutes': 0.0,
                'tp_count': 0
            }
    
    def _get_roi_threshold(self, current_roi: float) -> float:
        """
        Get threshold based on current ROI using tiered system
        
        Higher ROI = Lower threshold (easier to exit and take profits)
        Negative ROI = LOWER threshold (easier to exit for capital protection)
        """
        # Find the appropriate tier
        for roi_level in sorted(self.roi_thresholds.keys(), reverse=True):
            if current_roi >= roi_level:
                return self.roi_thresholds[roi_level]
        
        # 🔥 FIX (Nov 24, 2025): For catastrophic losses below lowest tier (< -40%),
        # return the LOWEST threshold (0.10) instead of base_threshold (0.55)
        # This ensures deep losses get EASIER exits, not HARDER
        lowest_threshold = min(self.roi_thresholds.values())
        return lowest_threshold
    
    def _build_reasoning(self, current_roi: float, time_minutes: float, 
                        tp_count: int, final_threshold: float,
                        roi_adj: float, time_adj: float, tp_adj: float,
                        ai_override: bool = False, exit_score: float | None = None) -> str:
        """Build human-readable explanation of threshold calculation"""
        
        parts = []
        
        # AI Confidence Override (highest priority)
        if ai_override and exit_score is not None:
            if exit_score >= 0.85:
                parts.append(f"🚨 AI VERY CONFIDENT ({exit_score:.2f}) → trust AI, low threshold")
            elif exit_score >= 0.75:
                parts.append(f"🎯 AI CONFIDENT ({exit_score:.2f}) → trust AI, reduced threshold")
            return "; ".join(parts) + f" = {final_threshold:.2f} gap required"
        
        # ROI component (only if no AI override)
        # FIX (Nov 24, 2025): Added negative ROI messaging to show "easier exit" logic
        if current_roi >= 75:
            parts.append(f"Very high ROI ({current_roi:.1f}%) → low threshold")
        elif current_roi >= 50:
            parts.append(f"High ROI ({current_roi:.1f}%) → reduced threshold")
        elif current_roi >= 25:
            parts.append(f"Moderate ROI ({current_roi:.1f}%) → standard threshold")
        elif current_roi >= 0:
            parts.append(f"Low ROI ({current_roi:.1f}%) → conservative threshold")
        elif current_roi >= -10:
            parts.append(f"Small loss ({current_roi:.1f}%) → easier exit to protect capital")
        elif current_roi >= -25:
            parts.append(f"Moderate loss ({current_roi:.1f}%) → much easier exit to stop bleeding")
        else:
            parts.append(f"Major loss ({current_roi:.1f}%) → very easy exit for damage control")
        
        # Time component
        if time_adj < -0.01:
            hours = time_minutes / 60.0
            parts.append(f"Position aged {hours:.1f}h → easier exit")
        
        # TP component
        if tp_count > 0:
            parts.append(f"{tp_count} TP(s) taken → de-risked, easier exit")
        
        reasoning = "; ".join(parts)
        reasoning += f" = {final_threshold:.2f} gap required"
        
        return reasoning


# Global singleton instance
dynamic_exit_threshold = DynamicExitThreshold()

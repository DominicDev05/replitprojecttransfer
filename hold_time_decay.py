"""
HOLD Time Decay System

Reduces HOLD boost confidence as positions age, making it easier to exit stale positions.

Rationale:
- Fresh positions (<30 min): Full HOLD protection (prevent panic selling on volatility)
- Aging positions (30m-2h): Gradual decay (memecoin pumps are fast, if nothing happened, exit easier)
- Old positions (>2h): Minimal HOLD (position likely stalled, make exits easy)

This prevents the bot from holding dead positions indefinitely.
"""

import logging
from typing import Dict, Any
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class HoldTimeDecay:
    """
    Calculates time-based decay on HOLD boost to prevent holding stale positions
    """
    
    def __init__(self):
        """Initialize time decay calculator"""
        # Decay configuration
        self.decay_start_minutes = 30  # Start decay after 30 minutes (memecoin pumps are fast)
        self.full_decay_minutes = 120  # Full decay at 2 hours
        self.min_decay_factor = 0.3    # Minimum 30% of original boost (never go to zero)
        
        # Special case: If position has TPs, slower decay (it's working!)
        self.tp_bonus_minutes = 30  # Add 30 min per TP before decay starts
        
    def calculate_decay_factor(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate time decay factor for HOLD boost
        
        Args:
            context: Position context containing:
                - time_in_position_minutes: Minutes since entry
                - tp_signals_sent: Number of TPs already sent
                - current_roi: Current ROI percentage
                
        Returns:
            {
                'decay_factor': float,  # 0.3-1.0 multiplier for HOLD boost
                'effective_age_minutes': float,  # Age after TP bonus adjustment
                'reasoning': str  # Explanation
            }
        """
        try:
            # Extract context
            time_in_position_minutes = context.get('time_in_position_minutes', 0)
            tp_count = context.get('tp_signals_sent', 0)
            current_roi = context.get('current_roi', 0)
            
            # Adjust effective age based on TPs (successful positions get longer HOLD)
            tp_time_bonus = tp_count * self.tp_bonus_minutes
            effective_age = max(0, time_in_position_minutes - tp_time_bonus)
            
            # Calculate decay factor
            if effective_age < self.decay_start_minutes:
                # No decay yet - full HOLD protection
                decay_factor = 1.0
                reasoning = f"Fresh position ({time_in_position_minutes:.0f}m) - full HOLD protection"
                
            elif effective_age >= self.full_decay_minutes:
                # Full decay - minimal HOLD
                decay_factor = self.min_decay_factor
                reasoning = f"Stale position ({time_in_position_minutes:.0f}m, {tp_count} TPs) - minimal HOLD (easy exit)"
                
            else:
                # Linear decay between start and full decay
                decay_range = self.full_decay_minutes - self.decay_start_minutes
                age_in_range = effective_age - self.decay_start_minutes
                decay_progress = age_in_range / decay_range
                
                # Decay from 1.0 to min_decay_factor
                decay_factor = 1.0 - (decay_progress * (1.0 - self.min_decay_factor))
                decay_factor = max(self.min_decay_factor, min(1.0, decay_factor))
                
                reasoning = (f"Aging position ({time_in_position_minutes:.0f}m, {tp_count} TPs) - "
                           f"decaying HOLD ({decay_factor:.0%} strength)")
            
            # Log significant decay
            if decay_factor < 1.0:
                logger.info(f"⏰ TIME DECAY: HOLD boost reduced to {decay_factor:.0%} "
                           f"(position age={time_in_position_minutes:.0f}m, TPs={tp_count})")
                if tp_time_bonus > 0:
                    logger.info(f"   TP bonus: +{tp_time_bonus}m effective rejuvenation")
            
            result = {
                'decay_factor': decay_factor,
                'effective_age_minutes': effective_age,
                'tp_time_bonus': tp_time_bonus,
                'reasoning': reasoning
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Error calculating time decay: {e}")
            return {
                'decay_factor': 1.0,
                'effective_age_minutes': 0,
                'tp_time_bonus': 0,
                'reasoning': "Using full HOLD (calculation error)"
            }
    
    def apply_decay_to_boost(self, original_boost: float, 
                            time_in_position_minutes: float,
                            tp_count: int = 0,
                            current_roi: float = 0) -> tuple:
        """
        Apply time decay to a HOLD boost
        
        Args:
            original_boost: Original HOLD boost value (e.g., 0.8, 0.4, 0.15)
            time_in_position_minutes: Minutes since entry
            tp_count: Number of TPs sent
            current_roi: Current ROI percentage
            
        Returns:
            (decayed_boost, decay_factor, reasoning)
        """
        context = {
            'time_in_position_minutes': time_in_position_minutes,
            'tp_signals_sent': tp_count,
            'current_roi': current_roi
        }
        
        decay_result = self.calculate_decay_factor(context)
        
        decayed_boost = original_boost * decay_result['decay_factor']
        
        return (
            decayed_boost,
            decay_result['decay_factor'],
            decay_result['reasoning']
        )


# Global singleton instance
hold_time_decay = HoldTimeDecay()

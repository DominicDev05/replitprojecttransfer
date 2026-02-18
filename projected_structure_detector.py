"""
PROJECTED STRUCTURE DETECTOR (Feb 19, 2026)

Detects forming bearish trendlines with only 2 connection points
and projects where the 3rd touch would be.

Key insight from performance analysis:
- Grokius, Jerry, Black Trout, Jeffrey Epstein's Dog all entered
  right before a bearish trendline confirmed its 3rd touch
- The bot couldn't see the trendline because it only had 2 points
- A real trader would see 2 lower-highs forming a descending line
  and WAIT before buying

This module projects that line forward and flags tokens where
price is approaching the projected resistance from below.

When detected:
    entry_state = DEFERRED
    Wait until: breakout above line OR rejection confirmed (go to support)
"""

import logging
from dataclasses import dataclass
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class ProjectedBearishResult:
    should_defer: bool
    confidence: float
    projected_resistance: float
    distance_to_resistance_pct: float
    touch_points: int
    slope_per_candle: float
    approaching_from_below: bool
    reasons: List[str]


class ProjectedStructureDetector:
    """
    Detects emerging bearish trendlines using 2-point projection.
    
    When 2 lower-highs form a potential descending line and price
    is approaching from below, this flags the entry as DEFER.
    """
    
    DEFER_DISTANCE_PCT = 10.0
    HIGH_CONFIDENCE_DISTANCE_PCT = 5.0
    MIN_SLOPE_PCT_PER_CANDLE = -0.3
    
    def evaluate(
        self,
        candles: List[Dict[str, Any]],
        current_price: float,
        token_name: str = ""
    ) -> ProjectedBearishResult:
        """
        Main evaluation - check if price is approaching a projected bearish trendline.
        
        Returns ProjectedBearishResult with defer recommendation.
        """
        default_result = ProjectedBearishResult(
            should_defer=False,
            confidence=0.0,
            projected_resistance=0.0,
            distance_to_resistance_pct=100.0,
            touch_points=0,
            slope_per_candle=0.0,
            approaching_from_below=False,
            reasons=[]
        )
        
        if not candles or len(candles) < 10 or current_price <= 0:
            return default_result
        
        try:
            swing_highs = self._find_swing_highs(candles)
            
            if len(swing_highs) < 2:
                return default_result
            
            best_pair = self._find_best_descending_pair(swing_highs, candles)
            
            if best_pair is None:
                return default_result
            
            idx1, val1, idx2, val2 = best_pair
            
            slope = (val2 - val1) / (idx2 - idx1) if idx2 != idx1 else 0
            
            current_idx = len(candles) - 1
            projected_resistance = val2 + slope * (current_idx - idx2)
            
            if projected_resistance <= 0:
                return default_result
            
            slope_pct = (slope / val1) * 100 if val1 > 0 else 0
            
            if slope_pct > self.MIN_SLOPE_PCT_PER_CANDLE:
                return default_result
            
            distance_pct = ((projected_resistance - current_price) / current_price) * 100
            
            recent_closes = [c.get('close', 0) for c in candles[-5:] if isinstance(c, dict)]
            approaching_from_below = (
                distance_pct > 0 and
                distance_pct < self.DEFER_DISTANCE_PCT and
                len(recent_closes) >= 2 and
                recent_closes[-1] > recent_closes[0] * 0.99
            )
            
            confidence = 0.0
            reasons = []
            
            if distance_pct <= 0:
                confidence = 0.95
                reasons.append(f"Price ABOVE projected bearish TL (already rejected or breaking)")
                approaching_from_below = False
            elif distance_pct < self.HIGH_CONFIDENCE_DISTANCE_PCT:
                confidence = 0.85
                reasons.append(f"Price {distance_pct:.1f}% from projected bearish TL (very close)")
            elif distance_pct < self.DEFER_DISTANCE_PCT:
                confidence = 0.65
                reasons.append(f"Price {distance_pct:.1f}% from projected bearish TL (approaching)")
            else:
                return default_result
            
            should_defer = approaching_from_below and confidence >= 0.6
            
            if should_defer:
                logger.warning(
                    f"⚠️ [{token_name}] PROJECTED BEARISH TL: Price {distance_pct:.1f}% from "
                    f"projected resistance at {projected_resistance:.8f} (slope: {slope_pct:.2f}%/candle). "
                    f"DEFER recommended (conf={confidence:.0%})"
                )
                reasons.append("DEFER: Wait for breakout above line OR rejection at support")
            
            return ProjectedBearishResult(
                should_defer=should_defer,
                confidence=confidence,
                projected_resistance=projected_resistance,
                distance_to_resistance_pct=distance_pct,
                touch_points=2,
                slope_per_candle=slope_pct,
                approaching_from_below=approaching_from_below,
                reasons=reasons
            )
            
        except Exception as e:
            logger.error(f"Error in projected structure detector: {e}")
            return default_result
    
    def _find_swing_highs(self, candles: List[Dict[str, Any]]) -> List[tuple]:
        """Find swing high points (local maxima) in candle data"""
        highs = [c.get('high', 0) for c in candles if isinstance(c, dict)]
        swing_highs = []
        
        for i in range(2, len(highs) - 2):
            if (highs[i] > highs[i-1] and highs[i] > highs[i-2] and
                highs[i] > highs[i+1] and highs[i] > highs[i+2]):
                swing_highs.append((i, highs[i]))
        
        return swing_highs
    
    def _find_best_descending_pair(
        self,
        swing_highs: List[tuple],
        candles: List[Dict[str, Any]]
    ) -> Optional[tuple]:
        """
        Find the best pair of descending swing highs to project.
        Prefer recent pairs with clear descending slope.
        """
        best_pair = None
        best_score = 0.0
        
        for i in range(len(swing_highs) - 1):
            for j in range(i + 1, len(swing_highs)):
                idx1, val1 = swing_highs[i]
                idx2, val2 = swing_highs[j]
                
                if val2 >= val1:
                    continue
                
                decline_pct = ((val1 - val2) / val1) * 100
                if decline_pct < 3:
                    continue
                
                recency = idx2 / len(candles) if len(candles) > 0 else 0
                separation = idx2 - idx1
                
                score = decline_pct * recency * min(separation / 5, 1.0)
                
                if score > best_score:
                    best_score = score
                    best_pair = (idx1, val1, idx2, val2)
        
        return best_pair


projected_structure_detector = ProjectedStructureDetector()


def get_projected_structure_detector() -> ProjectedStructureDetector:
    """Get the singleton instance"""
    return projected_structure_detector

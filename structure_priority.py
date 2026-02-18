"""
STRUCTURE PRIORITY SYSTEM (Feb 19, 2026)

Dynamic priority system for support vs trendline based on market phase.

Key insight from performance analysis:
- During EXPANSION: trendline is the real structure, support is noise
- Tokens repeatedly dip below support but respect trendlines
- Examples: Palantir, PETAH, Sad Bunny, Austin Appelbee, BLM, JEWJITSU

During EXPANSION:
    trendline_weight = HIGH (primary structure)
    support_weight = LOW (noise, retests expected)

During DISTRIBUTION/COLLAPSE:
    support_weight = HIGH (structure matters)
    trendline_weight = MODERATE

During ACCUMULATION/UNKNOWN:
    Both moderate weight
"""

import logging
from dataclasses import dataclass
from typing import Dict, Any, Optional
from enum import Enum

logger = logging.getLogger(__name__)


class StructureWeight(Enum):
    HIGH = "HIGH"
    MODERATE = "MODERATE"
    LOW = "LOW"
    NONE = "NONE"


@dataclass
class StructurePriority:
    trendline_weight: StructureWeight
    support_weight: StructureWeight
    support_break_threshold_pct: float
    allow_support_break_exit: bool
    phase: str
    reasons: list


class StructurePrioritySystem:
    """
    Determines which structural elements (support vs trendline) take priority
    based on the current market phase.
    """
    
    def evaluate(
        self,
        market_phase: str,
        chart_analysis: Dict[str, Any],
        current_roi: float = 0.0,
        time_in_trade_min: float = 0.0
    ) -> StructurePriority:
        """
        Evaluate which structure takes priority.
        
        Returns StructurePriority with weights and thresholds.
        """
        phase = (market_phase or "UNKNOWN").upper()
        
        if phase == "EXPANSION":
            return self._expansion_priority(chart_analysis, current_roi, time_in_trade_min)
        elif phase == "DISTRIBUTION":
            return self._distribution_priority(chart_analysis, current_roi)
        elif phase == "COLLAPSE":
            return self._collapse_priority()
        else:
            return self._default_priority(chart_analysis, current_roi)
    
    def _expansion_priority(
        self, chart_analysis: Dict[str, Any], current_roi: float, time_in_trade_min: float
    ) -> StructurePriority:
        """
        EXPANSION: Trendline is king, support breaks are noise.
        
        Support break exits are BLOCKED unless trendline is also broken.
        Support break threshold is widened to 12-15%.
        """
        reasons = []
        
        has_trendline = self._has_bullish_trendline(chart_analysis)
        
        if has_trendline:
            reasons.append("EXPANSION + bullish TL intact: Support breaks are retests, not breakdowns")
            return StructurePriority(
                trendline_weight=StructureWeight.HIGH,
                support_weight=StructureWeight.LOW,
                support_break_threshold_pct=15.0,
                allow_support_break_exit=False,
                phase="EXPANSION",
                reasons=reasons
            )
        else:
            reasons.append("EXPANSION but no clear trendline: Support gets moderate weight")
            return StructurePriority(
                trendline_weight=StructureWeight.MODERATE,
                support_weight=StructureWeight.MODERATE,
                support_break_threshold_pct=12.0,
                allow_support_break_exit=True,
                phase="EXPANSION",
                reasons=reasons
            )
    
    def _distribution_priority(
        self, chart_analysis: Dict[str, Any], current_roi: float
    ) -> StructurePriority:
        """DISTRIBUTION: Support breaks matter, exits allowed normally"""
        return StructurePriority(
            trendline_weight=StructureWeight.MODERATE,
            support_weight=StructureWeight.HIGH,
            support_break_threshold_pct=8.0,
            allow_support_break_exit=True,
            phase="DISTRIBUTION",
            reasons=["DISTRIBUTION: Support breaks are significant"]
        )
    
    def _collapse_priority(self) -> StructurePriority:
        """COLLAPSE: Everything matters, exit immediately"""
        return StructurePriority(
            trendline_weight=StructureWeight.NONE,
            support_weight=StructureWeight.HIGH,
            support_break_threshold_pct=5.0,
            allow_support_break_exit=True,
            phase="COLLAPSE",
            reasons=["COLLAPSE: Immediate exit priority"]
        )
    
    def _default_priority(
        self, chart_analysis: Dict[str, Any], current_roi: float
    ) -> StructurePriority:
        """UNKNOWN/ACCUMULATION: Moderate weights for both"""
        has_trendline = self._has_bullish_trendline(chart_analysis)
        
        threshold = 12.0 if has_trendline else 8.0
        
        return StructurePriority(
            trendline_weight=StructureWeight.MODERATE if has_trendline else StructureWeight.LOW,
            support_weight=StructureWeight.MODERATE,
            support_break_threshold_pct=threshold,
            allow_support_break_exit=not has_trendline,
            phase="UNKNOWN",
            reasons=[f"UNKNOWN phase: {'TL provides some protection' if has_trendline else 'Normal sensitivity'}"]
        )
    
    def _has_bullish_trendline(self, chart_analysis: Dict[str, Any]) -> bool:
        """Check if a meaningful bullish trendline exists"""
        if not chart_analysis:
            return False
        
        diagonal = chart_analysis.get('diagonal_analysis', {})
        if isinstance(diagonal, dict):
            ascending = diagonal.get('ascending_support')
            if isinstance(ascending, dict) and ascending.get('touches', 0) >= 2:
                return True
        
        candles = chart_analysis.get('candles', [])
        if isinstance(candles, list) and len(candles) >= 6:
            lows = [c.get('low', 0) for c in candles[-8:] if isinstance(c, dict) and c.get('low', 0) > 0]
            if len(lows) >= 4:
                hl_count = sum(1 for i in range(1, len(lows)) if lows[i] > lows[i-1] * 0.995)
                if hl_count >= 3:
                    return True
        
        return False


structure_priority = StructurePrioritySystem()


def get_structure_priority() -> StructurePrioritySystem:
    """Get the singleton instance"""
    return structure_priority

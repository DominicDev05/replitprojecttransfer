"""
Structure Gate - Wyckoff-Lite Detection for Memecoins
Created: Dec 29, 2025

PURPOSE: Detect tokens with NO technical structure (pure pump-and-dumps)
before allowing entry. This prevents entering tokens that:
- Spike vertically with no prior consolidation
- Have zero support levels (never tested any price)
- Are pure manipulation with instant dump risk

This is NOT strict Wyckoff - it's adapted for memecoin volatility.
We're asking: "Did this token BUILD any base before pumping?"

SCORING:
- 0-25: No structure (pure pump-dump) → BLOCK
- 26-50: Weak structure → Learning only, no BUY
- 51-75: Moderate structure → Normal processing  
- 76-100: Strong structure → Priority signal

KEY METRICS:
1. Consolidation Ratio: Time in sideways vs total chart time
2. Pump Speed: How fast did it spike? (% gain per minute)
3. Support Touches: Did price test any level multiple times?
4. Base Width: How many candles of consolidation before pump?
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class StructureQuality(Enum):
    """Structure quality classification"""
    NO_STRUCTURE = "no_structure"      # 0-25: Pure pump-dump
    WEAK_STRUCTURE = "weak_structure"  # 26-50: Minimal structure
    MODERATE_STRUCTURE = "moderate"    # 51-75: Tradeable structure
    STRONG_STRUCTURE = "strong"        # 76-100: Well-developed structure


@dataclass
class StructureResult:
    """Result from structure analysis"""
    score: float  # 0-100
    quality: StructureQuality
    consolidation_ratio: float  # 0-1 (what % of candles are in consolidation)
    pump_speed_pct_per_min: float  # % gain per minute during pump
    support_touches: int  # How many times price touched support levels
    base_width_candles: int  # How many candles of consolidation
    has_base: bool  # Did it form any base before pumping?
    is_blocked: bool  # Should we block this token?
    block_reason: str  # Why it's blocked (if applicable)
    reasoning: str  # Human-readable explanation


class StructureGate:
    """
    Detects tokens with no technical structure (pump-and-dumps).
    Uses Wyckoff-lite principles adapted for memecoin volatility.
    """
    
    # Thresholds (memecoin-adjusted - not too strict)
    THRESHOLDS = {
        # Minimum consolidation requirements
        'min_consolidation_ratio': 0.15,  # At least 15% of candles in consolidation
        'min_base_candles': 3,  # At least 3 candles of sideways action
        
        # Pump speed limits
        'extreme_pump_speed': 100,  # >100% per minute = extreme pump
        'high_pump_speed': 50,  # >50% per minute = suspicious
        'normal_pump_speed': 20,  # <20% per minute = healthy growth
        
        # Support requirements
        'min_support_touches': 2,  # At least 2 touches of a support level
        
        # Consolidation range (what counts as "sideways")
        'consolidation_range_pct': 15,  # <15% range = consolidation
        
        # Structure score thresholds
        'block_threshold': 25,  # Below this = block
        'learning_only_threshold': 50,  # Below this = learning only
        'priority_threshold': 75,  # Above this = priority signal
    }
    
    def __init__(self):
        logger.info("🏗️ StructureGate initialized - Wyckoff-lite detection active")
    
    def analyze_structure(
        self,
        candle_data: List[Dict[str, Any]],
        current_price: float = 0
    ) -> StructureResult:
        """
        Analyze token's price structure to detect pump-and-dumps.
        
        Args:
            candle_data: List of 1m OHLCV candles (oldest to newest)
            current_price: Current token price
            
        Returns:
            StructureResult with score and classification
        """
        try:
            if not candle_data or len(candle_data) < 5:
                logger.warning("⚠️ Insufficient candle data for structure analysis")
                return self._create_default_result("Insufficient data for analysis")
            
            # Extract prices
            closes = [c.get('close', 0) for c in candle_data if c.get('close', 0) > 0]
            highs = [c.get('high', 0) for c in candle_data if c.get('high', 0) > 0]
            lows = [c.get('low', 0) for c in candle_data if c.get('low', 0) > 0]
            
            if len(closes) < 5:
                return self._create_default_result("Not enough price data")
            
            # Calculate all metrics
            consolidation_ratio, base_candles = self._calculate_consolidation(closes)
            pump_speed = self._calculate_pump_speed(closes)
            support_touches = self._count_support_touches(lows, closes)
            has_base = base_candles >= self.THRESHOLDS['min_base_candles']
            
            # Calculate overall structure score
            score = self._calculate_structure_score(
                consolidation_ratio=consolidation_ratio,
                pump_speed=pump_speed,
                support_touches=support_touches,
                base_candles=base_candles,
                has_base=has_base
            )
            
            # Classify quality
            quality = self._classify_quality(score)
            
            # 🔥 Jan 7, 2026: HARD BLOCK for tokens with no base formation
            # User requirement: "No base = No entry" - tokens without any consolidation
            # or sideways action are pure pumps that will inevitably crash
            # This is a HARD requirement separate from the score-based blocking
            is_blocked = score < self.THRESHOLDS['block_threshold']
            block_reason = ""
            
            # 🔥 HARD BLOCK: No base formation = BLOCK regardless of score
            if not has_base and base_candles < self.THRESHOLDS['min_base_candles']:
                is_blocked = True
                block_reason = f"NO_BASE_HARD_BLOCK: Token has no base formation ({base_candles} candles < {self.THRESHOLDS['min_base_candles']} min) - pure pump detected, high crash risk"
                logger.warning(f"🛑 STRUCTURE GATE HARD BLOCK: No base formation - {block_reason}")
            elif is_blocked:
                block_reason = self._generate_block_reason(
                    score, consolidation_ratio, pump_speed, support_touches, base_candles
                )
            
            # Generate reasoning
            reasoning = self._generate_reasoning(
                score, quality, consolidation_ratio, pump_speed, 
                support_touches, base_candles, has_base
            )
            
            result = StructureResult(
                score=round(score, 1),
                quality=quality,
                consolidation_ratio=round(consolidation_ratio, 3),
                pump_speed_pct_per_min=round(pump_speed, 1),
                support_touches=support_touches,
                base_width_candles=base_candles,
                has_base=has_base,
                is_blocked=is_blocked,
                block_reason=block_reason,
                reasoning=reasoning
            )
            
            # Log result
            if is_blocked:
                logger.warning(f"🚫 STRUCTURE GATE BLOCKED: Score {score:.1f} - {block_reason}")
            else:
                logger.info(f"🏗️ Structure: {quality.value} (score={score:.1f}, base={base_candles} candles, "
                           f"consolidation={consolidation_ratio:.0%}, pump_speed={pump_speed:.1f}%/min)")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in structure analysis: {e}")
            return self._create_default_result(f"Analysis error: {e}")
    
    def _calculate_consolidation(self, closes: List[float]) -> Tuple[float, int]:
        """
        Calculate consolidation ratio and base width.
        
        Consolidation = candles where price stays within a tight range.
        
        Returns:
            (consolidation_ratio, base_candles)
        """
        if len(closes) < 3:
            return 0.0, 0
        
        consolidation_candles = 0
        longest_base = 0
        current_base_length = 0
        
        window_size = 5  # Look at 5-candle windows
        range_threshold = self.THRESHOLDS['consolidation_range_pct'] / 100
        
        for i in range(len(closes) - window_size + 1):
            window = closes[i:i + window_size]
            window_high = max(window)
            window_low = min(window)
            
            if window_low > 0:
                window_range = (window_high - window_low) / window_low
                
                if window_range <= range_threshold:
                    # This window is consolidating
                    consolidation_candles += 1
                    current_base_length += 1
                    longest_base = max(longest_base, current_base_length)
                else:
                    current_base_length = 0
        
        # Calculate ratio
        total_windows = max(1, len(closes) - window_size + 1)
        consolidation_ratio = consolidation_candles / total_windows
        
        return consolidation_ratio, longest_base
    
    def _calculate_pump_speed(self, closes: List[float]) -> float:
        """
        Calculate pump speed (% gain per minute during the fastest rise).
        
        High pump speed = likely pump-and-dump.
        """
        if len(closes) < 3:
            return 0.0
        
        max_speed = 0.0
        
        # Look at 3-candle segments to find fastest pump
        for i in range(len(closes) - 2):
            start_price = closes[i]
            end_price = closes[i + 2]
            
            if start_price > 0 and end_price > start_price:
                gain_pct = (end_price - start_price) / start_price * 100
                speed = gain_pct / 2  # 2 minutes for 3 candles (1m candles)
                max_speed = max(max_speed, speed)
        
        return max_speed
    
    def _count_support_touches(
        self,
        lows: List[float],
        closes: List[float],
        tolerance_pct: float = 3.0
    ) -> int:
        """
        Count how many times price touched support levels.
        
        Support = a price level that price returned to multiple times.
        More touches = more structure = better.
        """
        if len(lows) < 5:
            return 0
        
        # Find potential support levels (local lows)
        support_levels = []
        for i in range(1, len(lows) - 1):
            if lows[i] < lows[i-1] and lows[i] < lows[i+1]:
                support_levels.append(lows[i])
        
        if not support_levels:
            return 0
        
        # Count touches of each support level
        total_touches = 0
        tolerance = tolerance_pct / 100
        
        for support in support_levels:
            touches = 0
            for low in lows:
                if abs(low - support) / support <= tolerance:
                    touches += 1
            if touches >= 2:  # Only count if touched 2+ times
                total_touches += touches
        
        return total_touches
    
    def _calculate_structure_score(
        self,
        consolidation_ratio: float,
        pump_speed: float,
        support_touches: int,
        base_candles: int,
        has_base: bool
    ) -> float:
        """
        Calculate overall structure score (0-100).
        
        Weights:
        - Consolidation: 30 points
        - Pump speed (inverse): 30 points
        - Support touches: 20 points
        - Base width: 20 points
        """
        score = 0.0
        
        # === CONSOLIDATION SCORE (0-30 points) ===
        # Higher consolidation ratio = more structure
        min_ratio = self.THRESHOLDS['min_consolidation_ratio']
        if consolidation_ratio >= min_ratio * 2:
            score += 30  # Excellent consolidation
        elif consolidation_ratio >= min_ratio:
            score += 20  # Good consolidation
        elif consolidation_ratio >= min_ratio * 0.5:
            score += 10  # Some consolidation
        # else: 0 points - no consolidation
        
        # === PUMP SPEED SCORE (0-30 points) ===
        # Lower pump speed = healthier growth = more points
        extreme_speed = self.THRESHOLDS['extreme_pump_speed']
        high_speed = self.THRESHOLDS['high_pump_speed']
        normal_speed = self.THRESHOLDS['normal_pump_speed']
        
        if pump_speed <= normal_speed:
            score += 30  # Healthy growth rate
        elif pump_speed <= high_speed:
            score += 20  # Somewhat fast but acceptable
        elif pump_speed <= extreme_speed:
            score += 10  # Suspicious speed
        else:
            score += 0  # Extreme pump - likely manipulation
        
        # === SUPPORT TOUCHES SCORE (0-20 points) ===
        min_touches = self.THRESHOLDS['min_support_touches']
        if support_touches >= min_touches * 3:
            score += 20  # Excellent support structure
        elif support_touches >= min_touches * 2:
            score += 15  # Good support
        elif support_touches >= min_touches:
            score += 10  # Minimal support
        elif support_touches >= 1:
            score += 5  # Weak support
        # else: 0 points - no support
        
        # === BASE WIDTH SCORE (0-20 points) ===
        min_base = self.THRESHOLDS['min_base_candles']
        if base_candles >= min_base * 3:
            score += 20  # Wide base (9+ candles)
        elif base_candles >= min_base * 2:
            score += 15  # Good base (6+ candles)
        elif base_candles >= min_base:
            score += 10  # Minimal base (3+ candles)
        elif base_candles >= 1:
            score += 5  # Very thin base
        # else: 0 points - no base
        
        return min(100, max(0, score))
    
    def _classify_quality(self, score: float) -> StructureQuality:
        """Classify structure quality based on score."""
        if score < self.THRESHOLDS['block_threshold']:
            return StructureQuality.NO_STRUCTURE
        elif score < self.THRESHOLDS['learning_only_threshold']:
            return StructureQuality.WEAK_STRUCTURE
        elif score < self.THRESHOLDS['priority_threshold']:
            return StructureQuality.MODERATE_STRUCTURE
        else:
            return StructureQuality.STRONG_STRUCTURE
    
    def _generate_block_reason(
        self,
        score: float,
        consolidation_ratio: float,
        pump_speed: float,
        support_touches: int,
        base_candles: int
    ) -> str:
        """Generate human-readable block reason."""
        reasons = []
        
        if consolidation_ratio < self.THRESHOLDS['min_consolidation_ratio']:
            reasons.append(f"no consolidation ({consolidation_ratio:.0%})")
        
        if pump_speed > self.THRESHOLDS['extreme_pump_speed']:
            reasons.append(f"extreme pump speed ({pump_speed:.0f}%/min)")
        elif pump_speed > self.THRESHOLDS['high_pump_speed']:
            reasons.append(f"suspicious pump speed ({pump_speed:.0f}%/min)")
        
        if support_touches < self.THRESHOLDS['min_support_touches']:
            reasons.append(f"no support levels ({support_touches} touches)")
        
        if base_candles < self.THRESHOLDS['min_base_candles']:
            reasons.append(f"no base formed ({base_candles} candles)")
        
        if not reasons:
            reasons.append("insufficient structure")
        
        return f"Pump-dump pattern: {', '.join(reasons)}. Score: {score:.0f}/100"
    
    def _generate_reasoning(
        self,
        score: float,
        quality: StructureQuality,
        consolidation_ratio: float,
        pump_speed: float,
        support_touches: int,
        base_candles: int,
        has_base: bool
    ) -> str:
        """Generate detailed reasoning for the analysis."""
        parts = [f"Structure Score: {score:.0f}/100 ({quality.value})"]
        
        if has_base:
            parts.append(f"Base: {base_candles} candles")
        else:
            parts.append("No base formed")
        
        parts.append(f"Consolidation: {consolidation_ratio:.0%}")
        parts.append(f"Pump speed: {pump_speed:.1f}%/min")
        parts.append(f"Support touches: {support_touches}")
        
        return " | ".join(parts)
    
    def _create_default_result(self, reason: str) -> StructureResult:
        """
        Create default result for error/insufficient data cases.
        
        🔥 PHASE 3B FIX (Jan 3, 2026): FAIL-CLOSED behavior
        Expert diagnosis: Insufficient data returned score=50 and is_blocked=False,
        allowing potentially dangerous tokens through.
        
        Now: Insufficient data = BLOCK (fail-closed for safety)
        """
        logger.warning(f"🚫 StructureGate: Returning BLOCKED result due to: {reason}")
        return StructureResult(
            score=0.0,  # 🔥 FIX: Zero score = blocked
            quality=StructureQuality.NO_STRUCTURE,
            consolidation_ratio=0.0,
            pump_speed_pct_per_min=0.0,
            support_touches=0,
            base_width_candles=0,
            has_base=False,
            is_blocked=True,  # 🔥 FIX: FAIL-CLOSED - block on insufficient data
            block_reason=f"FAIL_CLOSED: {reason}",
            reasoning=f"BLOCKED (fail-closed): {reason}"
        )
    
    def should_block_entry(self, candle_data: List[Dict[str, Any]]) -> Tuple[bool, str]:
        """
        Quick check if token should be blocked.
        
        Returns:
            (should_block, reason)
        """
        result = self.analyze_structure(candle_data)
        return result.is_blocked, result.block_reason
    
    def is_learning_only(self, candle_data: List[Dict[str, Any]]) -> Tuple[bool, str]:
        """
        Check if token should be learning-only (no BUY signal).
        
        Returns:
            (is_learning_only, reason)
        """
        result = self.analyze_structure(candle_data)
        
        if result.is_blocked:
            return True, f"Blocked: {result.block_reason}"
        
        if result.score < self.THRESHOLDS['learning_only_threshold']:
            return True, f"Weak structure (score={result.score:.0f}) - learning only"
        
        return False, ""


# Singleton instance
structure_gate = StructureGate()

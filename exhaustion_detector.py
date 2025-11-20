"""
Exhaustion Detector - Identifies pump exhaustion through divergence analysis

Detects two key exhaustion signals:
1. Volume Divergence: Price increasing but volume declining (weak buying pressure)
2. RSI Divergence: Price making higher highs but RSI making lower highs (momentum loss)

These signals help identify peak exhaustion before dumps, allowing earlier TPs.
"""

import logging
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)


class ExhaustionDetector:
    """
    Detects pump exhaustion through volume and RSI divergence analysis
    """
    
    def __init__(self):
        """Initialize exhaustion detector"""
        self.volume_lookback_periods = 5  # Check last 5 data points
        self.rsi_lookback_periods = 5
        self.divergence_threshold = 0.3  # 30% divergence required
        
    def detect_exhaustion(self, tech_scores: Dict[str, Any], 
                         price_history: Optional[List[float]] = None,
                         volume_history: Optional[List[float]] = None,
                         rsi_history: Optional[List[float]] = None) -> Dict[str, Any]:
        """
        Detect pump exhaustion signals
        
        Args:
            tech_scores: Technical analysis scores from TechnicalContextService
            price_history: Recent price data points (newest last)
            volume_history: Recent volume data points (newest last)
            rsi_history: Recent RSI values (newest last)
            
        Returns:
            {
                'exhaustion_detected': bool,
                'volume_divergence': bool,
                'rsi_divergence': bool,
                'exhaustion_score': float (0-1),
                'signals': List[str]
            }
        """
        try:
            signals = []
            exhaustion_score = 0.0
            
            # Extract current values from tech_scores
            current_rsi = tech_scores.get('rsi', 50)
            
            # 1. Volume Divergence Detection
            volume_divergence = False
            if price_history and volume_history and len(price_history) >= self.volume_lookback_periods:
                volume_divergence = self._detect_volume_divergence(price_history, volume_history)
                if volume_divergence:
                    signals.append("Volume divergence: Price up, volume down (weak buyers)")
                    exhaustion_score += 0.4
                    logger.info("🚨 VOLUME DIVERGENCE detected: Price rising but volume declining")
            
            # 2. RSI Divergence Detection
            rsi_divergence = False
            if price_history and rsi_history and len(rsi_history) >= self.rsi_lookback_periods:
                rsi_divergence = self._detect_rsi_divergence(price_history, rsi_history)
                if rsi_divergence:
                    signals.append("RSI divergence: Price higher highs, RSI lower highs (momentum loss)")
                    exhaustion_score += 0.4
                    logger.info("🚨 RSI DIVERGENCE detected: Price making higher highs but RSI weakening")
            elif current_rsi > 70:
                # Fallback: Overbought RSI
                signals.append(f"RSI overbought: {current_rsi:.1f} (exhaustion likely)")
                exhaustion_score += 0.2
                logger.info(f"⚠️ RSI OVERBOUGHT: {current_rsi:.1f} (pump may be exhausted)")
            
            # 3. Combined Divergence (both signals = very strong exhaustion)
            if volume_divergence and rsi_divergence:
                signals.append("⚠️ DOUBLE DIVERGENCE: Both volume and RSI diverging (high exhaustion risk)")
                exhaustion_score = 1.0  # Max exhaustion
                logger.warning("🔥 DOUBLE DIVERGENCE DETECTED - Pump likely exhausted!")
            
            exhaustion_detected = exhaustion_score >= 0.4
            
            result = {
                'exhaustion_detected': exhaustion_detected,
                'volume_divergence': volume_divergence,
                'rsi_divergence': rsi_divergence,
                'exhaustion_score': min(1.0, exhaustion_score),
                'signals': signals,
                'rsi': current_rsi
            }
            
            if exhaustion_detected:
                logger.info(f"💥 EXHAUSTION DETECTED (score={exhaustion_score:.2f}): {', '.join(signals)}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error detecting exhaustion: {e}")
            return {
                'exhaustion_detected': False,
                'volume_divergence': False,
                'rsi_divergence': False,
                'exhaustion_score': 0.0,
                'signals': [],
                'rsi': 50
            }
    
    def _detect_volume_divergence(self, price_history: List[float], 
                                  volume_history: List[float]) -> bool:
        """
        Detect volume divergence: Price trending up but volume trending down
        
        Returns True if divergence detected
        """
        try:
            # Take last N periods
            recent_prices = price_history[-self.volume_lookback_periods:]
            recent_volumes = volume_history[-self.volume_lookback_periods:]
            
            if len(recent_prices) < 3 or len(recent_volumes) < 3:
                return False
            
            # Calculate price trend (simple linear trend)
            price_trend = self._calculate_trend(recent_prices)
            volume_trend = self._calculate_trend(recent_volumes)
            
            # Divergence: Price trending up (+) but volume trending down (-)
            # Require significant divergence (>30% difference in trends)
            if price_trend > 0 and volume_trend < 0:
                divergence_strength = abs(price_trend + volume_trend) / max(abs(price_trend), 0.01)
                
                if divergence_strength >= self.divergence_threshold:
                    logger.debug(f"Volume divergence strength: {divergence_strength:.2f} "
                               f"(price_trend={price_trend:.2f}, volume_trend={volume_trend:.2f})")
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error detecting volume divergence: {e}")
            return False
    
    def _detect_rsi_divergence(self, price_history: List[float], 
                               rsi_history: List[float]) -> bool:
        """
        Detect RSI divergence: Price making higher highs but RSI making lower highs
        
        Returns True if divergence detected
        """
        try:
            # Take last N periods
            recent_prices = price_history[-self.rsi_lookback_periods:]
            recent_rsi = rsi_history[-self.rsi_lookback_periods:]
            
            if len(recent_prices) < 3 or len(recent_rsi) < 3:
                return False
            
            # Find local peaks in price and RSI
            price_peaks = self._find_peaks(recent_prices)
            rsi_peaks = self._find_peaks(recent_rsi)
            
            # Need at least 2 peaks to compare
            if len(price_peaks) < 2 or len(rsi_peaks) < 2:
                return False
            
            # Check if latest price peak is higher than previous, but RSI peak is lower
            latest_price_peak = price_peaks[-1]
            prev_price_peak = price_peaks[-2]
            latest_rsi_peak = rsi_peaks[-1]
            prev_rsi_peak = rsi_peaks[-2]
            
            # Divergence: Higher price high but lower RSI high
            if latest_price_peak > prev_price_peak and latest_rsi_peak < prev_rsi_peak:
                divergence_pct = ((latest_price_peak - prev_price_peak) / prev_price_peak) * 100
                rsi_drop_pct = ((prev_rsi_peak - latest_rsi_peak) / prev_rsi_peak) * 100
                
                logger.debug(f"RSI divergence: Price +{divergence_pct:.1f}%, RSI -{rsi_drop_pct:.1f}%")
                
                # Require meaningful divergence
                if divergence_pct > 5 and rsi_drop_pct > 5:
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error detecting RSI divergence: {e}")
            return False
    
    def _calculate_trend(self, data: List[float]) -> float:
        """
        Calculate simple linear trend of data
        
        Returns:
            Positive = uptrend, Negative = downtrend, ~0 = flat
        """
        if len(data) < 2:
            return 0.0
        
        # Simple linear regression slope
        n = len(data)
        x = list(range(n))
        
        # Calculate means
        x_mean = sum(x) / n
        y_mean = sum(data) / n
        
        # Calculate slope
        numerator = sum((x[i] - x_mean) * (data[i] - y_mean) for i in range(n))
        denominator = sum((x[i] - x_mean) ** 2 for i in range(n))
        
        if denominator == 0:
            return 0.0
        
        slope = numerator / denominator
        
        # Normalize by data mean to get percentage trend
        if y_mean != 0:
            return slope / y_mean
        else:
            return 0.0
    
    def _find_peaks(self, data: List[float]) -> List[float]:
        """
        Find local peaks in data
        
        Returns list of peak values
        """
        if len(data) < 3:
            return []
        
        peaks = []
        
        # A peak is a point higher than both neighbors
        for i in range(1, len(data) - 1):
            if data[i] > data[i-1] and data[i] > data[i+1]:
                peaks.append(data[i])
        
        return peaks


# Global singleton instance
exhaustion_detector = ExhaustionDetector()

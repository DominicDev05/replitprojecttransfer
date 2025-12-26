"""
Exit Cohort Aggregator - Groups similar exit patterns and calculates penalty weights

This module analyzes exit_learning_checkpoints data to identify patterns where we
"sold too early" and creates cohort penalties that the AI uses to raise exit thresholds
for similar patterns in the future.

Dec 15, 2025 - Created for Exit Pattern Learning System

Cohort grouping by:
- RSI zone at exit (oversold, neutral, overbought)
- Momentum state at exit (strong_up, weak_up, neutral, weak_down, strong_down)
- Trend direction at exit (uptrend, downtrend, sideways)
- Support proximity at exit (at_support, near_support, mid_range, near_resistance, at_resistance)
- Market cap band at exit (tiny, small, medium, large)
- Exit trigger type (TP_1, TP_2, TP_3, SELL)
- Hold time bucket (flash, short, medium, long)
"""

import logging
import hashlib
from typing import Dict, Optional, List, Tuple
from datetime import datetime, timedelta

logger = logging.getLogger("exit_cohort_aggregator")


class ExitCohortAggregator:
    """
    Aggregates exit learning data into cohorts and calculates penalty weights
    
    The aggregator:
    1. Analyzes checkpoint outcomes (MISSED_UPSIDE, OPTIMAL_EXIT, AVOIDED_DUMP)
    2. Groups similar exit patterns into cohorts
    3. Calculates early_exit_rate and avg_missed_upside for each cohort
    4. Generates penalty_weight and threshold_boost_pct for AI consumption
    """
    
    def __init__(self):
        # Minimum samples required for a cohort to be considered reliable
        self.min_cohort_samples = 3
        
        # Penalty calculation parameters
        self.early_exit_weight = 1.0  # Weight for early exit rate in penalty calculation
        self.missed_upside_weight = 0.5  # Weight for avg missed upside
        
        # Decay factor for older data (per week)
        self.weekly_decay = 0.9
        
        logger.info("🎯 Exit Cohort Aggregator initialized")
    
    def classify_rsi_zone(self, rsi: Optional[float]) -> str:
        """Classify RSI into zones for cohort grouping"""
        if rsi is None:
            return "neutral"
        if rsi < 30:
            return "oversold"
        elif rsi > 70:
            return "overbought"
        return "neutral"
    
    def classify_momentum_state(self, momentum_score: Optional[float]) -> str:
        """Classify momentum into states for cohort grouping"""
        if momentum_score is None:
            return "neutral"
        if momentum_score > 0.6:
            return "strong_up"
        elif momentum_score > 0.3:
            return "weak_up"
        elif momentum_score < -0.6:
            return "strong_down"
        elif momentum_score < -0.3:
            return "weak_down"
        return "neutral"
    
    def classify_support_proximity(self, distance_to_support_pct: Optional[float], 
                                   distance_to_resistance_pct: Optional[float]) -> str:
        """Classify support/resistance proximity for cohort grouping (LEGACY - uses support only)"""
        if distance_to_support_pct is not None:
            if distance_to_support_pct <= 5:
                return "at_support"
            elif distance_to_support_pct <= 15:
                return "near_support"
        
        if distance_to_resistance_pct is not None:
            if distance_to_resistance_pct <= 5:
                return "at_resistance"
            elif distance_to_resistance_pct <= 15:
                return "near_resistance"
        
        return "mid_range"
    
    def classify_resistance_proximity(self, distance_to_resistance_pct: Optional[float]) -> str:
        """
        🆕 Phase 2A (Dec 26, 2025): Classify resistance proximity SEPARATELY for cohort grouping
        
        This was missing from the original cohort fingerprint, causing the AI to ignore
        resistance levels when matching historical patterns.
        """
        if distance_to_resistance_pct is None:
            return "unknown"
        if distance_to_resistance_pct <= 3:
            return "at_resistance"
        elif distance_to_resistance_pct <= 10:
            return "near_resistance"
        elif distance_to_resistance_pct <= 25:
            return "approaching_resistance"
        return "far_from_resistance"
    
    def classify_diagonal_pressure(self, diagonal_pressure: Optional[float]) -> str:
        """
        🆕 Phase 2C (Dec 26, 2025): Classify diagonal trendline pressure for cohort grouping
        
        Diagonal pressure: -1 (strong bearish) to +1 (strong bullish)
        """
        if diagonal_pressure is None:
            return "neutral"
        if diagonal_pressure <= -0.4:
            return "strong_bearish"
        elif diagonal_pressure <= -0.15:
            return "mild_bearish"
        elif diagonal_pressure >= 0.4:
            return "strong_bullish"
        elif diagonal_pressure >= 0.15:
            return "mild_bullish"
        return "neutral"
    
    def classify_market_cap_band(self, market_cap: Optional[float]) -> str:
        """Classify market cap into bands for cohort grouping"""
        if market_cap is None or market_cap <= 0:
            return "unknown"
        if market_cap < 100_000:
            return "tiny"
        elif market_cap < 500_000:
            return "small"
        elif market_cap < 2_000_000:
            return "medium"
        return "large"
    
    def classify_hold_time_bucket(self, hours_held: Optional[float]) -> str:
        """Classify hold time into buckets for cohort grouping"""
        if hours_held is None:
            return "unknown"
        if hours_held < 1:
            return "flash"
        elif hours_held < 4:
            return "short"
        elif hours_held < 24:
            return "medium"
        return "long"
    
    def generate_cohort_hash(self, rsi_zone: str, momentum_state: str, trend_direction: str,
                             support_proximity: str, market_cap_band: str, exit_trigger_type: str,
                             hold_time_bucket: str, resistance_proximity: str = "unknown",
                             diagonal_pressure_state: str = "neutral") -> str:
        """
        Generate unique hash for cohort identification
        
        🆕 Dec 26, 2025: Added resistance_proximity and diagonal_pressure_state to fingerprint
        """
        cohort_key = f"{rsi_zone}|{momentum_state}|{trend_direction}|{support_proximity}|{resistance_proximity}|{diagonal_pressure_state}|{market_cap_band}|{exit_trigger_type}|{hold_time_bucket}"
        return hashlib.md5(cohort_key.encode()).hexdigest()
    
    def aggregate_checkpoints(self) -> Dict[str, Dict]:
        """
        Aggregate all checkpoint data into cohorts
        
        Returns dict of cohort_hash -> cohort_data
        
        🔧 Dec 15, 2025 FIX: Proper linkage via exit_signal_id to prevent mixed data
        """
        try:
            from models import ExitLearningCheckpoints, ExitChartPatterns, ExitSignal
            from app import app, db
            
            with app.app_context():
                # 🔧 FIX: Join checkpoints to exit patterns via exit_signal_id
                # This ensures each checkpoint references its OWN exit pattern, not mixed data
                checkpoints = db.session.query(
                    ExitLearningCheckpoints,
                    ExitChartPatterns,
                    ExitSignal
                ).outerjoin(
                    ExitChartPatterns,
                    (ExitLearningCheckpoints.exit_signal_id == ExitChartPatterns.exit_signal_id)
                ).outerjoin(
                    ExitSignal,
                    (ExitLearningCheckpoints.exit_signal_id == ExitSignal.id)
                ).order_by(ExitLearningCheckpoints.created_at.desc()).all()
                
                if not checkpoints:
                    logger.info("📊 No checkpoints found for aggregation")
                    return {}
                
                logger.info(f"📊 Processing {len(checkpoints)} checkpoints for cohort aggregation")
                
                # Group checkpoints by cohort
                cohorts = {}
                
                for checkpoint, pattern, exit_signal in checkpoints:
                    # Extract pattern features for cohort classification
                    rsi_zone = self.classify_rsi_zone(pattern.rsi if pattern else None)
                    momentum_state = self.classify_momentum_state(pattern.momentum_score if pattern else None)
                    trend_direction = pattern.trend_direction if pattern else "unknown"
                    
                    # Calculate support proximity from pattern data
                    distance_to_support = None
                    distance_to_resistance = None
                    if pattern and pattern.support_level and checkpoint.exit_price:
                        distance_to_support = ((checkpoint.exit_price - pattern.support_level) / pattern.support_level) * 100
                    if pattern and pattern.resistance_level and checkpoint.exit_price:
                        distance_to_resistance = ((pattern.resistance_level - checkpoint.exit_price) / pattern.resistance_level) * 100
                    
                    support_proximity = self.classify_support_proximity(distance_to_support, distance_to_resistance)
                    
                    # 🆕 Phase 2A (Dec 26, 2025): Add resistance_proximity separately
                    resistance_proximity = self.classify_resistance_proximity(distance_to_resistance)
                    
                    # 🆕 Phase 2C (Dec 26, 2025): Get diagonal pressure from pattern
                    # Note: ExitChartPatterns may not have diagonal_pressure yet (added in this release)
                    diagonal_pressure = getattr(pattern, 'diagonal_pressure', None) if pattern else None
                    diagonal_pressure_state = self.classify_diagonal_pressure(diagonal_pressure)
                    
                    market_cap_band = self.classify_market_cap_band(checkpoint.exit_market_cap)
                    exit_trigger_type = pattern.exit_type if pattern else "UNKNOWN"
                    
                    # 🔧 FIX: Get hours_held from ExitSignal.hours_held (not time_in_position_minutes)
                    # checkpoint_hours is WHEN the checkpoint was recorded (0.5, 1, 4, etc)
                    # hours_held is HOW LONG we held the position before exiting
                    hours_held = None
                    if exit_signal and hasattr(exit_signal, 'hours_held') and exit_signal.hours_held:
                        hours_held = exit_signal.hours_held
                    elif pattern and hasattr(pattern, 'hours_held') and pattern.hours_held:
                        hours_held = pattern.hours_held
                    
                    hold_time_bucket = self.classify_hold_time_bucket(hours_held)
                    
                    # Generate cohort hash (now includes resistance_proximity and diagonal_pressure)
                    cohort_hash = self.generate_cohort_hash(
                        rsi_zone, momentum_state, trend_direction or "unknown",
                        support_proximity, market_cap_band, exit_trigger_type or "UNKNOWN",
                        hold_time_bucket, resistance_proximity, diagonal_pressure_state
                    )
                    
                    # Initialize cohort if needed
                    if cohort_hash not in cohorts:
                        cohorts[cohort_hash] = {
                            'rsi_zone': rsi_zone,
                            'momentum_state': momentum_state,
                            'trend_direction': trend_direction or "unknown",
                            'support_proximity': support_proximity,
                            'resistance_proximity': resistance_proximity,  # 🆕 Dec 26, 2025
                            'diagonal_pressure_state': diagonal_pressure_state,  # 🆕 Dec 26, 2025
                            'market_cap_band': market_cap_band,
                            'exit_trigger_type': exit_trigger_type or "UNKNOWN",
                            'hold_time_bucket': hold_time_bucket,
                            'checkpoints': [],
                            'early_exit_count': 0,
                            'optimal_count': 0,
                            'avoided_dump_count': 0,
                            'total_missed_upside': 0.0,
                            'max_missed_upside': 0.0,
                            'support_touches': 0,
                            'support_breaks': 0,
                        }
                    
                    # Add checkpoint to cohort
                    cohorts[cohort_hash]['checkpoints'].append(checkpoint)
                    
                    # Track outcome statistics
                    if checkpoint.checkpoint_outcome == "MISSED_UPSIDE":
                        cohorts[cohort_hash]['early_exit_count'] += 1
                        if checkpoint.missed_upside_pct:
                            cohorts[cohort_hash]['total_missed_upside'] += checkpoint.missed_upside_pct
                            if checkpoint.missed_upside_pct > cohorts[cohort_hash]['max_missed_upside']:
                                cohorts[cohort_hash]['max_missed_upside'] = checkpoint.missed_upside_pct
                    elif checkpoint.checkpoint_outcome == "OPTIMAL_EXIT":
                        cohorts[cohort_hash]['optimal_count'] += 1
                    elif checkpoint.checkpoint_outcome == "AVOIDED_DUMP":
                        cohorts[cohort_hash]['avoided_dump_count'] += 1
                    
                    # Track support interaction
                    if checkpoint.support_touched:
                        cohorts[cohort_hash]['support_touches'] += 1
                    if checkpoint.support_broken:
                        cohorts[cohort_hash]['support_breaks'] += 1
                
                logger.info(f"📊 Grouped into {len(cohorts)} unique cohorts")
                return cohorts
                
        except Exception as e:
            logger.error(f"❌ Failed to aggregate checkpoints: {e}")
            return {}
    
    def calculate_cohort_penalties(self, cohorts: Dict[str, Dict]) -> Dict[str, Dict]:
        """
        Calculate penalty weights for each cohort
        
        Penalty is based on:
        - early_exit_rate: % of exits that were "sold too early"
        - avg_missed_upside: Average % upside missed on early exits
        - confidence: Based on sample size
        """
        penalties = {}
        
        for cohort_hash, cohort_data in cohorts.items():
            sample_size = len(cohort_data['checkpoints'])
            
            # Skip cohorts with insufficient data
            if sample_size < self.min_cohort_samples:
                continue
            
            # Calculate rates
            early_exit_rate = cohort_data['early_exit_count'] / sample_size
            optimal_rate = cohort_data['optimal_count'] / sample_size
            late_exit_rate = cohort_data['avoided_dump_count'] / sample_size
            
            # Calculate avg missed upside (only for early exits)
            avg_missed_upside = 0.0
            if cohort_data['early_exit_count'] > 0:
                avg_missed_upside = cohort_data['total_missed_upside'] / cohort_data['early_exit_count']
            
            # Calculate support interaction stats
            support_held_rate = 0.0
            if cohort_data['support_touches'] > 0:
                support_held_rate = 1.0 - (cohort_data['support_breaks'] / cohort_data['support_touches'])
            
            # Calculate confidence based on sample size (0.5 at min_samples, 1.0 at 10+ samples)
            confidence = min(1.0, 0.5 + (sample_size - self.min_cohort_samples) * 0.1)
            
            # Calculate penalty weight
            # High early exit rate + high missed upside = high penalty
            penalty_weight = (
                early_exit_rate * self.early_exit_weight +
                min(avg_missed_upside / 100, 1.0) * self.missed_upside_weight
            ) * confidence
            
            # Calculate threshold boost %
            # If cohort has high early exit rate, boost exit thresholds
            threshold_boost_pct = 0.0
            if early_exit_rate > 0.3:  # More than 30% early exits
                threshold_boost_pct = min(50.0, avg_missed_upside * 0.5)  # Boost up to 50%
            
            penalties[cohort_hash] = {
                'cohort_hash': cohort_hash,
                'rsi_zone': cohort_data['rsi_zone'],
                'momentum_state': cohort_data['momentum_state'],
                'trend_direction': cohort_data['trend_direction'],
                'support_proximity': cohort_data['support_proximity'],
                'market_cap_band': cohort_data['market_cap_band'],
                'exit_trigger_type': cohort_data['exit_trigger_type'],
                'hold_time_bucket': cohort_data['hold_time_bucket'],
                'sample_size': sample_size,
                'early_exit_count': cohort_data['early_exit_count'],
                'early_exit_rate': early_exit_rate,
                'avg_missed_upside': avg_missed_upside,
                'max_missed_upside': cohort_data['max_missed_upside'],
                'late_exit_count': cohort_data['avoided_dump_count'],
                'late_exit_rate': late_exit_rate,
                'optimal_exit_count': cohort_data['optimal_count'],
                'optimal_exit_rate': optimal_rate,
                'penalty_weight': penalty_weight,
                'confidence': confidence,
                'threshold_boost_pct': threshold_boost_pct,
                'support_held_rate': support_held_rate,
            }
            
            logger.info(f"📊 Cohort {cohort_hash[:8]}: {sample_size} samples, {early_exit_rate:.0%} early exits, penalty={penalty_weight:.2f}")
        
        return penalties
    
    def save_cohort_penalties(self, penalties: Dict[str, Dict]) -> int:
        """
        Save calculated penalties to exit_cohort_penalties table
        
        Returns number of cohorts saved
        """
        try:
            from models import ExitCohortPenalties
            from app import app, db
            from datetime import datetime
            
            saved_count = 0
            
            with app.app_context():
                for cohort_hash, penalty_data in penalties.items():
                    # Check if cohort already exists
                    existing = ExitCohortPenalties.query.filter_by(cohort_hash=cohort_hash).first()
                    
                    if existing:
                        # Update existing record
                        existing.sample_size = penalty_data['sample_size']
                        existing.early_exit_count = penalty_data['early_exit_count']
                        existing.early_exit_rate = penalty_data['early_exit_rate']
                        existing.avg_missed_upside = penalty_data['avg_missed_upside']
                        existing.max_missed_upside = penalty_data['max_missed_upside']
                        existing.late_exit_count = penalty_data['late_exit_count']
                        existing.late_exit_rate = penalty_data['late_exit_rate']
                        existing.optimal_exit_count = penalty_data['optimal_exit_count']
                        existing.optimal_exit_rate = penalty_data['optimal_exit_rate']
                        existing.penalty_weight = penalty_data['penalty_weight']
                        existing.confidence = penalty_data['confidence']
                        existing.threshold_boost_pct = penalty_data['threshold_boost_pct']
                        existing.support_held_rate = penalty_data['support_held_rate']
                        existing.last_updated = datetime.utcnow()
                    else:
                        # Create new record
                        cohort = ExitCohortPenalties(
                            cohort_hash=cohort_hash,
                            rsi_zone=penalty_data['rsi_zone'],
                            momentum_state=penalty_data['momentum_state'],
                            trend_direction=penalty_data['trend_direction'],
                            support_proximity=penalty_data['support_proximity'],
                            market_cap_band=penalty_data['market_cap_band'],
                            exit_trigger_type=penalty_data['exit_trigger_type'],
                            hold_time_bucket=penalty_data['hold_time_bucket'],
                            sample_size=penalty_data['sample_size'],
                            early_exit_count=penalty_data['early_exit_count'],
                            early_exit_rate=penalty_data['early_exit_rate'],
                            avg_missed_upside=penalty_data['avg_missed_upside'],
                            max_missed_upside=penalty_data['max_missed_upside'],
                            late_exit_count=penalty_data['late_exit_count'],
                            late_exit_rate=penalty_data['late_exit_rate'],
                            optimal_exit_count=penalty_data['optimal_exit_count'],
                            optimal_exit_rate=penalty_data['optimal_exit_rate'],
                            penalty_weight=penalty_data['penalty_weight'],
                            confidence=penalty_data['confidence'],
                            threshold_boost_pct=penalty_data['threshold_boost_pct'],
                            support_held_rate=penalty_data['support_held_rate'],
                        )
                        db.session.add(cohort)
                    
                    saved_count += 1
                
                db.session.commit()
                logger.info(f"💾 Saved {saved_count} cohort penalties to database")
                return saved_count
                
        except Exception as e:
            logger.error(f"❌ Failed to save cohort penalties: {e}")
            try:
                from app import db as db_instance
                db_instance.session.rollback()
            except:
                pass
            return 0
    
    def run_aggregation(self) -> int:
        """
        Run full cohort aggregation pipeline
        
        1. Aggregate checkpoints into cohorts
        2. Calculate penalties for each cohort
        3. Save to database
        
        Returns number of cohorts processed
        """
        logger.info("🎯 Starting cohort aggregation pipeline...")
        
        # Step 1: Aggregate checkpoints
        cohorts = self.aggregate_checkpoints()
        
        if not cohorts:
            logger.info("📊 No cohorts to process")
            return 0
        
        # Step 2: Calculate penalties
        penalties = self.calculate_cohort_penalties(cohorts)
        
        if not penalties:
            logger.info("📊 No penalties calculated (insufficient data per cohort)")
            return 0
        
        # Step 3: Save to database
        saved_count = self.save_cohort_penalties(penalties)
        
        logger.info(f"✅ Cohort aggregation complete: {saved_count} cohorts saved")
        return saved_count
    
    def get_penalty_for_pattern(self, pattern_data: Dict) -> Optional[Dict]:
        """
        Look up penalty for a given exit pattern
        
        Used by ai_exit_decision_engine to apply cohort penalties in real-time
        
        Args:
            pattern_data: Dict with RSI, momentum, trend, support, etc.
            
        Returns:
            Penalty data if cohort found, None otherwise
        """
        try:
            # Classify pattern features
            rsi_zone = self.classify_rsi_zone(pattern_data.get('rsi'))
            momentum_state = self.classify_momentum_state(pattern_data.get('momentum_score'))
            trend_direction = pattern_data.get('trend_direction', 'unknown')
            
            distance_to_support = pattern_data.get('distance_to_support_pct')
            distance_to_resistance = pattern_data.get('distance_to_resistance_pct')
            support_proximity = self.classify_support_proximity(distance_to_support, distance_to_resistance)
            
            market_cap_band = self.classify_market_cap_band(pattern_data.get('market_cap'))
            exit_trigger_type = pattern_data.get('exit_type', 'UNKNOWN')
            hold_time_bucket = self.classify_hold_time_bucket(pattern_data.get('hours_held'))
            
            # Generate cohort hash
            cohort_hash = self.generate_cohort_hash(
                rsi_zone, momentum_state, trend_direction,
                support_proximity, market_cap_band, exit_trigger_type,
                hold_time_bucket
            )
            
            # Look up in database
            from models import ExitCohortPenalties
            from app import app, db
            
            with app.app_context():
                cohort = ExitCohortPenalties.query.filter_by(cohort_hash=cohort_hash).first()
                
                if cohort:
                    return {
                        'cohort_hash': cohort.cohort_hash,
                        'early_exit_rate': cohort.early_exit_rate,
                        'avg_missed_upside': cohort.avg_missed_upside,
                        'penalty_weight': cohort.penalty_weight,
                        'threshold_boost_pct': cohort.threshold_boost_pct,
                        'confidence': cohort.confidence,
                        'sample_size': cohort.sample_size,
                    }
                
                return None
                
        except Exception as e:
            logger.error(f"❌ Failed to get penalty for pattern: {e}")
            return None


# Global instance
exit_cohort_aggregator = ExitCohortAggregator()

"""
Exit Learning Analyzer
Queries historical exit data to find similar patterns and predict outcomes
Provides recovery rates, dump predictions, and missed upside statistics
"""

import logging
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import statistics

logger = logging.getLogger(__name__)

@dataclass
class HistoricalProfile:
    """Aggregated statistics from similar historical exits"""
    # Recovery & Outcome Stats
    recovery_rate: float  # 0-1: % of similar exits that recovered to higher highs
    rebound_strength: float  # 0-1: average recovery magnitude after dips
    
    # Dump Predictions
    average_drawdown: float  # Average % dump after exit signal
    max_drawdown: float  # Worst case % dump
    drawdown_std: float  # Volatility of dumps
    
    # Missed Upside Analysis  
    missed_upside_avg: float  # Average % gain missed after exit
    missed_upside_max: float  # Maximum % gain missed
    exit_too_early_rate: float  # 0-1: % of times we exited too early
    
    # Pattern Matching
    cohort_size: int  # Number of similar historical exits found
    cohort_ids: List[str]  # IDs for traceability
    match_quality: float  # 0-1: how similar the cohort is to current situation
    
    # Exit Band Recommendations
    recommended_exit_pct_min: float  # Minimum recommended exit %
    recommended_exit_pct_max: float  # Maximum recommended exit %
    confidence: float  # 0-1: confidence in recommendations


class ExitLearningAnalyzer:
    """Analyzes historical exit data to predict optimal exit strategies"""
    
    def __init__(self):
        self.logger = logger
        
        # Load historical data sources
        from exit_outcome_tracker import exit_outcome_tracker
        from passive_learning_tracker import passive_learning_tracker
        
        self.outcome_tracker = exit_outcome_tracker
        self.passive_tracker = passive_learning_tracker
        
        logger.info("🎓 ExitLearningAnalyzer initialized")
        logger.info(f"   📊 {len(self.outcome_tracker.outcomes)} exit outcomes loaded")
        logger.info(f"   📈 {len(self.passive_tracker.learning_states)} passive learning states loaded")
    
    def find_similar_exits(self, context: Dict[str, Any]) -> Optional[HistoricalProfile]:
        """
        Find similar historical exits and return aggregated statistics
        
        Args:
            context: Current technical context (ROI, momentum, volatility, etc.)
        
        Returns:
            HistoricalProfile with recovery rates, drawdown predictions, and exit recommendations
        """
        try:
            current_roi = context.get('current_roi', 0)
            momentum = context.get('momentum_score', 0.5)
            reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
            
            # Find similar exits from multiple sources
            similar_outcomes = self._find_similar_exit_outcomes(current_roi, momentum, reversal_risk)
            similar_passive_learning = self._find_similar_passive_learning(current_roi)
            similar_chart_patterns = self._find_similar_chart_patterns_from_db(current_roi, context)
            
            # Combine all sources
            all_similar = similar_outcomes + similar_passive_learning + similar_chart_patterns
            
            if len(all_similar) < 3:
                logger.info(f"⚠️ Insufficient historical data: only {len(all_similar)} similar exits found")
                return None
            
            # Aggregate statistics
            profile = self._aggregate_historical_profile(all_similar, context)
            
            logger.info(f"🎓 Found {profile.cohort_size} similar exits: "
                       f"recovery_rate={profile.recovery_rate:.1%}, "
                       f"avg_drawdown={profile.average_drawdown:.1f}%, "
                       f"missed_upside={profile.missed_upside_avg:.1f}%")
            
            return profile
            
        except Exception as e:
            logger.error(f"Error finding similar exits: {e}")
            return None
    
    def _find_similar_exit_outcomes(self, current_roi: float, momentum: float, reversal_risk: str) -> List[Dict[str, Any]]:
        """Find similar exits from exit_outcome_tracker"""
        similar = []
        
        try:
            for outcome in self.outcome_tracker.outcomes:
                if not outcome.get('outcome_evaluated', False):
                    continue  # Skip unevaluated outcomes
                
                exit_roi = outcome.get('exit_roi', 0)
                
                # Match criteria: ROI within ±30%
                roi_match = abs(exit_roi - current_roi) / max(abs(current_roi), 1) < 0.3
                
                if roi_match:
                    # Calculate recovery metrics
                    max_roi_after = outcome.get('max_roi_24h_after', exit_roi)
                    final_roi = outcome.get('roi_24h_later', exit_roi)
                    
                    recovered = max_roi_after > exit_roi * 1.1  # 10%+ recovery
                    drawdown = exit_roi - final_roi if final_roi < exit_roi else 0
                    missed_upside = max_roi_after - exit_roi if max_roi_after > exit_roi else 0
                    
                    similar.append({
                        'source': 'outcome_tracker',
                        'exit_roi': exit_roi,
                        'recovered': recovered,
                        'drawdown_pct': drawdown,
                        'missed_upside_pct': missed_upside,
                        'exit_too_early': max_roi_after > exit_roi * 1.2,  # Missed 20%+ gains
                        'match_quality': 1.0 - (abs(exit_roi - current_roi) / max(abs(current_roi), 1))
                    })
            
            logger.debug(f"Found {len(similar)} similar exits from outcome tracker")
            return similar
            
        except Exception as e:
            logger.error(f"Error finding similar exit outcomes: {e}")
            return []
    
    def _find_similar_passive_learning(self, current_roi: float) -> List[Dict[str, Any]]:
        """Find similar exits from passive learning tracker"""
        similar = []
        
        try:
            for address, state in self.passive_tracker.learning_states.items():
                exit_roi = state.exit_roi_pct
                
                # Match criteria: ROI within ±30%
                if abs(exit_roi - current_roi) / max(abs(current_roi), 1) < 0.3:
                    # Calculate post-exit performance
                    roi_after_exit = state.current_roi_vs_exit
                    peak_after_exit = ((state.peak_price_after_exit / state.exit_price) - 1) * 100 if state.exit_price > 0 else 0
                    
                    recovered = peak_after_exit > 10  # 10%+ recovery from exit
                    drawdown = abs(roi_after_exit) if roi_after_exit < 0 else 0
                    missed_upside = peak_after_exit if peak_after_exit > 0 else 0
                    
                    similar.append({
                        'source': 'passive_learning',
                        'exit_roi': exit_roi,
                        'recovered': recovered,
                        'drawdown_pct': drawdown,
                        'missed_upside_pct': missed_upside,
                        'exit_too_early': peak_after_exit > 20,  # Missed 20%+ gains
                        'match_quality': 1.0 - (abs(exit_roi - current_roi) / max(abs(current_roi), 1)),
                        'learning_outcome': state.learning_outcome
                    })
            
            logger.debug(f"Found {len(similar)} similar exits from passive learning")
            return similar
            
        except Exception as e:
            logger.error(f"Error finding passive learning matches: {e}")
            return []
    
    def _find_similar_chart_patterns_from_db(self, current_roi: float, context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Find similar chart patterns from database (1,600+ historical exits)"""
        similar = []
        
        try:
            from models import app, db, ExitChartPatterns, TokenPerformance
            
            with app.app_context():
                # Query exits with similar ROI
                roi_min = current_roi * 0.7  # ±30% ROI range
                roi_max = current_roi * 1.3
                
                # Get chart patterns at similar ROI levels
                patterns = db.session.query(ExitChartPatterns).filter(
                    ExitChartPatterns.roi_at_exit >= roi_min,
                    ExitChartPatterns.roi_at_exit <= roi_max
                ).limit(100).all()
                
                for pattern in patterns:
                    # Get final outcome from token_performance
                    performance = db.session.query(TokenPerformance).filter_by(
                        token_address=pattern.token_address
                    ).first()
                    
                    if performance:
                        exit_roi = pattern.roi_at_exit
                        final_roi = performance.total_roi_pct
                        
                        # Estimate if token recovered after this exit
                        recovered = final_roi > exit_roi * 1.1
                        drawdown = exit_roi - final_roi if final_roi < exit_roi else 0
                        missed_upside = final_roi - exit_roi if final_roi > exit_roi else 0
                        
                        similar.append({
                            'source': 'database',
                            'exit_roi': exit_roi,
                            'recovered': recovered,
                            'drawdown_pct': drawdown,
                            'missed_upside_pct': missed_upside,
                            'exit_too_early': final_roi > exit_roi * 1.2,
                            'match_quality': 1.0 - (abs(exit_roi - current_roi) / max(abs(current_roi), 1)),
                            'pattern_id': pattern.id
                        })
                
                logger.debug(f"Found {len(similar)} similar chart patterns from database")
                return similar
                
        except Exception as e:
            logger.error(f"Error querying database for patterns: {e}")
            return []
    
    def _aggregate_historical_profile(self, similar_exits: List[Dict[str, Any]], context: Dict[str, Any]) -> HistoricalProfile:
        """Aggregate statistics from similar historical exits"""
        
        # Extract metrics
        recoveries = [e['recovered'] for e in similar_exits]
        drawdowns = [e['drawdown_pct'] for e in similar_exits if e['drawdown_pct'] > 0]
        missed_upsides = [e['missed_upside_pct'] for e in similar_exits if e['missed_upside_pct'] > 0]
        exit_too_early = [e['exit_too_early'] for e in similar_exits]
        match_qualities = [e['match_quality'] for e in similar_exits]
        
        # Recovery stats
        recovery_rate = sum(recoveries) / len(recoveries) if recoveries else 0.5
        rebound_strength = statistics.mean(missed_upsides) / 100 if missed_upsides else 0.0
        
        # Dump predictions
        avg_drawdown = statistics.mean(drawdowns) if drawdowns else 10.0
        max_drawdown = max(drawdowns) if drawdowns else 30.0
        drawdown_std = statistics.stdev(drawdowns) if len(drawdowns) > 1 else 10.0
        
        # Missed upside
        missed_upside_avg = statistics.mean(missed_upsides) if missed_upsides else 0.0
        missed_upside_max = max(missed_upsides) if missed_upsides else 0.0
        exit_too_early_rate = sum(exit_too_early) / len(exit_too_early) if exit_too_early else 0.0
        
        # Match quality
        match_quality = statistics.mean(match_qualities) if match_qualities else 0.5
        
        # Calculate exit band recommendations based on dump predictions
        exit_pct_min, exit_pct_max = self._calculate_exit_bands(
            avg_drawdown, recovery_rate, exit_too_early_rate, context
        )
        
        return HistoricalProfile(
            recovery_rate=recovery_rate,
            rebound_strength=rebound_strength,
            average_drawdown=avg_drawdown,
            max_drawdown=max_drawdown,
            drawdown_std=drawdown_std,
            missed_upside_avg=missed_upside_avg,
            missed_upside_max=missed_upside_max,
            exit_too_early_rate=exit_too_early_rate,
            cohort_size=len(similar_exits),
            cohort_ids=[f"{e['source']}-{i}" for i, e in enumerate(similar_exits[:10])],
            match_quality=match_quality,
            recommended_exit_pct_min=exit_pct_min,
            recommended_exit_pct_max=exit_pct_max,
            confidence=min(1.0, len(similar_exits) / 20 * match_quality)  # Higher confidence with more matches
        )
    
    def _calculate_exit_bands(self, avg_drawdown: float, recovery_rate: float, 
                            exit_too_early_rate: float, context: Dict[str, Any]) -> Tuple[float, float]:
        """
        Calculate recommended exit percentage bands based on historical patterns
        
        Returns:
            (min_exit_pct, max_exit_pct) tuple
        """
        # Base exit percentage on predicted dump depth
        if avg_drawdown < 10:
            # Minor dump predicted (0-10%)
            base_min, base_max = 15.0, 30.0
        elif avg_drawdown < 20:
            # Small dump (10-20%)
            base_min, base_max = 25.0, 45.0
        elif avg_drawdown < 35:
            # Medium dump (20-35%)
            base_min, base_max = 40.0, 65.0
        else:
            # Severe dump (>35%)
            base_min, base_max = 70.0, 90.0
        
        # Adjust based on recovery potential
        if recovery_rate > 0.7:
            # High recovery rate - reduce exit %
            base_min *= 0.8
            base_max *= 0.85
        elif recovery_rate < 0.3:
            # Low recovery rate - increase exit %
            base_min *= 1.2
            base_max *= 1.15
        
        # Adjust based on missed upside history
        if exit_too_early_rate > 0.6:
            # We've exited too early a lot - be more conservative
            base_min *= 0.7
            base_max *= 0.8
        
        # Clamp to valid ranges
        return (
            max(15.0, min(85.0, base_min)),
            max(25.0, min(100.0, base_max))
        )


# Singleton instance
exit_learning_analyzer = ExitLearningAnalyzer()

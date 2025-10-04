"""
Exit Outcome Tracker
Tracks exit decisions and their actual outcomes for continuous learning
"""

import logging
import time
import json
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict

logger = logging.getLogger(__name__)

@dataclass
class ExitOutcome:
    """Represents the outcome of an exit decision"""
    decision_timestamp: float
    token_address: str
    token_symbol: str
    exit_action: str  # 'partial', 'full', 'hold'
    exit_percent: float
    exit_roi: float
    exit_price: float
    
    # Context at exit
    roi_velocity_5min: Optional[float]
    roi_acceleration: Optional[float]
    multi_timeframe_reversal_confirmed: bool
    sector_bearish: bool
    reversal_risk: str
    
    # Outcome tracking (filled in later)
    roi_24h_later: Optional[float] = None
    max_roi_24h_after: Optional[float] = None
    outcome_evaluated: bool = False
    outcome_quality: Optional[str] = None  # 'excellent', 'good', 'ok', 'poor', 'bad'
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

class ExitOutcomeTracker:
    """Tracks exit decisions and evaluates their outcomes"""
    
    def __init__(self):
        self.storage_file = "data/exit_outcomes.json"
        self.outcomes: List[Dict[str, Any]] = []
        self.scoring_weights_file = "data/exit_scoring_weights.json"
        self.scoring_weights = self._load_default_weights()
        self.load_outcomes()
        
    def _load_default_weights(self) -> Dict[str, float]:
        """Default scoring weights"""
        return {
            'roi_velocity_positive': 0.25,
            'roi_velocity_negative': 0.3,
            'roi_acceleration_positive': 0.15,
            'roi_acceleration_negative': 0.2,
            'multi_timeframe_reversal': 0.3,
            'sector_dump': 0.35,
            'reversal_risk_high': 0.4,
            'momentum_strong': 0.3
        }
    
    def load_outcomes(self):
        """Load historical outcomes from storage"""
        try:
            if os.path.exists(self.storage_file):
                with open(self.storage_file, 'r') as f:
                    self.outcomes = json.load(f)
                logger.info(f"📊 Loaded {len(self.outcomes)} exit outcomes for learning")
        except Exception as e:
            logger.error(f"Error loading exit outcomes: {e}")
            self.outcomes = []
    
    def save_outcomes(self):
        """Save outcomes to storage"""
        try:
            os.makedirs(os.path.dirname(self.storage_file), exist_ok=True)
            with open(self.storage_file, 'w') as f:
                json.dump(self.outcomes, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving exit outcomes: {e}")
    
    def record_exit_decision(self, decision_data: Dict[str, Any], context: Dict[str, Any], tracking_state) -> None:
        """Record an exit decision for outcome tracking"""
        try:
            outcome = ExitOutcome(
                decision_timestamp=time.time(),
                token_address=decision_data.get('address', ''),
                token_symbol=decision_data.get('symbol', 'UNKNOWN'),
                exit_action=decision_data.get('action_type', 'hold'),
                exit_percent=decision_data.get('percent_to_exit', 0),
                exit_roi=tracking_state.current_roi_pct,
                exit_price=tracking_state.current_price,
                roi_velocity_5min=context.get('roi_velocity_5min'),
                roi_acceleration=context.get('roi_acceleration'),
                multi_timeframe_reversal_confirmed=context.get('multi_timeframe_reversal', {}).get('reversal_confirmed', False),
                sector_bearish=context.get('market_correlation', {}).get('sector_bearish', False),
                reversal_risk=context.get('reversal_signals', {}).get('reversal_risk', 'low')
            )
            
            self.outcomes.append(outcome.to_dict())
            
            # Save periodically
            if len(self.outcomes) % 10 == 0:
                self.save_outcomes()
                
        except Exception as e:
            logger.error(f"Error recording exit decision: {e}")
    
    def evaluate_outcome(self, token_address: str, final_roi: float, max_roi_after_exit: float) -> None:
        """Evaluate the outcome of an exit decision after 24h"""
        try:
            for outcome in reversed(self.outcomes):
                if outcome['token_address'] == token_address and not outcome['outcome_evaluated']:
                    exit_roi = outcome['exit_roi']
                    exit_action = outcome['exit_action']
                    
                    outcome['roi_24h_later'] = final_roi
                    outcome['max_roi_24h_after'] = max_roi_after_exit
                    outcome['outcome_evaluated'] = True
                    
                    # Evaluate quality
                    if exit_action == 'full':
                        # Full exit - did price drop after?
                        if max_roi_after_exit < exit_roi * 1.1:
                            # Token didn't go much higher - good exit
                            outcome['outcome_quality'] = 'excellent'
                        elif max_roi_after_exit < exit_roi * 1.5:
                            # Went a bit higher but not too much
                            outcome['outcome_quality'] = 'good'
                        else:
                            # Went much higher - exited too early
                            outcome['outcome_quality'] = 'poor'
                    
                    elif exit_action == 'partial':
                        # Partial exit - balanced approach
                        if max_roi_after_exit > exit_roi * 1.5:
                            # Went much higher - good partial exit
                            outcome['outcome_quality'] = 'excellent'
                        elif max_roi_after_exit > exit_roi * 1.2:
                            # Went higher - ok partial
                            outcome['outcome_quality'] = 'good'
                        elif max_roi_after_exit < exit_roi * 0.9:
                            # Dropped - should have exited more
                            outcome['outcome_quality'] = 'ok'
                        else:
                            # Sideways - partial was fine
                            outcome['outcome_quality'] = 'good'
                    
                    elif exit_action == 'hold':
                        # Hold - did it keep going up?
                        if max_roi_after_exit > exit_roi * 1.3:
                            # Went much higher - excellent hold
                            outcome['outcome_quality'] = 'excellent'
                        elif max_roi_after_exit > exit_roi * 1.1:
                            # Went higher - good hold
                            outcome['outcome_quality'] = 'good'
                        elif max_roi_after_exit < exit_roi * 0.8:
                            # Dropped significantly - bad hold
                            outcome['outcome_quality'] = 'poor'
                        else:
                            # Slight drop/sideways - ok
                            outcome['outcome_quality'] = 'ok'
                    
                    logger.info(f"✅ Evaluated exit outcome for {outcome['token_symbol']}: {outcome['outcome_quality']}")
                    self.save_outcomes()
                    break
                    
        except Exception as e:
            logger.error(f"Error evaluating outcome: {e}")
    
    def analyze_success_rates(self) -> Dict[str, Any]:
        """Analyze success rates of different exit strategies"""
        try:
            evaluated = [o for o in self.outcomes if o.get('outcome_evaluated', False)]
            
            if len(evaluated) < 10:
                return {'insufficient_data': True, 'total_evaluated': len(evaluated)}
            
            # Analyze by action type
            action_stats = {}
            for action in ['full', 'partial', 'hold']:
                action_outcomes = [o for o in evaluated if o['exit_action'] == action]
                if action_outcomes:
                    excellent = len([o for o in action_outcomes if o.get('outcome_quality') == 'excellent'])
                    good = len([o for o in action_outcomes if o.get('outcome_quality') == 'good'])
                    total = len(action_outcomes)
                    success_rate = (excellent + good) / total if total > 0 else 0
                    
                    action_stats[action] = {
                        'total': total,
                        'success_rate': success_rate,
                        'excellent_count': excellent,
                        'good_count': good
                    }
            
            # Analyze factors that led to excellent outcomes
            excellent_outcomes = [o for o in evaluated if o.get('outcome_quality') == 'excellent']
            
            factor_analysis = {
                'mtf_reversal_in_excellent': len([o for o in excellent_outcomes if o.get('multi_timeframe_reversal_confirmed', False)]) / len(excellent_outcomes) if excellent_outcomes else 0,
                'sector_dump_in_excellent': len([o for o in excellent_outcomes if o.get('sector_bearish', False)]) / len(excellent_outcomes) if excellent_outcomes else 0,
            }
            
            return {
                'total_evaluated': len(evaluated),
                'action_stats': action_stats,
                'factor_analysis': factor_analysis
            }
            
        except Exception as e:
            logger.error(f"Error analyzing success rates: {e}")
            return {'error': str(e)}
    
    def suggest_weight_adjustments(self) -> Dict[str, float]:
        """Suggest weight adjustments based on outcome analysis (future enhancement)"""
        stats = self.analyze_success_rates()
        
        if stats.get('insufficient_data'):
            logger.info("📊 Insufficient data for weight adjustments")
            return self.scoring_weights
        
        # Log insights
        logger.info(f"📊 Exit Strategy Performance Analysis:")
        for action, data in stats.get('action_stats', {}).items():
            logger.info(f"  {action.upper()}: {data['success_rate']*100:.1f}% success rate ({data['total']} decisions)")
        
        # Future: Implement auto-tuning based on success rates
        # For now, just return current weights
        return self.scoring_weights

# Global instance
exit_outcome_tracker = ExitOutcomeTracker()

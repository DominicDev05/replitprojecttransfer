"""
Performance Evaluator Module

Analyzes signal performance data to evaluate prediction accuracy
and provide metrics for continuous improvement.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple
from models import db, SignalHistory, ModelPerformance
import json

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class PerformanceEvaluator:
    """
    Evaluates model performance and generates improvement insights
    """
    
    def __init__(self):
        """Initialize the performance evaluator"""
        self.logger = logger
    
    def evaluate_prediction_accuracy(self, days_back: int = 30) -> Dict[str, Any]:
        """
        Evaluate prediction accuracy over specified time period
        
        Args:
            days_back: How many days back to analyze
            
        Returns:
            Dictionary with performance metrics
        """
        try:
            # Get signals from specified time period
            cutoff_date = datetime.utcnow() - timedelta(days=days_back)
            signals = SignalHistory.query.filter(
                SignalHistory.signal_time >= cutoff_date,
                SignalHistory.is_profitable.isnot(None)  # Only completed signals
            ).all()
            
            if not signals:
                self.logger.warning("No completed signals found for evaluation")
                return {'error': 'No completed signals found'}
            
            # Classify signals based on confidence and outcome
            high_confidence = [s for s in signals if s.confidence_score >= 75]
            low_confidence = [s for s in signals if s.confidence_score < 75]
            
            # Calculate confusion matrix
            true_positives = len([s for s in high_confidence if s.is_profitable])
            false_positives = len([s for s in high_confidence if not s.is_profitable])
            true_negatives = len([s for s in low_confidence if not s.is_profitable])
            false_negatives = len([s for s in low_confidence if s.is_profitable])
            
            # Calculate metrics
            total_signals = len(signals)
            precision = true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else 0
            recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else 0
            f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
            accuracy = (true_positives + true_negatives) / total_signals if total_signals > 0 else 0
            
            # Calculate ROI metrics
            profitable_signals = [s for s in signals if s.is_profitable]
            losing_signals = [s for s in signals if not s.is_profitable]
            
            avg_roi_winners = sum(s.final_roi or s.pnl_percentage for s in profitable_signals) / len(profitable_signals) if profitable_signals else 0
            avg_roi_losers = sum(s.final_roi or s.pnl_percentage for s in losing_signals) / len(losing_signals) if losing_signals else 0
            win_rate = len(profitable_signals) / total_signals * 100 if total_signals > 0 else 0
            
            # Best and worst performers
            best_performer = max(signals, key=lambda s: s.max_multiplier) if signals else None
            worst_performer = min(signals, key=lambda s: s.max_multiplier) if signals else None
            
            evaluation = {
                'evaluation_period_days': days_back,
                'total_signals': total_signals,
                'completed_signals': len(signals),
                
                # Confusion matrix
                'true_positives': true_positives,
                'false_positives': false_positives,
                'true_negatives': true_negatives,
                'false_negatives': false_negatives,
                
                # Performance metrics
                'precision': round(precision, 3),
                'recall': round(recall, 3),
                'f1_score': round(f1_score, 3),
                'accuracy': round(accuracy, 3),
                
                # ROI metrics
                'win_rate': round(win_rate, 1),
                'avg_roi_winners': round(avg_roi_winners, 1),
                'avg_roi_losers': round(avg_roi_losers, 1),
                'profit_factor': abs(avg_roi_winners / avg_roi_losers) if avg_roi_losers != 0 else float('inf'),
                
                # Performance insights
                'high_confidence_signals': len(high_confidence),
                'low_confidence_signals': len(low_confidence),
                'high_confidence_success_rate': round(true_positives / len(high_confidence) * 100, 1) if high_confidence else 0,
                
                # Best/worst performers
                'best_performer': {
                    'symbol': best_performer.symbol,
                    'multiplier': round(best_performer.max_multiplier, 2),
                    'roi': round(best_performer.final_roi or best_performer.pnl_percentage, 1)
                } if best_performer else None,
                'worst_performer': {
                    'symbol': worst_performer.symbol,
                    'multiplier': round(worst_performer.max_multiplier, 2),
                    'roi': round(worst_performer.final_roi or worst_performer.pnl_percentage, 1)
                } if worst_performer else None,
                
                'evaluation_timestamp': datetime.utcnow().isoformat()
            }
            
            self.logger.info(f"📊 Performance Evaluation Complete: {total_signals} signals, "
                           f"Precision: {precision:.2f}, Recall: {recall:.2f}, Win Rate: {win_rate:.1f}%")
            
            return evaluation
            
        except Exception as e:
            self.logger.error(f"❌ Error evaluating performance: {e}")
            return {'error': str(e)}
    
    def analyze_strategy_performance(self) -> Dict[str, Any]:
        """
        Analyze performance by strategy type
        
        Returns:
            Dictionary with strategy-specific performance
        """
        try:
            signals = SignalHistory.query.filter(
                SignalHistory.is_profitable.isnot(None)
            ).all()
            
            if not signals:
                return {'error': 'No completed signals found'}
            
            # Group by strategy type
            strategy_groups = {}
            for signal in signals:
                strategy = signal.strategy_type or 'Unknown'
                if strategy not in strategy_groups:
                    strategy_groups[strategy] = []
                strategy_groups[strategy].append(signal)
            
            strategy_analysis = {}
            for strategy, strategy_signals in strategy_groups.items():
                profitable = [s for s in strategy_signals if s.is_profitable]
                total = len(strategy_signals)
                
                strategy_analysis[strategy] = {
                    'total_signals': total,
                    'profitable_signals': len(profitable),
                    'win_rate': round(len(profitable) / total * 100, 1) if total > 0 else 0,
                    'avg_roi': round(sum(s.final_roi or s.pnl_percentage for s in strategy_signals) / total, 1) if total > 0 else 0,
                    'avg_max_multiplier': round(sum(s.max_multiplier for s in strategy_signals) / total, 2) if total > 0 else 0,
                    'best_multiplier': round(max(s.max_multiplier for s in strategy_signals), 2) if strategy_signals else 0
                }
            
            # Find best and worst strategies
            best_strategy = max(strategy_analysis.items(), key=lambda x: x[1]['win_rate']) if strategy_analysis else None
            worst_strategy = min(strategy_analysis.items(), key=lambda x: x[1]['win_rate']) if strategy_analysis else None
            
            return {
                'strategy_breakdown': strategy_analysis,
                'best_strategy': {
                    'name': best_strategy[0],
                    'win_rate': best_strategy[1]['win_rate']
                } if best_strategy else None,
                'worst_strategy': {
                    'name': worst_strategy[0],
                    'win_rate': worst_strategy[1]['win_rate']
                } if worst_strategy else None,
                'total_strategies': len(strategy_analysis)
            }
            
        except Exception as e:
            self.logger.error(f"❌ Error analyzing strategy performance: {e}")
            return {'error': str(e)}
    
    def identify_improvement_opportunities(self) -> Dict[str, Any]:
        """
        Identify patterns and opportunities for improvement
        
        Returns:
            Dictionary with improvement suggestions
        """
        try:
            signals = SignalHistory.query.filter(
                SignalHistory.is_profitable.isnot(None)
            ).all()
            
            if not signals:
                return {'error': 'No completed signals found'}
            
            opportunities = []
            
            # Analyze confidence vs outcome correlation
            high_conf_fails = [s for s in signals if s.confidence_score >= 80 and not s.is_profitable]
            low_conf_wins = [s for s in signals if s.confidence_score < 60 and s.is_profitable]
            
            if len(high_conf_fails) > len(signals) * 0.2:  # >20% of high confidence fails
                opportunities.append({
                    'type': 'overconfidence',
                    'description': f'High confidence signals failing too often ({len(high_conf_fails)} failures)',
                    'suggestion': 'Consider raising confidence thresholds or improving confidence calculation'
                })
            
            if len(low_conf_wins) > len(signals) * 0.15:  # >15% of low confidence wins
                opportunities.append({
                    'type': 'underconfidence',
                    'description': f'Low confidence signals succeeding unexpectedly ({len(low_conf_wins)} wins)',
                    'suggestion': 'Review confidence calculation - may be too conservative'
                })
            
            # Analyze risk vs outcome
            low_risk_fails = [s for s in signals if s.risk_score <= 3.0 and not s.is_profitable]
            high_risk_wins = [s for s in signals if s.risk_score >= 7.0 and s.is_profitable]
            
            if len(low_risk_fails) > len(signals) * 0.1:  # >10% of low risk fails
                opportunities.append({
                    'type': 'risk_assessment',
                    'description': f'Low risk tokens failing unexpectedly ({len(low_risk_fails)} failures)',
                    'suggestion': 'Review risk scoring methodology'
                })
            
            # Analyze social vs outcome
            high_social_fails = [s for s in signals if s.social_score >= 80 and not s.is_profitable]
            
            if len(high_social_fails) > len(signals) * 0.15:  # >15% of high social fails
                opportunities.append({
                    'type': 'social_signals',
                    'description': f'High social score tokens failing ({len(high_social_fails)} failures)',
                    'suggestion': 'Social metrics may not be predictive - consider reweighting'
                })
            
            # Analyze timing patterns
            quick_fails = [s for s in signals if s.duration_hours < 24 and not s.is_profitable]
            slow_wins = [s for s in signals if s.duration_hours > 168 and s.is_profitable]  # 1 week+
            
            if len(quick_fails) > len(signals) * 0.3:  # >30% fail quickly
                opportunities.append({
                    'type': 'timing',
                    'description': f'Many signals failing quickly ({len(quick_fails)} within 24h)',
                    'suggestion': 'Consider stricter entry criteria or better timing indicators'
                })
            
            return {
                'total_opportunities': len(opportunities),
                'opportunities': opportunities,
                'analysis_timestamp': datetime.utcnow().isoformat()
            }
            
        except Exception as e:
            self.logger.error(f"❌ Error identifying improvement opportunities: {e}")
            return {'error': str(e)}
    
    def save_performance_evaluation(self, evaluation: Dict[str, Any], model_version: str = "v1.0") -> bool:
        """
        Save performance evaluation to database
        
        Args:
            evaluation: Performance evaluation data
            model_version: Model version identifier
            
        Returns:
            True if successful, False otherwise
        """
        try:
            performance_record = ModelPerformance(
                model_version=model_version,
                evaluation_date=datetime.utcnow(),
                precision=evaluation.get('precision', 0),
                recall=evaluation.get('recall', 0),
                f1_score=evaluation.get('f1_score', 0),
                accuracy=evaluation.get('accuracy', 0),
                total_signals=evaluation.get('total_signals', 0),
                true_positives=evaluation.get('true_positives', 0),
                false_positives=evaluation.get('false_positives', 0),
                true_negatives=evaluation.get('true_negatives', 0),
                false_negatives=evaluation.get('false_negatives', 0),
                avg_roi_winners=evaluation.get('avg_roi_winners', 0),
                avg_roi_losers=evaluation.get('avg_roi_losers', 0),
                win_rate=evaluation.get('win_rate', 0),
                notes=json.dumps(evaluation, default=str)
            )
            
            db.session.add(performance_record)
            db.session.commit()
            
            self.logger.info(f"✅ Saved performance evaluation for model {model_version}")
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error saving performance evaluation: {e}")
            db.session.rollback()
            return False

# Global instance
performance_evaluator = PerformanceEvaluator()
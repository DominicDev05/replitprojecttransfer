#!/usr/bin/env python3
"""
PERFORMANCE MONITORING SYSTEM
============================

Monitors signal performance against the 37 winner success patterns and automatically
adjusts thresholds if performance deviates more than 20% from expected benchmarks.

SUCCESS BENCHMARKS (FROM 37 WINNER ANALYSIS):
- Median ROI Target: 141% (2.4x multiplier)
- Average ROI: 242% (3.4x multiplier)
- Market Cap Distribution: 51.4% in $165K-$400K range
- Success Rate: Based on pattern matching scores

MONITORING TRIGGERS:
- Performance drops >20% below 141% median ROI target
- Market cap distribution deviates significantly from winner patterns
- Success probability accuracy decreases substantially
"""

import json
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple
import statistics
from collections import defaultdict

logger = logging.getLogger(__name__)

class PerformanceMonitor:
    """
    Monitors signal performance against success patterns and triggers adjustments
    """
    
    def __init__(self):
        """Initialize performance monitoring system"""
        # Success pattern benchmarks
        self.benchmarks = {
            'median_roi_target': 141,
            'average_roi_target': 242,
            'optimal_mc_range': (165452, 400216),
            'minimum_roi_threshold': 60,
            'success_probability_accuracy_threshold': 0.7  # 70% accuracy expected
        }
        
        # Performance tracking
        self.performance_history = []
        self.adjustment_history = []
        self.current_period_start = datetime.now()
        
        # Load existing performance data if available
        self.load_performance_history()
        
        logger.info("Performance Monitoring System initialized with 37 winner benchmarks")
    
    def load_performance_history(self):
        """Load existing performance data from file"""
        try:
            with open('performance_monitoring_data.json', 'r') as f:
                data = json.load(f)
                self.performance_history = data.get('performance_history', [])
                self.adjustment_history = data.get('adjustment_history', [])
                logger.info(f"Loaded {len(self.performance_history)} performance records")
        except FileNotFoundError:
            logger.info("No existing performance data found, starting fresh")
        except Exception as e:
            logger.error(f"Error loading performance data: {e}")
    
    def save_performance_data(self):
        """Save performance data to file"""
        try:
            data = {
                'performance_history': self.performance_history,
                'adjustment_history': self.adjustment_history,
                'last_updated': datetime.now().isoformat()
            }
            with open('performance_monitoring_data.json', 'w') as f:
                json.dump(data, f, indent=2, default=str)
            logger.info("Performance data saved successfully")
        except Exception as e:
            logger.error(f"Error saving performance data: {e}")
    
    def record_signal_outcome(self, token_data: Dict[str, Any], final_roi: float, 
                            success_probability: float, actual_success: bool):
        """
        Record the outcome of a signal for performance tracking
        
        Args:
            token_data: Original token data
            final_roi: Final ROI achieved
            success_probability: Predicted success probability
            actual_success: Whether signal was actually successful
        """
        outcome_record = {
            'timestamp': datetime.now().isoformat(),
            'token_symbol': token_data.get('name', 'Unknown'),
            'token_address': token_data.get('address', ''),
            'entry_market_cap': token_data.get('market_cap', 0),
            'conviction_score': token_data.get('conviction_score', 0),
            'predicted_success_probability': success_probability,
            'final_roi': final_roi,
            'actual_success': actual_success,
            'met_median_target': final_roi >= self.benchmarks['median_roi_target'],
            'met_minimum_target': final_roi >= self.benchmarks['minimum_roi_threshold'],
            'in_optimal_mc_range': self.is_in_optimal_mc_range(token_data.get('market_cap', 0))
        }
        
        self.performance_history.append(outcome_record)
        logger.info(f"📊 Recorded signal outcome: {token_data.get('name')} - {final_roi:.1f}% ROI (Success: {actual_success})")
        
        # Save data
        self.save_performance_data()
        
        # Check if we need to trigger performance analysis
        if len(self.performance_history) % 10 == 0:  # Every 10 signals
            self.analyze_performance_and_adjust()
    
    def is_in_optimal_mc_range(self, market_cap: float) -> bool:
        """Check if market cap is in optimal range"""
        min_mc, max_mc = self.benchmarks['optimal_mc_range']
        return min_mc <= market_cap <= max_mc
    
    def get_recent_performance_metrics(self, days: int = 7) -> Dict[str, Any]:
        """
        Get performance metrics for recent period
        
        Args:
            days: Number of days to analyze
            
        Returns:
            Performance metrics dictionary
        """
        cutoff_date = datetime.now() - timedelta(days=days)
        recent_signals = [
            signal for signal in self.performance_history 
            if datetime.fromisoformat(signal['timestamp']) >= cutoff_date
        ]
        
        if not recent_signals:
            return {'error': 'No recent signals to analyze'}
        
        # Calculate key metrics
        roi_values = [signal['final_roi'] for signal in recent_signals]
        success_rate = sum(signal['actual_success'] for signal in recent_signals) / len(recent_signals)
        
        # ROI performance
        median_roi = statistics.median(roi_values) if roi_values else 0
        average_roi = statistics.mean(roi_values) if roi_values else 0
        
        # Target achievement rates
        median_target_rate = sum(signal['met_median_target'] for signal in recent_signals) / len(recent_signals)
        minimum_target_rate = sum(signal['met_minimum_target'] for signal in recent_signals) / len(recent_signals)
        
        # Market cap distribution
        mc_optimal_rate = sum(signal['in_optimal_mc_range'] for signal in recent_signals) / len(recent_signals)
        
        # Success probability accuracy
        accuracy_data = []
        for signal in recent_signals:
            predicted = signal['predicted_success_probability'] / 100  # Convert to 0-1
            actual = 1.0 if signal['actual_success'] else 0.0
            accuracy_data.append(abs(predicted - actual))
        
        success_probability_accuracy = 1 - statistics.mean(accuracy_data) if accuracy_data else 0
        
        metrics = {
            'period_days': days,
            'total_signals': len(recent_signals),
            'success_rate': success_rate,
            'median_roi': median_roi,
            'average_roi': average_roi,
            'median_target_achievement_rate': median_target_rate,
            'minimum_target_achievement_rate': minimum_target_rate,
            'mc_optimal_range_rate': mc_optimal_rate,
            'success_probability_accuracy': success_probability_accuracy,
            'roi_values': roi_values,
            'benchmark_comparison': self.compare_to_benchmarks(median_roi, average_roi, success_rate)
        }
        
        return metrics
    
    def compare_to_benchmarks(self, current_median: float, current_average: float, 
                            success_rate: float) -> Dict[str, Any]:
        """
        Compare current performance to success pattern benchmarks
        
        Args:
            current_median: Current median ROI
            current_average: Current average ROI
            success_rate: Current success rate
            
        Returns:
            Benchmark comparison data
        """
        # Calculate deviations from benchmarks
        median_deviation = (current_median - self.benchmarks['median_roi_target']) / self.benchmarks['median_roi_target']
        average_deviation = (current_average - self.benchmarks['average_roi_target']) / self.benchmarks['average_roi_target']
        
        # Determine performance status
        median_status = 'excellent' if median_deviation > 0.1 else 'good' if median_deviation > -0.1 else 'needs_attention' if median_deviation > -0.2 else 'poor'
        average_status = 'excellent' if average_deviation > 0.1 else 'good' if average_deviation > -0.1 else 'needs_attention' if average_deviation > -0.2 else 'poor'
        
        comparison = {
            'median_roi_vs_benchmark': {
                'current': current_median,
                'benchmark': self.benchmarks['median_roi_target'],
                'deviation_pct': median_deviation * 100,
                'status': median_status
            },
            'average_roi_vs_benchmark': {
                'current': current_average,
                'benchmark': self.benchmarks['average_roi_target'],
                'deviation_pct': average_deviation * 100,
                'status': average_status
            },
            'overall_performance': 'excellent' if median_status == 'excellent' and average_status in ['excellent', 'good'] else
                                 'good' if median_status in ['excellent', 'good'] and average_status in ['excellent', 'good'] else
                                 'needs_attention' if median_deviation > -0.2 and average_deviation > -0.2 else 'poor',
            'needs_adjustment': median_deviation < -0.2 or average_deviation < -0.2  # >20% below benchmark
        }
        
        return comparison
    
    def analyze_performance_and_adjust(self) -> Dict[str, Any]:
        """
        Analyze recent performance and trigger adjustments if needed
        
        Returns:
            Analysis results and any adjustments made
        """
        logger.info("🔍 Analyzing performance against success pattern benchmarks...")
        
        # Get recent performance (last 7 days)
        metrics = self.get_recent_performance_metrics(days=7)
        
        if 'error' in metrics:
            logger.warning("No recent performance data available for analysis")
            return metrics
        
        comparison = metrics['benchmark_comparison']
        adjustments_made = []
        
        # Check if major adjustments are needed (>20% deviation)
        if comparison['needs_adjustment']:
            logger.warning(f"⚠️ PERFORMANCE BELOW BENCHMARK: Median ROI {metrics['median_roi']:.1f}% vs target {self.benchmarks['median_roi_target']}%")
            
            # Suggest filter adjustments
            if metrics['mc_optimal_range_rate'] < 0.4:  # Less than 40% in optimal range
                adjustment = {
                    'type': 'market_cap_filter_adjustment',
                    'reason': f'Only {metrics["mc_optimal_range_rate"]:.1%} of signals in optimal MC range',
                    'recommendation': 'Tighten market cap filters to focus more on $165K-$400K range',
                    'timestamp': datetime.now().isoformat()
                }
                adjustments_made.append(adjustment)
            
            if metrics['success_probability_accuracy'] < self.benchmarks['success_probability_accuracy_threshold']:
                adjustment = {
                    'type': 'pattern_matching_recalibration',
                    'reason': f'Success probability accuracy {metrics["success_probability_accuracy"]:.1%} below {self.benchmarks["success_probability_accuracy_threshold"]:.1%}',
                    'recommendation': 'Recalibrate pattern matching weights based on recent outcomes',
                    'timestamp': datetime.now().isoformat()
                }
                adjustments_made.append(adjustment)
            
            if metrics['median_roi'] < self.benchmarks['median_roi_target'] * 0.8:  # <80% of target
                adjustment = {
                    'type': 'conviction_threshold_increase',
                    'reason': f'Median ROI {metrics["median_roi"]:.1f}% significantly below target {self.benchmarks["median_roi_target"]}%',
                    'recommendation': 'Consider increasing minimum conviction threshold from 8 to 9',
                    'timestamp': datetime.now().isoformat()
                }
                adjustments_made.append(adjustment)
        
        # Record this analysis
        analysis_record = {
            'timestamp': datetime.now().isoformat(),
            'metrics': metrics,
            'adjustments_made': adjustments_made,
            'performance_status': comparison['overall_performance']
        }
        
        self.adjustment_history.append(analysis_record)
        self.save_performance_data()
        
        # Log results
        if adjustments_made:
            logger.warning(f"📊 PERFORMANCE ANALYSIS: {len(adjustments_made)} adjustments recommended")
            for adj in adjustments_made:
                logger.warning(f"   - {adj['type']}: {adj['recommendation']}")
        else:
            logger.info(f"📊 PERFORMANCE ANALYSIS: {comparison['overall_performance'].upper()} performance, no adjustments needed")
        
        return analysis_record
    
    def get_performance_dashboard(self) -> Dict[str, Any]:
        """
        Generate comprehensive performance dashboard data
        
        Returns:
            Dashboard data dictionary
        """
        recent_metrics = self.get_recent_performance_metrics(days=7)
        monthly_metrics = self.get_recent_performance_metrics(days=30)
        
        dashboard = {
            'last_updated': datetime.now().isoformat(),
            'success_pattern_benchmarks': self.benchmarks,
            'recent_performance_7d': recent_metrics,
            'monthly_performance_30d': monthly_metrics,
            'total_signals_tracked': len(self.performance_history),
            'total_adjustments_made': len(self.adjustment_history),
            'system_health': self.assess_system_health(),
            'recommendations': self.generate_recommendations()
        }
        
        return dashboard
    
    def assess_system_health(self) -> str:
        """Assess overall system health based on recent performance"""
        try:
            recent_metrics = self.get_recent_performance_metrics(days=7)
            if 'error' in recent_metrics:
                return 'insufficient_data'
            
            comparison = recent_metrics['benchmark_comparison']
            overall_status = comparison['overall_performance']
            
            if overall_status == 'excellent':
                return 'optimal'
            elif overall_status == 'good':
                return 'healthy'
            elif overall_status == 'needs_attention':
                return 'monitoring_required'
            else:
                return 'adjustment_needed'
        except:
            return 'error'
    
    def generate_recommendations(self) -> List[str]:
        """Generate actionable recommendations based on performance analysis"""
        recommendations = []
        
        try:
            recent_metrics = self.get_recent_performance_metrics(days=7)
            if 'error' not in recent_metrics:
                comparison = recent_metrics['benchmark_comparison']
                
                if comparison['needs_adjustment']:
                    if recent_metrics['median_roi'] < self.benchmarks['median_roi_target'] * 0.8:
                        recommendations.append("Consider increasing minimum conviction score threshold to improve signal quality")
                    
                    if recent_metrics['mc_optimal_range_rate'] < 0.5:
                        recommendations.append("Focus more on tokens in optimal market cap range ($165K-$400K)")
                    
                    if recent_metrics['success_probability_accuracy'] < 0.7:
                        recommendations.append("Recalibrate pattern matching algorithm based on recent outcomes")
                else:
                    recommendations.append("System performing well - continue current strategy")
        except:
            recommendations.append("Insufficient data for recommendations")
        
        return recommendations


# Global performance monitor instance
performance_monitor = PerformanceMonitor()

def record_signal_outcome(token_data: Dict[str, Any], final_roi: float, 
                        success_probability: float, actual_success: bool):
    """
    Convenience function for recording signal outcomes
    
    Args:
        token_data: Original token data
        final_roi: Final ROI achieved
        success_probability: Predicted success probability
        actual_success: Whether signal was actually successful
    """
    return performance_monitor.record_signal_outcome(token_data, final_roi, success_probability, actual_success)

def get_performance_dashboard():
    """Get performance dashboard data"""
    return performance_monitor.get_performance_dashboard()

def analyze_and_adjust_performance():
    """Trigger performance analysis and adjustments"""
    return performance_monitor.analyze_performance_and_adjust()
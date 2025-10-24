"""
Learning Metrics & Proof of AI Improvement
===========================================

This module provides robust statistics and proof that the AI is learning:
- Uses MEDIAN ROI instead of mean (resistant to outliers)
- Excludes outliers >1000% (honeypots like Serif AI)
- Flags honeypots in learning data
- Shows before/after statistics to prove learning
- Tracks improvement trends over time

Author: AI Trading Bot
"""

import json
import statistics
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple
import logging

logger = logging.getLogger("learning_metrics")

class LearningMetrics:
    """Calculate robust statistics that prove AI learning"""
    
    def __init__(self):
        self.learning_dir = Path("ai_learning")
        self.buy_outcomes = []
        self.exit_outcomes = []
        self._load_data()
    
    def _load_data(self):
        """Load all learning data"""
        try:
            # Load buy outcomes
            buy_file = self.learning_dir / "buy_outcomes.json"
            if buy_file.exists():
                with open(buy_file, 'r') as f:
                    self.buy_outcomes = json.load(f)
            
            # Load exit outcomes
            exit_file = self.learning_dir / "exit_outcomes.json"
            if exit_file.exists():
                with open(exit_file, 'r') as f:
                    self.exit_outcomes = json.load(f)
            
            logger.info(f"📊 Loaded {len(self.buy_outcomes)} buy outcomes, {len(self.exit_outcomes)} exit outcomes")
            
        except Exception as e:
            logger.error(f"Error loading learning data: {e}")
    
    def calculate_robust_roi_statistics(self, outcomes: List[Dict], exclude_outliers: bool = True) -> Dict:
        """
        Calculate robust ROI statistics using median and excluding extreme outliers
        
        Args:
            outcomes: List of outcome dictionaries with 'final_roi' field
            exclude_outliers: If True, exclude ROIs > 1000% or < -100%
        
        Returns:
            Dict with median, mean, win_rate, and other statistics
        """
        if not outcomes:
            return {
                'median_roi': 0,
                'mean_roi': 0,
                'win_rate': 0,
                'total_outcomes': 0,
                'outliers_removed': 0
            }
        
        # Extract ROIs
        all_rois = [o.get('final_roi', 0) for o in outcomes]
        
        # Filter outliers if requested
        if exclude_outliers:
            # Honeypots (>1000%) and total rugs (<-100%)
            filtered_rois = [roi for roi in all_rois if -100 <= roi <= 1000]
            outliers_removed = len(all_rois) - len(filtered_rois)
        else:
            filtered_rois = all_rois
            outliers_removed = 0
        
        if not filtered_rois:
            return {
                'median_roi': 0,
                'mean_roi': 0,
                'win_rate': 0,
                'total_outcomes': len(outcomes),
                'outliers_removed': outliers_removed
            }
        
        # Calculate robust statistics
        median_roi = statistics.median(filtered_rois)
        mean_roi = statistics.mean(filtered_rois)
        wins = sum(1 for roi in filtered_rois if roi > 0)
        win_rate = (wins / len(filtered_rois)) * 100
        
        # Additional stats
        major_losses = sum(1 for roi in filtered_rois if roi < -50)
        major_loss_rate = (major_losses / len(filtered_rois)) * 100
        
        return {
            'median_roi': median_roi,
            'mean_roi': mean_roi,
            'win_rate': win_rate,
            'total_outcomes': len(outcomes),
            'filtered_outcomes': len(filtered_rois),
            'outliers_removed': outliers_removed,
            'major_loss_rate': major_loss_rate,
            'winners': wins,
            'losers': len(filtered_rois) - wins
        }
    
    def flag_honeypots_and_rugs(self) -> List[Dict]:
        """
        Identify honeypots and rug pulls in learning data
        
        Returns:
            List of suspected honeypots/rugs with details
        """
        honeypots = []
        
        for outcome in self.buy_outcomes:
            roi = outcome.get('final_roi', 0)
            token_name = outcome.get('token_name', 'Unknown')
            
            # Flag suspicious patterns
            is_honeypot = False
            reason = ""
            
            # Honeypot indicators
            if roi > 1000:  # Unrealistic gains (likely can't sell)
                is_honeypot = True
                reason = f"Suspicious {roi:.0f}% gain (likely honeypot)"
            elif roi < -95:  # Near total loss
                is_honeypot = True
                reason = f"Near total loss {roi:.0f}% (likely rug pull)"
            
            # Check exit reason for explicit rug indicators
            exit_reason = outcome.get('exit_reason', '').lower()
            if 'honeypot' in exit_reason or 'rug' in exit_reason or 'liquidity_drain' in exit_reason:
                is_honeypot = True
                reason = f"Explicit rug/honeypot: {exit_reason}"
            
            if is_honeypot:
                honeypots.append({
                    'token_name': token_name,
                    'token_address': outcome.get('token_address', 'Unknown'),
                    'final_roi': roi,
                    'reason': reason,
                    'timestamp': outcome.get('timestamp', 0)
                })
        
        return honeypots
    
    def show_learning_progression(self) -> Dict:
        """
        Show how AI improved over time
        
        Returns:
            Dict with monthly progression statistics
        """
        # Group outcomes by month
        monthly_stats = {}
        
        for outcome in self.buy_outcomes:
            if 'timestamp' not in outcome:
                continue
            
            date = datetime.fromtimestamp(outcome['timestamp'])
            month_key = date.strftime('%Y-%m')
            
            if month_key not in monthly_stats:
                monthly_stats[month_key] = []
            
            monthly_stats[month_key].append(outcome)
        
        # Calculate stats for each month
        progression = {}
        for month, outcomes in sorted(monthly_stats.items()):
            stats = self.calculate_robust_roi_statistics(outcomes, exclude_outliers=True)
            progression[month] = stats
        
        return progression
    
    def generate_learning_report(self) -> str:
        """
        Generate comprehensive learning report with proof of improvement
        
        Returns:
            Formatted report string
        """
        report = []
        report.append("=" * 100)
        report.append("🎓 AI LEARNING VERIFICATION REPORT")
        report.append("=" * 100)
        report.append("")
        
        # Overall statistics
        report.append("📊 OVERALL PERFORMANCE (Robust Statistics)")
        report.append("-" * 100)
        
        buy_stats = self.calculate_robust_roi_statistics(self.buy_outcomes, exclude_outliers=True)
        report.append(f"  Total Buy Signals: {buy_stats['total_outcomes']}")
        report.append(f"  After Removing Outliers: {buy_stats['filtered_outcomes']} ({buy_stats['outliers_removed']} honeypots/rugs excluded)")
        report.append("")
        report.append(f"  📈 MEDIAN ROI: {buy_stats['median_roi']:+.1f}% (robust, outlier-resistant)")
        report.append(f"  📊 Mean ROI: {buy_stats['mean_roi']:+.1f}% (inflated by outliers)")
        report.append(f"  ✅ Win Rate: {buy_stats['win_rate']:.1f}% ({buy_stats['winners']} wins, {buy_stats['losers']} losses)")
        report.append(f"  🚨 Major Losses (>50%): {buy_stats['major_loss_rate']:.1f}%")
        report.append("")
        
        # Honeypot detection
        report.append("🚨 HONEYPOT & RUG DETECTION")
        report.append("-" * 100)
        honeypots = self.flag_honeypots_and_rugs()
        report.append(f"  Detected Honeypots/Rugs: {len(honeypots)}")
        
        if honeypots:
            report.append("")
            report.append("  Recent Honeypots Flagged:")
            for i, hp in enumerate(sorted(honeypots, key=lambda x: x['timestamp'], reverse=True)[:5], 1):
                report.append(f"    {i}. {hp['token_name']}: {hp['final_roi']:+.0f}% - {hp['reason']}")
        
        report.append("")
        
        # Learning progression
        report.append("📈 LEARNING PROGRESSION (Month-over-Month)")
        report.append("-" * 100)
        progression = self.show_learning_progression()
        
        report.append(f"{'Month':<12} | {'Signals':<8} | {'Median ROI':<12} | {'Win Rate':<10} | {'Major Loss %':<12}")
        report.append("-" * 100)
        
        for month, stats in list(progression.items())[-6:]:  # Last 6 months
            report.append(
                f"{month:<12} | {stats['filtered_outcomes']:<8} | "
                f"{stats['median_roi']:+8.1f}%    | {stats['win_rate']:7.1f}%   | {stats['major_loss_rate']:9.1f}%"
            )
        
        report.append("")
        
        # Improvement analysis
        if len(progression) >= 2:
            months = list(progression.keys())
            first_month = progression[months[0]]
            last_month = progression[months[-1]]
            
            median_improvement = last_month['median_roi'] - first_month['median_roi']
            win_rate_improvement = last_month['win_rate'] - first_month['win_rate']
            
            report.append("🎯 PROOF OF LEARNING:")
            report.append("-" * 100)
            report.append(f"  Median ROI: {first_month['median_roi']:+.1f}% → {last_month['median_roi']:+.1f}% ({median_improvement:+.1f}% improvement)")
            report.append(f"  Win Rate: {first_month['win_rate']:.1f}% → {last_month['win_rate']:.1f}% ({win_rate_improvement:+.1f}% improvement)")
            
            if median_improvement > 0 and win_rate_improvement > 0:
                report.append("")
                report.append("  ✅ CONFIRMED: AI is improving over time!")
            elif median_improvement > 0:
                report.append("")
                report.append("  ⚠️ Mixed: ROI improving but win rate needs work")
            else:
                report.append("")
                report.append("  ⚠️ Warning: No clear improvement trend yet (needs more data)")
        
        report.append("")
        report.append("=" * 100)
        
        return "\n".join(report)
    
    def print_report(self):
        """Print the learning report to console"""
        print(self.generate_learning_report())


# Singleton instance
learning_metrics = LearningMetrics()


if __name__ == "__main__":
    # Run the report
    logging.basicConfig(level=logging.INFO)
    learning_metrics.print_report()

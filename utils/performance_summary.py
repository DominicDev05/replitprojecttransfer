#!/usr/bin/env python3
"""
Performance Summary Analyzer - Solana Memecoin Trading Bot

Analyzes comprehensive performance data from buy_outcomes.json and signal_performance files
to provide detailed statistics and insights for optimization.
"""

import json
import os
import glob
from datetime import datetime
from pathlib import Path
import pandas as pd
from collections import defaultdict

class PerformanceSummaryAnalyzer:
    def __init__(self):
        self.buy_outcomes_file = "ai_learning/buy_outcomes.json"
        self.signal_performance_dir = "signal_performance"
        self.output_dir = Path("analysis_results")
        self.output_dir.mkdir(exist_ok=True)
        
        # Data containers
        self.buy_outcomes = []
        self.signal_performance = []
        self.stats = {}
        
    def load_data(self):
        """Load all performance data from JSON files"""
        print("📊 Loading performance data...")
        
        # Load buy outcomes (ground truth ROI data)
        if os.path.exists(self.buy_outcomes_file):
            with open(self.buy_outcomes_file, 'r') as f:
                self.buy_outcomes = json.load(f)
            print(f"✅ Loaded {len(self.buy_outcomes)} buy outcomes")
        else:
            print("❌ No buy outcomes file found")
            
        # Load all signal performance files
        signal_files = glob.glob(f"{self.signal_performance_dir}/signals_*.json")
        for file_path in signal_files:
            try:
                with open(file_path, 'r') as f:
                    signals = json.load(f)
                    self.signal_performance.extend(signals)
            except Exception as e:
                print(f"⚠️ Error loading {file_path}: {e}")
                
        print(f"✅ Loaded {len(self.signal_performance)} signal performance records")
        
    def analyze_basic_stats(self):
        """Calculate basic performance statistics"""
        print("📈 Analyzing basic performance statistics...")
        
        # Count total buy signals sent via Telegram
        telegram_signals = [s for s in self.signal_performance if s.get('telegram_sent', False)]
        total_signals = len(telegram_signals)
        
        # Analyze profitability from buy outcomes
        profitable_trades = [t for t in self.buy_outcomes if t.get('was_profitable', False)]
        unprofitable_trades = [t for t in self.buy_outcomes if not t.get('was_profitable', False)]
        
        profitable_count = len(profitable_trades)
        unprofitable_count = len(unprofitable_trades)
        total_completed_trades = len(self.buy_outcomes)
        
        # Win rate calculation
        win_rate = (profitable_count / total_completed_trades * 100) if total_completed_trades > 0 else 0
        
        # ROI statistics
        all_rois = [t.get('final_roi', 0) for t in self.buy_outcomes if 'final_roi' in t]
        profitable_rois = [t.get('final_roi', 0) for t in profitable_trades]
        losing_rois = [t.get('final_roi', 0) for t in unprofitable_trades]
        
        # Average ROI calculations
        avg_roi = sum(all_rois) / len(all_rois) if all_rois else 0
        avg_winning_roi = sum(profitable_rois) / len(profitable_rois) if profitable_rois else 0
        avg_losing_roi = sum(losing_rois) / len(losing_rois) if losing_rois else 0
        
        # 10x+ and major loss tracking
        ten_x_plus = len([t for t in self.buy_outcomes if t.get('was_10x_plus', False)])
        major_losses = len([t for t in self.buy_outcomes if t.get('was_major_loss', False)])
        
        self.stats = {
            'total_telegram_signals': total_signals,
            'total_completed_trades': total_completed_trades,
            'profitable_trades': profitable_count,
            'unprofitable_trades': unprofitable_count,
            'win_rate_percent': round(win_rate, 2),
            'average_roi_percent': round(avg_roi, 2),
            'average_winning_roi_percent': round(avg_winning_roi, 2),
            'average_losing_roi_percent': round(avg_losing_roi, 2),
            'ten_x_plus': ten_x_plus,
            'major_losses': major_losses,
            'best_roi': max(all_rois) if all_rois else 0,
            'worst_roi': min(all_rois) if all_rois else 0
        }
        
        print(f"📊 PERFORMANCE SUMMARY:")
        print(f"   📤 Total Telegram signals sent: {total_signals}")
        print(f"   🎯 Total completed trades: {total_completed_trades}")
        print(f"   ✅ Profitable trades: {profitable_count} ({win_rate:.1f}%)")
        print(f"   ❌ Unprofitable trades: {unprofitable_count}")
        print(f"   📈 Average ROI: {avg_roi:.1f}%")
        print(f"   🚀 10x+ hits: {ten_x_plus}")
        print(f"   💥 Major losses (>50%): {major_losses}")
        
    def get_top_performers(self):
        """Get top 10 best and worst performing tokens"""
        print("🏆 Identifying top performers...")
        
        # Sort by final ROI for best performers
        best_performers = sorted(self.buy_outcomes, key=lambda x: x.get('final_roi', 0), reverse=True)[:10]
        worst_performers = sorted(self.buy_outcomes, key=lambda x: x.get('final_roi', 0))[:10]
        
        self.stats['top_10_best'] = []
        self.stats['top_10_worst'] = []
        
        for token in best_performers:
            self.stats['top_10_best'].append({
                'name': token.get('token_name', 'Unknown'),
                'symbol': token.get('token_symbol', 'N/A'),
                'address': token.get('token_address', ''),
                'final_roi': round(token.get('final_roi', 0), 2),
                'max_roi': round(token.get('max_roi', 0), 2),
                'entry_mc': token.get('entry_market_cap', 0),
                'hours_held': round(token.get('hours_held', 0), 2),
                'conviction_score': token.get('conviction_score', 0)
            })
            
        for token in worst_performers:
            self.stats['top_10_worst'].append({
                'name': token.get('token_name', 'Unknown'),
                'symbol': token.get('token_symbol', 'N/A'), 
                'address': token.get('token_address', ''),
                'final_roi': round(token.get('final_roi', 0), 2),
                'max_roi': round(token.get('max_roi', 0), 2),
                'entry_mc': token.get('entry_market_cap', 0),
                'hours_held': round(token.get('hours_held', 0), 2),
                'conviction_score': token.get('conviction_score', 0)
            })
        
    def analyze_patterns(self):
        """Analyze patterns between winners and losers"""
        print("🔍 Analyzing success patterns...")
        
        profitable_trades = [t for t in self.buy_outcomes if t.get('was_profitable', False)]
        unprofitable_trades = [t for t in self.buy_outcomes if not t.get('was_profitable', False)]
        
        # Average metrics for profitable vs unprofitable
        def calc_avg_metrics(trades):
            if not trades:
                return {}
            return {
                'avg_entry_mc': sum(t.get('entry_market_cap', 0) for t in trades) / len(trades),
                'avg_entry_liquidity': sum(t.get('entry_liquidity', 0) for t in trades) / len(trades),
                'avg_social_score': sum(t.get('social_score', 0) for t in trades) / len(trades),
                'avg_conviction_score': sum(t.get('conviction_score', 0) for t in trades) / len(trades),
                'avg_hours_held': sum(t.get('hours_held', 0) for t in trades) / len(trades)
            }
        
        self.stats['profitable_patterns'] = calc_avg_metrics(profitable_trades)
        self.stats['unprofitable_patterns'] = calc_avg_metrics(unprofitable_trades)
        
    def generate_report(self):
        """Generate comprehensive markdown report"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        report_file = self.output_dir / f"performance_summary_{timestamp}.md"
        
        report_content = f"""# Solana Memecoin Trading Bot - Performance Analysis Report
Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## 📊 Executive Summary
- **Total Telegram Signals Sent**: {self.stats['total_telegram_signals']:,}
- **Total Completed Trades**: {self.stats['total_completed_trades']:,}
- **Win Rate**: {self.stats['win_rate_percent']}% ({self.stats['profitable_trades']}/{self.stats['total_completed_trades']})
- **Average ROI**: {self.stats['average_roi_percent']}%
- **10x+ Hits**: {self.stats['ten_x_plus']}
- **Major Losses (>50%)**: {self.stats['major_losses']}

## 📈 ROI Performance
- **Average Winning Trade**: +{self.stats['average_winning_roi_percent']}%
- **Average Losing Trade**: {self.stats['average_losing_roi_percent']}%
- **Best Performance**: +{self.stats['best_roi']}%
- **Worst Performance**: {self.stats['worst_roi']}%

## 🏆 Top 10 Best Performers
| Rank | Token | Symbol | Final ROI | Max ROI | Entry MC | Hours Held | Conviction |
|------|-------|--------|-----------|---------|----------|------------|------------|
"""
        
        for i, token in enumerate(self.stats['top_10_best'], 1):
            report_content += f"| {i} | {token['name'][:20]} | {token['symbol']} | +{token['final_roi']}% | +{token['max_roi']}% | ${token['entry_mc']:,.0f} | {token['hours_held']}h | {token['conviction_score']} |\n"
        
        report_content += f"""
## 💥 Top 10 Worst Performers
| Rank | Token | Symbol | Final ROI | Max ROI | Entry MC | Hours Held | Conviction |
|------|-------|--------|-----------|---------|----------|------------|------------|
"""
        
        for i, token in enumerate(self.stats['top_10_worst'], 1):
            report_content += f"| {i} | {token['name'][:20]} | {token['symbol']} | {token['final_roi']}% | +{token['max_roi']}% | ${token['entry_mc']:,.0f} | {token['hours_held']}h | {token['conviction_score']} |\n"
        
        # Add pattern analysis
        if 'profitable_patterns' in self.stats and 'unprofitable_patterns' in self.stats:
            profit_patterns = self.stats['profitable_patterns']
            loss_patterns = self.stats['unprofitable_patterns']
            
            report_content += f"""
## 🔍 Success vs Failure Patterns

### Profitable Trades Average Characteristics:
- **Entry Market Cap**: ${profit_patterns.get('avg_entry_mc', 0):,.0f}
- **Entry Liquidity**: ${profit_patterns.get('avg_entry_liquidity', 0):,.0f}
- **Social Score**: {profit_patterns.get('avg_social_score', 0):.1f}
- **Conviction Score**: {profit_patterns.get('avg_conviction_score', 0):.1f}
- **Hold Time**: {profit_patterns.get('avg_hours_held', 0):.1f} hours

### Unprofitable Trades Average Characteristics:
- **Entry Market Cap**: ${loss_patterns.get('avg_entry_mc', 0):,.0f}
- **Entry Liquidity**: ${loss_patterns.get('avg_entry_liquidity', 0):,.0f}
- **Social Score**: {loss_patterns.get('avg_social_score', 0):.1f}
- **Conviction Score**: {loss_patterns.get('avg_conviction_score', 0):.1f}
- **Hold Time**: {loss_patterns.get('avg_hours_held', 0):.1f} hours

## 💡 Key Insights
Based on the data analysis, here are the key patterns for improvement:

1. **Market Cap Sweet Spot**: Profitable trades averaged ${profit_patterns.get('avg_entry_mc', 0):,.0f} vs ${loss_patterns.get('avg_entry_mc', 0):,.0f} for losses
2. **Liquidity Impact**: Winners had ${profit_patterns.get('avg_entry_liquidity', 0):,.0f} liquidity vs ${loss_patterns.get('avg_entry_liquidity', 0):,.0f} for losers
3. **Conviction Accuracy**: Average conviction score for winners: {profit_patterns.get('avg_conviction_score', 0):.1f} vs {loss_patterns.get('avg_conviction_score', 0):.1f} for losers
4. **Hold Time Patterns**: Profitable trades held for {profit_patterns.get('avg_hours_held', 0):.1f}h vs {loss_patterns.get('avg_hours_held', 0):.1f}h for losses

## 🎯 Recommendations for 60% Confidence Threshold
- Current win rate of {self.stats['win_rate_percent']}% suggests need for higher selectivity
- Implementing 60% confidence threshold should improve quality over quantity
- Focus on tokens with higher liquidity and optimal market cap range
- Continue tracking all tokens for learning, but be more selective on signals
"""
        
        # Write report
        with open(report_file, 'w') as f:
            f.write(report_content)
            
        # Also save raw stats as JSON
        stats_file = self.output_dir / f"performance_stats_{timestamp}.json"
        with open(stats_file, 'w') as f:
            json.dump(self.stats, f, indent=2)
            
        print(f"📄 Report saved to: {report_file}")
        print(f"📊 Raw stats saved to: {stats_file}")
        
        return report_file, stats_file

    def run_analysis(self):
        """Run complete performance analysis"""
        print("🚀 Starting comprehensive performance analysis...")
        
        self.load_data()
        self.analyze_basic_stats()
        self.get_top_performers()
        self.analyze_patterns()
        report_file, stats_file = self.generate_report()
        
        print("\n✅ Performance analysis complete!")
        print(f"📋 Summary: {self.stats['profitable_trades']}/{self.stats['total_completed_trades']} profitable ({self.stats['win_rate_percent']}%)")
        print(f"📈 Best performer: +{self.stats['best_roi']}%")
        print(f"📉 Worst performer: {self.stats['worst_roi']}%")
        
        return self.stats

if __name__ == "__main__":
    analyzer = PerformanceSummaryAnalyzer()
    stats = analyzer.run_analysis()
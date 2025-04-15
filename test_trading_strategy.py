"""
Trading Strategy Tester

This script tests the updated trading strategy (buy, take profit, sell signals) 
with generated token data to simulate real-world performance.
"""

import logging
import random
import json
from datetime import datetime, timedelta
import numpy as np
import os
import matplotlib.pyplot as plt

from signal_generator import should_take_profit, should_sell
from utils import calculate_risk_level, format_market_cap

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create output directory
os.makedirs("strategy_test_results", exist_ok=True)

class TradingStrategyTester:
    """Tests the performance of the trading strategy on simulated tokens"""
    
    def __init__(self):
        self.test_tokens = []
        self.strategy_results = []
        self.performance_metrics = {}
    
    def generate_test_tokens(self, num_tokens=100):
        """Generate test tokens with realistic price trajectories"""
        logger.info(f"Generating {num_tokens} test tokens...")
        
        tokens = []
        
        for i in range(num_tokens):
            # Determine if this will be a successful token (for simulation)
            # In reality we don't know this in advance
            is_successful = random.random() > 0.6  # 40% success rate
            
            # Generate basic token properties
            token_name = f"TestToken{i+1}"
            token_symbol = f"TEST{i+1}"
            
            # Market cap - successful tokens tend to have slightly higher initial caps
            if is_successful:
                market_cap = random.uniform(50000, 1500000)
            else:
                market_cap = random.uniform(15000, 1000000)
            
            # Token verification factors
            is_pump_fun = random.random() < (0.6 if is_successful else 0.3)
            is_dex_screener_paid = random.random() < (0.7 if is_successful else 0.4)
            
            # Volume (higher for successful tokens)
            if is_successful:
                vol_ratio = random.uniform(0.05, 0.2)  # 5-20% of MC
            else:
                vol_ratio = random.uniform(0.01, 0.1)  # 1-10% of MC
            vol_5min = market_cap * vol_ratio
            
            # Social score (higher for successful tokens)
            if is_successful:
                social_score = random.uniform(60, 95)
            else:
                social_score = random.uniform(20, 70)
            
            # Risk level calculation
            risk_level = calculate_risk_level(market_cap, social_score, is_pump_fun, is_dex_screener_paid)
            
            # Generate price trajectory for 7 days (168 hours)
            trajectory, peak_data = self.generate_price_trajectory(
                initial_mc=market_cap,
                is_successful=is_successful,
                hours=168,
                social_score=social_score,
                risk_level=risk_level
            )
            
            # Record token data
            token = {
                'id': i + 1,
                'name': token_name,
                'symbol': token_symbol,
                'initial_mc': market_cap,
                'is_pump_fun': is_pump_fun,
                'is_dex_screener_paid': is_dex_screener_paid,
                'vol_5min': vol_5min,
                'vol_ratio': vol_ratio,
                'social_score': social_score,
                'risk_level': risk_level,
                'trajectory': trajectory,
                'peak_mc': peak_data['peak_mc'],
                'peak_hour': peak_data['peak_hour'],
                'max_performance': peak_data['max_performance'],
                'is_successful': is_successful
            }
            
            tokens.append(token)
        
        self.test_tokens = tokens
        logger.info(f"Generated {len(tokens)} test tokens with price trajectories")
        return tokens
    
    def generate_price_trajectory(self, initial_mc, is_successful, hours=168, social_score=50, risk_level=3):
        """Generate a realistic price trajectory for a token"""
        
        # Parameters that affect the trajectory
        # Higher social score = more likely positive performance
        social_factor = (social_score - 50) / 50  # -1 to +1
        
        # Higher risk = more volatility
        risk_volatility = 0.1 + (risk_level / 10)  # 0.1 to 0.6
        
        # Success bias - affects growth trend
        if is_successful:
            growth_bias = 0.1 + (social_factor * 0.2)  # 0.1 to 0.3 (higher with social)
            max_multiplier = random.uniform(3, 15)  # 3x to 15x
        else:
            growth_bias = -0.05 + (social_factor * 0.15)  # -0.05 to +0.1
            max_multiplier = random.uniform(0.2, 2)  # 0.2x to 2x
        
        # Generate trajectory (hourly for more granularity)
        trajectory = []
        current_mc = initial_mc
        peak_mc = initial_mc
        peak_hour = 0
        
        # Social score trajectory (it changes over time)
        social_scores = []
        current_social = social_score
        
        # Volume trajectory
        volumes = []
        current_volume = initial_mc * random.uniform(0.05, 0.15)
        
        for hour in range(hours):
            # Social score drift (it can change over time)
            social_drift = random.normalvariate(0, 5)  # Social score change
            current_social = max(0, min(100, current_social + social_drift))
            social_scores.append(current_social)
            
            # Volume changes
            volume_change = random.normalvariate(growth_bias, risk_volatility)
            current_volume = max(current_volume * (1 + volume_change), 0.001)  # Ensure non-zero volume
            volumes.append(current_volume)
            
            # Price movement influenced by social score and volume
            social_impact = (current_social - 50) / 100  # -0.5 to +0.5
            volume_impact = (current_volume / initial_mc) * 0.1  # Normalized volume impact
            
            # Random movement with bias and impacts
            change = random.normalvariate(
                growth_bias + (social_impact * 0.1) + (volume_impact), 
                risk_volatility
            )
            
            # Add some randomization - sometimes big pumps or dumps
            if random.random() < 0.05:  # 5% chance of spike/dump
                change += random.choice([-1, 1]) * random.uniform(0.05, 0.2)
            
            # Update market cap
            current_mc = current_mc * (1 + change)
            
            # Ensure we don't go below a minimum threshold
            current_mc = max(initial_mc * 0.1, current_mc)
            
            # Ensure we don't exceed the max multiplier
            current_mc = min(initial_mc * max_multiplier, current_mc)
            
            # Track peak market cap
            if current_mc > peak_mc:
                peak_mc = current_mc
                peak_hour = hour
            
            # Add to trajectory with social, volume data and rate of change
            if hour > 0:
                # Calculate rate of change (per minute)
                mc_change = (current_mc - trajectory[-1]['market_cap']) / max(trajectory[-1]['market_cap'], 0.001)
                price_change_rate = (mc_change * 100) / 60  # % per minute
            else:
                price_change_rate = 0
                
            trajectory.append({
                'hour': hour,
                'market_cap': current_mc,
                'percent_change': ((current_mc / initial_mc) - 1) * 100,
                'price_change_rate': price_change_rate,
                'social_score': current_social,
                'volume': current_volume,
                'volume_change': ((current_volume / max(volumes[0], 0.001)) - 1) * 100 if hour > 0 else 0,
                'is_price_spiking': hour >= 2 and 
                                   current_mc > trajectory[-1]['market_cap'] * 1.1 and
                                   trajectory[-1]['market_cap'] > trajectory[-2]['market_cap'] * 1.1
            })
        
        max_performance = ((peak_mc / initial_mc) - 1) * 100
        
        return trajectory, {
            'peak_mc': peak_mc,
            'peak_hour': peak_hour,
            'max_performance': max_performance
        }
    
    def test_strategy(self):
        """Test the trading strategy on the simulated tokens"""
        logger.info("Testing trading strategy on simulated tokens...")
        
        if not self.test_tokens:
            self.generate_test_tokens()
        
        strategy_results = []
        
        for token in self.test_tokens:
            # Initialize tracking variables
            entry_mc = token['initial_mc']
            current_holdings = 1.0  # Start with 100% holdings
            take_profit_triggered = False
            take_profit_hour = None
            sell_triggered = False
            sell_hour = None
            realized_gains = 0
            
            # Track performance at each hour
            hourly_performance = []
            
            for i, point in enumerate(token['trajectory']):
                hour = point['hour']
                current_mc = point['market_cap']
                
                # Skip if already sold completely
                if current_holdings <= 0:
                    hourly_performance.append({
                        'hour': hour,
                        'market_cap': current_mc,
                        'holdings': 0,
                        'realized_gains': realized_gains,
                        'total_value': realized_gains,
                        'action': None
                    })
                    continue
                
                # Prepare performance data for signal evaluation
                performance_data = {
                    'current_mc': current_mc,
                    'price_change': point['percent_change'],
                    'price_change_rate': point['price_change_rate'],
                    'volume_change': point['volume_change'],
                    'is_price_spiking': point['is_price_spiking'],
                    'social_score': point['social_score'],
                    'social_score_change': (point['social_score'] - token['social_score']),
                    'risk_level': token['risk_level']
                }
                
                # Check for take profit (if not already triggered)
                action = None
                if not take_profit_triggered and should_take_profit(performance_data):
                    take_profit_triggered = True
                    take_profit_hour = hour
                    
                    # Take out a percentage (30% by default)
                    take_out_percent = 30
                    take_out_amount = current_holdings * (take_out_percent / 100)
                    current_holdings -= take_out_amount
                    
                    # Add realized gains
                    realized_gains += take_out_amount * current_mc
                    action = "take_profit"
                
                # Check for sell signal
                elif should_sell(performance_data):
                    sell_triggered = True
                    sell_hour = hour
                    
                    # Sell remaining holdings
                    realized_gains += current_holdings * current_mc
                    current_holdings = 0
                    action = "sell"
                
                # Calculate current total value (realized + unrealized)
                unrealized_value = current_holdings * current_mc
                total_value = realized_gains + unrealized_value
                
                hourly_performance.append({
                    'hour': hour,
                    'market_cap': current_mc,
                    'holdings': current_holdings,
                    'realized_gains': realized_gains,
                    'unrealized_value': unrealized_value,
                    'total_value': total_value,
                    'action': action
                })
            
            # Final performance calculation
            initial_value = entry_mc
            
            # If we never sold completely, calculate final value at end of trajectory
            if current_holdings > 0:
                final_value = realized_gains + (current_holdings * token['trajectory'][-1]['market_cap'])
            else:
                final_value = realized_gains
            
            # Calculate performance metrics
            strategy_performance_pct = ((final_value / initial_value) - 1) * 100
            max_possible_pct = ((token['peak_mc'] / entry_mc) - 1) * 100
            efficiency = (strategy_performance_pct / max_possible_pct * 100) if max_possible_pct > 0 else 0
            
            result = {
                'token_id': token['id'],
                'name': token['name'],
                'symbol': token['symbol'],
                'initial_mc': entry_mc,
                'peak_mc': token['peak_mc'],
                'peak_hour': token['peak_hour'],
                'take_profit_triggered': take_profit_triggered,
                'take_profit_hour': take_profit_hour,
                'sell_triggered': sell_triggered,
                'sell_hour': sell_hour,
                'strategy_performance': strategy_performance_pct,
                'max_possible_performance': max_possible_pct,
                'efficiency': efficiency,
                'final_value': final_value,
                'realized_gains': realized_gains,
                'hourly_performance': hourly_performance,
                'token_properties': {
                    'is_pump_fun': token['is_pump_fun'],
                    'is_dex_screener_paid': token['is_dex_screener_paid'],
                    'social_score': token['social_score'],
                    'vol_ratio': token['vol_ratio'],
                    'risk_level': token['risk_level']
                }
            }
            
            strategy_results.append(result)
        
        self.strategy_results = strategy_results
        logger.info(f"Completed strategy testing on {len(strategy_results)} tokens")
        
        # Calculate overall metrics
        self.calculate_performance_metrics()
        
        return strategy_results
    
    def calculate_performance_metrics(self):
        """Calculate overall performance metrics for the strategy"""
        if not self.strategy_results:
            logger.warning("No strategy results available for metrics calculation")
            return {}
        
        # Gather metrics
        performances = [result['strategy_performance'] for result in self.strategy_results]
        max_performances = [result['max_possible_performance'] for result in self.strategy_results]
        efficiencies = [result['efficiency'] for result in self.strategy_results]
        
        take_profit_counts = sum(1 for result in self.strategy_results if result['take_profit_triggered'])
        sell_counts = sum(1 for result in self.strategy_results if result['sell_triggered'])
        
        # Profitable trades
        profitable_trades = sum(1 for perf in performances if perf > 0)
        profit_rate = profitable_trades / len(performances) * 100
        
        # Big wins (>100% gains)
        big_wins = sum(1 for perf in performances if perf > 100)
        big_win_rate = big_wins / len(performances) * 100
        
        # Calculate metrics
        metrics = {
            'avg_performance': sum(performances) / len(performances),
            'median_performance': sorted(performances)[len(performances) // 2],
            'max_performance': max(performances),
            'min_performance': min(performances),
            'avg_max_possible': sum(max_performances) / len(max_performances),
            'avg_efficiency': sum(efficiencies) / len(efficiencies),
            'take_profit_rate': take_profit_counts / len(self.strategy_results) * 100,
            'sell_rate': sell_counts / len(self.strategy_results) * 100,
            'profit_rate': profit_rate,
            'big_win_rate': big_win_rate,
            'total_tokens': len(self.strategy_results)
        }
        
        self.performance_metrics = metrics
        
        # Print summary
        logger.info(f"Strategy Performance Summary:")
        logger.info(f"  Avg Performance: {metrics['avg_performance']:.2f}%")
        logger.info(f"  Median Performance: {metrics['median_performance']:.2f}%")
        logger.info(f"  Profit Rate: {metrics['profit_rate']:.1f}% of trades")
        logger.info(f"  Avg Efficiency: {metrics['avg_efficiency']:.1f}% of maximum possible gains")
        logger.info(f"  Take Profit Triggered: {metrics['take_profit_rate']:.1f}% of tokens")
        logger.info(f"  Sell Signal Triggered: {metrics['sell_rate']:.1f}% of tokens")
        logger.info(f"  Big Wins (>100% gain): {metrics['big_win_rate']:.1f}% of trades")
        
        return metrics
    
    def visualize_results(self):
        """Create visualizations of strategy performance"""
        if not self.strategy_results or not self.performance_metrics:
            logger.warning("No results available for visualization")
            return
        
        # 1. Performance distribution
        plt.figure(figsize=(10, 6))
        performances = [result['strategy_performance'] for result in self.strategy_results]
        plt.hist(performances, bins=20, alpha=0.7, color='blue')
        plt.axvline(x=0, color='red', linestyle='--')
        plt.axvline(x=100, color='green', linestyle='--', label='2x (100% gain)')
        plt.axvline(x=self.performance_metrics['avg_performance'], color='black', 
                   linestyle='-', label=f"Avg: {self.performance_metrics['avg_performance']:.1f}%")
        plt.xlabel('Strategy Performance (%)')
        plt.ylabel('Number of Tokens')
        plt.title('Trading Strategy Performance Distribution')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.savefig('strategy_test_results/performance_distribution.png')
        plt.close()
        
        # 2. Efficiency distribution
        plt.figure(figsize=(10, 6))
        efficiencies = [result['efficiency'] for result in self.strategy_results]
        plt.hist(efficiencies, bins=20, alpha=0.7, color='green')
        plt.axvline(x=self.performance_metrics['avg_efficiency'], color='black', 
                   linestyle='-', label=f"Avg: {self.performance_metrics['avg_efficiency']:.1f}%")
        plt.xlabel('Strategy Efficiency (%)')
        plt.ylabel('Number of Tokens')
        plt.title('Trading Strategy Efficiency Distribution\n(% of Maximum Possible Gains Captured)')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.savefig('strategy_test_results/efficiency_distribution.png')
        plt.close()
        
        # 3. Performance by risk level
        # Group by risk level
        risk_performance = {}
        for result in self.strategy_results:
            risk_level = result['token_properties']['risk_level']
            if risk_level not in risk_performance:
                risk_performance[risk_level] = []
            risk_performance[risk_level].append(result['strategy_performance'])
        
        # Calculate averages by risk level
        risk_levels = sorted(risk_performance.keys())
        avg_performances = [sum(risk_performance[risk]) / len(risk_performance[risk]) 
                           if risk_performance[risk] else 0 
                           for risk in risk_levels]
        
        plt.figure(figsize=(10, 6))
        plt.bar(risk_levels, avg_performances, alpha=0.7)
        plt.xlabel('Risk Level')
        plt.ylabel('Average Performance (%)')
        plt.title('Strategy Performance by Risk Level')
        plt.xticks(risk_levels)
        plt.grid(True, alpha=0.3)
        plt.savefig('strategy_test_results/performance_by_risk.png')
        plt.close()
        
        # 4. Strategy decisions timeline (for a few example tokens)
        # Choose 3 representative tokens (good, average, poor performance)
        performances = [(i, result['strategy_performance']) 
                        for i, result in enumerate(self.strategy_results)]
        performances.sort(key=lambda x: x[1])
        
        if len(performances) >= 3:
            # Choose poor, median, and good performing tokens
            indices_to_plot = [
                performances[0][0],  # Poor
                performances[len(performances)//2][0],  # Median
                performances[-1][0]  # Best
            ]
            
            for idx in indices_to_plot:
                result = self.strategy_results[idx]
                token_name = result['name']
                
                # Get hourly data
                hours = [point['hour'] for point in result['hourly_performance']]
                mc_values = [point['market_cap'] for point in result['hourly_performance']]
                total_values = [point['total_value'] for point in result['hourly_performance']]
                
                # Normalize to percentages for easier comparison
                mc_pct = [(mc / result['initial_mc'] - 1) * 100 for mc in mc_values]
                value_pct = [(value / result['initial_mc'] - 1) * 100 for value in total_values]
                
                # Find take profit and sell points
                take_profit_point = None
                sell_point = None
                
                if result['take_profit_triggered']:
                    take_profit_hour = result['take_profit_hour']
                    take_profit_index = next((i for i, point in enumerate(result['hourly_performance']) 
                                             if point['hour'] == take_profit_hour), None)
                    if take_profit_index is not None:
                        take_profit_point = (take_profit_hour, mc_pct[take_profit_index])
                
                if result['sell_triggered']:
                    sell_hour = result['sell_hour']
                    sell_index = next((i for i, point in enumerate(result['hourly_performance']) 
                                      if point['hour'] == sell_hour), None)
                    if sell_index is not None:
                        sell_point = (sell_hour, mc_pct[sell_index])
                
                # Plot
                plt.figure(figsize=(12, 6))
                plt.plot(hours, mc_pct, label='Token Price (%)', color='blue')
                plt.plot(hours, value_pct, label='Strategy Value (%)', color='green', linestyle='--')
                
                if take_profit_point:
                    plt.scatter(take_profit_point[0], take_profit_point[1], color='orange', s=100, 
                               marker='^', label='Take Profit')
                
                if sell_point:
                    plt.scatter(sell_point[0], sell_point[1], color='red', s=100, 
                               marker='v', label='Sell Signal')
                
                # Plot peak point
                peak_hour = result['peak_hour']
                peak_index = next((i for i, point in enumerate(result['hourly_performance']) 
                                  if point['hour'] == peak_hour), None)
                if peak_index is not None:
                    plt.scatter(peak_hour, mc_pct[peak_index], color='purple', s=100, 
                               marker='*', label='Price Peak')
                
                plt.xlabel('Hours from Initial Signal')
                plt.ylabel('Performance (%)')
                plt.title(f'Strategy Timeline for {token_name} (Performance: {result["strategy_performance"]:.1f}%)')
                plt.legend()
                plt.grid(True, alpha=0.3)
                plt.savefig(f'strategy_test_results/timeline_{token_name}.png')
                plt.close()
        
        logger.info("Created visualizations in strategy_test_results directory")
    
    def generate_report(self):
        """Generate a comprehensive report of the strategy test results"""
        if not self.strategy_results or not self.performance_metrics:
            logger.warning("No results available for report generation")
            return
        
        # Create report markdown file
        report = "# Trading Strategy Test Results\n"
        report += f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        
        # Performance summary
        report += "## Strategy Performance Summary\n\n"
        report += f"- **Average Performance**: {self.performance_metrics['avg_performance']:.2f}%\n"
        report += f"- **Median Performance**: {self.performance_metrics['median_performance']:.2f}%\n"
        report += f"- **Profit Rate**: {self.performance_metrics['profit_rate']:.1f}% of trades\n"
        report += f"- **Efficiency**: {self.performance_metrics['avg_efficiency']:.1f}% of maximum possible gains\n"
        report += f"- **Take Profit Rate**: {self.performance_metrics['take_profit_rate']:.1f}% triggered\n"
        report += f"- **Sell Signal Rate**: {self.performance_metrics['sell_rate']:.1f}% triggered\n"
        report += f"- **Big Win Rate (>100% gain)**: {self.performance_metrics['big_win_rate']:.1f}% of trades\n\n"
        
        # Performance range
        report += "## Performance Range\n\n"
        report += f"- **Minimum Performance**: {self.performance_metrics['min_performance']:.2f}%\n"
        report += f"- **Maximum Performance**: {self.performance_metrics['max_performance']:.2f}%\n"
        report += f"- **Average Maximum Possible**: {self.performance_metrics['avg_max_possible']:.2f}%\n\n"
        
        # Top 5 performing tokens
        performances = [(result['name'], result['symbol'], result['strategy_performance'], 
                        result['max_possible_performance'], result['efficiency']) 
                       for result in self.strategy_results]
        performances.sort(key=lambda x: x[2], reverse=True)
        
        report += "## Top Performing Tokens\n\n"
        report += "| Token | Symbol | Performance | Max Possible | Efficiency |\n"
        report += "| ----- | ------ | ----------- | ------------ | ---------- |\n"
        for name, symbol, perf, max_perf, eff in performances[:5]:
            report += f"| {name} | {symbol} | {perf:.2f}% | {max_perf:.2f}% | {eff:.1f}% |\n"
        report += "\n"
        
        # Bottom 5 performing tokens
        report += "## Worst Performing Tokens\n\n"
        report += "| Token | Symbol | Performance | Max Possible | Efficiency |\n"
        report += "| ----- | ------ | ----------- | ------------ | ---------- |\n"
        for name, symbol, perf, max_perf, eff in performances[-5:]:
            report += f"| {name} | {symbol} | {perf:.2f}% | {max_perf:.2f}% | {eff:.1f}% |\n"
        report += "\n"
        
        # Performance by risk level
        # Group by risk level
        risk_performance = {}
        for result in self.strategy_results:
            risk_level = result['token_properties']['risk_level']
            if risk_level not in risk_performance:
                risk_performance[risk_level] = []
            risk_performance[risk_level].append(result['strategy_performance'])
        
        report += "## Performance by Risk Level\n\n"
        report += "| Risk Level | Avg Performance | Trades | Profit Rate |\n"
        report += "| ---------- | --------------- | ------ | ----------- |\n"
        for risk in sorted(risk_performance.keys()):
            avg_perf = sum(risk_performance[risk]) / len(risk_performance[risk]) if risk_performance[risk] else 0
            count = len(risk_performance[risk])
            profit_rate = sum(1 for p in risk_performance[risk] if p > 0) / count * 100 if count > 0 else 0
            report += f"| {risk} | {avg_perf:.2f}% | {count} | {profit_rate:.1f}% |\n"
        report += "\n"
        
        # Add links to visualizations
        report += "## Visualizations\n\n"
        report += "The following visualizations are available in the strategy_test_results directory:\n\n"
        report += "1. performance_distribution.png - Distribution of strategy performance\n"
        report += "2. efficiency_distribution.png - How efficiently the strategy captured potential gains\n"
        report += "3. performance_by_risk.png - Performance breakdown by risk level\n"
        report += "4. timeline_*.png - Detailed strategy timelines for example tokens\n\n"
        
        # Save the report
        with open("strategy_test_results/strategy_test_report.md", "w") as f:
            f.write(report)
        
        logger.info("Generated strategy test report: strategy_test_results/strategy_test_report.md")
        
        # Also save detailed results as JSON for further analysis
        try:
            # Simplify results to make them serializable
            simplified_results = []
            for result in self.strategy_results:
                # Remove the hourly detail to keep file size reasonable
                result_copy = result.copy()
                result_copy['hourly_performance'] = f"{len(result['hourly_performance'])} hourly data points (omitted for brevity)"
                simplified_results.append(result_copy)
                
            with open("strategy_test_results/detailed_results.json", "w") as f:
                json.dump({
                    'metrics': self.performance_metrics,
                    'results': simplified_results
                }, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving detailed results: {e}")
    
    def run_full_test(self, num_tokens=100):
        """Run the full testing pipeline"""
        logger.info(f"Starting full trading strategy test with {num_tokens} tokens")
        
        # Step 1: Generate test tokens
        self.generate_test_tokens(num_tokens)
        
        # Step 2: Test strategy
        self.test_strategy()
        
        # Step 3: Visualize results
        self.visualize_results()
        
        # Step 4: Generate report
        self.generate_report()
        
        logger.info("Full strategy test completed")
        return self.performance_metrics

if __name__ == "__main__":
    print("==== MEMECOIN TRADING STRATEGY TESTER ====")
    tester = TradingStrategyTester()
    metrics = tester.run_full_test(200)  # Test with 200 tokens
    
    print("\nTest complete! Results saved to the strategy_test_results directory.")
    print("Key files:")
    print("  - strategy_test_report.md - Full test report")
    print("  - Various visualization PNG files of strategy performance")
    
    # Print summary
    print("\nStrategy Performance Summary:")
    print(f"  Average Performance: {metrics['avg_performance']:.2f}%")
    print(f"  Median Performance: {metrics['median_performance']:.2f}%")
    print(f"  Profit Rate: {metrics['profit_rate']:.1f}%")
    print(f"  Efficiency: {metrics['avg_efficiency']:.1f}% of maximum possible gains")
    print(f"  Big Win Rate (>100% gain): {metrics['big_win_rate']:.1f}%")
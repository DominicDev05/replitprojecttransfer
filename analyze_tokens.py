"""
Simplified Token Analysis Script

This script analyzes token performance to identify patterns in successful vs. unsuccessful memecoin tokens
"""

import os
import json
import random
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.model_selection import train_test_split

# Create output directory
os.makedirs("analysis_results", exist_ok=True)

# Parameters for token simulation
NUM_TOKENS = 500  # Number of tokens to simulate
SUCCESS_THRESHOLD = 100  # 100% gain (2x) to be considered successful

class TokenAnalyzer:
    def __init__(self):
        self.tokens = []
        self.patterns = {}
        self.recommendations = []
        self.feature_importance = []
        self.performance_metrics = {}
    
    def generate_tokens(self):
        """Generate simulated token data"""
        print("Generating simulated token data...")
        tokens = []
        
        # Token name components
        prefixes = ["MEGA", "SUPER", "BABY", "KING", "DOGE", "SHIB", "FLOKI", "PEPE", "WOJAK", "APE"]
        animals = ["DOG", "CAT", "PANDA", "FROG", "APE", "BULL", "BEAR", "WHALE", "SHARK", "FOX"]
        suffixes = ["INU", "MOON", "ROCKET", "ELON", "COIN", "PUMP", "SAFE", "MONEY", "LAMBO", "RICH"]
        
        for i in range(NUM_TOKENS):
            # Randomize if this will be a successful token
            is_successful = random.random() > 0.6  # 40% success rate
            
            # Generate token details
            token_name = f"{random.choice(prefixes)} {random.choice(animals)}"
            if random.random() > 0.7:
                token_name += f" {random.choice(suffixes)}"
            
            symbol = ''.join([word[0] for word in token_name.split()])
            
            # Market cap (successful tokens tend to have slightly higher initial caps)
            if is_successful:
                market_cap = random.uniform(50000, 1500000)
            else:
                market_cap = random.uniform(15000, 1000000)
            
            # Generate age (newer tokens are more common in signals)
            days_old = random.choices(
                [0, 1, 2, 3, 7, 14, 30],
                weights=[30, 25, 20, 15, 5, 3, 2],
                k=1
            )[0]
            
            # Token verification factors
            is_pump_fun = random.random() < (0.6 if is_successful else 0.3)
            is_dex_screener_paid = random.random() < (0.7 if is_successful else 0.4)
            
            # Trading volume (higher for successful tokens)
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
            
            # Risk level calculation (1-5)
            risk_factors = 0
            if market_cap < 50000:  # Low MC
                risk_factors += 1
            if social_score < 40:  # Low social score
                risk_factors += 1
            if not is_pump_fun:  # Not verified
                risk_factors += 1
            if not is_dex_screener_paid:  # Not paid for dexscreener
                risk_factors += 1
            
            base_risk = 2  # Base risk level
            risk_level = min(5, max(1, base_risk + risk_factors - (1 if is_successful else 0)))
            
            # Performance simulation
            if is_successful:
                # Most successful tokens with 2-15x gains
                max_multiplier = random.uniform(2, 15)
            else:
                # Unsuccessful tokens with 0.2-1.8x
                max_multiplier = random.uniform(0.2, 1.8)
            
            max_performance = (max_multiplier - 1) * 100  # Convert to percentage
            
            # Create token record
            token = {
                'id': i + 1,
                'name': token_name,
                'symbol': symbol,
                'initial_mc': market_cap,
                'days_old': days_old,
                'is_pump_fun': is_pump_fun,
                'is_dex_screener_paid': is_dex_screener_paid,
                'vol_5min': vol_5min,
                'vol_ratio': vol_ratio,
                'social_score': social_score,
                'risk_level': risk_level,
                'max_performance': max_performance,
                'is_successful': is_successful  # True if performance >= SUCCESS_THRESHOLD
            }
            
            tokens.append(token)
        
        self.tokens = tokens
        print(f"Generated {len(tokens)} simulated tokens")
        return tokens
    
    def analyze_patterns(self):
        """Analyze patterns in token performance"""
        print("Analyzing token performance patterns...")
        if not self.tokens:
            self.generate_tokens()
        
        # Convert to DataFrame for easier analysis
        data = pd.DataFrame(self.tokens)
        
        # Calculate success rate
        success_rate = data['is_successful'].mean() * 100
        print(f"Overall token success rate: {success_rate:.1f}%")
        
        # Pattern analysis
        patterns = {}
        
        # 1. Market Cap influence
        mc_bins = [0, 50000, 100000, 500000, 1000000, float('inf')]
        mc_labels = ['<50K', '50K-100K', '100K-500K', '500K-1M', '>1M']
        data['mc_bin'] = pd.cut(data['initial_mc'], bins=mc_bins, labels=mc_labels)
        mc_success = data.groupby('mc_bin')['is_successful'].mean() * 100
        patterns['market_cap_influence'] = mc_success.to_dict()
        
        print("Success rate by market cap:")
        for mc_range, rate in patterns['market_cap_influence'].items():
            print(f"  {mc_range}: {rate:.1f}%")
        
        # 2. Pump.fun verification influence
        pump_fun_success = data.groupby('is_pump_fun')['is_successful'].mean() * 100
        patterns['pump_fun_influence'] = {
            'verified': pump_fun_success.get(True, 0),
            'not_verified': pump_fun_success.get(False, 0)
        }
        
        print("Success rate by pump.fun verification:")
        print(f"  Verified: {patterns['pump_fun_influence']['verified']:.1f}%")
        print(f"  Not verified: {patterns['pump_fun_influence']['not_verified']:.1f}%")
        
        # 3. DEX Screener paid influence
        dex_screener_success = data.groupby('is_dex_screener_paid')['is_successful'].mean() * 100
        patterns['dex_screener_influence'] = {
            'paid': dex_screener_success.get(True, 0),
            'not_paid': dex_screener_success.get(False, 0)
        }
        
        print("Success rate by DEX Screener paid:")
        print(f"  Paid: {patterns['dex_screener_influence']['paid']:.1f}%")
        print(f"  Not paid: {patterns['dex_screener_influence']['not_paid']:.1f}%")
        
        # 4. Social score influence
        social_bins = [0, 30, 50, 70, 90, 100]
        social_labels = ['Very Low', 'Low', 'Medium', 'High', 'Very High']
        data['social_bin'] = pd.cut(data['social_score'], bins=social_bins, labels=social_labels)
        social_success = data.groupby('social_bin')['is_successful'].mean() * 100
        patterns['social_score_influence'] = social_success.to_dict()
        
        print("Success rate by social score:")
        for social_range, rate in patterns['social_score_influence'].items():
            print(f"  {social_range}: {rate:.1f}%")
        
        # 5. Volume influence
        vol_bins = [0, 0.01, 0.05, 0.1, float('inf')]
        vol_labels = ['<1%', '1-5%', '5-10%', '>10%']
        data['vol_bin'] = pd.cut(data['vol_ratio'], bins=vol_bins, labels=vol_labels)
        vol_success = data.groupby('vol_bin')['is_successful'].mean() * 100
        patterns['volume_influence'] = vol_success.to_dict()
        
        print("Success rate by volume/market cap ratio:")
        for vol_range, rate in patterns['volume_influence'].items():
            print(f"  {vol_range}: {rate:.1f}%")
        
        # 6. Risk level influence
        risk_success = data.groupby('risk_level')['is_successful'].mean() * 100
        patterns['risk_level_influence'] = risk_success.to_dict()
        
        print("Success rate by risk level:")
        for risk_level, rate in patterns['risk_level_influence'].items():
            print(f"  Risk level {risk_level}: {rate:.1f}%")
        
        # Calculate feature importance using Random Forest
        features = ['initial_mc', 'days_old', 'is_pump_fun', 'is_dex_screener_paid', 
                   'vol_ratio', 'social_score', 'risk_level']
        
        X = data[features].copy()
        # Convert boolean features to int
        X['is_pump_fun'] = X['is_pump_fun'].astype(int)
        X['is_dex_screener_paid'] = X['is_dex_screener_paid'].astype(int)
        y = data['is_successful']
        
        # Train a model to get feature importance
        rf = RandomForestClassifier(n_estimators=100, random_state=42)
        rf.fit(X, y)
        
        # Get feature importance
        feature_imp = pd.DataFrame({
            'feature': features,
            'importance': rf.feature_importances_
        }).sort_values('importance', ascending=False)
        
        self.feature_importance = feature_imp.to_dict('records')
        self.patterns = patterns
        
        print("\nFeature importance for predicting success:")
        for idx, row in feature_imp.iterrows():
            print(f"  {row['feature']}: {row['importance']:.4f}")
        
        # Generate visualizations
        self.create_visualizations(data)
        
        return patterns
    
    def optimize_take_profit_parameters(self):
        """Optimize take profit parameters for maximum returns"""
        print("\nOptimizing take profit parameters...")
        
        if not self.tokens:
            self.generate_tokens()
        
        data = pd.DataFrame(self.tokens)
        
        # Define test thresholds
        take_profit_thresholds = [20, 30, 40, 50, 60, 70, 80, 90, 100]
        results = []
        
        for threshold in take_profit_thresholds:
            # Simulate taking profit at this threshold
            total_return = 0
            successful_exits = 0
            
            for _, token in data.iterrows():
                # Skip tokens that never reached the threshold
                if token['max_performance'] < threshold:
                    continue
                
                # Count this as a successful exit
                successful_exits += 1
                
                # Add to return (assume we take out 30% at this threshold)
                take_out_percent = 30
                remaining_percent = 100 - take_out_percent
                
                # Calculate return: 
                # 30% at threshold, remaining at max_performance
                profit_at_threshold = (threshold / 100) * take_out_percent
                profit_at_max = (token['max_performance'] / 100) * remaining_percent
                total_profit = profit_at_threshold + profit_at_max
                
                total_return += total_profit
            
            # Calculate average return across all tokens
            avg_return = total_return / len(data) if len(data) > 0 else 0
            exit_rate = successful_exits / len(data) if len(data) > 0 else 0
            
            results.append({
                'threshold': threshold,
                'avg_return': avg_return,
                'exit_rate': exit_rate,
                'successful_exits': successful_exits
            })
        
        # Find optimal threshold
        results_df = pd.DataFrame(results)
        optimal_idx = results_df['avg_return'].idxmax()
        optimal_threshold = results_df.loc[optimal_idx]['threshold']
        
        self.performance_metrics['take_profit_optimization'] = {
            'optimal_threshold': optimal_threshold,
            'thresholds_tested': results
        }
        
        print(f"Optimal take profit threshold: {optimal_threshold}%")
        print(f"Expected average return: {results_df.loc[optimal_idx]['avg_return']:.2f}%")
        print(f"Exit rate at this threshold: {results_df.loc[optimal_idx]['exit_rate']*100:.1f}%")
        
        # Create visualization
        plt.figure(figsize=(10, 6))
        plt.plot(results_df['threshold'], results_df['avg_return'], 'o-', label='Avg Return')
        plt.axvline(x=optimal_threshold, color='red', linestyle='--', label=f'Optimal: {optimal_threshold}%')
        plt.xlabel('Take Profit Threshold (%)')
        plt.ylabel('Average Return (%)')
        plt.title('Take Profit Threshold Optimization')
        plt.grid(True, alpha=0.3)
        plt.legend()
        plt.savefig('analysis_results/take_profit_optimization.png')
        
        return optimal_threshold
    
    def optimize_sell_parameters(self):
        """Optimize sell signal parameters"""
        print("\nOptimizing sell signal parameters...")
        
        if not self.tokens:
            self.generate_tokens()
        
        data = pd.DataFrame(self.tokens)
        
        # Test different combinations of price_change_rate and volume_change thresholds
        price_change_rates = [-0.5, -1, -1.5, -2, -2.5, -3]
        volume_changes = [-10, -20, -30, -40, -50]
        
        results = []
        
        for price_rate in price_change_rates:
            for volume_change in volume_changes:
                # Simulate using these params as sell triggers
                avg_performance = 0
                sell_count = 0
                
                for _, token in data.iterrows():
                    # Simplified simulation - in reality would need price trajectory
                    # Here we just estimate when the sell would trigger based on the rate
                    
                    # If token has negative performance, assume we caught it at this % of the bottom
                    if token['max_performance'] < 0:
                        # More aggressive parameters (more negative) catch the drop earlier
                        # This is a simplified approximation
                        catch_factor = min(0.9, 0.5 - (price_rate/6) - (volume_change/100))
                        performance = token['max_performance'] * catch_factor
                    else:
                        # For positive performers, we want to sell near the top
                        # Estimated performance based on parameters
                        # Conservative (less negative) parameters sell later
                        sell_delay = ((-price_rate) + (-volume_change/10)) / 10
                        performance = token['max_performance'] * (1 - sell_delay)
                    
                    avg_performance += performance
                    sell_count += 1
                
                # Calculate average performance
                avg_performance = avg_performance / sell_count if sell_count > 0 else 0
                
                results.append({
                    'price_change_rate': price_rate,
                    'volume_change': volume_change,
                    'avg_performance': avg_performance,
                    'sell_count': sell_count
                })
        
        # Find optimal parameters
        results_df = pd.DataFrame(results)
        optimal_idx = results_df['avg_performance'].idxmax()
        optimal_params = results_df.loc[optimal_idx]
        
        self.performance_metrics['sell_optimization'] = {
            'optimal_price_change_rate': optimal_params['price_change_rate'],
            'optimal_volume_change': optimal_params['volume_change'],
            'avg_performance': optimal_params['avg_performance'],
            'all_results': results
        }
        
        print(f"Optimal sell parameters:")
        print(f"  Price change rate: {optimal_params['price_change_rate']}% per minute")
        print(f"  Volume change threshold: {optimal_params['volume_change']}%")
        print(f"  Expected average performance: {optimal_params['avg_performance']:.2f}%")
        
        # Create heatmap visualization
        plt.figure(figsize=(12, 8))
        pivot_table = results_df.pivot(index='price_change_rate', columns='volume_change', values='avg_performance')
        plt.imshow(pivot_table, cmap='viridis', interpolation='nearest')
        plt.colorbar(label='Average Performance (%)')
        plt.xticks(range(len(volume_changes)), volume_changes)
        plt.yticks(range(len(price_change_rates)), price_change_rates)
        plt.xlabel('Volume Change Threshold (%)')
        plt.ylabel('Price Change Rate (% per minute)')
        plt.title('Sell Parameter Optimization Heatmap')
        for i in range(len(price_change_rates)):
            for j in range(len(volume_changes)):
                plt.text(j, i, f"{pivot_table.iloc[i, j]:.1f}%", 
                         ha="center", va="center", color="white" if pivot_table.iloc[i, j] < 50 else "black")
        plt.savefig('analysis_results/sell_parameters_heatmap.png')
        
        return optimal_params['price_change_rate'], optimal_params['volume_change']
    
    def simulate_trading_strategy(self):
        """Simulate full trading strategy with optimized parameters"""
        print("\nSimulating complete trading strategy...")
        
        if not self.tokens:
            self.generate_tokens()
        
        data = pd.DataFrame(self.tokens)
        
        # Get optimized parameters if available
        take_profit_threshold = 50  # Default
        if 'take_profit_optimization' in self.performance_metrics:
            take_profit_threshold = self.performance_metrics['take_profit_optimization']['optimal_threshold']
        
        # Price drop and volume drop thresholds for sell signals
        price_change_rate = -2.0  # Default
        volume_change = -30  # Default
        if 'sell_optimization' in self.performance_metrics:
            price_change_rate = self.performance_metrics['sell_optimization']['optimal_price_change_rate']
            volume_change = self.performance_metrics['sell_optimization']['optimal_volume_change']
        
        # Simulation results
        simulation_results = []
        
        for _, token in data.iterrows():
            # Basic token info
            token_info = {
                'token_id': token['id'],
                'name': token['name'],
                'symbol': token['symbol'],
                'initial_mc': token['initial_mc'],
                'max_performance': token['max_performance']
            }
            
            # Determine if we would take this trade based on our filters
            # Minimum market cap filter
            if token['initial_mc'] < 15000:
                token_info['trade_taken'] = False
                token_info['reason'] = 'Market cap too low'
                simulation_results.append(token_info)
                continue
            
            # Add additional filters based on our pattern analysis
            # For example, if pump.fun verified tokens are much better
            pump_fun_boost = self.patterns['pump_fun_influence']['verified'] - self.patterns['pump_fun_influence']['not_verified']
            if pump_fun_boost > 30 and not token['is_pump_fun']:
                # Only take pump.fun tokens if the boost is significant
                token_info['trade_taken'] = False
                token_info['reason'] = 'Not pump.fun verified'
                simulation_results.append(token_info)
                continue
            
            # Social score filter - skip very low social scores
            if token['social_score'] < 30:
                token_info['trade_taken'] = False
                token_info['reason'] = 'Social score too low'
                simulation_results.append(token_info)
                continue
            
            # Trade taken
            token_info['trade_taken'] = True
            
            # Check if token would hit take profit threshold
            would_take_profit = token['max_performance'] >= take_profit_threshold
            token_info['would_take_profit'] = would_take_profit
            
            if would_take_profit:
                # Calculate performance with take profit strategy
                take_out_percent = 30  # Take out 30% at threshold
                remaining_percent = 100 - take_out_percent
                
                # Calculate return: 
                # 30% at threshold, remaining at max_performance
                profit_at_threshold = (take_profit_threshold / 100) * take_out_percent
                profit_at_max = (token['max_performance'] / 100) * remaining_percent
                total_profit = profit_at_threshold + profit_at_max
                
                token_info['strategy_performance'] = total_profit
            else:
                # No take profit, just the max performance
                token_info['strategy_performance'] = token['max_performance']
            
            simulation_results.append(token_info)
        
        # Calculate overall performance metrics
        sim_df = pd.DataFrame(simulation_results)
        trades_taken = sim_df[sim_df['trade_taken']].copy()
        
        if len(trades_taken) > 0:
            # Overall performance
            avg_performance = trades_taken['strategy_performance'].mean()
            median_performance = trades_taken['strategy_performance'].median()
            
            # Win rate (positive performance)
            win_rate = (trades_taken['strategy_performance'] > 0).mean() * 100
            
            # Big win rate (> 100% gain)
            big_win_rate = (trades_taken['strategy_performance'] > 100).mean() * 100
            
            # Take profit rate
            take_profit_rate = trades_taken['would_take_profit'].mean() * 100
            
            # Store metrics
            self.performance_metrics['strategy_simulation'] = {
                'avg_performance': avg_performance,
                'median_performance': median_performance,
                'win_rate': win_rate,
                'big_win_rate': big_win_rate,
                'take_profit_rate': take_profit_rate,
                'trades_taken': len(trades_taken),
                'trades_available': len(sim_df),
                'take_profit_threshold': take_profit_threshold,
                'price_change_rate': price_change_rate,
                'volume_change': volume_change
            }
            
            print(f"Trading strategy simulation results:")
            print(f"  Avg Performance: {avg_performance:.2f}%")
            print(f"  Median Performance: {median_performance:.2f}%")
            print(f"  Win Rate: {win_rate:.1f}%")
            print(f"  Big Win Rate (>100% gain): {big_win_rate:.1f}%")
            print(f"  Take Profit Rate: {take_profit_rate:.1f}%")
            print(f"  Trades Taken: {len(trades_taken)} of {len(sim_df)} available")
            
            # Create performance distribution visualization
            plt.figure(figsize=(10, 6))
            plt.hist(trades_taken['strategy_performance'], bins=20, alpha=0.7, color='blue')
            plt.axvline(x=0, color='red', linestyle='--')
            plt.axvline(x=100, color='green', linestyle='--', label='2x (100% gain)')
            plt.xlabel('Strategy Performance (%)')
            plt.ylabel('Number of Tokens')
            plt.title('Trading Strategy Performance Distribution')
            plt.legend()
            plt.grid(True, alpha=0.3)
            plt.savefig('analysis_results/strategy_performance_distribution.png')
        else:
            print("No trades taken in simulation")
        
        return self.performance_metrics['strategy_simulation'] if 'strategy_simulation' in self.performance_metrics else None
    
    def generate_recommendations(self):
        """Generate recommendations based on analysis"""
        print("\nGenerating recommendations...")
        
        recommendations = []
        
        # Patterns based recommendations
        if self.patterns:
            patterns = self.patterns
            
            # Market cap recommendations
            if 'market_cap_influence' in patterns:
                mc_data = patterns['market_cap_influence']
                best_mc_bin = max(mc_data.items(), key=lambda x: x[1])[0]
                recommendations.append({
                    'category': 'Market Cap',
                    'recommendation': f"Focus on tokens with market cap in the {best_mc_bin} range for best success rate",
                    'success_rate': mc_data[best_mc_bin]
                })
            
            # Pump.fun recommendations
            if 'pump_fun_influence' in patterns:
                pump_data = patterns['pump_fun_influence']
                pump_diff = pump_data['verified'] - pump_data['not_verified']
                if pump_diff > 10:
                    recommendations.append({
                        'category': 'Token Verification',
                        'recommendation': "Prioritize pump.fun verified tokens",
                        'success_rate_diff': f"+{pump_diff:.1f}%"
                    })
            
            # Social score recommendations
            if 'social_score_influence' in patterns:
                social_data = patterns['social_score_influence']
                if isinstance(social_data, dict) and len(social_data) > 0:
                    best_social = max(social_data.items(), key=lambda x: x[1])[0]
                    recommendations.append({
                        'category': 'Social Score',
                        'recommendation': f"Target tokens with {best_social} social scores",
                        'success_rate': social_data[best_social]
                    })
        
        # Take profit recommendations
        if 'take_profit_optimization' in self.performance_metrics:
            tp_data = self.performance_metrics['take_profit_optimization']
            recommendations.append({
                'category': 'Take Profit Strategy',
                'recommendation': f"Set take profit threshold at {tp_data['optimal_threshold']}%",
                'expected_return': f"Optimizes average return across tokens"
            })
        
        # Sell signal recommendations
        if 'sell_optimization' in self.performance_metrics:
            sell_data = self.performance_metrics['sell_optimization']
            recommendations.append({
                'category': 'Sell Signal Tuning',
                'recommendation': f"Trigger sell when price drops at rate of {sell_data['optimal_price_change_rate']}% per minute with volume down {sell_data['optimal_volume_change']}%",
                'expected_performance': f"{sell_data['avg_performance']:.2f}% average"
            })
        
        # Feature importance recommendations
        if self.feature_importance:
            if len(self.feature_importance) > 0:
                top_feature = self.feature_importance[0]
                recommendations.append({
                    'category': 'Key Success Indicator',
                    'recommendation': f"Pay closest attention to {top_feature['feature']} when evaluating tokens",
                    'importance': f"{top_feature['importance']:.4f} relative importance"
                })
        
        # Strategy simulation recommendations
        if 'strategy_simulation' in self.performance_metrics:
            sim_data = self.performance_metrics['strategy_simulation']
            recommendations.append({
                'category': 'Overall Strategy',
                'recommendation': f"With optimized parameters, expect {sim_data['win_rate']:.1f}% win rate and {sim_data['avg_performance']:.2f}% average return",
                'details': f"Take profit at {sim_data['take_profit_threshold']}%, {sim_data['big_win_rate']:.1f}% chance of >100% gains"
            })
        
        self.recommendations = recommendations
        
        print("Key recommendations:")
        for rec in recommendations:
            print(f"  [{rec['category']}] {rec['recommendation']}")
        
        # Generate final report
        self.generate_report()
        
        return recommendations
    
    def create_visualizations(self, data):
        """Create visualizations of the token data"""
        print("\nCreating visualizations...")
        
        # 1. Performance distribution
        plt.figure(figsize=(10, 6))
        plt.hist(data['max_performance'], bins=20, alpha=0.7, color='blue')
        plt.axvline(x=0, color='red', linestyle='--')
        plt.axvline(x=100, color='green', linestyle='--', label='2x (100% gain)')
        plt.xlabel('Maximum Performance (%)')
        plt.ylabel('Number of Tokens')
        plt.title('Token Performance Distribution')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.savefig('analysis_results/performance_distribution.png')
        plt.close()
        
        # 2. Success factors bar chart
        if self.feature_importance:
            # Sort by importance
            feature_imp = pd.DataFrame(self.feature_importance)
            
            # Create bar chart
            plt.figure(figsize=(10, 6))
            plt.bar(feature_imp['feature'], feature_imp['importance'], align='center', alpha=0.7)
            plt.xticks(rotation=45, ha='right')
            plt.xlabel('Features')
            plt.ylabel('Importance')
            plt.title('Feature Importance for Token Success')
            plt.tight_layout()
            plt.grid(True, alpha=0.3)
            plt.savefig('analysis_results/feature_importance.png')
            plt.close()
        
        # 3. Social score vs Performance
        plt.figure(figsize=(10, 6))
        plt.scatter(data['social_score'], data['max_performance'], alpha=0.6)
        plt.xlabel('Social Score')
        plt.ylabel('Maximum Performance (%)')
        plt.title('Relationship Between Social Score and Performance')
        plt.grid(True, alpha=0.3)
        # Add trend line
        z = np.polyfit(data['social_score'], data['max_performance'], 1)
        p = np.poly1d(z)
        plt.plot(data['social_score'], p(data['social_score']), "r--", alpha=0.8)
        plt.savefig('analysis_results/social_score_vs_performance.png')
        plt.close()
        
        # 4. Market cap vs Performance
        plt.figure(figsize=(10, 6))
        plt.scatter(data['initial_mc'], data['max_performance'], alpha=0.6)
        plt.xlabel('Initial Market Cap ($)')
        plt.ylabel('Maximum Performance (%)')
        plt.title('Relationship Between Initial Market Cap and Performance')
        plt.grid(True, alpha=0.3)
        plt.xscale('log')  # Log scale for market cap
        plt.savefig('analysis_results/market_cap_vs_performance.png')
        plt.close()
        
        # 5. Risk level vs Performance
        plt.figure(figsize=(10, 6))
        risk_perf = data.groupby('risk_level')['max_performance'].mean()
        risk_levels = risk_perf.index
        performances = risk_perf.values
        
        plt.bar(risk_levels, performances, alpha=0.7)
        plt.xlabel('Risk Level')
        plt.ylabel('Average Performance (%)')
        plt.title('Average Performance by Risk Level')
        plt.xticks(risk_levels)
        plt.grid(True, alpha=0.3)
        plt.savefig('analysis_results/risk_vs_performance.png')
        plt.close()
        
        print("Visualizations saved to analysis_results directory")
    
    def generate_report(self):
        """Generate a comprehensive analysis report"""
        # Create report markdown file
        report = "# Memecoin Performance Analysis Report\n"
        report += f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        
        # Add recommendations
        report += "## Key Recommendations\n\n"
        for rec in self.recommendations:
            report += f"### {rec['category']}\n"
            report += f"**Recommendation:** {rec['recommendation']}\n"
            
            # Add additional details
            for key, value in rec.items():
                if key not in ['category', 'recommendation']:
                    report += f"- {key}: {value}\n"
            report += "\n"
        
        # Add pattern analysis
        if self.patterns:
            report += "## Pattern Analysis\n\n"
            patterns = self.patterns
            
            # Market cap influence
            if 'market_cap_influence' in patterns:
                report += "### Market Cap Influence\n"
                report += "Success rate by market cap range:\n\n"
                for mc_range, success_rate in patterns['market_cap_influence'].items():
                    report += f"- {mc_range}: {success_rate:.1f}%\n"
                report += "\n"
            
            # Pump.fun verification influence
            if 'pump_fun_influence' in patterns:
                report += "### Pump.fun Verification Influence\n"
                report += f"- Verified tokens: {patterns['pump_fun_influence']['verified']:.1f}% success rate\n"
                report += f"- Non-verified tokens: {patterns['pump_fun_influence']['not_verified']:.1f}% success rate\n\n"
            
            # DEX Screener paid influence
            if 'dex_screener_influence' in patterns:
                report += "### DEX Screener Paid Influence\n"
                report += f"- Paid tokens: {patterns['dex_screener_influence']['paid']:.1f}% success rate\n"
                report += f"- Non-paid tokens: {patterns['dex_screener_influence']['not_paid']:.1f}% success rate\n\n"
            
            # Social score influence
            if 'social_score_influence' in patterns:
                report += "### Social Score Influence\n"
                report += "Success rate by social score range:\n\n"
                for score_range, success_rate in patterns['social_score_influence'].items():
                    report += f"- {score_range}: {success_rate:.1f}%\n"
                report += "\n"
            
            # Volume influence
            if 'volume_influence' in patterns:
                report += "### Volume Influence\n"
                report += "Success rate by volume/market cap ratio:\n\n"
                for vol_range, success_rate in patterns['volume_influence'].items():
                    report += f"- {vol_range}: {success_rate:.1f}%\n"
                report += "\n"
            
            # Risk level influence
            if 'risk_level_influence' in patterns:
                report += "### Risk Level Influence\n"
                report += "Success rate by risk level:\n\n"
                for risk_level, success_rate in patterns['risk_level_influence'].items():
                    report += f"- Risk level {risk_level}: {success_rate:.1f}%\n"
                report += "\n"
        
        # Add optimization results
        if 'take_profit_optimization' in self.performance_metrics:
            report += "## Take Profit Optimization\n\n"
            tp_data = self.performance_metrics['take_profit_optimization']
            report += f"**Optimal take profit threshold: {tp_data['optimal_threshold']}%**\n\n"
            report += "Results by threshold:\n\n"
            report += "| Threshold | Avg Return | Exit Rate | Successful Exits |\n"
            report += "| --------- | ---------- | --------- | ---------------- |\n"
            for result in tp_data['thresholds_tested']:
                report += f"| {result['threshold']}% | {result['avg_return']:.2f}% | {result['exit_rate']*100:.1f}% | {result['successful_exits']} |\n"
            report += "\n"
        
        if 'sell_optimization' in self.performance_metrics:
            report += "## Sell Signal Optimization\n\n"
            sell_data = self.performance_metrics['sell_optimization']
            report += f"**Optimal price change rate: {sell_data['optimal_price_change_rate']}% per minute**\n"
            report += f"**Optimal volume change threshold: {sell_data['optimal_volume_change']}%**\n"
            report += f"**Expected average performance: {sell_data['avg_performance']:.2f}%**\n\n"
        
        # Add strategy simulation results
        if 'strategy_simulation' in self.performance_metrics:
            report += "## Trading Strategy Simulation\n\n"
            sim_data = self.performance_metrics['strategy_simulation']
            report += f"**Average performance: {sim_data['avg_performance']:.2f}%**\n"
            report += f"**Median performance: {sim_data['median_performance']:.2f}%**\n"
            report += f"**Win rate: {sim_data['win_rate']:.1f}%**\n"
            report += f"**Big win rate (>100% gain): {sim_data['big_win_rate']:.1f}%**\n"
            report += f"**Take profit rate: {sim_data['take_profit_rate']:.1f}%**\n"
            report += f"**Trades taken: {sim_data['trades_taken']} of {sim_data['trades_available']} available**\n\n"
            report += f"**Strategy parameters:**\n"
            report += f"- Take profit threshold: {sim_data['take_profit_threshold']}%\n"
            report += f"- Price change rate for sell signals: {sim_data['price_change_rate']}% per minute\n"
            report += f"- Volume change threshold for sell signals: {sim_data['volume_change']}%\n\n"
        
        # Add feature importance
        if self.feature_importance:
            report += "## Feature Importance\n\n"
            report += "Relative importance of features for token success:\n\n"
            for feature in self.feature_importance:
                report += f"- {feature['feature']}: {feature['importance']:.4f}\n"
            report += "\n"
        
        # Add links to visualizations
        report += "## Visualizations\n\n"
        report += "The following visualizations are available in the analysis_results directory:\n\n"
        report += "1. performance_distribution.png - Distribution of token performance\n"
        report += "2. feature_importance.png - Importance of different features for token success\n"
        report += "3. social_score_vs_performance.png - Relationship between social score and performance\n"
        report += "4. market_cap_vs_performance.png - Relationship between initial market cap and performance\n"
        report += "5. risk_vs_performance.png - Average performance by risk level\n"
        report += "6. take_profit_optimization.png - Optimization of take profit thresholds\n"
        report += "7. sell_parameters_heatmap.png - Optimization of sell signal parameters\n"
        report += "8. strategy_performance_distribution.png - Performance distribution with optimized strategy\n\n"
        
        # Save the report
        with open("analysis_results/memecoin_analysis_report.md", "w") as f:
            f.write(report)
        
        print("Comprehensive analysis report saved to: analysis_results/memecoin_analysis_report.md")
    
    def run_full_analysis(self):
        """Run the full analysis pipeline"""
        print("Starting full token performance analysis...")
        
        # Step 1: Generate token data
        self.generate_tokens()
        
        # Step 2: Analyze patterns
        self.analyze_patterns()
        
        # Step 3: Optimize take profit parameters
        self.optimize_take_profit_parameters()
        
        # Step 4: Optimize sell parameters
        self.optimize_sell_parameters()
        
        # Step 5: Simulate trading strategy
        self.simulate_trading_strategy()
        
        # Step 6: Generate recommendations
        recommendations = self.generate_recommendations()
        
        print("\nFull analysis completed!")
        return recommendations

if __name__ == "__main__":
    # Create and run the analyzer
    print("==== MEMECOIN TOKEN ANALYZER ====")
    analyzer = TokenAnalyzer()
    recommendations = analyzer.run_full_analysis()
    
    print("\nAnalysis complete! Results saved to the analysis_results directory.")
    print("Key files:")
    print("  - memecoin_analysis_report.md - Full analysis report")
    print("  - Various visualization PNG files for pattern analysis")
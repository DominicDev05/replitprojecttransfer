"""
Token Performance Analyzer

This module analyzes historical token data to identify patterns in successful vs. unsuccessful 
tokens, optimize signal generation parameters, and generate performance reports.
"""

import logging
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import random
import json
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, mean_squared_error, classification_report
import matplotlib.pyplot as plt
import os

from app import db, Token, SignalHistory
from signal_generator import should_take_profit, should_sell, generate_risk_circles
from utils import format_market_cap, calculate_risk_level

logger = logging.getLogger(__name__)

# Simulation parameters
SIMULATION_TOKENS = 100
MIN_MC_RANGE = [15000, 2000000]  # $15k to $2M
MAX_PUMP_MULTIPLIER = 20  # Maximum 20x for rare moonshots
SOCIAL_SCORE_INFLUENCE = 0.6  # How much social score affects price movement

class TokenAnalyzer:
    """Class to analyze token performance and optimize signal generation"""
    
    def __init__(self):
        self.historical_data = None
        self.simulation_data = None
        self.performance_metrics = {}
        self.pattern_features = []
        self.success_model = None
        self.target_model = None
    
    def load_historical_data(self):
        """Load historical data from database"""
        try:
            tokens = Token.query.all()
            signals = SignalHistory.query.all()
            
            if not tokens:
                logger.warning("No historical token data found in database")
                return False
            
            # Convert to DataFrame for easier analysis
            token_data = []
            for token in tokens:
                # Get buy signal
                buy_signal = SignalHistory.query.filter_by(
                    token_id=token.id, signal_type="buy"
                ).first()
                
                # Get take_profit signal if exists
                take_profit_signal = SignalHistory.query.filter_by(
                    token_id=token.id, signal_type="take_profit"
                ).first()
                
                # Get sell signal if exists
                sell_signal = SignalHistory.query.filter_by(
                    token_id=token.id, signal_type="sell"
                ).first()
                
                # Calculate days since creation
                days_since_creation = None
                if token.created_at:
                    days_since_creation = (datetime.now() - token.created_at).days
                
                # Calculate max performance
                max_performance = 0
                if take_profit_signal and take_profit_signal.performance:
                    max_performance = max(max_performance, take_profit_signal.performance)
                if sell_signal and sell_signal.performance:
                    max_performance = max(max_performance, sell_signal.performance)
                
                # Determine if token was successful (reached 2x)
                is_successful = max_performance >= 100  # 100% gain = 2x
                
                token_data.append({
                    'id': token.id,
                    'name': token.name,
                    'symbol': token.symbol,
                    'address': token.address,
                    'initial_mc': token.market_cap,
                    'created_at': token.created_at,
                    'days_since_creation': days_since_creation,
                    'is_pump_fun': token.is_pump_fun,
                    'is_dex_screener_paid': token.is_dex_screener_paid,
                    'vol_5min': token.vol_5min,
                    'min_target_mc': token.min_target_mc,
                    'max_target_mc': token.max_target_mc,
                    'confidence_score': token.confidence_score,
                    'social_score': token.social_score,
                    'risk_level': token.risk_level,
                    'signal_date': token.signal_date,
                    'status': token.status,
                    'max_performance': max_performance,
                    'is_successful': is_successful,
                    'has_take_profit': take_profit_signal is not None,
                    'has_sell': sell_signal is not None
                })
            
            self.historical_data = pd.DataFrame(token_data)
            logger.info(f"Loaded {len(self.historical_data)} historical tokens for analysis")
            return True
            
        except Exception as e:
            logger.error(f"Error loading historical data: {e}", exc_info=True)
            return False
    
    def generate_simulated_data(self, num_tokens=SIMULATION_TOKENS):
        """Generate simulated token data for analysis"""
        try:
            # Base features for tokens
            tokens = []
            
            # Generate successful and unsuccessful tokens
            for i in range(num_tokens):
                # Randomize if this will be a successful token (60% failure rate is realistic)
                is_successful = random.random() > 0.6
                
                # Base market cap - small cap for most memecoin launches
                market_cap = random.uniform(MIN_MC_RANGE[0], MIN_MC_RANGE[1])
                
                # Success tokens have some common patterns
                if is_successful:
                    # Successful tokens tend to have higher initial volumes
                    vol_5min = market_cap * random.uniform(0.03, 0.15)
                    
                    # More likely to be pump.fun verified
                    is_pump_fun = random.random() > 0.3
                    
                    # More likely to have paid for DEX Screener
                    is_dex_screener_paid = random.random() > 0.4
                    
                    # Higher social score
                    social_score = random.uniform(60, 95)
                    
                    # Performance tends to be higher
                    max_performance = random.uniform(100, 1500)  # 100% to 1500% (1x to 16x)
                else:
                    # Failed tokens
                    vol_5min = market_cap * random.uniform(0.005, 0.06)
                    is_pump_fun = random.random() > 0.7
                    is_dex_screener_paid = random.random() > 0.8
                    social_score = random.uniform(10, 70)
                    max_performance = random.uniform(-80, 90)  # -80% to +90% 
                
                # Common attributes for all tokens
                created_days_ago = random.randint(0, 60)
                created_at = datetime.now() - timedelta(days=created_days_ago)
                
                # Calculate risk level
                risk_level = calculate_risk_level(
                    market_cap, 
                    social_score, 
                    is_pump_fun, 
                    is_dex_screener_paid
                )
                
                # Generate confidence score (higher for successful tokens)
                if is_successful:
                    confidence_score = random.uniform(65, 95)
                else:
                    confidence_score = random.uniform(30, 85)
                
                # Determine if signals were generated
                has_take_profit = max_performance >= 50  # Take profit at 50%
                has_sell = max_performance < 0 or max_performance >= 200  # Sell at loss or big gain
                
                # Target MCs
                min_target_mc = market_cap * 5
                max_target_mc = market_cap * 12
                
                # Create token entry
                token = {
                    'id': i + 1,
                    'name': f"SimToken_{i+1}",
                    'symbol': f"SIM{i+1}",
                    'address': f"sim{i+1}address{random.randint(10000, 99999)}",
                    'initial_mc': market_cap,
                    'created_at': created_at,
                    'days_since_creation': created_days_ago,
                    'is_pump_fun': is_pump_fun,
                    'is_dex_screener_paid': is_dex_screener_paid,
                    'vol_5min': vol_5min,
                    'min_target_mc': min_target_mc,
                    'max_target_mc': max_target_mc,
                    'confidence_score': confidence_score,
                    'social_score': social_score,
                    'risk_level': risk_level,
                    'signal_date': datetime.now() - timedelta(days=random.randint(1, 30)),
                    'status': 'sell',  # All completed
                    'max_performance': max_performance,
                    'is_successful': is_successful,
                    'has_take_profit': has_take_profit,
                    'has_sell': has_sell,
                    'simulated': True
                }
                
                tokens.append(token)
            
            self.simulation_data = pd.DataFrame(tokens)
            logger.info(f"Generated {len(self.simulation_data)} simulated tokens for analysis")
            
            # Save the simulation data for reference
            try:
                self.simulation_data.to_csv('simulated_token_data.csv', index=False)
            except:
                pass
                
            return True
            
        except Exception as e:
            logger.error(f"Error generating simulation data: {e}", exc_info=True)
            return False
    
    def analyze_patterns(self):
        """Analyze patterns in token performance"""
        try:
            # Use historical data if available, otherwise use simulation data
            data = self.historical_data if self.historical_data is not None else self.simulation_data
            if data is None or len(data) == 0:
                logger.warning("No data available for pattern analysis")
                self.generate_simulated_data()
                data = self.simulation_data
            
            # Key metrics to analyze
            self.pattern_features = [
                'initial_mc', 'vol_5min', 'social_score', 'days_since_creation',
                'is_pump_fun', 'is_dex_screener_paid', 'confidence_score', 'risk_level'
            ]
            
            # Calculate success rate
            success_rate = data['is_successful'].mean() * 100
            logger.info(f"Overall token success rate: {success_rate:.2f}%")
            
            # Pattern analysis
            patterns = {}
            
            # 1. Market Cap influence
            mc_bins = [0, 50000, 100000, 500000, 1000000, float('inf')]
            mc_labels = ['<50K', '50K-100K', '100K-500K', '500K-1M', '>1M']
            data['mc_bin'] = pd.cut(data['initial_mc'], bins=mc_bins, labels=mc_labels)
            mc_success = data.groupby('mc_bin')['is_successful'].mean() * 100
            patterns['market_cap_influence'] = mc_success.to_dict()
            
            # 2. Pump.fun verification influence
            pump_fun_success = data.groupby('is_pump_fun')['is_successful'].mean() * 100
            patterns['pump_fun_influence'] = {
                'verified': pump_fun_success.get(True, 0),
                'not_verified': pump_fun_success.get(False, 0)
            }
            
            # 3. DEX Screener paid influence
            dex_screener_success = data.groupby('is_dex_screener_paid')['is_successful'].mean() * 100
            patterns['dex_screener_influence'] = {
                'paid': dex_screener_success.get(True, 0),
                'not_paid': dex_screener_success.get(False, 0)
            }
            
            # 4. Social score influence
            social_bins = [0, 30, 50, 70, 90, 100]
            social_labels = ['Very Low', 'Low', 'Medium', 'High', 'Very High']
            data['social_bin'] = pd.cut(data['social_score'], bins=social_bins, labels=social_labels)
            social_success = data.groupby('social_bin')['is_successful'].mean() * 100
            patterns['social_score_influence'] = social_success.to_dict()
            
            # 5. Token age influence
            age_bins = [0, 1, 7, 30, float('inf')]
            age_labels = ['<1 day', '1-7 days', '1-4 weeks', '>1 month']
            data['age_bin'] = pd.cut(data['days_since_creation'], bins=age_bins, labels=age_labels)
            age_success = data.groupby('age_bin')['is_successful'].mean() * 100
            patterns['token_age_influence'] = age_success.to_dict()
            
            # 6. Volume influence
            data['vol_ratio'] = data['vol_5min'] / data['initial_mc']
            vol_bins = [0, 0.01, 0.05, 0.1, float('inf')]
            vol_labels = ['<1%', '1-5%', '5-10%', '>10%']
            data['vol_bin'] = pd.cut(data['vol_ratio'], bins=vol_bins, labels=vol_labels)
            vol_success = data.groupby('vol_bin')['is_successful'].mean() * 100
            patterns['volume_influence'] = vol_success.to_dict()
            
            # 7. Risk level influence
            risk_success = data.groupby('risk_level')['is_successful'].mean() * 100
            patterns['risk_level_influence'] = risk_success.to_dict()
            
            # 8. Optimal take profit timing
            # This requires simulating different take profit thresholds
            
            # Store the patterns
            self.performance_metrics['patterns'] = patterns
            
            # Calculate feature importance using Random Forest
            if len(data) >= 10:  # Minimum size for meaningful analysis
                X = data[self.pattern_features].copy()
                X['is_pump_fun'] = X['is_pump_fun'].astype(int)
                X['is_dex_screener_paid'] = X['is_dex_screener_paid'].astype(int)
                y = data['is_successful']
                
                # Train a simple model to get feature importance
                rf = RandomForestClassifier(n_estimators=100, random_state=42)
                rf.fit(X, y)
                
                # Get feature importance
                feature_imp = pd.DataFrame({
                    'feature': self.pattern_features,
                    'importance': rf.feature_importances_
                }).sort_values('importance', ascending=False)
                
                self.performance_metrics['feature_importance'] = feature_imp.to_dict('records')
                
                # Save the model for later use
                self.success_model = rf
            
            logger.info("Pattern analysis completed")
            return True
            
        except Exception as e:
            logger.error(f"Error analyzing patterns: {e}", exc_info=True)
            return False
    
    def optimize_take_profit_parameters(self):
        """Optimize take profit parameters for maximum returns"""
        try:
            # Use historical data if available, otherwise use simulation data
            data = self.historical_data if self.historical_data is not None else self.simulation_data
            if data is None or len(data) == 0:
                logger.warning("No data available for take profit optimization")
                return False
            
            # Create price trajectories for each token (simplified simulation)
            # In real scenario, this would use actual price data points
            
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
                    # Simplified model - in reality would consider multiple take profits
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
            optimal_threshold = results_df.loc[results_df['avg_return'].idxmax()]['threshold']
            
            self.performance_metrics['take_profit_optimization'] = {
                'optimal_threshold': optimal_threshold,
                'thresholds_tested': results
            }
            
            logger.info(f"Optimal take profit threshold: {optimal_threshold}%")
            return True
            
        except Exception as e:
            logger.error(f"Error optimizing take profit parameters: {e}", exc_info=True)
            return False
    
    def optimize_sell_parameters(self):
        """Optimize sell signal parameters"""
        try:
            # Use historical data if available, otherwise use simulation data
            data = self.historical_data if self.historical_data is not None else self.simulation_data
            if data is None or len(data) == 0:
                logger.warning("No data available for sell parameter optimization")
                return False
            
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
                            # More aggressive parameters might sell too early
                            # More conservative parameters might sell too late
                            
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
            
            logger.info(f"Optimal sell parameters: price_change_rate={optimal_params['price_change_rate']}, "
                      f"volume_change={optimal_params['volume_change']}")
            return True
            
        except Exception as e:
            logger.error(f"Error optimizing sell parameters: {e}", exc_info=True)
            return False
    
    def train_target_prediction_model(self):
        """Train a model to predict realistic price targets"""
        try:
            # Use historical data if available, otherwise use simulation data
            data = self.historical_data if self.historical_data is not None else self.simulation_data
            if data is None or len(data) == 0:
                logger.warning("No data available for target prediction model training")
                return False
            
            # Features for target prediction
            X = data[self.pattern_features].copy()
            X['is_pump_fun'] = X['is_pump_fun'].astype(int)
            X['is_dex_screener_paid'] = X['is_dex_screener_paid'].astype(int)
            
            # Target variable - maximum performance
            y = data['max_performance']
            
            # Train-test split
            X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
            
            # Train model
            rf = RandomForestRegressor(n_estimators=100, random_state=42)
            rf.fit(X_train, y_train)
            
            # Evaluate model
            train_preds = rf.predict(X_train)
            test_preds = rf.predict(X_test)
            
            train_rmse = np.sqrt(mean_squared_error(y_train, train_preds))
            test_rmse = np.sqrt(mean_squared_error(y_test, test_preds))
            
            # Store model and metrics
            self.target_model = rf
            self.performance_metrics['target_model'] = {
                'train_rmse': train_rmse,
                'test_rmse': test_rmse,
                'feature_importance': dict(zip(self.pattern_features, rf.feature_importances_))
            }
            
            logger.info(f"Target prediction model trained. Test RMSE: {test_rmse:.2f}")
            return True
            
        except Exception as e:
            logger.error(f"Error training target prediction model: {e}", exc_info=True)
            return False
    
    def simulate_trading_strategy(self):
        """Simulate full trading strategy with optimized parameters"""
        try:
            # Use historical data if available, otherwise use simulation data
            data = self.historical_data if self.historical_data is not None else self.simulation_data
            if data is None or len(data) == 0:
                logger.warning("No data available for strategy simulation")
                return False
            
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
                
                # Can add more filters here based on pattern analysis
                
                # Trade taken
                token_info['trade_taken'] = True
                
                # Simulate price trajectory - in reality, would use actual price data
                # Here we use a simple model:
                # 1. Linear growth to max performance
                # 2. Take profit when crossing threshold
                # 3. Sell based on optimized parameters
                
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
                
                logger.info(f"Strategy simulation completed. Avg Performance: {avg_performance:.2f}%, "
                          f"Win Rate: {win_rate:.2f}%")
            else:
                logger.warning("No trades taken in simulation")
            
            return True
            
        except Exception as e:
            logger.error(f"Error in strategy simulation: {e}", exc_info=True)
            return False
    
    def generate_recommendations(self):
        """Generate recommendations based on analysis"""
        try:
            recommendations = []
            
            # Patterns based recommendations
            if 'patterns' in self.performance_metrics:
                patterns = self.performance_metrics['patterns']
                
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
            if 'feature_importance' in self.performance_metrics:
                features = self.performance_metrics['feature_importance']
                if len(features) > 0:
                    top_feature = features[0]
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
            
            self.performance_metrics['recommendations'] = recommendations
            logger.info(f"Generated {len(recommendations)} recommendations")
            
            # Save all performance metrics to file
            try:
                with open('token_performance_analysis.json', 'w') as f:
                    # Convert any non-serializable objects
                    metrics = {}
                    for key, value in self.performance_metrics.items():
                        if isinstance(value, dict):
                            metrics[key] = value
                        elif isinstance(value, list):
                            metrics[key] = value
                        else:
                            metrics[key] = str(value)
                    
                    json.dump(metrics, f, indent=2)
            except Exception as e:
                logger.error(f"Error saving performance metrics: {e}")
            
            return recommendations
            
        except Exception as e:
            logger.error(f"Error generating recommendations: {e}", exc_info=True)
            return []
    
    def run_full_analysis(self):
        """Run the full analysis pipeline"""
        logger.info("Starting full token performance analysis")
        
        # Step 1: Load historical data or generate simulation
        if not self.load_historical_data():
            logger.info("No historical data available, generating simulation data")
            self.generate_simulated_data()
        
        # Step 2: Analyze patterns
        logger.info("Analyzing token performance patterns")
        self.analyze_patterns()
        
        # Step 3: Optimize take profit parameters
        logger.info("Optimizing take profit parameters")
        self.optimize_take_profit_parameters()
        
        # Step 4: Optimize sell parameters
        logger.info("Optimizing sell signal parameters")
        self.optimize_sell_parameters()
        
        # Step 5: Train target prediction model
        logger.info("Training target prediction model")
        self.train_target_prediction_model()
        
        # Step 6: Simulate trading strategy
        logger.info("Simulating trading strategy with optimized parameters")
        self.simulate_trading_strategy()
        
        # Step 7: Generate recommendations
        logger.info("Generating recommendations")
        recommendations = self.generate_recommendations()
        
        logger.info("Full analysis completed")
        return recommendations

# Function to generate sample signals for testing/simulation
def generate_sample_signals(count=5):
    """Generate sample signals for testing"""
    try:
        # Clear existing data for clean test
        Token.query.delete()
        SignalHistory.query.delete()
        db.session.commit()
        
        # Generate sample tokens
        for i in range(count):
            # Randomize token data
            market_cap = random.uniform(20000, 2000000)
            is_successful = random.random() > 0.5
            
            if is_successful:
                max_performance = random.uniform(100, 800)
                social_score = random.uniform(60, 95)
                vol_5min = market_cap * random.uniform(0.05, 0.12)
                is_pump_fun = random.random() > 0.3
                is_dex_screener_paid = random.random() > 0.4
            else:
                max_performance = random.uniform(-50, 80)
                social_score = random.uniform(20, 70)
                vol_5min = market_cap * random.uniform(0.01, 0.05)
                is_pump_fun = random.random() > 0.7
                is_dex_screener_paid = random.random() > 0.8
            
            # Create token
            token = Token(
                name=f"TestToken{i+1}",
                symbol=f"TEST{i+1}",
                address=f"sol{i+1}address{random.randint(10000, 99999)}",
                market_cap=market_cap,
                created_at=datetime.now() - timedelta(days=random.randint(1, 30)),
                is_pump_fun=is_pump_fun,
                is_dex_screener_paid=is_dex_screener_paid,
                vol_5min=vol_5min,
                min_target_mc=market_cap * 5,
                max_target_mc=market_cap * 12,
                confidence_score=random.uniform(60, 90),
                social_score=social_score,
                risk_level=random.randint(1, 5),
                signal_date=datetime.now() - timedelta(days=random.randint(1, 10)),
                status="sell"
            )
            
            db.session.add(token)
            db.session.commit()
            
            # Create buy signal
            buy_signal = SignalHistory(
                token_id=token.id,
                signal_type="buy",
                market_cap=market_cap,
                timestamp=token.signal_date,
                confidence_score=token.confidence_score,
                social_score=token.social_score
            )
            db.session.add(buy_signal)
            
            # Create take profit signal if successful
            if max_performance >= 50:
                take_profit_mc = market_cap * (1 + 50/100)
                take_profit_signal = SignalHistory(
                    token_id=token.id,
                    signal_type="take_profit",
                    market_cap=take_profit_mc,
                    timestamp=token.signal_date + timedelta(hours=random.randint(1, 48)),
                    performance=50,
                    confidence_score=token.confidence_score,
                    social_score=token.social_score
                )
                db.session.add(take_profit_signal)
            
            # Create sell signal
            current_mc = market_cap * (1 + max_performance/100)
            sell_signal = SignalHistory(
                token_id=token.id,
                signal_type="sell",
                market_cap=current_mc,
                timestamp=token.signal_date + timedelta(days=random.randint(1, 5)),
                performance=max_performance,
                confidence_score=token.confidence_score,
                social_score=token.social_score
            )
            db.session.add(sell_signal)
            
            db.session.commit()
        
        logger.info(f"Generated {count} sample tokens with signals")
        return True
        
    except Exception as e:
        logger.error(f"Error generating sample signals: {e}", exc_info=True)
        return False

def main():
    """Main function to run the token analyzer"""
    logging.basicConfig(level=logging.INFO)
    
    # Create an instance of the analyzer
    analyzer = TokenAnalyzer()
    
    # First, generate some sample data for testing
    generate_sample_signals(10)
    
    # Run the full analysis
    recommendations = analyzer.run_full_analysis()
    
    # Print recommendations
    print("\n=== TOKEN ANALYSIS RECOMMENDATIONS ===")
    for rec in recommendations:
        print(f"\n[{rec['category']}]")
        print(f"- {rec['recommendation']}")
        for key, value in rec.items():
            if key not in ['category', 'recommendation']:
                print(f"  {key}: {value}")
    
    print("\nAnalysis complete. Full results saved to 'token_performance_analysis.json'")

if __name__ == "__main__":
    main()
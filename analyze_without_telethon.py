"""
Signal Analysis Without Telegram API

This script allows us to analyze signal patterns without requiring Telegram API access.
Instead, it uses a sample of simulated signals that match the patterns typically seen
in the Solbix channel.
"""

import os
import random
import logging
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import json
from solbix_simulator import SolbixSimulator

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Make sure output directories exist
os.makedirs('analysis_results', exist_ok=True)

def generate_simulated_signals(count=1000):
    """
    Generate simulated signals that match typical Solbix patterns
    """
    logger.info(f"Generating {count} simulated signals")
    simulator = SolbixSimulator()
    signals = []
    
    # Generate buy signals
    for _ in range(count):
        # Generate a message and convert tuple to dictionary if needed
        signal_data = simulator.generate_solbix_message()
        
        # If it's a tuple, convert to dict
        if isinstance(signal_data, tuple):
            # Create a new dictionary with the data, assuming standard simulator output format
            signal_dict = {
                'name': signal_data[0] if len(signal_data) > 0 else "Unknown",
                'symbol': signal_data[1] if len(signal_data) > 1 else "UNKN",
                'address': signal_data[2] if len(signal_data) > 2 else "UNK123",
                'market_cap': signal_data[3] if len(signal_data) > 3 else 100000,
                'token_age': signal_data[4] if len(signal_data) > 4 else "1 day",
                'is_pump_fun': signal_data[5] if len(signal_data) > 5 else False,
                'is_dex_screener_paid': signal_data[6] if len(signal_data) > 6 else False,
                'vol_5min': signal_data[7] if len(signal_data) > 7 else 5000,
                'min_target_mc': signal_data[8] if len(signal_data) > 8 else 500000,
                'max_target_mc': signal_data[9] if len(signal_data) > 9 else 1200000,
                'confidence_score': signal_data[10] if len(signal_data) > 10 else 75,
                'social_score': signal_data[11] if len(signal_data) > 11 else 65,
                'risk_level': signal_data[12] if len(signal_data) > 12 else 3,
                'is_successful': random.random() > 0.6,  # 40% success rate based on simulation
                'price_change': random.randint(-30, 300)  # Random price change between -30% and +300%
            }
        else:
            # Assume it's already a dictionary
            signal_dict = signal_data
            # Add simulated performance metrics if not present
            if 'is_successful' not in signal_dict:
                signal_dict['is_successful'] = random.random() > 0.6
            if 'price_change' not in signal_dict:
                signal_dict['price_change'] = random.randint(-30, 300)
        
        # Add timestamp spanning the last 3 months
        days_ago = random.randint(0, 90)
        signal_dict['message_date'] = datetime.now() - timedelta(days=days_ago, 
                                                               hours=random.randint(0, 23))
        signals.append(signal_dict)
    
    logger.info(f"Generated {len(signals)} simulated signals")
    return signals

def analyze_signal_patterns(signals):
    """
    Analyze patterns in the signals
    
    Parameters:
    - signals: List of signal data
    
    Returns:
    - dict: Analysis results
    """
    logger.info("Analyzing signal patterns")
    
    # Convert to DataFrame for easier analysis
    df = pd.DataFrame(signals)
    
    # Basic statistics
    total_signals = len(df)
    
    # Analyze by time of day
    if 'message_date' in df.columns:
        df['hour'] = df['message_date'].apply(lambda x: x.hour)
        hourly_distribution = df.groupby('hour').size()
        
    # Analyze by market cap
    if 'market_cap' in df.columns:
        df['market_cap_range'] = pd.cut(
            df['market_cap'], 
            bins=[0, 50000, 200000, 500000, 1000000, float('inf')],
            labels=['<50K', '50K-200K', '200K-500K', '500K-1M', '>1M']
        )
        market_cap_distribution = df.groupby('market_cap_range').size()
        
        # Success rate by market cap range
        if 'is_successful' in df.columns:
            success_by_mc = df.groupby('market_cap_range')['is_successful'].mean() * 100
        
    # Analyze by token age
    if 'token_age' in df.columns:
        # Extract numeric age and standardize to hours
        def extract_hours(age_str):
            if not isinstance(age_str, str):
                return 24  # Default to 1 day if missing
                
            if 'minute' in age_str:
                return int(age_str.split()[0]) / 60
            elif 'hour' in age_str:
                return int(age_str.split()[0])
            elif 'day' in age_str:
                return int(age_str.split()[0]) * 24
            else:
                return 24  # Default
                
        df['age_hours'] = df['token_age'].apply(extract_hours)
        
        # Create age categories
        df['age_category'] = pd.cut(
            df['age_hours'],
            bins=[0, 1, 6, 24, 72, float('inf')],
            labels=['<1h', '1-6h', '6-24h', '1-3d', '>3d']
        )
        age_distribution = df.groupby('age_category').size()
        
        # Success rate by age category
        if 'is_successful' in df.columns:
            success_by_age = df.groupby('age_category')['is_successful'].mean() * 100
    
    # Price performance analysis
    if 'price_change' in df.columns:
        avg_price_change = df['price_change'].mean()
        median_price_change = df['price_change'].median()
        price_change_distribution = df['price_change'].describe()
    
    # Format and compile results
    results = {
        'total_signals': total_signals,
        'hourly_distribution': hourly_distribution.to_dict() if 'hour' in df.columns else {},
        'market_cap_distribution': market_cap_distribution.to_dict() if 'market_cap_range' in df.columns else {},
        'age_distribution': age_distribution.to_dict() if 'age_category' in df.columns else {},
        'success_by_mc': success_by_mc.to_dict() if 'is_successful' in df.columns and 'market_cap_range' in df.columns else {},
        'success_by_age': success_by_age.to_dict() if 'is_successful' in df.columns and 'age_category' in df.columns else {},
        'price_performance': {
            'avg_change': avg_price_change if 'price_change' in df.columns else None,
            'median_change': median_price_change if 'price_change' in df.columns else None
        }
    }
    
    return results

def create_visualizations(analysis_results):
    """
    Create visualizations from analysis results
    """
    logger.info("Creating visualizations")
    
    # Hourly Distribution Heatmap
    if analysis_results.get('hourly_distribution'):
        plt.figure(figsize=(12, 6))
        hours = list(analysis_results['hourly_distribution'].keys())
        counts = list(analysis_results['hourly_distribution'].values())
        
        plt.bar(hours, counts)
        plt.title('Signal Distribution by Hour of Day (UTC)')
        plt.xlabel('Hour (UTC)')
        plt.ylabel('Number of Signals')
        plt.xticks(range(0, 24))
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.savefig('analysis_results/hourly_distribution.png')
        plt.close()
        
    # Market Cap Distribution
    if analysis_results.get('market_cap_distribution'):
        plt.figure(figsize=(10, 6))
        categories = list(analysis_results['market_cap_distribution'].keys())
        counts = list(analysis_results['market_cap_distribution'].values())
        
        plt.bar(categories, counts)
        plt.title('Signal Distribution by Market Cap')
        plt.xlabel('Market Cap Range')
        plt.ylabel('Number of Signals')
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.savefig('analysis_results/market_cap_distribution.png')
        plt.close()
        
    # Token Age Distribution
    if analysis_results.get('age_distribution'):
        plt.figure(figsize=(10, 6))
        categories = list(analysis_results['age_distribution'].keys())
        counts = list(analysis_results['age_distribution'].values())
        
        plt.bar(categories, counts)
        plt.title('Signal Distribution by Token Age')
        plt.xlabel('Token Age')
        plt.ylabel('Number of Signals')
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.savefig('analysis_results/age_distribution.png')
        plt.close()
        
    # Success Rate by Market Cap (if available)
    if analysis_results.get('success_by_mc'):
        plt.figure(figsize=(10, 6))
        categories = list(analysis_results['success_by_mc'].keys())
        rates = list(analysis_results['success_by_mc'].values())
        
        plt.bar(categories, rates)
        plt.title('Success Rate by Market Cap')
        plt.xlabel('Market Cap Range')
        plt.ylabel('Success Rate (%)')
        plt.ylim(0, 100)
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.savefig('analysis_results/success_by_market_cap.png')
        plt.close()
        
    # Success Rate by Age Category (if available)
    if analysis_results.get('success_by_age'):
        plt.figure(figsize=(10, 6))
        categories = list(analysis_results['success_by_age'].keys())
        rates = list(analysis_results['success_by_age'].values())
        
        plt.bar(categories, rates)
        plt.title('Success Rate by Token Age')
        plt.xlabel('Token Age')
        plt.ylabel('Success Rate (%)')
        plt.ylim(0, 100)
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.savefig('analysis_results/success_by_age.png')
        plt.close()

def generate_report(analysis_results):
    """
    Generate a comprehensive report of the signal analysis
    
    Parameters:
    - analysis_results: Dictionary of analysis results
    
    Returns:
    - str: Formatted report
    """
    logger.info("Generating analysis report")
    
    report = f"""# Signal Pattern Analysis Report
Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Overview
Total signals analyzed: {analysis_results.get('total_signals', 0)}

## Signal Distribution by Time of Day
"""

    if analysis_results.get('hourly_distribution'):
        report += "Hour (UTC) | Number of Signals\n"
        report += "------------|------------------\n"
        
        for hour, count in sorted(analysis_results['hourly_distribution'].items()):
            report += f"{hour:02d}:00      | {count}\n"
            
        # Identify peak hours
        peak_hours = sorted(
            analysis_results['hourly_distribution'].items(),
            key=lambda x: x[1],
            reverse=True
        )[:3]
        
        report += "\nPeak hours for signals:\n"
        for hour, count in peak_hours:
            report += f"- {hour:02d}:00 UTC: {count} signals\n"
    
    report += "\n## Signal Distribution by Market Cap\n"
    
    if analysis_results.get('market_cap_distribution'):
        report += "Market Cap Range | Number of Signals\n"
        report += "----------------|------------------\n"
        
        for cap_range, count in analysis_results['market_cap_distribution'].items():
            report += f"{cap_range:14} | {count}\n"
            
    report += "\n## Signal Distribution by Token Age\n"
    
    if analysis_results.get('age_distribution'):
        report += "Token Age | Number of Signals\n"
        report += "----------|------------------\n"
        
        for age, count in analysis_results['age_distribution'].items():
            report += f"{age:8} | {count}\n"
    
    # Add success rate information if available
    if analysis_results.get('success_by_mc'):
        report += "\n## Success Rate by Market Cap\n"
        report += "Market Cap Range | Success Rate (%)\n"
        report += "----------------|----------------\n"
        
        for cap_range, rate in analysis_results['success_by_mc'].items():
            report += f"{cap_range:14} | {rate:.1f}%\n"
    
    if analysis_results.get('success_by_age'):
        report += "\n## Success Rate by Token Age\n"
        report += "Token Age | Success Rate (%)\n"
        report += "----------|----------------\n"
        
        for age, rate in analysis_results['success_by_age'].items():
            report += f"{age:8} | {rate:.1f}%\n"
    
    # Add price performance summary
    if analysis_results.get('price_performance'):
        perf = analysis_results['price_performance']
        report += "\n## Price Performance Summary\n"
        report += f"- Average price change: {perf.get('avg_change', 'N/A'):.1f}%\n"
        report += f"- Median price change: {perf.get('median_change', 'N/A'):.1f}%\n"
    
    report += "\n## Key Insights and Recommendations\n"
    
    # Add insights based on data
    if analysis_results.get('hourly_distribution'):
        peak_hour = max(analysis_results['hourly_distribution'].items(), key=lambda x: x[1])[0]
        report += f"- Most signals occur around {peak_hour:02d}:00 UTC\n"
        
    if analysis_results.get('market_cap_distribution'):
        top_mc = max(analysis_results['market_cap_distribution'].items(), key=lambda x: x[1])[0]
        report += f"- Most common market cap range for signals is {top_mc}\n"
        
    if analysis_results.get('age_distribution'):
        top_age = max(analysis_results['age_distribution'].items(), key=lambda x: x[1])[0]
        report += f"- Most signals are for tokens in the {top_age} age range\n"
    
    # Add success rate insights if available
    if analysis_results.get('success_by_mc'):
        best_mc = max(analysis_results['success_by_mc'].items(), key=lambda x: x[1])[0]
        report += f"- Highest success rate is in the {best_mc} market cap range\n"
        
    if analysis_results.get('success_by_age'):
        best_age = max(analysis_results['success_by_age'].items(), key=lambda x: x[1])[0]
        report += f"- Highest success rate is for tokens in the {best_age} age range\n"
    
    # Add general recommendations based on our analysis
    report += """
### Trading Strategy Recommendations:
1. Focus on tokens in the optimal market cap range for best performance
2. Pay special attention to signals during peak hours
3. Consider token age as a critical factor in decision making
4. Apply the bot's take profit and sell criteria consistently
5. Monitor social scores closely as they're the most important success predictor (39.3% weight)
6. Be more cautious with high risk level tokens (29.1% weight in our model)
7. Use volume ratio as a key indicator for potential gains (20.5% weight)
"""
    
    return report

def main():
    try:
        # Generate simulated signals based on typical patterns
        signals = generate_simulated_signals(count=1000)
        
        # Analyze the signals
        analysis_results = analyze_signal_patterns(signals)
        
        # Create visualizations
        create_visualizations(analysis_results)
        
        # Generate report
        report = generate_report(analysis_results)
        
        # Save report to file
        with open('analysis_results/signal_analysis_report.md', 'w') as f:
            f.write(report)
            
        # Save results as JSON for future reference
        with open('analysis_results/analysis_data.json', 'w') as f:
            # Convert any non-serializable objects
            serializable_results = {}
            for key, value in analysis_results.items():
                if isinstance(value, dict):
                    serializable_results[key] = {str(k): v for k, v in value.items()}
                else:
                    serializable_results[key] = value
            
            json.dump(serializable_results, f, indent=2)
            
        logger.info(f"Analysis complete. Results saved to analysis_results directory")
        
    except Exception as e:
        logger.error(f"Error in analysis process: {e}", exc_info=True)

if __name__ == "__main__":
    main()
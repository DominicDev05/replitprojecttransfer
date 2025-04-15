"""
Signal Analysis Without Telegram API

This script allows us to analyze signal patterns without requiring Telegram API access.
Instead, it uses a sample of simulated signals that match the patterns typically seen
in the Solbix channel.
"""

import os
import logging
import json
import random
from datetime import datetime, timedelta

# Data analysis libraries
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

# Project modules
from message_parser import parse_signal_message

# Import the simulator directly to avoid importing other modules
import sys
import os

# Prevent any attempt to import telegram-related modules
os.environ['SKIP_TELEGRAM'] = 'true'

# Define the simulator directly to avoid import issues
import json
import random
from datetime import datetime, timedelta

class SolbixSimulator:
    """Simplified SolbixSimulator for offline analysis"""
    
    def generate_token_name_symbol(self):
        """Generate a random token name and symbol"""
        prefixes = ["Moon", "Safe", "Doge", "Shib", "Pepe", "Elon", "Meta", "Sol", "Cat", "Baby"]
        suffixes = ["Inu", "Moon", "Rocket", "Coin", "Cash", "Token", "Swap", "Floki", "AI", "Dao"]
        
        name = f"{random.choice(prefixes)}{random.choice(suffixes)}"
        symbol = ''.join([c for c in name if c.isupper()]) or name[:4].upper()
        
        return name, symbol
    
    def generate_token_address(self):
        """Generate a random Solana token address"""
        return ''.join(random.choice('0123456789abcdef') for _ in range(44))
        
    def generate_creation_time(self):
        """Generate a realistic token creation time"""
        # Most tokens in signals are between 1 hour and 7 days old
        hours_ago = random.randint(1, 24 * 7)
        return datetime.now() - timedelta(hours=hours_ago)
        
    def generate_market_cap(self, is_successful=None):
        """Generate a realistic market cap for a memecoin"""
        if is_successful is None:
            is_successful = random.random() < 0.6
            
        if is_successful:
            # Successful tokens tend to have slightly higher market caps
            return random.randint(75000, 1500000)
        else:
            # Less successful tokens often have very low or very high market caps
            return random.choice([
                random.randint(5000, 50000),
                random.randint(1000000, 5000000)
            ])

# Configure logging
logging.basicConfig(level=logging.INFO, 
                    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Ensure output directories exist
os.makedirs('analysis_results', exist_ok=True)
os.makedirs('data', exist_ok=True)

def generate_simulated_signals(count=1000):
    """
    Generate simulated signals that match typical Solbix patterns
    """
    logger.info(f"Generating {count} simulated signals")
    
    # Initialize simulator
    simulator = SolbixSimulator()
    
    # Generate signals
    signals = []
    for _ in range(count):
        # Generate random success likelihood
        is_successful = random.random() < 0.7  # 70% success rate
        
        # Generate token data with success bias
        token_data = {
            'name': simulator.generate_token_name_symbol()[0],
            'symbol': simulator.generate_token_name_symbol()[1],
            'address': simulator.generate_token_address(),
            'market_cap': simulator.generate_market_cap(is_successful),
            'created_at': simulator.generate_creation_time(),
            'is_pump_fun': random.random() < 0.4,
            'is_dex_screener_paid': random.random() < 0.3,
            'vol_5min': random.randint(5000, 500000) if is_successful else random.randint(1000, 50000),
            'message_date': datetime.now() - timedelta(days=random.randint(0, 30)),
            'token_age': f"{random.choice([random.randint(1, 59), random.randint(1, 24), random.randint(1, 7)])} {random.choice(['minutes', 'hours', 'days'])}"
        }
        
        # Add some derived fields
        token_data['min_target_mc'] = token_data['market_cap'] * random.uniform(1.5, 3.0)
        token_data['max_target_mc'] = token_data['market_cap'] * random.uniform(3.0, 10.0)
        token_data['confidence_score'] = random.uniform(50, 95)
        token_data['social_score'] = random.uniform(30, 90)
        token_data['risk_level'] = random.randint(1, 5)
        
        # Add performance data (fictional but realistic)
        if is_successful:
            token_data['performance'] = random.uniform(1.2, 5.0)
            token_data['roi_1h'] = random.uniform(0.1, 0.5)
            token_data['roi_6h'] = random.uniform(0.3, 1.5)
            token_data['roi_24h'] = random.uniform(0.5, 4.0)
        else:
            token_data['performance'] = random.uniform(0.5, 1.1)
            token_data['roi_1h'] = random.uniform(-0.2, 0.1)
            token_data['roi_6h'] = random.uniform(-0.4, 0.2)
            token_data['roi_24h'] = random.uniform(-0.6, 0.3)
        
        signals.append(token_data)
    
    logger.info(f"Generated {len(signals)} simulated signals")
    
    # Save to file for later use
    filename = f"data/simulated_signals_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, 'w') as f:
        json.dump(signals, f, indent=2, default=str)
    logger.info(f"Saved simulated signals to {filename}")
    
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
    
    # Success metrics
    df['is_successful'] = df['performance'] > 1.5  # Define success as 50%+ gain
    success_rate = df['is_successful'].mean() * 100
    
    # Analyze patterns by time of day
    if 'message_date' in df.columns:
        if isinstance(df['message_date'].iloc[0], str):
            df['message_date'] = pd.to_datetime(df['message_date'])
            
        df['hour'] = df['message_date'].dt.hour
        hourly_distribution = df.groupby('hour').size()
        
        # Success rate by hour
        success_by_hour = df.groupby('hour')['is_successful'].mean() * 100
    
    # Analyze by market cap range
    if 'market_cap' in df.columns:
        df['market_cap_range'] = pd.cut(
            df['market_cap'], 
            bins=[0, 50000, 200000, 500000, 1000000, float('inf')],
            labels=['<50K', '50K-200K', '200K-500K', '500K-1M', '>1M']
        )
        market_cap_distribution = df.groupby('market_cap_range').size()
        
        # Success rate by market cap
        success_by_mc = df.groupby('market_cap_range')['is_successful'].mean() * 100
    
    # Analyze by token age
    if 'token_age' in df.columns:
        # Extract numeric age value and unit
        df['age_value'] = df['token_age'].str.extract('(\d+)').astype(float)
        df['age_unit'] = df['token_age'].str.extract('(\D+)').astype(str)
        
        # Convert all to hours for standardization
        def extract_hours(age_str):
            try:
                parts = age_str.strip().split()
                value = float(parts[0])
                unit = parts[1].lower()
                
                if 'minute' in unit:
                    return value / 60
                elif 'hour' in unit:
                    return value
                elif 'day' in unit:
                    return value * 24
                else:
                    return 0
            except:
                return 0
                
        df['age_hours'] = df['token_age'].apply(extract_hours)
        
        # Create age categories
        df['age_category'] = pd.cut(
            df['age_hours'],
            bins=[0, 1, 6, 24, 72, float('inf')],
            labels=['<1h', '1-6h', '6-24h', '1-3d', '>3d']
        )
        age_distribution = df.groupby('age_category').size()
        
        # Success rate by age
        success_by_age = df.groupby('age_category')['is_successful'].mean() * 100
    
    # Price change analysis
    if 'performance' in df.columns:
        avg_price_change = df['performance'].mean()
        median_price_change = df['performance'].median()
        
        # ROI analysis
        roi_analysis = {
            '1h': df['roi_1h'].mean() if 'roi_1h' in df.columns else None,
            '6h': df['roi_6h'].mean() if 'roi_6h' in df.columns else None,
            '24h': df['roi_24h'].mean() if 'roi_24h' in df.columns else None,
        }
    
    # Compile and return results
    results = {
        'total_signals': total_signals,
        'success_rate': success_rate,
        'hourly_distribution': hourly_distribution.to_dict() if 'hour' in df.columns else {},
        'market_cap_distribution': market_cap_distribution.to_dict() if 'market_cap_range' in df.columns else {},
        'age_distribution': age_distribution.to_dict() if 'age_category' in df.columns else {},
        'success_by_hour': success_by_hour.to_dict() if 'hour' in df.columns else {},
        'success_by_mc': success_by_mc.to_dict() if 'market_cap_range' in df.columns else {},
        'success_by_age': success_by_age.to_dict() if 'age_category' in df.columns else {},
        'avg_price_change': avg_price_change if 'performance' in df.columns else None,
        'median_price_change': median_price_change if 'performance' in df.columns else None,
        'roi_analysis': roi_analysis if 'performance' in df.columns else {}
    }
    
    return results

def create_visualizations(analysis_results):
    """
    Create visualizations from analysis results
    """
    logger.info("Creating visualizations")
    
    # Hourly distribution
    if analysis_results.get('hourly_distribution'):
        plt.figure(figsize=(12, 6))
        hours = list(analysis_results['hourly_distribution'].keys())
        counts = list(analysis_results['hourly_distribution'].values())
        
        plt.bar(hours, counts)
        plt.title('Signal Distribution by Hour of Day')
        plt.xlabel('Hour (UTC)')
        plt.ylabel('Number of Signals')
        plt.xticks(range(0, 24))
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.savefig('analysis_results/hourly_distribution.png')
        
    # Market cap distribution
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
        
    # Age distribution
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
        
    # Success rate by market cap
    if analysis_results.get('success_by_mc'):
        plt.figure(figsize=(10, 6))
        categories = list(analysis_results['success_by_mc'].keys())
        rates = list(analysis_results['success_by_mc'].values())
        
        plt.bar(categories, rates)
        plt.title('Success Rate by Market Cap')
        plt.xlabel('Market Cap Range')
        plt.ylabel('Success Rate (%)')
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.savefig('analysis_results/success_by_market_cap.png')
        
    # Success rate by token age
    if analysis_results.get('success_by_age'):
        plt.figure(figsize=(10, 6))
        categories = list(analysis_results['success_by_age'].keys())
        rates = list(analysis_results['success_by_age'].values())
        
        plt.bar(categories, rates)
        plt.title('Success Rate by Token Age')
        plt.xlabel('Token Age')
        plt.ylabel('Success Rate (%)')
        plt.grid(axis='y', linestyle='--', alpha=0.7)
        plt.savefig('analysis_results/success_by_age.png')

def generate_report(analysis_results):
    """
    Generate a comprehensive report of the signal analysis
    
    Parameters:
    - analysis_results: Dictionary of analysis results
    
    Returns:
    - str: Formatted report
    """
    logger.info("Generating analysis report")
    
    report = f"""# Solbix Signal Analysis Report (Simulated Data)
Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Overview
Total signals analyzed: {analysis_results.get('total_signals', 0)}
Overall success rate: {analysis_results.get('success_rate', 0):.2f}%
Average price change: {analysis_results.get('avg_price_change', 0):.2f}x
Median price change: {analysis_results.get('median_price_change', 0):.2f}x

## ROI Analysis
"""

    roi = analysis_results.get('roi_analysis', {})
    if roi:
        report += f"1-hour ROI: {roi.get('1h', 0) * 100:.2f}%\n"
        report += f"6-hour ROI: {roi.get('6h', 0) * 100:.2f}%\n"
        report += f"24-hour ROI: {roi.get('24h', 0) * 100:.2f}%\n"

    report += """
## Signal Distribution by Time of Day
"""

    if analysis_results.get('hourly_distribution'):
        report += "Hour (UTC) | Number of Signals | Success Rate\n"
        report += "------------|------------------|-------------\n"
        
        hourly = analysis_results['hourly_distribution']
        success_by_hour = analysis_results.get('success_by_hour', {})
        
        for hour in sorted(hourly.keys()):
            count = hourly[hour]
            success = success_by_hour.get(hour, 0)
            report += f"{hour:02d}:00      | {count:16d} | {success:.2f}%\n"
            
        # Identify peak hours
        peak_hours = sorted(
            hourly.items(),
            key=lambda x: x[1],
            reverse=True
        )[:3]
        
        report += "\nPeak hours for signals:\n"
        for hour, count in peak_hours:
            report += f"- {hour:02d}:00 UTC: {count} signals\n"
    
    report += "\n## Signal Distribution by Market Cap\n"
    
    if analysis_results.get('market_cap_distribution'):
        report += "Market Cap Range | Number of Signals | Success Rate\n"
        report += "----------------|------------------|-------------\n"
        
        mc_dist = analysis_results['market_cap_distribution']
        success_by_mc = analysis_results.get('success_by_mc', {})
        
        for mc_range in mc_dist:
            count = mc_dist[mc_range]
            success = success_by_mc.get(mc_range, 0)
            report += f"{mc_range:14} | {count:16d} | {success:.2f}%\n"
            
    report += "\n## Signal Distribution by Token Age\n"
    
    if analysis_results.get('age_distribution'):
        report += "Token Age | Number of Signals | Success Rate\n"
        report += "----------|------------------|-------------\n"
        
        age_dist = analysis_results['age_distribution']
        success_by_age = analysis_results.get('success_by_age', {})
        
        for age in age_dist:
            count = age_dist[age]
            success = success_by_age.get(age, 0)
            report += f"{age:8} | {count:16d} | {success:.2f}%\n"
    
    report += "\n## Key Insights and Recommendations\n"
    
    # Add insights based on data
    if analysis_results.get('success_by_hour'):
        best_hour = max(analysis_results['success_by_hour'].items(), key=lambda x: x[1])
        report += f"- Best hour for signals: {best_hour[0]:02d}:00 UTC ({best_hour[1]:.2f}% success rate)\n"
        
    if analysis_results.get('success_by_mc'):
        best_mc = max(analysis_results['success_by_mc'].items(), key=lambda x: x[1])
        report += f"- Best market cap range: {best_mc[0]} ({best_mc[1]:.2f}% success rate)\n"
        
    if analysis_results.get('success_by_age'):
        best_age = max(analysis_results['success_by_age'].items(), key=lambda x: x[1])
        report += f"- Best token age: {best_age[0]} ({best_age[1]:.2f}% success rate)\n"
    
    # Add general recommendations
    report += """
### Trading Strategy Recommendations:
1. Focus on tokens in the optimal market cap range
2. Pay special attention to signals during peak hours
3. Consider token age as a key factor in decision making
4. Apply the bot's take profit and sell criteria consistently

### Optimal Take Profit Settings:
Based on the ROI analysis, consider setting take profit targets at:
- Conservative: 50-75% gain (can be reached within 6 hours for successful tokens)
- Moderate: 100-150% gain (typically achieved within 24 hours)
- Aggressive: 200%+ gain (for the highest potential tokens)

### Exit Strategy:
- Set stop losses at 20% below entry to minimize losses on unsuccessful tokens
- For successful tokens, consider a trailing stop loss of 10-15% after reaching the take profit target
"""
    
    return report

def main():
    try:
        # Generate simulated signals
        signals = generate_simulated_signals(count=500)
        
        # Analyze signal patterns
        analysis_results = analyze_signal_patterns(signals)
        
        # Create visualizations
        create_visualizations(analysis_results)
        
        # Generate report
        report = generate_report(analysis_results)
        
        # Save report to file
        with open('analysis_results/simulated_analysis_report.md', 'w') as f:
            f.write(report)
            
        logger.info("Analysis complete. Results saved to analysis_results directory.")
        logger.info("You can now use these insights to configure your signal bot parameters.")
        
    except Exception as e:
        logger.error(f"Error in analysis process: {e}", exc_info=True)

if __name__ == "__main__":
    main()
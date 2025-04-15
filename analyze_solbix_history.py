"""
Solbix Signal History Analyzer

This script retrieves and analyzes historical signal messages from the Solbix channel.
It processes the last 1000 signals and generates insights about performance patterns.
"""

import os
import asyncio
import logging
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from telethon import TelegramClient
from telethon.tl.types import Channel, Message
from config import TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE, TARGET_CHANNEL
from message_parser import parse_signal_message

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Ensure output directories exist
os.makedirs('analysis_results', exist_ok=True)

async def get_historical_messages(limit=1000):
    """
    Retrieve historical messages from the target channel
    
    Parameters:
    - limit: Maximum number of messages to retrieve
    
    Returns:
    - list: Retrieved messages
    """
    logger.info(f"Retrieving the last {limit} messages from {TARGET_CHANNEL}")
    
    try:
        # Use a persistent session name for authentication
        session_name = 'memecoin_signal_bot'
        
        # Create a client with the session
        client = TelegramClient(session_name, TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect to Telegram
        await client.connect()
        
        # Check if we're authorized
        if not await client.is_user_authorized():
            logger.error("Not authenticated. Please run telegram_session_setup.py first.")
            await client.disconnect()
            return []
        
        # Get the channel entity
        channel = await client.get_entity(TARGET_CHANNEL)
        logger.info(f"Found channel: {getattr(channel, 'title', TARGET_CHANNEL)}")
        
        # Get messages
        messages = await client.get_messages(channel, limit=limit)
        logger.info(f"Retrieved {len(messages)} messages from {TARGET_CHANNEL}")
        
        # Disconnect and return
        await client.disconnect()
        return messages
        
    except Exception as e:
        logger.error(f"Error retrieving historical messages: {e}", exc_info=True)
        return []

def parse_messages(messages):
    """
    Parse the retrieved messages into structured data
    
    Parameters:
    - messages: List of message objects
    
    Returns:
    - list: List of parsed signal data
    """
    logger.info("Parsing messages")
    parsed_data = []
    
    for msg in messages:
        if not msg.text:
            continue
            
        try:
            # Only process messages that look like signals
            if "🚀" in msg.text or "signal" in msg.text.lower() or "alert" in msg.text.lower():
                signal_data = parse_signal_message(msg.text)
                
                if signal_data:
                    # Add message date
                    signal_data['message_date'] = msg.date
                    parsed_data.append(signal_data)
                    
        except Exception as e:
            logger.error(f"Error parsing message: {e}")
            continue
    
    logger.info(f"Successfully parsed {len(parsed_data)} signals")
    return parsed_data

def analyze_token_performance(parsed_data):
    """
    Analyze token performance trends from historical data
    
    Parameters:
    - parsed_data: List of parsed signal data
    
    Returns:
    - dict: Analysis results
    """
    logger.info("Analyzing token performance")
    
    # Convert to DataFrame for easier analysis
    df = pd.DataFrame(parsed_data)
    
    # Basic statistics
    total_signals = len(df)
    
    # Analyze patterns by time of day
    if 'message_date' in df.columns:
        df['hour'] = df['message_date'].apply(lambda x: x.hour)
        hourly_distribution = df.groupby('hour').size()
        
        # Find best performing time periods
        # This would require follow-up data on performance
        
    # Analyze by market cap range
    if 'market_cap' in df.columns:
        df['market_cap_range'] = pd.cut(
            df['market_cap'], 
            bins=[0, 50000, 200000, 500000, 1000000, float('inf')],
            labels=['<50K', '50K-200K', '200K-500K', '500K-1M', '>1M']
        )
        market_cap_distribution = df.groupby('market_cap_range').size()
        
    # Analyze by token age
    if 'token_age' in df.columns:
        # Extract numeric age value and unit
        df['age_value'] = df['token_age'].str.extract('(\d+)').astype(float)
        df['age_unit'] = df['token_age'].str.extract('(\D+)').astype(str)
        
        # Convert all to hours for standardization
        def standardize_age(row):
            if 'minute' in row['age_unit']:
                return row['age_value'] / 60
            elif 'hour' in row['age_unit']:
                return row['age_value']
            elif 'day' in row['age_unit']:
                return row['age_value'] * 24
            else:
                return None
                
        df['age_hours'] = df.apply(standardize_age, axis=1)
        
        # Create age categories
        df['age_category'] = pd.cut(
            df['age_hours'],
            bins=[0, 1, 6, 24, 72, float('inf')],
            labels=['<1h', '1-6h', '6-24h', '1-3d', '>3d']
        )
        age_distribution = df.groupby('age_category').size()
    
    # Integration with other features if available
    # We can enhance this as we gather more data
    
    # Compile and return results
    results = {
        'total_signals': total_signals,
        'hourly_distribution': hourly_distribution.to_dict() if 'hour' in df.columns else {},
        'market_cap_distribution': market_cap_distribution.to_dict() if 'market_cap' in df.columns else {},
        'age_distribution': age_distribution.to_dict() if 'age_category' in df.columns else {}
    }
    
    return results

def create_visualizations(analysis_results):
    """
    Create visualizations of the analysis results
    
    Parameters:
    - analysis_results: Dictionary of analysis results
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

def generate_report(analysis_results):
    """
    Generate a comprehensive analysis report
    
    Parameters:
    - analysis_results: Dictionary of analysis results
    
    Returns:
    - str: Formatted report
    """
    logger.info("Generating analysis report")
    
    report = f"""# Solbix Signal Analysis Report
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
    
    # Add general recommendations
    report += """
### Trading Strategy Recommendations:
1. Focus on tokens in the optimal market cap range
2. Pay special attention to signals during peak hours
3. Consider token age as a key factor in decision making
4. Apply the bot's take profit and sell criteria consistently
"""
    
    return report

async def main():
    """Main function to run the Solbix history analyzer"""
    try:
        # Check for Telegram API credentials
        if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
            logger.error("Telegram API credentials not available. Cannot proceed with historical analysis.")
            return
            
        # Get historical messages
        messages = await get_historical_messages(limit=1000)
        
        if not messages:
            logger.error("No messages retrieved. Cannot proceed with analysis.")
            return
            
        # Parse messages
        parsed_data = parse_messages(messages)
        
        if not parsed_data:
            logger.error("No signals could be parsed from the messages. Cannot proceed with analysis.")
            return
            
        # Analyze token performance
        analysis_results = analyze_token_performance(parsed_data)
        
        # Create visualizations
        create_visualizations(analysis_results)
        
        # Generate report
        report = generate_report(analysis_results)
        
        # Save report to file
        with open('analysis_results/solbix_analysis_report.md', 'w') as f:
            f.write(report)
            
        logger.info("Analysis complete. Results saved to analysis_results directory.")
        
    except Exception as e:
        logger.error(f"Error in analysis process: {e}", exc_info=True)

if __name__ == "__main__":
    asyncio.run(main())
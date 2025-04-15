"""
Test Signal Cycle

This script runs a full test of the signal cycle:
1. Detects a token based on enhanced criteria
2. Sends buy signal
3. Tracks performance
4. Sends take profit signal
5. Sends sell signal
"""

import logging
import os
import json
import random
import time
from datetime import datetime, timedelta

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import the components we need
from simplified_telegram_bot import (
    send_buy_signal,
    send_take_profit_signal,
    send_sell_signal,
    test_send_message
)

def load_token_data():
    """Load token data from the simulated dataset"""
    try:
        # Try to load the filtered tokens
        if os.path.exists('data/simulated_signals.json'):
            with open('data/simulated_signals.json', 'r') as f:
                all_tokens = json.load(f)
                
            # Filter to get only the tokens that match our criteria
            filtered_tokens = []
            for token in all_tokens:
                if (
                    token['market_cap'] >= 70000 and
                    token['market_cap'] <= 11000000 and
                    token['vol_5min'] >= 10000 and
                    token['top_holder_pct'] <= 35 and
                    token['confidence_score'] >= 70 and
                    token['social_score'] >= 50 and
                    token['risk_level'] <= 2 and
                    token['liquidity_burned'] and
                    token['mint_disabled'] and
                    token['is_successful']
                ):
                    filtered_tokens.append(token)
            
            if filtered_tokens:
                # Randomly select one of the filtered tokens
                return random.choice(filtered_tokens)
            else:
                logger.warning("No matching tokens found in the dataset")
                return None
        else:
            logger.error("Simulated signals file not found. Run enhanced_signal_analyzer.py first.")
            return None
    except Exception as e:
        logger.error(f"Error loading token data: {e}")
        return None

def generate_sample_token():
    """Generate a sample token if no data is available"""
    return {
        'name': 'PumpRocket',
        'symbol': 'PUMP',
        'address': 'SOLANA1234567890abcdefghijklmnopqrstuvwxyz123456',
        'market_cap': 500000,
        'vol_5min': 30000,
        'token_age': '12 hours',
        'min_target_mc': 2000000,
        'max_target_mc': 5000000,
        'confidence_score': 85,
        'social_score': 75,
        'risk_level': 2,
        'liquidity_burned': True,
        'mint_disabled': True,
        'has_viral_content': True,
        'price_correlates_social': True
    }

def simulate_token_performance(token, hours=48):
    """
    Simulate token performance over time
    
    Parameters:
    - token: The token data
    - hours: Number of hours to simulate
    
    Returns:
    - performance_data: List of performance data points
    """
    performance_data = []
    
    # Initial market cap
    initial_mc = token['market_cap']
    current_mc = initial_mc
    
    # Generate a realistic growth curve for a successful token
    # Exponential growth in first phase, then stabilization or decline
    
    # Hours until peak (random between 6 and 24 hours)
    peak_hour = random.randint(6, 24)
    
    # Target multiplier at peak (between 2x and 8x)
    peak_multiplier = random.uniform(2.0, 8.0)
    
    # Take profit around 100% gain (2x)
    take_profit_multiplier = 2.0
    take_profit_hour = 0
    take_profit_detected = False
    
    # Hourly data points
    for hour in range(hours):
        # Calculate market cap based on time
        if hour <= peak_hour:
            # Growth phase - exponential curve to peak
            progress = hour / peak_hour
            multiplier = 1.0 + (peak_multiplier - 1.0) * (progress ** 1.5)
        else:
            # Post-peak phase (random between decline, stability, or continued slower growth)
            post_peak_scenario = random.random()
            
            if post_peak_scenario < 0.4:  # 40% chance of decline
                # Decline phase, gradually dropping
                decay_rate = random.uniform(0.97, 0.995)  # 0.5% to 3% drop per hour
                multiplier = peak_multiplier * (decay_rate ** (hour - peak_hour))
            elif post_peak_scenario < 0.7:  # 30% chance of stability
                # Stability phase with minor fluctuations
                fluctuation = random.uniform(0.98, 1.02)  # +/- 2% fluctuation
                multiplier = peak_multiplier * fluctuation
            else:  # 30% chance of continued growth
                # Continued growth but at slower rate
                extra_growth = random.uniform(0.002, 0.01) * (hour - peak_hour)  # 0.2% to 1% per hour
                multiplier = peak_multiplier * (1.0 + extra_growth)
        
        # Calculate current market cap
        current_mc = initial_mc * multiplier
        
        # Calculate volume (correlated with price change)
        volume_change = (current_mc / initial_mc - 1) * 100  # percent change
        
        # Add some random noise to volume
        volume_change = volume_change * random.uniform(0.8, 1.2)
        
        # Check for take profit condition around 2x
        if not take_profit_detected and multiplier >= take_profit_multiplier:
            take_profit_hour = hour
            take_profit_detected = True
        
        # Generate data point
        data_point = {
            'hour': hour,
            'market_cap': current_mc,
            'price_change': (current_mc / initial_mc - 1) * 100,  # percent change
            'volume_change': volume_change,
            'price_change_rate': random.uniform(-0.1, 0.5) if hour < peak_hour else random.uniform(-0.5, 0.1),
            'social_score_change': random.uniform(-5, 15) if hour < peak_hour else random.uniform(-10, 5),
            'take_profit_point': hour == take_profit_hour
        }
        
        performance_data.append(data_point)
    
    return performance_data

def run_token_signal_cycle():
    """Run a complete signal cycle for a token"""
    
    # Step 1: Check if Telegram connection is working
    logger.info("Testing Telegram connection...")
    if not test_send_message():
        logger.error("Failed to connect to Telegram. Please check your API keys.")
        return False
    
    # Step 2: Get a token that passes our criteria
    logger.info("Loading token data...")
    token = load_token_data()
    
    if not token:
        logger.warning("Using sample token data since no matching token was found")
        token = generate_sample_token()
    
    logger.info(f"Selected token: {token['name']} ({token['symbol']})")
    
    # Step 3: Send buy signal
    logger.info("Sending buy signal...")
    buy_signal_sent = send_buy_signal(token)
    
    if not buy_signal_sent:
        logger.error("Failed to send buy signal")
        return False
    
    # Step 4: Simulate token performance
    logger.info("Simulating token performance...")
    performance_data = simulate_token_performance(token)
    
    # Step 5: Find the take profit point
    take_profit_index = -1
    for i, data in enumerate(performance_data):
        if data.get('take_profit_point'):
            take_profit_index = i
            break
    
    if take_profit_index < 0:
        logger.warning("No take profit point found in simulation, using middle point")
        take_profit_index = len(performance_data) // 2
    
    # Wait for 3 seconds to simulate time passing
    logger.info("Waiting for token performance...")
    time.sleep(3)
    
    # Step 6: Send take profit signal
    take_profit_data = performance_data[take_profit_index]
    performance = {
        'entry_mc': token['market_cap'],
        'current_mc': take_profit_data['market_cap'],
        'price_change': take_profit_data['price_change'],
        'take_out_percent': 30,  # Take out 30% at this point
        'new_min_target': token['market_cap'] * 3,  # 3x from entry
        'new_max_target': token['market_cap'] * 6,  # 6x from entry
        'updated_confidence': min(100, token['confidence_score'] * 1.1),  # 10% higher confidence
        'social_score': min(100, token['social_score'] + take_profit_data['social_score_change']),
        'token_id': token.get('id', 1)  # For deterministic reason selection
    }
    
    logger.info("Sending take profit signal...")
    logger.info(f"Current gain: {take_profit_data['price_change']:.2f}%")
    take_profit_sent = send_take_profit_signal(token, performance)
    
    if not take_profit_sent:
        logger.error("Failed to send take profit signal")
        return False
    
    # Wait for 3 more seconds
    logger.info("Continuing to track token performance...")
    time.sleep(3)
    
    # Step 7: Send sell signal
    sell_index = len(performance_data) - 1  # Last data point
    sell_data = performance_data[sell_index]
    
    performance = {
        'entry_mc': token['market_cap'],
        'current_mc': sell_data['market_cap'],
        'price_change': sell_data['price_change'],
        'volume_change': sell_data['volume_change'],
        'price_change_rate': sell_data['price_change_rate'],
        'social_score_change': sell_data['social_score_change'],
        'previous_take_profit': 30,  # From above
        'take_profit_x': take_profit_data['market_cap'] / token['market_cap'],
        'token_id': token.get('id', 1)  # For deterministic reason selection
    }
    
    logger.info("Sending sell signal...")
    logger.info(f"Final gain: {sell_data['price_change']:.2f}%")
    sell_sent = send_sell_signal(token, performance)
    
    if not sell_sent:
        logger.error("Failed to send sell signal")
        return False
    
    logger.info("Signal cycle complete!")
    return True

if __name__ == "__main__":
    logger.info("Starting signal cycle test...")
    result = run_token_signal_cycle()
    
    if result:
        logger.info("✅ Test completed successfully!")
    else:
        logger.error("❌ Test failed!")
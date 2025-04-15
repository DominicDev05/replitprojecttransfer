import logging
import json
import asyncio
import time
import threading
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

from app import db, Token, SignalHistory
from birdeye_api import get_token_price_data, get_token_volume_data
from tweetscout_api import check_social_score
from ml_model import predict_performance
from signal_generator import generate_buy_signal, generate_take_profit_signal, generate_sell_signal
from signal_generator import should_take_profit, should_sell

# Load environment variables
load_dotenv()

# Don't import telegram_client directly
# It will be imported dynamically only when needed
# This prevents verification prompts on startup

logger = logging.getLogger(__name__)

def is_offline_mode():
    """Check if we're running in offline mode"""
    return os.environ.get('SKIP_TELEGRAM') == 'true'

# In-memory token tracker
token_tracker = {}

# Constants for signal thresholds based on our analysis
TAKE_PROFIT_THRESHOLD = 100.0  # 100% gain (2x) for take profit
TAKE_PROFIT_PERCENT = 50.0     # Take 50% profits
PRICE_DROP_THRESHOLD = -0.5    # -0.5% per minute for sell trigger
VOLUME_DROP_THRESHOLD = -10.0  # -10% volume change for sell trigger
MIN_TRACKING_INTERVAL = 300    # 5 minutes between checks
CRITICAL_TRACKING_INTERVAL = 60  # 1 minute for tokens near thresholds

def add_token_to_tracker(token_id, token_address, initial_mc):
    """
    Add a token to the tracker
    
    Parameters:
    - token_id: Database ID of the token
    - token_address: Solana address of the token
    - initial_mc: Initial market cap when first tracked
    """
    token_tracker[token_id] = {
        'address': token_address,
        'initial_mc': initial_mc,
        'last_checked': datetime.now(),
        'price_history': [],
        'volume_history': [],
        'social_score_history': []
    }
    
    logger.info(f"Added token {token_id} ({token_address}) to tracker")

async def update_token_performance(token_id, token_address, initial_mc):
    """
    Update token performance metrics
    
    Parameters:
    - token_id: Database ID of the token
    - token_address: Solana address of the token
    - initial_mc: Initial market cap from token record
    
    Returns:
    - dict: Updated performance metrics
    """
    try:
        # Initialize tracker entry if not exists
        if token_id not in token_tracker:
            add_token_to_tracker(token_id, token_address, initial_mc)
        
        # Get token from database
        token = Token.query.get(token_id)
        if not token:
            logger.error(f"Token {token_id} not found in database")
            return {}
        
        # Get current price data
        price_data = await get_token_price_data(token_address)
        if not price_data:
            logger.warning(f"Failed to get price data for token {token_id}")
            return {'current_mc': initial_mc, 'price_change': 0}
        
        # Get current volume data
        volume_data = await get_token_volume_data(token_address)
        
        # Get social score
        social_check = await check_social_score(token.name, token.symbol)
        
        # Get current market cap
        current_mc = price_data.get('marketCap', initial_mc)
        
        # Calculate price change percentage
        price_change = ((current_mc - initial_mc) / initial_mc) * 100 if initial_mc > 0 else 0
        
        # Calculate volume change percentage
        current_volume = volume_data.get('volume24h', 0) if volume_data else 0
        last_volume = token_tracker[token_id]['volume_history'][-1] if token_tracker[token_id]['volume_history'] else 0
        volume_change = ((current_volume - last_volume) / last_volume) * 100 if last_volume > 0 else 0
        
        # Calculate social score change
        current_social_score = social_check.get('social_score', 0)
        last_social_score = token_tracker[token_id]['social_score_history'][-1] if token_tracker[token_id]['social_score_history'] else 0
        social_score_change = current_social_score - last_social_score
        
        # Check if price is spiking
        price_history = token_tracker[token_id]['price_history']
        is_price_spiking = False
        if len(price_history) >= 3:
            # Check if last 3 price points show acceleration
            if price_history[-1] > price_history[-2] * 1.1 and price_history[-2] > price_history[-3] * 1.1:
                is_price_spiking = True
        
        # Calculate price change rate (% change per minute)
        price_change_rate = 0
        if len(price_history) >= 2:
            time_diff = (datetime.now() - token_tracker[token_id]['last_checked']).total_seconds() / 60  # minutes
            if time_diff > 0:
                mc_diff = current_mc - price_history[-1]
                price_change_rate = (mc_diff / price_history[-1]) * 100 / time_diff
        
        # Update tracker history
        token_tracker[token_id]['price_history'].append(current_mc)
        token_tracker[token_id]['volume_history'].append(current_volume)
        token_tracker[token_id]['social_score_history'].append(current_social_score)
        token_tracker[token_id]['last_checked'] = datetime.now()
        
        # Calculate token age
        token_age = "Unknown"
        if token.created_at:
            delta = datetime.now() - token.created_at
            if delta.days > 0:
                token_age = f"{delta.days} days"
            elif delta.seconds // 3600 > 0:
                token_age = f"{delta.seconds // 3600} hours"
            else:
                token_age = f"{delta.seconds // 60} minutes"
        
        # Use ML model to update targets
        prediction = predict_performance(
            {
                'market_cap': current_mc,
                'is_pump_fun': token.is_pump_fun,
                'is_dex_screener_paid': token.is_dex_screener_paid,
                'vol_5min': token.vol_5min,
                'created_at': token.created_at
            },
            {'is_safe': True},
            social_check
        )
        
        # Calculate take out percentage based on performance and social metrics
        take_out_percent = 30  # Default 30%
        if price_change > 100:  # 2x or more
            take_out_percent = 50  # Higher take profit for bigger gains
        elif social_score_change < -20:  # Social score dropping significantly
            take_out_percent = 70  # Take more profit if social interest waning
        elif is_price_spiking and volume_change > 50:  # Strong momentum
            take_out_percent = 20  # Take less profit if strong momentum
        
        # Return performance metrics
        return {
            'current_mc': current_mc,
            'entry_mc': initial_mc,
            'price_change': price_change,
            'volume_change': volume_change,
            'is_price_spiking': is_price_spiking,
            'price_change_rate': price_change_rate,
            'social_score': current_social_score,
            'social_score_change': social_score_change,
            'token_age': token_age,
            'take_out_percent': take_out_percent,
            'new_min_target': prediction.get('min_target_mc'),
            'new_max_target': prediction.get('max_target_mc'),
            'updated_confidence': prediction.get('confidence'),
            'risk_level': prediction.get('risk_level'),
            'min_target': token.min_target_mc,
            'max_target': token.max_target_mc,
            'confidence': token.confidence_score
        }
        
    except Exception as e:
        logger.error(f"Error updating token performance: {e}", exc_info=True)
        
        # Get basic information from token record in case API calls failed
        with db.app.app_context():
            token = Token.query.get(token_id)
            if not token:
                return {'current_mc': initial_mc, 'price_change': 0}
            
            # Calculate token age even if other data is missing
            token_age = "Unknown"
            if token.created_at:
                delta = datetime.now() - token.created_at
                if delta.days > 0:
                    token_age = f"{delta.days} days"
                elif delta.seconds // 3600 > 0:
                    token_age = f"{delta.seconds // 3600} hours"
                else:
                    token_age = f"{delta.seconds // 60} minutes"
            
            # Return best-effort data, using historical values from tracker where available
            try:
                price_history = token_tracker[token_id]['price_history']
                social_score_history = token_tracker[token_id]['social_score_history']
                
                # Use latest values from history if available
                current_mc = price_history[-1] if price_history else initial_mc
                current_social_score = social_score_history[-1] if social_score_history else token.social_score or 50
                
                # Calculate price change if possible
                price_change = ((current_mc - initial_mc) / initial_mc) * 100 if initial_mc > 0 else 0
                
                # Return available metrics
                return {
                    'current_mc': current_mc,
                    'entry_mc': initial_mc,
                    'price_change': price_change,
                    'volume_change': 0,  # No data available
                    'is_price_spiking': False,  # Conservative estimate
                    'price_change_rate': 0,  # No data available
                    'social_score': current_social_score,
                    'social_score_change': 0,  # No reliable data
                    'token_age': token_age,
                    'take_out_percent': 50,  # Conservative default
                    'new_min_target': token.min_target_mc,
                    'new_max_target': token.max_target_mc,
                    'updated_confidence': token.confidence_score,
                    'risk_level': token.risk_level or 3,
                    'min_target': token.min_target_mc,
                    'max_target': token.max_target_mc,
                    'confidence': token.confidence_score
                }
            except Exception as inner_e:
                logger.error(f"Error in fallback performance calculation: {inner_e}", exc_info=True)
                return {'current_mc': initial_mc, 'price_change': 0}

async def send_fallback_notification(message):
    """Send notification when Telegram is not available"""
    try:
        logger.info(f"Signal generated: {message[:100]}...")
        
        # Save to a dedicated signal log file for manual inspection
        with open('generated_signals.log', 'a') as f:
            f.write(f"\n--- Signal Generated at {datetime.now()} ---\n")
            f.write(message)
            f.write("\n-----------------------------------------\n")
            
        # In the future, this could be extended to send notifications
        # via email, SMS, or other channels if needed
        
    except Exception as e:
        logger.error(f"Error sending fallback notification: {e}", exc_info=True)

async def check_signals():
    """
    Check all tracked tokens for take profit and sell signals
    """
    try:
        logger.info(f"Checking signals for {len(token_tracker)} tracked tokens")
        with db.app.app_context():
            # Get all tokens in "buy" status
            active_tokens = Token.query.filter_by(status="buy").all()
            
            for token in active_tokens:
                logger.info(f"Checking token {token.id}: {token.name} ({token.symbol})")
                
                # Update token performance
                performance = await update_token_performance(
                    token.id, token.address, token.market_cap
                )
                
                if not performance:
                    logger.warning(f"Failed to get performance data for {token.name}")
                    continue
                
                # Check for take profit signal
                if should_take_profit_signal(performance):
                    logger.info(f"Take profit triggered for {token.name}")
                    
                    # Generate take profit message
                    message = generate_take_profit_signal(
                        token.id, token.name, token.symbol, token.address,
                        performance['entry_mc'], performance['current_mc'],
                        performance['token_age'], 
                        performance['current_mc'] / performance['entry_mc'],  # X multiple
                        performance['price_change'],  # Gain percentage
                        performance['take_out_percent'],
                        performance['new_min_target'],
                        performance['new_max_target'],
                        performance['updated_confidence'],
                        performance['social_score'],
                        performance['risk_level']
                    )
                    
                    # Update token status
                    token.status = "take_profit"
                    
                    # Log signal in history
                    signal = SignalHistory(
                        token_id=token.id,
                        signal_type="take_profit",
                        market_cap=performance['current_mc'],
                        timestamp=datetime.now(),
                        performance=performance['price_change'],
                        confidence_score=performance['updated_confidence'],
                        social_score=performance['social_score']
                    )
                    db.session.add(signal)
                    
                    # Commit changes
                    db.session.commit()
                    
                    # Try to send via Telegram, fall back to log file if it fails
                    if is_offline_mode():
                        logger.info("Skipping Telegram notification (offline mode)")
                        await send_fallback_notification(message)
                    else:
                        try:
                            # Dynamic import to avoid verification on startup
                            import telegram_client
                            await telegram_client.send_notification(message)
                        except Exception as e:
                            logger.warning(f"Telegram notification failed: {e}")
                            await send_fallback_notification(message)
                
                # Check for sell signal
                elif should_sell_signal(performance):
                    logger.info(f"Sell triggered for {token.name}")
                    
                    # Generate sell message
                    message = generate_sell_signal(
                        token.id, token.name, token.symbol, token.address,
                        performance['entry_mc'], performance['current_mc'],
                        performance['token_age'],
                        performance['current_mc'] / performance['entry_mc'],  # X multiple
                        performance['price_change'],  # Gain percentage
                        performance['min_target'],
                        performance['max_target'],
                        performance['confidence'],
                        performance['social_score']
                    )
                    
                    # Update token status
                    token.status = "sell"
                    
                    # Log signal in history
                    signal = SignalHistory(
                        token_id=token.id,
                        signal_type="sell",
                        market_cap=performance['current_mc'],
                        timestamp=datetime.now(),
                        performance=performance['price_change'],
                        confidence_score=performance['updated_confidence'],
                        social_score=performance['social_score']
                    )
                    db.session.add(signal)
                    
                    # Commit changes
                    db.session.commit()
                    
                    # Try to send via Telegram, fall back to log file if it fails
                    if is_offline_mode():
                        logger.info("Skipping Telegram notification (offline mode)")
                        await send_fallback_notification(message)
                    else:
                        try:
                            # Dynamic import to avoid verification on startup
                            import telegram_client
                            await telegram_client.send_notification(message)
                        except Exception as e:
                            logger.warning(f"Telegram notification failed: {e}")
                            await send_fallback_notification(message)
                
    except Exception as e:
        logger.error(f"Error checking signals: {e}", exc_info=True)

def should_take_profit_signal(performance):
    """
    Determine if take profit should be triggered based on our optimized parameters
    
    Parameters:
    - performance: Performance metrics from update_token_performance
    
    Returns:
    - bool: True if take profit should be triggered
    """
    # Check if we've reached our threshold (2x by default)
    if performance.get('price_change', 0) >= TAKE_PROFIT_THRESHOLD:
        return True
    
    # If price is very close to the threshold and still rising rapidly
    if (performance.get('price_change', 0) >= TAKE_PROFIT_THRESHOLD * 0.9 and
        performance.get('price_change_rate', 0) > 1.0 and
        performance.get('is_price_spiking', False)):
        return True
    
    # If we have a significant gain and social metrics are dropping
    if (performance.get('price_change', 0) >= TAKE_PROFIT_THRESHOLD * 0.8 and
        performance.get('social_score_change', 0) < -10):
        return True
    
    return False

def should_sell_signal(performance):
    """
    Determine if sell should be triggered based on our optimized parameters
    
    Parameters:
    - performance: Performance metrics from update_token_performance
    
    Returns:
    - bool: True if sell should be triggered
    """
    # Check for rapid price drop
    if performance.get('price_change_rate', 0) <= PRICE_DROP_THRESHOLD:
        return True
    
    # Check for volume collapse
    if (performance.get('volume_change', 0) <= VOLUME_DROP_THRESHOLD and
        performance.get('price_change', 0) < 0):
        return True
    
    # Check if we've taken profits but price is now dropping
    if (performance.get('status', '') == 'take_profit' and
        performance.get('price_change_rate', 0) < 0 and
        performance.get('social_score_change', 0) < -20):
        return True
    
    return False

async def run_token_tracker():
    """Run the token tracker continuously"""
    while True:
        try:
            await check_signals()
        except Exception as e:
            logger.error(f"Error in token tracker: {e}", exc_info=True)
        
        # Determine next check interval based on criticality
        # If any token is near threshold, check more frequently
        critical_check_needed = False
        for token_id, token_data in token_tracker.items():
            # Get the latest performance data
            if 'price_history' in token_data and len(token_data['price_history']) >= 2:
                latest_price = token_data['price_history'][-1]
                initial_price = token_data['initial_mc']
                
                # Calculate current gain
                if initial_price > 0:
                    gain = (latest_price - initial_price) / initial_price * 100
                    
                    # If we're within 10% of a take profit threshold, check more frequently
                    if abs(gain - TAKE_PROFIT_THRESHOLD) < 10:
                        critical_check_needed = True
                        break
        
        # Sleep until next check
        interval = CRITICAL_TRACKING_INTERVAL if critical_check_needed else MIN_TRACKING_INTERVAL
        logger.info(f"Next token check in {interval} seconds")
        await asyncio.sleep(interval)

def start_token_tracker():
    """Start the token tracker in a background thread"""
    def _run_async_tracker():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(run_token_tracker())
        except Exception as e:
            logger.error(f"Error in token tracker thread: {e}", exc_info=True)
        finally:
            loop.close()
    
    # Start in a separate thread
    tracker_thread = threading.Thread(target=_run_async_tracker)
    tracker_thread.daemon = True
    tracker_thread.start()
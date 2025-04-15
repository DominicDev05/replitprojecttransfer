import logging
import json
import asyncio
from datetime import datetime
import os

from app import db, Token, SignalHistory
from birdeye_api import get_token_price_data, get_token_volume_data
from tweetscout_api import check_social_score
from ml_model import predict_performance

logger = logging.getLogger(__name__)

# In-memory token tracker
token_tracker = {}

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
        return {'current_mc': initial_mc, 'price_change': 0}

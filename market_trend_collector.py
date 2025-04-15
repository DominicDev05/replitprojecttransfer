"""
Market Trend Collector

This module collects real-time market trend data from Birdeye API for tokens
tracked in our database and prepares the data for visualization.
"""

import asyncio
import logging
import threading
from datetime import datetime, timedelta
import json
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from app import db, Token
from birdeye_api import get_token_price_data, get_token_volume_data

logger = logging.getLogger(__name__)

# Global cache for market trend data
market_trends = {
    'timestamps': [],
    'tokens': {},
    'market_caps': {},
    'volumes': {},
    'price_changes': {},
    'volume_changes': {}
}

# Time interval settings
TREND_DATA_MAX_POINTS = 48  # Store up to 48 data points (8 hours at 10-minute intervals)
TREND_DATA_INTERVAL = 600  # Update every 10 minutes

async def get_token_market_data(token_address):
    """
    Get market data for a specific token
    
    Parameters:
    - token_address: Solana token address
    
    Returns:
    - dict: Market data including price, market cap, volume
    """
    try:
        price_data = await get_token_price_data(token_address)
        volume_data = await get_token_volume_data(token_address)
        
        if not price_data:
            return None
            
        return {
            'price': price_data.get('price', 0),
            'market_cap': price_data.get('marketCap', 0),
            'volume': volume_data.get('volume24h', 0) if volume_data else 0,
            'timestamp': datetime.now()
        }
    except Exception as e:
        logger.error(f"Error getting market data for {token_address}: {e}")
        return None

def calculate_changes(current_data, previous_data):
    """
    Calculate percentage changes between two data points
    
    Parameters:
    - current_data: Current market data
    - previous_data: Previous market data
    
    Returns:
    - dict: Calculated percentage changes
    """
    if not previous_data or not current_data:
        return {'market_cap_change': 0, 'volume_change': 0}
        
    prev_mc = previous_data.get('market_cap', 0)
    curr_mc = current_data.get('market_cap', 0)
    
    prev_vol = previous_data.get('volume', 0)
    curr_vol = current_data.get('volume', 0)
    
    mc_change = ((curr_mc - prev_mc) / prev_mc * 100) if prev_mc > 0 else 0
    vol_change = ((curr_vol - prev_vol) / prev_vol * 100) if prev_vol > 0 else 0
    
    return {
        'market_cap_change': mc_change,
        'volume_change': vol_change
    }

async def collect_market_trends():
    """
    Collect market trend data for all tracked tokens
    """
    global market_trends
    
    try:
        from app import app
        with app.app_context():
            # Get active tokens from database
            tokens = Token.query.filter(Token.status.in_(["buy", "take_profit"])).all()
            
            # Skip if no tokens to track
            if not tokens:
                logger.info("No active tokens to track for market trends")
                return
                
            # Add current timestamp
            current_time = datetime.now()
            market_trends['timestamps'].append(current_time.strftime("%H:%M"))
            
            # Trim timestamps list if it exceeds max points
            if len(market_trends['timestamps']) > TREND_DATA_MAX_POINTS:
                market_trends['timestamps'] = market_trends['timestamps'][-TREND_DATA_MAX_POINTS:]
                
            # Process each token
            for token in tokens:
                token_id = str(token.id)
                token_data = await get_token_market_data(token.address)
                
                if not token_data:
                    continue
                
                # Initialize token data if not exists
                if token_id not in market_trends['tokens']:
                    market_trends['tokens'][token_id] = {
                        'name': token.name,
                        'symbol': token.symbol,
                        'address': token.address
                    }
                    market_trends['market_caps'][token_id] = []
                    market_trends['volumes'][token_id] = []
                    market_trends['price_changes'][token_id] = []
                    market_trends['volume_changes'][token_id] = []
                
                # Add current data
                market_trends['market_caps'][token_id].append(token_data['market_cap'])
                market_trends['volumes'][token_id].append(token_data['volume'])
                
                # Trim data if it exceeds max points
                if len(market_trends['market_caps'][token_id]) > TREND_DATA_MAX_POINTS:
                    market_trends['market_caps'][token_id] = market_trends['market_caps'][token_id][-TREND_DATA_MAX_POINTS:]
                    market_trends['volumes'][token_id] = market_trends['volumes'][token_id][-TREND_DATA_MAX_POINTS:]
                
                # Calculate changes if we have at least two data points
                if len(market_trends['market_caps'][token_id]) >= 2:
                    current_data = {
                        'market_cap': market_trends['market_caps'][token_id][-1],
                        'volume': market_trends['volumes'][token_id][-1]
                    }
                    previous_data = {
                        'market_cap': market_trends['market_caps'][token_id][-2],
                        'volume': market_trends['volumes'][token_id][-2]
                    }
                    
                    changes = calculate_changes(current_data, previous_data)
                    market_trends['price_changes'][token_id].append(changes['market_cap_change'])
                    market_trends['volume_changes'][token_id].append(changes['volume_change'])
                    
                    # Trim change data if it exceeds max points
                    if len(market_trends['price_changes'][token_id]) > TREND_DATA_MAX_POINTS - 1:  # One less point for changes
                        market_trends['price_changes'][token_id] = market_trends['price_changes'][token_id][-(TREND_DATA_MAX_POINTS-1):]
                        market_trends['volume_changes'][token_id] = market_trends['volume_changes'][token_id][-(TREND_DATA_MAX_POINTS-1):]
                    
            # Save trends to file for persistence
            save_trend_data()
            
    except Exception as e:
        logger.error(f"Error collecting market trends: {e}", exc_info=True)

def save_trend_data():
    """Save trend data to a JSON file for persistence"""
    try:
        with open('data/market_trends.json', 'w') as f:
            json.dump(market_trends, f, indent=2, default=str)
        logger.debug("Market trend data saved to file")
    except Exception as e:
        logger.error(f"Error saving market trends: {e}")

def load_trend_data():
    """Load trend data from JSON file"""
    global market_trends
    try:
        if os.path.exists('data/market_trends.json'):
            with open('data/market_trends.json', 'r') as f:
                market_trends = json.load(f)
            logger.info("Loaded market trend data from file")
    except Exception as e:
        logger.error(f"Error loading market trends: {e}")
        # Initialize empty trends
        market_trends = {
            'timestamps': [],
            'tokens': {},
            'market_caps': {},
            'volumes': {},
            'price_changes': {},
            'volume_changes': {}
        }

def get_trends_data():
    """Get market trend data for the frontend"""
    return market_trends

async def run_trend_collector():
    """Run market trend collector continuously"""
    # Ensure data directory exists
    os.makedirs('data', exist_ok=True)
    
    # Load existing trend data if available
    load_trend_data()
    
    logger.info("Market trend collector started")
    while True:
        try:
            await collect_market_trends()
            logger.debug("Market trends collected")
        except Exception as e:
            logger.error(f"Error in market trend collector: {e}", exc_info=True)
        
        # Wait for next collection interval
        await asyncio.sleep(TREND_DATA_INTERVAL)

def start_trend_collector():
    """Start the market trend collector in a background thread"""
    def _run_async_collector():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(run_trend_collector())
        except Exception as e:
            logger.error(f"Error in market trend collector thread: {e}", exc_info=True)
        finally:
            loop.close()
    
    # Start in a separate thread
    collector_thread = threading.Thread(target=_run_async_collector)
    collector_thread.daemon = True
    collector_thread.start()
    logger.info("Market trend collector thread started")
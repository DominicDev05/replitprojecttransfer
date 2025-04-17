"""
Token Tracker

This module keeps track of tokens we're monitoring and their performance.
"""

import os
import json
import logging
import time
from datetime import datetime

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class TokenTracker:
    """Token tracker for managing token data and signals"""
    
    def __init__(self, storage_file="tracked_tokens.json"):
        """Initialize the token tracker"""
        self.storage_file = storage_file
        self.tokens = []
        self.load_tokens()
    
    def load_tokens(self):
        """Load tokens from storage file"""
        try:
            if os.path.exists(self.storage_file):
                with open(self.storage_file, 'r') as f:
                    self.tokens = json.load(f)
                logger.info(f"Loaded {len(self.tokens)} tokens from storage")
        except Exception as e:
            logger.error(f"Error loading tokens: {e}")
    
    def save_tokens(self):
        """Save tokens to storage file"""
        try:
            with open(self.storage_file, 'w') as f:
                json.dump(self.tokens, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")
    
    def add_token(self, name, symbol, address, market_cap, confidence_score, 
                 social_score=50, risk_level=3):
        """
        Add a new token to track
        
        Parameters:
        - name: Token name
        - symbol: Token symbol
        - address: Token address (contract)
        - market_cap: Initial market cap
        - confidence_score: Our confidence score (0-100)
        - social_score: Social media score (0-100)
        - risk_level: Risk level (1-5)
        
        Returns:
        - bool: Success status
        """
        # Check if token already exists
        for token in self.tokens:
            if token['address'] == address:
                logger.warning(f"Token {symbol} already being tracked")
                return False
        
        # Add the new token
        token = {
            'name': name,
            'symbol': symbol,
            'address': address,
            'market_cap': market_cap,
            'confidence_score': confidence_score,
            'social_score': social_score,
            'risk_level': risk_level,
            'status': 'buy',  # Initial status is buy
            'signal_time': datetime.now().isoformat(),
            'initial_price': 0,  # Will be updated when we get price data
            'last_price': 0,
            'last_volume': 0,
            'price_change_pct': 0,
            'volume_change_pct': 0,
            'price_change_rate': 0,  # % change per minute
            'last_update': time.time()
        }
        
        self.tokens.append(token)
        self.save_tokens()
        logger.info(f"Added token {symbol} ({name}) to tracker")
        return True
    
    def update_token_price(self, address, price, volume):
        """
        Update token price information
        
        Parameters:
        - address: Token address
        - price: Current price
        - volume: Current volume
        
        Returns:
        - bool: Success status
        """
        for token in self.tokens:
            if token['address'] == address:
                # Calculate time delta since last update (in minutes)
                current_time = time.time()
                time_delta_minutes = (current_time - token['last_update']) / 60
                
                # Store previous values for calculations
                prev_price = token['last_price']
                prev_volume = token['last_volume']
                
                # Check if this is the first price update
                if token['initial_price'] == 0:
                    token['initial_price'] = price
                
                # Update with new values
                token['last_price'] = price
                token['last_volume'] = volume
                
                # Calculate changes since last update
                if prev_price > 0:
                    # Calculate price change percentage from initial price
                    initial_price = token['initial_price']
                    if initial_price > 0:
                        token['price_change_pct'] = (price - initial_price) / initial_price * 100
                    
                    # Calculate rate of price change (% per minute)
                    if time_delta_minutes > 0:
                        price_change = (price - prev_price) / prev_price * 100
                        token['price_change_rate'] = price_change / time_delta_minutes
                
                # Calculate volume change percentage
                if prev_volume > 0:
                    token['volume_change_pct'] = (volume - prev_volume) / prev_volume * 100
                
                # Update last update time
                token['last_update'] = current_time
                
                self.save_tokens()
                return True
        
        logger.warning(f"Token with address {address} not found")
        return False
    
    def update_token_status(self, address, status):
        """
        Update token status (buy, take_profit, sell)
        
        Parameters:
        - address: Token address
        - status: New status
        
        Returns:
        - bool: Success status
        """
        for token in self.tokens:
            if token['address'] == address:
                token['status'] = status
                token['status_update_time'] = datetime.now().isoformat()
                self.save_tokens()
                return True
        
        logger.warning(f"Token with address {address} not found")
        return False
    
    def get_tokens(self):
        """
        Get all tracked tokens
        
        Returns:
        - list: List of token data
        """
        return self.tokens
    
    def get_token(self, address):
        """
        Get a specific token by address
        
        Parameters:
        - address: Token address
        
        Returns:
        - dict: Token data or None if not found
        """
        for token in self.tokens:
            if token['address'] == address:
                return token
        return None
    
    def get_active_signals(self):
        """
        Get tokens with active signals (buy or take_profit status)
        
        Returns:
        - list: List of tokens with active signals
        """
        return [token for token in self.tokens if token['status'] in ['buy', 'take_profit']]
    
    def cleanup_old_tokens(self, days=7):
        """
        Remove tokens older than the specified number of days
        
        Parameters:
        - days: Number of days to keep tokens for
        
        Returns:
        - int: Number of tokens removed
        """
        # Convert days to seconds
        cutoff_time = time.time() - (days * 24 * 60 * 60)
        
        original_count = len(self.tokens)
        self.tokens = [token for token in self.tokens if time.mktime(datetime.fromisoformat(token['signal_time']).timetuple()) > cutoff_time]
        
        removed_count = original_count - len(self.tokens)
        
        if removed_count > 0:
            self.save_tokens()
            logger.info(f"Removed {removed_count} old tokens from tracker")
        
        return removed_count

# Test the token tracker
if __name__ == "__main__":
    tracker = TokenTracker()
    
    # Add some test tokens
    tracker.add_token(
        "Dogecoin",
        "DOGE",
        "SOL123456789",
        5000000,
        85,
        70,
        2
    )
    
    # Update price
    tracker.update_token_price("SOL123456789", 0.1, 1000000)
    
    # Wait a bit and update again to test rate calculations
    time.sleep(2)
    tracker.update_token_price("SOL123456789", 0.11, 1100000)
    
    # Print the token info
    token = tracker.get_token("SOL123456789")
    print(json.dumps(token, indent=2))
    
    # Update status
    tracker.update_token_status("SOL123456789", "take_profit")
    
    # Get active signals
    active = tracker.get_active_signals()
    print(f"Active signals: {len(active)}")
    
    # Cleanup test
    removed = tracker.cleanup_old_tokens(days=0.001)  # 1.5 minutes
    print(f"Removed {removed} tokens during cleanup")
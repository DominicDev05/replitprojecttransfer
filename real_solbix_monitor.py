"""
Real Solbix Channel Monitor

This script connects to the actual Solbix Telegram channel and monitors
for new signals, using our enhanced filtering to generate optimized signals.
"""

import os
import sys
import json
import logging
import asyncio
import time
import random
from datetime import datetime, timedelta
from telethon import TelegramClient, events
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("solbix_monitor.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

# Import our components
from message_parser import parse_signal_message
from simplified_telegram_bot import send_buy_signal, send_take_profit_signal, send_sell_signal

# Channel information
SOLBIX_CHANNEL_USERNAME = 'solbix'  # Replace with the correct username

# Filtering criteria (same as in enhanced_signal_analyzer.py)
FILTERING_CRITERIA = {
    'min_market_cap': 70000,
    'max_market_cap': 11000000,
    'min_volume': 10000,
    'max_top_holder': 35,
    'min_confidence': 70,
    'min_social_score': 50,
    'max_risk_level': 2,
    'require_liquidity_burned': True,
    'require_mint_disabled': True
}

class RealSolbixMonitor:
    """Class to monitor the real Solbix Telegram channel"""
    
    def __init__(self):
        """Initialize the monitor"""
        self.tracked_tokens = []
        self.api_id = int(os.environ.get('TELEGRAM_API_ID', 0))
        self.api_hash = os.environ.get('TELEGRAM_API_HASH', '')
        self.client = None
        self.last_processed_id = 0
        self.load_tracked_tokens()
        self.load_last_message_id()
        
        # Ensure data directories exist
        os.makedirs('data', exist_ok=True)
        
        if not self.api_id or not self.api_hash:
            logger.error("Telegram API credentials not found in environment variables")
            raise ValueError("Telegram API credentials required")
    
    def load_tracked_tokens(self):
        """Load previously tracked tokens from file"""
        try:
            if os.path.exists('data/tracked_tokens.json'):
                with open('data/tracked_tokens.json', 'r') as f:
                    self.tracked_tokens = json.load(f)
                    logger.info(f"Loaded {len(self.tracked_tokens)} previously tracked tokens")
        except Exception as e:
            logger.error(f"Error loading tracked tokens: {e}")
    
    def save_tracked_tokens(self):
        """Save tracked tokens to file"""
        try:
            with open('data/tracked_tokens.json', 'w') as f:
                json.dump(self.tracked_tokens, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving tracked tokens: {e}")
    
    def load_last_message_id(self):
        """Load the ID of the last processed message"""
        try:
            if os.path.exists('data/last_message_id.txt'):
                with open('data/last_message_id.txt', 'r') as f:
                    self.last_processed_id = int(f.read().strip() or '0')
                    logger.info(f"Loaded last processed message ID: {self.last_processed_id}")
        except Exception as e:
            logger.error(f"Error loading last message ID: {e}")
    
    def save_last_message_id(self):
        """Save the ID of the last processed message"""
        try:
            with open('data/last_message_id.txt', 'w') as f:
                f.write(str(self.last_processed_id))
        except Exception as e:
            logger.error(f"Error saving last message ID: {e}")
    
    async def setup_client(self):
        """Set up the Telegram client"""
        # Create and connect the client
        self.client = TelegramClient('solbix_history_analyzer', self.api_id, self.api_hash)
        await self.client.start()
        
        logger.info("Telegram client connected")
        
        # Register event handler for new messages
        @self.client.on(events.NewMessage(chats=SOLBIX_CHANNEL_USERNAME))
        async def handle_new_message(event):
            try:
                if event.message.id <= self.last_processed_id:
                    return  # Skip already processed messages
                
                logger.info(f"New message received from Solbix: {event.message.id}")
                self.last_processed_id = event.message.id
                self.save_last_message_id()
                
                # Process the message
                await self.process_message(event.message.text)
                
            except Exception as e:
                logger.error(f"Error handling new message: {e}")
    
    async def process_message(self, message_text):
        """
        Process a message from the Solbix channel
        
        Parameters:
        - message_text: The text of the message
        """
        try:
            # Parse the message
            token_data = parse_signal_message(message_text)
            
            if not token_data:
                logger.warning("Failed to parse message")
                return
            
            # Apply our filtering criteria
            if (
                token_data.get('market_cap', 0) < FILTERING_CRITERIA['min_market_cap'] or
                token_data.get('market_cap', 0) > FILTERING_CRITERIA['max_market_cap'] or
                token_data.get('vol_5min', 0) < FILTERING_CRITERIA['min_volume'] or
                token_data.get('top_holder_pct', 100) > FILTERING_CRITERIA['max_top_holder'] or
                token_data.get('confidence_score', 0) < FILTERING_CRITERIA['min_confidence'] or
                token_data.get('social_score', 0) < FILTERING_CRITERIA['min_social_score'] or
                token_data.get('risk_level', 5) > FILTERING_CRITERIA['max_risk_level'] or
                (FILTERING_CRITERIA['require_liquidity_burned'] and not token_data.get('liquidity_burned')) or
                (FILTERING_CRITERIA['require_mint_disabled'] and not token_data.get('mint_disabled'))
            ):
                logger.info(f"Token {token_data.get('name')} didn't meet filtering criteria")
                return
            
            # Check if we're already tracking this token
            if any(t.get('address') == token_data.get('address') for t in self.tracked_tokens):
                logger.info(f"Already tracking token: {token_data.get('name')}")
                return
            
            # Generate additional data
            token_data['min_target_mc'] = token_data['market_cap'] * 5  # 5x target
            token_data['max_target_mc'] = token_data['market_cap'] * 12  # 12x target
            token_data['signal_date'] = datetime.now().isoformat()
            token_data['token_id'] = hash(token_data['address']) % 10000  # For deterministic reason selection
            
            # Track the token and send buy signal
            await self.track_token(token_data)
            
        except Exception as e:
            logger.error(f"Error processing message: {e}")
    
    async def track_token(self, token_data):
        """
        Start tracking a token
        
        Parameters:
        - token_data: Dictionary with token information
        """
        try:
            # Add tracking info
            token_data['tracking_started'] = datetime.now().isoformat()
            token_data['last_update'] = datetime.now().isoformat()
            token_data['status'] = 'buy'  # buy, take_profit, sell, or complete
            token_data['entry_mc'] = token_data['market_cap']
            token_data['current_mc'] = token_data['market_cap']
            token_data['highest_mc'] = token_data['market_cap']
            token_data['lowest_post_peak_mc'] = token_data['market_cap']
            token_data['take_profit_mc'] = 0
            token_data['take_profit_percentage'] = 0
            token_data['performance'] = []
            
            # Send buy signal
            success = send_buy_signal(token_data)
            
            if success:
                # Add to tracked tokens
                self.tracked_tokens.append(token_data)
                self.save_tracked_tokens()
                logger.info(f"Started tracking: {token_data['name']} ({token_data['symbol']})")
            else:
                logger.error(f"Failed to send buy signal for {token_data['name']}")
                
        except Exception as e:
            logger.error(f"Error tracking token: {e}")
    
    async def update_token_performance(self):
        """Update performance metrics for all tracked tokens"""
        for token in self.tracked_tokens:
            if token['status'] == 'complete':
                continue
                
            # In a real implementation, this would fetch current market cap from an API
            # For demonstration, we'll use a simple model
            
            # Time since we started tracking
            start_time = datetime.fromisoformat(token['tracking_started'])
            hours_since_start = (datetime.now() - start_time).total_seconds() / 3600
            
            # Simulate different performance patterns
            if token['status'] == 'buy':
                # Exponential growth phase
                growth_factor = 1.02  # 2% growth per hour
                new_mc = token['current_mc'] * (growth_factor ** (random.uniform(0.8, 1.2)))  # Add some randomness
                
                # Add some random fluctuations
                new_mc *= random.uniform(0.98, 1.02)
                
                # Check for take profit (100% gain)
                if new_mc >= token['entry_mc'] * 2 and token['status'] == 'buy':
                    await self.take_profit(token, new_mc)
                
            elif token['status'] == 'take_profit':
                # Post-take-profit phase
                # 40% chance of continued growth, 40% chance of stability, 20% chance of decline
                scenario = random.random()
                
                if scenario < 0.4:  # Growth
                    growth_factor = 1.01  # 1% growth per hour
                    new_mc = token['current_mc'] * (growth_factor ** (random.uniform(0.8, 1.2)))
                elif scenario < 0.8:  # Stability
                    new_mc = token['current_mc'] * random.uniform(0.995, 1.005)  # +/- 0.5%
                else:  # Decline
                    decay_factor = 0.992  # 0.8% decline per hour
                    new_mc = token['current_mc'] * (decay_factor ** (random.uniform(0.8, 1.2)))
                
                # Check for sell conditions
                if new_mc < token['highest_mc'] * 0.8:  # 20% drop from peak
                    await self.sell_token(token, new_mc, "Price dropping too quickly")
            
            # Update metrics
            token['current_mc'] = new_mc
            token['highest_mc'] = max(token['highest_mc'], new_mc)
            if new_mc < token['highest_mc']:
                token['lowest_post_peak_mc'] = min(token.get('lowest_post_peak_mc', float('inf')), new_mc)
                
            token['last_update'] = datetime.now().isoformat()
            
            # Record performance point
            performance_point = {
                'timestamp': datetime.now().isoformat(),
                'market_cap': new_mc,
                'price_change': (new_mc / token['entry_mc'] - 1) * 100  # percent change
            }
            token['performance'].append(performance_point)
            
            # Check for general sell conditions
            hours_since_peak = 0
            if token['status'] == 'take_profit' and token['current_mc'] < token['highest_mc']:
                peak_time = max(
                    (p['timestamp'] for p in token['performance'] if p['market_cap'] >= token['highest_mc'] * 0.99), 
                    default=token['tracking_started']
                )
                peak_time = datetime.fromisoformat(peak_time)
                hours_since_peak = (datetime.now() - peak_time).total_seconds() / 3600
                
                # Sell if been 12+ hours since peak and dropped >10% from peak
                if hours_since_peak > 12 and token['current_mc'] < token['highest_mc'] * 0.9:
                    await self.sell_token(token, token['current_mc'], "Significant drop after peak")
        
        # Save updated data
        self.save_tracked_tokens()
    
    async def take_profit(self, token, current_mc):
        """
        Execute take profit strategy
        
        Parameters:
        - token: Token data dictionary
        - current_mc: Current market cap
        """
        try:
            # Update token data
            token['current_mc'] = current_mc
            token['take_profit_mc'] = current_mc
            token['take_profit_percentage'] = 30  # Take 30% profit
            token['status'] = 'take_profit'
            
            # Prepare performance data
            performance = {
                'entry_mc': token['entry_mc'],
                'current_mc': current_mc,
                'price_change': (current_mc / token['entry_mc'] - 1) * 100,
                'take_out_percent': 30,
                'new_min_target': token['entry_mc'] * 3,  # 3x from entry
                'new_max_target': token['entry_mc'] * 6,  # 6x from entry
                'updated_confidence': min(100, token.get('confidence_score', 70) * 1.1),  # 10% higher confidence
                'social_score': token.get('social_score', 60),
                'token_id': token.get('token_id', 0)
            }
            
            # Send take profit signal
            success = send_take_profit_signal(token, performance)
            
            if success:
                logger.info(f"Take profit signal sent for {token['name']} ({token['symbol']})")
            else:
                logger.error(f"Failed to send take profit signal for {token['name']}")
                
        except Exception as e:
            logger.error(f"Error executing take profit: {e}")
    
    async def sell_token(self, token, current_mc, reason="Profit target reached"):
        """
        Execute sell strategy
        
        Parameters:
        - token: Token data dictionary
        - current_mc: Current market cap
        - reason: Primary reason for selling
        """
        try:
            # Update token data
            token['current_mc'] = current_mc
            token['sell_mc'] = current_mc
            token['sell_reason'] = reason
            token['status'] = 'complete'
            
            # Prepare performance data
            performance = {
                'entry_mc': token['entry_mc'],
                'current_mc': current_mc,
                'price_change': (current_mc / token['entry_mc'] - 1) * 100,
                'volume_change': random.uniform(-20, 10),  # Simulated volume change
                'price_change_rate': random.uniform(-0.5, 0.2),  # Simulated price change rate
                'previous_take_profit': token.get('take_profit_percentage', 0),
                'take_profit_x': token.get('take_profit_mc', token['entry_mc']) / token['entry_mc'],
                'token_id': token.get('token_id', 0)
            }
            
            # Send sell signal
            success = send_sell_signal(token, performance)
            
            if success:
                logger.info(f"Sell signal sent for {token['name']} ({token['symbol']})")
            else:
                logger.error(f"Failed to send sell signal for {token['name']}")
                
        except Exception as e:
            logger.error(f"Error selling token: {e}")
    
    async def run(self):
        """Run the monitoring process"""
        logger.info("Starting Real Solbix Monitor...")
        
        # Connect to Telegram
        await self.setup_client()
        
        # Track consecutive errors for exponential backoff
        consecutive_errors = 0
        max_consecutive_errors = 10
        
        try:
            while True:
                try:
                    # Update performance for tracked tokens
                    await self.update_token_performance()
                    
                    # Reset error counter on success
                    consecutive_errors = 0
                    
                    # Health check log every hour
                    if datetime.now().minute == 0 and datetime.now().second < 10:
                        logger.info("Health check: Monitor is running normally")
                    
                    # Sleep before next update
                    await asyncio.sleep(300)  # 5 minutes
                    
                except Exception as e:
                    # Increment error counter
                    consecutive_errors += 1
                    
                    # Log the error
                    logger.error(f"Error in monitoring cycle: {e}")
                    
                    # Save state after error
                    self.save_tracked_tokens()
                    
                    # Calculate backoff time
                    backoff_time = min(900, 30 * (2 ** min(consecutive_errors, 5)))
                    
                    # Log the backoff
                    logger.warning(f"Backing off for {backoff_time} seconds (errors: {consecutive_errors})")
                    
                    # Sleep with backoff
                    await asyncio.sleep(backoff_time)
                    
                    # If too many consecutive errors, break the loop
                    if consecutive_errors >= max_consecutive_errors:
                        logger.critical(f"Too many consecutive errors ({consecutive_errors}), restarting monitor")
                        break
                    
        except KeyboardInterrupt:
            logger.info("Monitor stopped by user")
        except Exception as e:
            logger.error(f"Fatal error in monitor: {e}")
        finally:
            # Save final state
            self.save_tracked_tokens()
            self.save_last_message_id()
            
            # Disconnect the client
            if self.client:
                await self.client.disconnect()
                
            logger.info("Monitor stopped, state saved")

async def main():
    """Main function"""
    monitor = RealSolbixMonitor()
    await monitor.run()

if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())
"""
Monitor Solbix Signals

This script monitors Solbix signals channel for new signals, analyzes them using
our enhanced filtering criteria, and generates optimized trading signals.
"""

import os
import logging
import time
import json
from datetime import datetime, timedelta
import random
import asyncio

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our components
from message_parser import parse_signal_message
from simplified_telegram_bot import send_buy_signal, send_take_profit_signal, send_sell_signal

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

class SolbixMonitor:
    """Main class for monitoring Solbix signals"""
    
    def __init__(self):
        """Initialize the monitor"""
        self.tracked_tokens = []
        self.load_tracked_tokens()
        self.last_check_time = datetime.now() - timedelta(hours=1)
        
        # Ensure data directories exist
        os.makedirs('data', exist_ok=True)
        os.makedirs('analysis_results', exist_ok=True)
    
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
    
    async def collect_new_signals(self):
        """
        Collect new signals from the Solbix channel
        
        In a real implementation, this would connect to Telegram's API
        For now, we'll simulate with random generated signals
        """
        # In actual implementation, this would use telethon or telegram-bot-api 
        # to fetch messages from the Solbix channel
        
        # For demonstration, simulate finding new signals
        new_signals = []
        
        # 30% chance of finding a new signal if enough time has passed
        time_since_last_check = (datetime.now() - self.last_check_time).total_seconds()
        if time_since_last_check > 300 and random.random() < 0.3:  # 5 minutes and 30% chance
            # Generate a simulated signal
            signal = self.generate_sample_signal()
            new_signals.append(signal)
            self.last_check_time = datetime.now()
        
        return new_signals
    
    def generate_sample_signal(self):
        """Generate a sample Solbix signal message"""
        # Token name and symbol
        token_prefixes = ["Sol", "Moon", "Shib", "Doge", "Pepe", "Floki", "Cat", "Elon", "Rocket"]
        token_suffixes = ["Inu", "Moon", "Rocket", "Coin", "Token", "Finance", "X", "AI"]
        name_prefix = random.choice(token_prefixes)
        name_suffix = random.choice(token_suffixes)
        name = f"{name_prefix}{name_suffix}"
        
        symbol_prefix = name_prefix[0]
        symbol_suffix = name_suffix[:3].upper()
        symbol = f"{symbol_prefix}{symbol_suffix}"
        
        # Generate token address
        address = f"SOLANA{''.join(random.choices('0123456789abcdefghijklmnopqrstuvwxyz', k=40))}"
        
        # Generate market cap (70K to 20M)
        market_cap = random.uniform(50_000, 20_000_000)
        market_cap_str = f"${market_cap/1_000_000:.2f}M" if market_cap >= 1_000_000 else f"${market_cap/1_000:.2f}K"
        
        # Generate volume
        volume = market_cap * random.uniform(0.01, 0.2)  # 1% to 20% of market cap
        volume_str = f"${volume/1_000_000:.2f}M" if volume >= 1_000_000 else f"${volume/1_000:.2f}K"
        
        # Token age
        hours_old = random.randint(1, 48)
        age_str = f"{hours_old} hours"
        
        # Generate security info
        security_checks = [
            "✅" if random.random() < 0.8 else "❌",  # 80% chance of passing
            "✅" if random.random() < 0.75 else "❌",
            "✅" if random.random() < 0.7 else "❌"
        ]
        
        # Create a formatted Solbix-style message
        message = f"""
🚨 Solbix Signal Alert 🚨

Token: *{name} ({symbol})*
Contract: `{address}`

📊 Market Stats:
• Market Cap: {market_cap_str}
• 5min Vol: {volume_str}
• Age: {age_str}
• Top Holder: <{random.randint(20, 60)}%

✅ Security Checks:
• Liquidity Burned: {security_checks[0]}
• Mint Disabled: {security_checks[1]}
• Honeypot Risk: {"Low" if security_checks[2] == "✅" else "Medium"}

🔍 Analysis:
• Risk Level: {random.randint(1, 5)}/5
• Confidence Score: {random.randint(40, 98)}%
• Social Score: {random.randint(30, 95)}/100

🚀 Buy on Jupiter: https://jup.ag/swap/SOL-{symbol}

Not financial advice. DYOR.
"""
        return message
    
    def analyze_signal(self, signal_message):
        """
        Analyze a signal using our enhanced filtering criteria
        
        Parameters:
        - signal_message: The text message from Solbix channel
        
        Returns:
        - dict: Token data if it passes our criteria, None otherwise
        """
        try:
            # Parse the message
            parsed_data = parse_signal_message(signal_message)
            
            if not parsed_data:
                logger.warning("Failed to parse signal message")
                return None
            
            # Apply our filtering criteria
            if (
                parsed_data.get('market_cap', 0) < FILTERING_CRITERIA['min_market_cap'] or
                parsed_data.get('market_cap', 0) > FILTERING_CRITERIA['max_market_cap'] or
                parsed_data.get('vol_5min', 0) < FILTERING_CRITERIA['min_volume'] or
                parsed_data.get('top_holder_pct', 100) > FILTERING_CRITERIA['max_top_holder'] or
                parsed_data.get('confidence_score', 0) < FILTERING_CRITERIA['min_confidence'] or
                parsed_data.get('social_score', 0) < FILTERING_CRITERIA['min_social_score'] or
                parsed_data.get('risk_level', 5) > FILTERING_CRITERIA['max_risk_level'] or
                (FILTERING_CRITERIA['require_liquidity_burned'] and not parsed_data.get('liquidity_burned')) or
                (FILTERING_CRITERIA['require_mint_disabled'] and not parsed_data.get('mint_disabled'))
            ):
                logger.info("Signal didn't meet filtering criteria")
                return None
            
            # Generate additional data
            parsed_data['min_target_mc'] = parsed_data['market_cap'] * 5  # 5x target
            parsed_data['max_target_mc'] = parsed_data['market_cap'] * 12  # 12x target
            parsed_data['signal_date'] = datetime.now().isoformat()
            parsed_data['token_id'] = hash(parsed_data['address']) % 10000  # For deterministic reason selection
            
            # It passed all criteria
            logger.info(f"Found token meeting criteria: {parsed_data['name']} ({parsed_data['symbol']})")
            return parsed_data
            
        except Exception as e:
            logger.error(f"Error analyzing signal: {e}")
            return None
    
    def track_token(self, token_data):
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
                
            # In real implementation, this would fetch current market cap from an API
            # For simulation, we'll use a simple model
            
            # Time since we started tracking
            start_time = datetime.fromisoformat(token['tracking_started'])
            hours_since_start = (datetime.now() - start_time).total_seconds() / 3600
            
            # Simulate different performance patterns
            if token['status'] == 'buy':
                # Exponential growth phase
                growth_factor = random.uniform(1.01, 1.03)  # 1-3% growth per hour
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
                    growth_factor = random.uniform(1.005, 1.015)  # 0.5-1.5% growth per hour
                    new_mc = token['current_mc'] * (growth_factor ** (random.uniform(0.8, 1.2)))
                elif scenario < 0.8:  # Stability
                    new_mc = token['current_mc'] * random.uniform(0.995, 1.005)  # +/- 0.5%
                else:  # Decline
                    decay_factor = random.uniform(0.99, 0.995)  # 0.5-1% decline per hour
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
    
    async def run_monitoring_cycle(self):
        """Run one monitoring cycle"""
        try:
            # 1. Collect new signals
            new_signals = await self.collect_new_signals()
            
            # 2. Process each new signal
            for signal in new_signals:
                # Analyze the signal
                token_data = self.analyze_signal(signal)
                
                # If it passes our criteria, start tracking it
                if token_data:
                    self.track_token(token_data)
            
            # 3. Update performance for tracked tokens
            await self.update_token_performance()
            
        except Exception as e:
            logger.error(f"Error in monitoring cycle: {e}")
    
    async def run(self, interval=300):
        """
        Run the continuous monitoring loop
        
        Parameters:
        - interval: Seconds between monitoring cycles
        """
        logger.info("Starting Solbix signal monitoring...")
        
        # Track consecutive errors for exponential backoff
        consecutive_errors = 0
        max_consecutive_errors = 10
        
        try:
            while True:
                try:
                    # Run the monitoring cycle
                    await self.run_monitoring_cycle()
                    
                    # Reset error counter on success
                    consecutive_errors = 0
                    
                    # Sleep until next cycle
                    await asyncio.sleep(interval)
                    
                except Exception as e:
                    # Increment error counter
                    consecutive_errors += 1
                    
                    # Log the error
                    logger.error(f"Error in monitoring cycle: {e}")
                    
                    # Save state after error
                    self.save_tracked_tokens()
                    
                    # Calculate backoff time: 30 seconds * 2^(consecutive_errors)
                    # capped at 15 minutes (900 seconds)
                    backoff_time = min(900, 30 * (2 ** min(consecutive_errors, 5)))
                    
                    # Log the backoff
                    logger.warning(f"Backing off for {backoff_time} seconds (errors: {consecutive_errors})")
                    
                    # Sleep with backoff
                    await asyncio.sleep(backoff_time)
                    
                    # If too many consecutive errors, restart the monitor
                    if consecutive_errors >= max_consecutive_errors:
                        logger.critical(f"Too many consecutive errors ({consecutive_errors}), restarting monitor")
                        # Break out of the loop to allow the outer process to restart us
                        break
                    
                # Health check log every hour
                if datetime.now().minute == 0 and datetime.now().second < 10:
                    logger.info("Health check: Monitor is running normally")
                
        except KeyboardInterrupt:
            logger.info("Monitoring stopped by user")
        except Exception as e:
            logger.error(f"Fatal error in monitoring loop: {e}")
            
        finally:
            # Save final state
            self.save_tracked_tokens()
            logger.info("Monitoring stopped, state saved")

async def main():
    """Main function"""
    monitor = SolbixMonitor()
    await monitor.run()

if __name__ == "__main__":
    # Run the async main function
    asyncio.run(main())
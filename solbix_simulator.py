"""
Solbix Signal Simulator

This module generates realistic Solbix signal messages for testing the message parser
and training the machine learning models with a variety of scenarios.
"""

import logging
import random
import json
from datetime import datetime, timedelta
import os
from app import db, Token, SignalHistory

logger = logging.getLogger(__name__)

# Sample token names and symbols for simulation
TOKEN_NAMES = [
    "SOLANA DOG", "PEPE SOLANA", "SOLCAT", "SOLPANDA", "FLOKI SOL", 
    "PEPENOMICS", "MONKEY KING", "BONK FRENS", "SOLAGON", "PEPEBUX",
    "PUMP TOKEN", "SOLAR FLARE", "JUPITER", "SOLANIUM", "DOGWIFCAT",
    "PEPESOL", "FLOKIVERSE", "MEMEONICS", "WOJAK", "SHIBAVERSE",
    "CATTHEMOON", "BEARISH", "BULLRUN", "SOLANIMALS", "MOONSOL"
]

# Patterns for token symbols
SYMBOL_PATTERNS = [
    "{name}", "{name}SOL", "SOL{name}", "{name}INU", "{name}PEPE", 
    "{name}MOON", "THE{name}", "KING{name}", "{name}KING", "BABY{name}"
]

class SolbixSimulator:
    """Class to simulate Solbix signal messages with realistic data"""
    
    def __init__(self):
        self.simulated_tokens = []
    
    def generate_token_name_symbol(self):
        """Generate a random token name and symbol"""
        name_base = random.choice(TOKEN_NAMES)
        
        # Sometimes add a descriptor
        if random.random() > 0.7:
            descriptors = ["SUPER", "MEGA", "BABY", "KING", "QUEEN", "GOLDEN", "SILVER"]
            name = f"{random.choice(descriptors)} {name_base}"
        else:
            name = name_base
        
        # Generate symbol from name
        name_part = name.split()[-1][:4].upper()
        pattern = random.choice(SYMBOL_PATTERNS)
        symbol = pattern.replace("{name}", name_part)
        
        return name, symbol
    
    def generate_token_address(self):
        """Generate a random Solana token address"""
        return ''.join(random.choices('0123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz', k=44))
    
    def generate_creation_time(self):
        """Generate a realistic token creation time"""
        # Most tokens in signals are new
        days_old = random.choices(
            [0, 1, 2, 3, 7, 14, 30, 60, 90],
            weights=[40, 30, 15, 10, 5, 3, 2, 1, 1],
            k=1
        )[0]
        
        if days_old == 0:
            hours_old = random.randint(1, 23)
            minutes_old = random.randint(0, 59)
            return f"{hours_old} hour{'s' if hours_old != 1 else ''} ago" if hours_old > 0 else f"{minutes_old} minutes ago"
        else:
            return f"{days_old} day{'s' if days_old != 1 else ''} ago"
    
    def generate_market_cap(self, is_successful=None):
        """Generate a realistic market cap for a memecoin"""
        # Determine if this will be a successful token if not specified
        is_successful = is_successful if is_successful is not None else random.random() > 0.6
        
        # Market cap ranges with weights
        ranges = [
            (15000, 50000),    # $15K-$50K (very small)
            (50000, 100000),   # $50K-$100K (small)
            (100000, 250000),  # $100K-$250K (medium-small)
            (250000, 500000),  # $250K-$500K (medium)
            (500000, 1000000), # $500K-$1M (medium-large)
            (1000000, 2000000) # $1M-$2M (large)
        ]
        
        weights = [30, 25, 20, 15, 7, 3]  # Most are smaller caps
        
        # Successful tokens tend to have slightly higher initial market caps
        if is_successful:
            weights = [20, 25, 25, 20, 7, 3]  # Shift toward medium-small
        
        # Choose a range and generate a value within it
        mc_range = random.choices(ranges, weights=weights, k=1)[0]
        market_cap = random.uniform(mc_range[0], mc_range[1])
        
        return market_cap
    
    def generate_price_trajectory(self, initial_mc, is_successful=None, days=7):
        """Generate a realistic price trajectory for a token"""
        is_successful = is_successful if is_successful is not None else random.random() > 0.6
        
        # Parameters that affect the trajectory
        volatility = random.uniform(0.1, 0.3)  # Daily volatility
        
        if is_successful:
            # Successful tokens have a growth bias
            growth_bias = random.uniform(0.1, 0.3)  # Daily bias
            max_multiplier = random.uniform(3, 15)  # 3x to 15x
        else:
            # Unsuccessful tokens may have initial pump but overall decline
            growth_bias = random.uniform(-0.15, 0.1)  # Daily bias
            max_multiplier = random.uniform(0.2, 2)  # 0.2x to 2x
        
        # Generate trajectory points (hourly for more granularity)
        hours = days * 24
        trajectory = []
        current_mc = initial_mc
        peak_mc = initial_mc
        
        for hour in range(hours):
            # Random movement with bias
            change = random.normalvariate(growth_bias/24, volatility/24)  # Scale daily values to hourly
            
            # Add some randomization - sometimes big pumps or dumps
            if random.random() < 0.05:  # 5% chance of spike/dump
                change += random.choice([-1, 1]) * random.uniform(0.05, 0.2)
            
            # Update market cap
            current_mc = current_mc * (1 + change)
            
            # Ensure we don't go below a minimum threshold
            current_mc = max(initial_mc * 0.1, current_mc)
            
            # Ensure we don't exceed the max multiplier
            current_mc = min(initial_mc * max_multiplier, current_mc)
            
            # Track peak market cap
            peak_mc = max(peak_mc, current_mc)
            
            # Add to trajectory
            trajectory.append({
                'hour': hour,
                'market_cap': current_mc,
                'percent_change': ((current_mc / initial_mc) - 1) * 100
            })
        
        return trajectory, peak_mc
    
    def generate_social_data(self, token_name, token_symbol, is_successful=None):
        """Generate simulated social media data for a token"""
        is_successful = is_successful if is_successful is not None else random.random() > 0.6
        
        if is_successful:
            # Higher social metrics for successful tokens
            tweet_count = random.randint(50, 500)
            trending_score = random.uniform(3, 9)
            viral_tweets = random.randint(0, 3)
            influencer_tweets = random.randint(0, 2)
        else:
            # Lower social metrics for unsuccessful tokens
            tweet_count = random.randint(5, 100)
            trending_score = random.uniform(0, 4)
            viral_tweets = 0 if random.random() < 0.8 else 1
            influencer_tweets = 0 if random.random() < 0.9 else 1
        
        # Calculate social score (similar to tweetscout_api.py logic)
        social_score = min(100, (
            (tweet_count / 100) * 30 +  # 30% weight for tweet count
            (trending_score / 10) * 30 +  # 30% weight for trending score
            (viral_tweets * 5) +  # 5 points per viral tweet
            (influencer_tweets * 10)  # 10 points per influencer tweet
        ))
        
        return {
            "social_score": social_score,
            "is_trending": trending_score > 5 or viral_tweets > 0,
            "has_viral_tweets": viral_tweets > 0,
            "has_influencer_tweets": influencer_tweets > 0,
            "tweet_count": tweet_count,
            "trending_score": trending_score,
            "viral_tweets": viral_tweets,
            "influencer_tweets": influencer_tweets
        }
    
    def generate_safety_check(self, is_successful=None):
        """Generate simulated safety check data"""
        is_successful = is_successful if is_successful is not None else random.random() > 0.6
        
        # Higher quality tokens tend to have better safety checks
        if is_successful:
            mint_revoked_prob = 0.95
            freeze_revoked_prob = 0.9
            bonding_curve = 100 if random.random() < 0.9 else random.uniform(95, 99)
            liquidity_burned = random.random() < 0.8
            dex_screener_paid = random.random() < 0.7
        else:
            mint_revoked_prob = 0.8
            freeze_revoked_prob = 0.7
            bonding_curve = 100 if random.random() < 0.7 else random.uniform(90, 99)
            liquidity_burned = random.random() < 0.5
            dex_screener_paid = random.random() < 0.3
        
        return {
            "is_safe": True,  # We only consider tokens that passed the safety check
            "mint_authority_revoked": random.random() < mint_revoked_prob,
            "freeze_authority_revoked": random.random() < freeze_revoked_prob,
            "bonding_curve": bonding_curve,
            "liquidity_burned": liquidity_burned,
            "dex_screener_paid": dex_screener_paid
        }
    
    def generate_volume_data(self, market_cap, is_successful=None):
        """Generate simulated volume data"""
        is_successful = is_successful if is_successful is not None else random.random() > 0.6
        
        # Volume as percentage of market cap
        if is_successful:
            vol_ratio = random.uniform(0.05, 0.2)  # 5-20% of MC
        else:
            vol_ratio = random.uniform(0.01, 0.1)  # 1-10% of MC
        
        vol_5min = market_cap * vol_ratio
        
        return {
            "vol_5min": vol_5min,
            "vol_ratio": vol_ratio
        }
    
    def generate_solbix_message(self, token_data=None):
        """Generate a Solbix signal message from token data or create new random data"""
        try:
            if token_data is None:
                # Generate random token data
                is_successful = random.random() > 0.6
                name, symbol = self.generate_token_name_symbol()
                address = self.generate_token_address()
                market_cap = self.generate_market_cap(is_successful)
                token_age = self.generate_creation_time()
                safety_check = self.generate_safety_check(is_successful)
                volume_data = self.generate_volume_data(market_cap, is_successful)
                
                token_data = {
                    "name": name,
                    "symbol": symbol,
                    "address": address,
                    "market_cap": market_cap,
                    "token_age": token_age,
                    "is_pump_fun": random.random() < 0.4,  # 40% chance of being pump.fun token
                    "is_dex_screener_paid": safety_check["dex_screener_paid"],
                    "vol_5min": volume_data["vol_5min"],
                    "is_successful": is_successful
                }
            
            # Format market cap with commas for thousands separator
            formatted_mc = "{:,.0f}".format(token_data["market_cap"])
            
            # Format volume if available
            formatted_vol = ""
            if token_data.get("vol_5min"):
                formatted_vol = f"\n📈5min Vol: ${token_data['vol_5min']:,.2f}"
            
            # Build the message
            message = f"""🚨 HOT SOL SIGNAL 🚨

🪙 {token_data['name']} (${token_data['symbol']})
└{token_data['address']}

💎 Market Cap: ${formatted_mc}
🕙 Created: {token_data['token_age']}"""
            
            if token_data.get("is_pump_fun", False):
                message += "\n💊 pump.fun Token"
                
            message += f"\n🦅 DexScreener Paid?: {'✅' if token_data.get('is_dex_screener_paid', False) else '❌'}"
            
            if formatted_vol:
                message += formatted_vol
                
            message += f"""

CA: {token_data['address']}

🌐 https://solscan.io/token/{token_data['address']}
🌐 https://dexscreener.com/solana/{token_data['address']}
"""
            
            return message, token_data
            
        except Exception as e:
            logger.error(f"Error generating Solbix message: {e}", exc_info=True)
            return None, None
    
    def simulate_token_performance(self, count=10, save_to_db=True):
        """Simulate token performance and save results to database"""
        simulated_tokens = []
        
        try:
            # Clear existing data if requested
            if save_to_db:
                Token.query.delete()
                SignalHistory.query.delete()
                db.session.commit()
            
            for i in range(count):
                # Determine if this token will be successful
                is_successful = random.random() > 0.6  # 40% success rate
                
                # Generate token data
                name, symbol = self.generate_token_name_symbol()
                address = self.generate_token_address()
                market_cap = self.generate_market_cap(is_successful)
                days_old = random.randint(0, 14)
                created_at = datetime.now() - timedelta(days=days_old)
                token_age = f"{days_old} day{'s' if days_old != 1 else ''} ago"
                
                # Generate safety and volume data
                safety_check = self.generate_safety_check(is_successful)
                volume_data = self.generate_volume_data(market_cap, is_successful)
                
                # Generate price trajectory
                trajectory, peak_mc = self.generate_price_trajectory(market_cap, is_successful)
                
                # Generate social data
                social_data = self.generate_social_data(name, symbol, is_successful)
                
                # Calculate the maximum performance
                max_performance = ((peak_mc / market_cap) - 1) * 100
                
                # Calculate risk level
                from utils import calculate_risk_level
                risk_level = calculate_risk_level(
                    market_cap, 
                    social_data["social_score"], 
                    safety_check.get("is_pump_fun", False), 
                    safety_check["dex_screener_paid"]
                )
                
                # Determine signal status based on performance
                if max_performance < 0:
                    status = "sell"  # Failed, sold at loss
                elif max_performance >= 200:
                    status = "sell"  # Successful, sold at big profit
                elif max_performance >= 50:
                    status = "take_profit"  # Partial profit taken
                else:
                    status = "buy"  # Still holding
                
                # Create token data
                token_info = {
                    "id": i + 1,
                    "name": name,
                    "symbol": symbol,
                    "address": address,
                    "market_cap": market_cap,
                    "created_at": created_at,
                    "days_old": days_old,
                    "is_pump_fun": safety_check.get("is_pump_fun", random.random() < 0.4),
                    "is_dex_screener_paid": safety_check["dex_screener_paid"],
                    "vol_5min": volume_data["vol_5min"],
                    "min_target_mc": market_cap * 5,  # 5x target
                    "max_target_mc": market_cap * 12,  # 12x target
                    "confidence_score": random.uniform(60, 90),
                    "social_score": social_data["social_score"],
                    "risk_level": risk_level,
                    "signal_date": datetime.now() - timedelta(days=random.randint(1, 7)),
                    "status": status,
                    "trajectory": trajectory,
                    "peak_mc": peak_mc,
                    "max_performance": max_performance,
                    "is_successful": is_successful
                }
                
                simulated_tokens.append(token_info)
                
                if save_to_db:
                    # Save token to database
                    token = Token(
                        name=name,
                        symbol=symbol,
                        address=address,
                        market_cap=market_cap,
                        created_at=created_at,
                        is_pump_fun=token_info["is_pump_fun"],
                        is_dex_screener_paid=token_info["is_dex_screener_paid"],
                        vol_5min=token_info["vol_5min"],
                        min_target_mc=token_info["min_target_mc"],
                        max_target_mc=token_info["max_target_mc"],
                        confidence_score=token_info["confidence_score"],
                        social_score=token_info["social_score"],
                        risk_level=token_info["risk_level"],
                        signal_date=token_info["signal_date"],
                        status=token_info["status"]
                    )
                    
                    db.session.add(token)
                    db.session.commit()
                    
                    # Create a buy signal
                    buy_signal = SignalHistory(
                        token_id=token.id,
                        signal_type="buy",
                        market_cap=market_cap,
                        timestamp=token_info["signal_date"],
                        confidence_score=token_info["confidence_score"],
                        social_score=token_info["social_score"]
                    )
                    db.session.add(buy_signal)
                    
                    # Create a take profit signal if needed
                    if status in ["take_profit", "sell"] and max_performance >= 50:
                        take_profit_mc = market_cap * 1.5  # 50% gain
                        take_profit_signal = SignalHistory(
                            token_id=token.id,
                            signal_type="take_profit",
                            market_cap=take_profit_mc,
                            timestamp=token_info["signal_date"] + timedelta(hours=random.randint(6, 48)),
                            performance=50,  # 50% gain at take profit
                            confidence_score=token_info["confidence_score"],
                            social_score=token_info["social_score"]
                        )
                        db.session.add(take_profit_signal)
                    
                    # Create a sell signal if status is sell
                    if status == "sell":
                        sell_signal = SignalHistory(
                            token_id=token.id,
                            signal_type="sell",
                            market_cap=peak_mc if max_performance >= 0 else market_cap * (1 + max_performance/100),
                            timestamp=token_info["signal_date"] + timedelta(days=random.randint(1, 5)),
                            performance=max_performance,
                            confidence_score=token_info["confidence_score"],
                            social_score=token_info["social_score"]
                        )
                        db.session.add(sell_signal)
                    
                    db.session.commit()
            
            self.simulated_tokens = simulated_tokens
            
            # Save simulation data to a JSON file for reference
            try:
                # Remove the trajectory data to make the file smaller
                save_data = []
                for token in simulated_tokens:
                    token_copy = token.copy()
                    token_copy.pop('trajectory', None)
                    token_copy['created_at'] = str(token_copy['created_at'])
                    token_copy['signal_date'] = str(token_copy['signal_date'])
                    save_data.append(token_copy)
                
                with open('simulated_tokens.json', 'w') as f:
                    json.dump(save_data, f, indent=2)
            except Exception as e:
                logger.error(f"Error saving simulation data: {e}")
            
            logger.info(f"Simulated {count} tokens with performance data")
            return simulated_tokens
            
        except Exception as e:
            logger.error(f"Error simulating token performance: {e}", exc_info=True)
            return []
    
    def generate_sample_messages(self, count=5, save_to_file=True):
        """Generate sample Solbix messages for parser testing"""
        messages = []
        
        try:
            for i in range(count):
                message, token_data = self.generate_solbix_message()
                if message:
                    messages.append({
                        "text": message,
                        "token_data": token_data
                    })
            
            if save_to_file:
                with open('sample_solbix_messages.json', 'w') as f:
                    # Convert token_data to strings to make it serializable
                    save_data = []
                    for msg in messages:
                        msg_copy = {
                            "text": msg["text"],
                            "token_data": {k: str(v) if isinstance(v, float) else v 
                                          for k, v in msg["token_data"].items()}
                        }
                        save_data.append(msg_copy)
                    
                    json.dump(save_data, f, indent=2)
            
            logger.info(f"Generated {len(messages)} sample Solbix messages")
            return messages
            
        except Exception as e:
            logger.error(f"Error generating sample messages: {e}", exc_info=True)
            return []

def main():
    """Main function to run the Solbix simulator"""
    logging.basicConfig(level=logging.INFO)
    
    simulator = SolbixSimulator()
    
    # Generate sample Solbix messages for parser testing
    simulator.generate_sample_messages(10)
    
    # Simulate token performance data for analysis
    simulator.simulate_token_performance(50)
    
    print("\nSimulation complete. Data saved to files:")
    print("1. sample_solbix_messages.json - Sample messages for parser testing")
    print("2. simulated_tokens.json - Token performance data for analysis")

if __name__ == "__main__":
    main()
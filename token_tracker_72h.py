#!/usr/bin/env python3
"""
72-Hour Token Tracking System

Monitors tokens that received BUY signals for 72 hours and sends follow-up
Telegram alerts based on price movements, targets reached, and social activity.
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
import traceback
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from telegram_signal_sender import send_telegram_message

def debug_trace(tag: str):
    """Trace Telegram send with full stack"""
    stack = "".join(traceback.format_stack(limit=5))
    print(f"\n🚨 TELEGRAM SEND TRACED [{tag}] 🚨\n{stack}\n")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("token_tracker")

class TokenTracker72H:
    """
    72-hour token tracking system for follow-up alerts
    """
    
    def __init__(self):
        """Initialize the tracker"""
        self.tracking_file = "tracked_signals.json"
        self.tracked_tokens: List[Dict[str, Any]] = []
        self.load_tracked_tokens()
        
    def load_tracked_tokens(self):
        """Load tracked tokens from file"""
        try:
            if os.path.exists(self.tracking_file):
                with open(self.tracking_file, 'r') as f:
                    self.tracked_tokens = json.load(f)
                logger.info(f"Loaded {len(self.tracked_tokens)} tracked tokens")
            else:
                self.tracked_tokens = []
                logger.info("No existing tracked tokens file found")
        except Exception as e:
            logger.error(f"Error loading tracked tokens: {e}")
            self.tracked_tokens = []
    
    def save_tracked_tokens(self):
        """Save tracked tokens to file"""
        try:
            with open(self.tracking_file, 'w') as f:
                json.dump(self.tracked_tokens, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving tracked tokens: {e}")
    
    def add_signal_token(self, token_data: Dict[str, Any]):
        """
        Add a new signaled token to tracking
        
        Args:
            token_data: Token data from the signal
        """
        try:
            # Calculate targets
            entry_market_cap = token_data.get('market_cap', 0)
            
            # Extract target multipliers from the signal
            targets = self.calculate_targets_for_tracking(token_data)
            
            tracking_entry = {
                "token": token_data.get('symbol', 'UNKNOWN'),
                "name": token_data.get('name', 'Unknown Token'),
                "address": token_data.get('address', ''),
                "entry_price": 0,  # Will be calculated from market cap
                "entry_market_cap": entry_market_cap,
                "target_min_x": targets['min_x'],
                "target_max_x": targets['max_x'],
                "timestamp": datetime.now().timestamp(),
                "alerts_sent": {
                    "min_target_reached": False,
                    "max_target_reached": False,
                    "take_profit_pump": False,
                    "social_spike": False,
                    "reversal_warning": False
                },
                "last_check": datetime.now().timestamp(),
                "last_price": 0,
                "last_market_cap": entry_market_cap,
                "peak_roi": 1.0
            }
            
            self.tracked_tokens.append(tracking_entry)
            self.save_tracked_tokens()
            
            logger.info(f"Added {token_data.get('name', 'Unknown')} to 72h tracking")
            
        except Exception as e:
            logger.error(f"Error adding token to tracking: {e}")
    
    def calculate_targets_for_tracking(self, token_data: Dict[str, Any]) -> Dict[str, float]:
        """Calculate target multipliers for tracking"""
        # Use similar logic to the telegram sender
        confidence = token_data.get('decision_score', 50) / 100
        volume = token_data.get('volume_5min', 0)
        social = token_data.get('social_score', 0)
        risk = token_data.get('risk_level', 5)
        
        score = (
            (confidence * 1.5) + 
            (min(social, 100) / 100) + 
            (volume / 50000) - 
            (risk * 0.4)
        )
        
        min_mult = max(1.5, round(1.5 + score, 1))
        max_mult = round(min_mult + (confidence * 2.5), 1)
        
        return {
            "min_x": min_mult,
            "max_x": max_mult
        }
    
    async def get_current_token_data(self, address: str) -> Optional[Dict[str, Any]]:
        """
        Get current token data from DexScreener API
        
        Args:
            address: Token address
            
        Returns:
            Current token data or None if failed
        """
        try:
            url = f"https://api.dexscreener.com/latest/dex/tokens/{address}"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        if data.get('pairs') and len(data['pairs']) > 0:
                            pair = data['pairs'][0]  # Get the first pair
                            
                            return {
                                "market_cap": float(pair.get('fdv', 0)),
                                "price": float(pair.get('priceUsd', 0)),
                                "volume_24h": float(pair.get('volume', {}).get('h24', 0)),
                                "price_change_5m": float(pair.get('priceChange', {}).get('m5', 0)),
                                "price_change_15m": float(pair.get('priceChange', {}).get('m15', 0))
                            }
                        
            return None
            
        except Exception as e:
            logger.error(f"Error fetching current data for {address}: {e}")
            return None
    
    async def check_social_activity(self, token_name: str, symbol: str) -> Dict[str, Any]:
        """
        Check social activity using TweetScout (if available)
        
        Args:
            token_name: Token name
            symbol: Token symbol
            
        Returns:
            Social activity data
        """
        # This would use TweetScout API if available
        # For now, return mock data structure
        return {
            "mentions_30m": 0,
            "avg_engagement": 0,
            "sentiment_score": 50
        }
    
    def calculate_roi(self, entry_mc: float, current_mc: float) -> float:
        """Calculate ROI between entry and current market cap"""
        if entry_mc <= 0:
            return 1.0
        return current_mc / entry_mc
    
    async def send_target_reached_alert(self, token: Dict[str, Any], roi: float, target_type: str):
        """Send target reached alert"""
        target_x = token[f'target_{target_type}_x']
        
        message = f"""🎯 <b>Target Reached!</b>

🪙 <b>{token['name']} (${token['token']})</b>
📊 <b>ROI:</b> {roi:.1f}x
💰 <b>Market Cap:</b> ${token['last_market_cap']:,.0f}
🎯 <b>Target Hit:</b> {target_x}x ({target_type.title()})

🔔 <b>Suggested Action:</b> {'Take 50-70% profit to lock in gains' if target_type == 'min' else 'Take profits and secure gains - max target reached!'}

💡 <b>Strategy:</b> {'Keep moonbag for higher targets' if target_type == 'min' else 'Consider full exit or small moonbag'}"""

        debug_trace("token_tracker_72h.py/send_target_reached_alert")
        success = send_telegram_message(message)
        if success:
            token['alerts_sent'][f'{target_type}_target_reached'] = True
            logger.info(f"Sent {target_type} target alert for {token['name']}")
    
    async def send_pump_alert(self, token: Dict[str, Any], roi: float, price_change: float):
        """Send sudden pump alert"""
        message = f"""⚡ <b>Big Pump Detected!</b>

🪙 <b>{token['name']} (${token['token']})</b>
📈 <b>Price Surge:</b> +{price_change:.1f}% in 15 minutes
📊 <b>ROI:</b> {roi:.1f}x
💰 <b>Market Cap:</b> ${token['last_market_cap']:,.0f}

🧠 <b>Tip:</b> Take profit now (sell 70-95%) — leave moonbag for higher targets

⚠️ <b>Reason:</b> Sudden pumps often reverse quickly"""

        debug_trace("token_tracker_72h.py/send_pump_alert")
        success = send_telegram_message(message)
        if success:
            token['alerts_sent']['take_profit_pump'] = True
            logger.info(f"Sent pump alert for {token['name']}")
    
    async def send_reversal_warning(self, token: Dict[str, Any], roi: float, price_change: float):
        """Send reversal warning alert"""
        message = f"""🔻 <b>Take Profit Warning</b>

🪙 <b>{token['name']} (${token['token']})</b>
📊 <b>Peak ROI:</b> {token['peak_roi']:.1f}x
📉 <b>Current ROI:</b> {roi:.1f}x
📉 <b>Recent Change:</b> {price_change:.1f}% in 15m

💡 <b>Action:</b> Take profits and protect gains
⚠️ <b>Reason:</b> Price reversing from peak - protect your profits"""

        debug_trace("token_tracker_72h.py/send_reversal_warning")
        success = send_telegram_message(message)
        if success:
            token['alerts_sent']['reversal_warning'] = True
            logger.info(f"Sent reversal warning for {token['name']}")
    
    async def check_token_status(self, token: Dict[str, Any]) -> bool:
        """
        Check a single token's status and send alerts if needed
        
        Args:
            token: Token tracking data
            
        Returns:
            Whether to continue tracking this token
        """
        try:
            # Check if token is older than 72 hours
            age_hours = (datetime.now().timestamp() - token['timestamp']) / 3600
            if age_hours > 72:
                logger.info(f"Token {token['name']} aged out (72h+ old)")
                return False
            
            # Get current data
            current_data = await self.get_current_token_data(token['address'])
            if not current_data:
                logger.warning(f"Could not fetch data for {token['name']}")
                return True  # Keep tracking, might be temporary API issue
            
            # Update token data
            current_mc = current_data['market_cap']
            roi = self.calculate_roi(token['entry_market_cap'], current_mc)
            
            # Update peak ROI
            if roi > token['peak_roi']:
                token['peak_roi'] = roi
            
            # Update tracking data
            token['last_check'] = datetime.now().timestamp()
            token['last_market_cap'] = current_mc
            token['last_price'] = current_data['price']
            
            # Check for alerts
            price_change_15m = current_data.get('price_change_15m', 0)
            
            # Target reached alerts
            if roi >= token['target_min_x'] and not token['alerts_sent']['min_target_reached']:
                await self.send_target_reached_alert(token, roi, 'min')
            
            if roi >= token['target_max_x'] and not token['alerts_sent']['max_target_reached']:
                await self.send_target_reached_alert(token, roi, 'max')
            
            # Pump alerts
            if (roi >= 2.0 and price_change_15m > 40 and 
                not token['alerts_sent']['take_profit_pump']):
                await self.send_pump_alert(token, roi, price_change_15m)
            
            # Reversal warnings
            if (roi >= 1.5 and roi < token['peak_roi'] * 0.8 and 
                not token['alerts_sent']['reversal_warning']):
                await self.send_reversal_warning(token, roi, price_change_15m)
            
            return True
            
        except Exception as e:
            logger.error(f"Error checking token {token.get('name', 'Unknown')}: {e}")
            return True
    
    async def run_tracking_cycle(self):
        """Run one tracking cycle for all tokens"""
        if not self.tracked_tokens:
            logger.info("No tokens currently being tracked")
            return
        
        logger.info(f"Checking {len(self.tracked_tokens)} tracked tokens...")
        
        # Check each token
        tokens_to_keep = []
        for token in self.tracked_tokens:
            should_continue = await self.check_token_status(token)
            if should_continue:
                tokens_to_keep.append(token)
            else:
                logger.info(f"Stopped tracking {token['name']}")
        
        # Update tracking list
        self.tracked_tokens = tokens_to_keep
        self.save_tracked_tokens()
        
        logger.info(f"Tracking cycle complete. {len(self.tracked_tokens)} tokens remaining")
    
    async def run_continuous_tracking(self, check_interval: int = 300):
        """
        Run continuous tracking with specified interval
        
        Args:
            check_interval: Seconds between checks (default: 5 minutes)
        """
        logger.info(f"Starting continuous 72h tracking (checking every {check_interval}s)")
        
        while True:
            try:
                await self.run_tracking_cycle()
                await asyncio.sleep(check_interval)
                
            except KeyboardInterrupt:
                logger.info("Tracking stopped by user")
                break
            except Exception as e:
                logger.error(f"Error in tracking cycle: {e}")
                await asyncio.sleep(check_interval)

# Integration function for main pipeline
def track_new_signal(token_data: Dict[str, Any]):
    """
    Add a new signaled token to tracking (for use by main pipeline)
    
    Args:
        token_data: Token data from the signal
    """
    tracker = TokenTracker72H()
    tracker.add_signal_token(token_data)

async def main():
    """Main function for running tracker standalone"""
    tracker = TokenTracker72H()
    await tracker.run_continuous_tracking()

if __name__ == "__main__":
    asyncio.run(main())
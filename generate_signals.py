"""
Signal Generation Module

This module generates trading signals (buy, take_profit, sell) for verified tokens.
"""

import os
import logging
import asyncio
import argparse
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta

from app import app, db
from models import Token, TradingSignal
from db_integration import create_signal

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('signals.log')
    ]
)
logger = logging.getLogger('signal_generation')

class SignalGenerator:
    """Class for generating trading signals for tokens"""
    
    def __init__(self):
        """Initialize the signal generator"""
        # Configure thresholds
        self.confidence_threshold = 70  # Minimum confidence score for buy signals
        self.min_market_cap = 100000  # Minimum market cap ($)
        self.min_social_score = 50  # Minimum social score 
        self.max_risk_level = 3  # Maximum risk level (1-5)
        
        # Take profit and sell thresholds
        self.take_profit_percentage = 100  # Take profit at 100% gain
        self.sell_price_drop_rate = -0.5  # Sell if price drops at 0.5% per minute
        self.sell_volume_change = -10.0  # Sell if volume drops by 10%
        
    async def process_verified_tokens(self):
        """Process verified tokens and generate buy signals"""
        logger.info("Processing verified tokens for buy signals")
        
        # Get verified tokens that don't have signals yet
        tokens = Token.query.filter_by(
            verified=True,
            signal_status="verified"
        ).order_by(Token.discovery_time.desc()).all()
        
        if not tokens:
            logger.info("No verified tokens to process")
            return
        
        logger.info(f"Found {len(tokens)} verified tokens to process")
        
        # Process each token
        signal_count = 0
        for token in tokens:
            try:
                if await self.generate_buy_signal(token):
                    signal_count += 1
            except Exception as e:
                logger.error(f"Error generating buy signal for {token.address}: {e}")
        
        logger.info(f"Signal generation complete. Generated {signal_count} buy signals")
    
    async def process_active_tokens(self):
        """Process tokens with active signals for take_profit or sell signals"""
        logger.info("Processing tokens with active signals")
        
        # Get tokens with buy signals (monitoring for take profit)
        tokens = Token.query.filter_by(
            signal_status="buy"
        ).all()
        
        if not tokens:
            logger.info("No tokens with active buy signals")
            return
        
        logger.info(f"Found {len(tokens)} tokens with active buy signals")
        
        # Process each token
        take_profit_count = 0
        sell_count = 0
        for token in tokens:
            try:
                # Get current price (in practice, you'd fetch this from an API)
                current_price = await self._get_current_price(token)
                buy_signal = TradingSignal.query.filter_by(
                    token_id=token.id,
                    signal_type="buy"
                ).order_by(TradingSignal.created_at.desc()).first()
                
                if not buy_signal:
                    continue
                
                # Calculate price change since buy signal
                buy_price = buy_signal.price_usd or 0
                if buy_price == 0:
                    continue
                
                price_change_pct = ((current_price - buy_price) / buy_price) * 100
                
                # Check if take profit threshold is reached
                if price_change_pct >= self.take_profit_percentage:
                    if await self.generate_take_profit_signal(token, current_price, price_change_pct):
                        take_profit_count += 1
                # Check if sell conditions are met (sustained price drop)
                elif self._should_sell(token, current_price):
                    if await self.generate_sell_signal(token, current_price, "Price drop triggered sell signal"):
                        sell_count += 1
            except Exception as e:
                logger.error(f"Error processing token {token.address}: {e}")
        
        logger.info(f"Signal processing complete. Generated {take_profit_count} take-profit signals and {sell_count} sell signals")
    
    async def generate_buy_signal(self, token: Token) -> bool:
        """
        Generate a buy signal for a token if it meets criteria
        
        Args:
            token: Token to generate buy signal for
            
        Returns:
            True if signal was generated, False otherwise
        """
        # Check if token meets buy criteria
        if not self._meets_buy_criteria(token):
            return False
        
        # Get current price (in real implementation, fetch from API)
        current_price = await self._get_current_price(token)
        
        # Generate confidence score
        confidence_score = self._calculate_confidence_score(token)
        
        # Create the signal
        reason = f"Token meets buy criteria with {confidence_score}% confidence"
        
        try:
            signal = create_signal(
                token_id=token.id,
                signal_type="buy",
                price_usd=current_price,
                market_cap=token.market_cap,
                confidence_score=confidence_score,
                reason=reason
            )
            
            if signal:
                # Update token status
                token.signal_status = "buy"
                token.signal_time = datetime.now()
                token.confidence_score = confidence_score
                db.session.commit()
                
                logger.info(f"Generated BUY signal for {token.symbol} at ${current_price}")
                return True
            else:
                logger.error(f"Failed to create BUY signal for {token.symbol}")
                return False
        except Exception as e:
            logger.error(f"Error creating BUY signal for {token.symbol}: {e}")
            db.session.rollback()
            return False
    
    async def generate_take_profit_signal(self, token: Token, current_price: float, price_change_pct: float) -> bool:
        """
        Generate a take_profit signal for a token
        
        Args:
            token: Token to generate take_profit signal for
            current_price: Current token price
            price_change_pct: Price change percentage since buy
            
        Returns:
            True if signal was generated, False otherwise
        """
        # Create the signal
        reason = f"Token reached take-profit threshold of {self.take_profit_percentage}% with {price_change_pct:.2f}% gain"
        
        try:
            signal = create_signal(
                token_id=token.id,
                signal_type="take_profit",
                price_usd=current_price,
                market_cap=token.market_cap,
                confidence_score=token.confidence_score,
                reason=reason
            )
            
            if signal:
                # Update token status
                token.signal_status = "take_profit"
                token.signal_time = datetime.now()
                db.session.commit()
                
                logger.info(f"Generated TAKE-PROFIT signal for {token.symbol} at ${current_price} with {price_change_pct:.2f}% gain")
                return True
            else:
                logger.error(f"Failed to create TAKE-PROFIT signal for {token.symbol}")
                return False
        except Exception as e:
            logger.error(f"Error creating TAKE-PROFIT signal for {token.symbol}: {e}")
            db.session.rollback()
            return False
    
    async def generate_sell_signal(self, token: Token, current_price: float, reason: str) -> bool:
        """
        Generate a sell signal for a token
        
        Args:
            token: Token to generate sell signal for
            current_price: Current token price
            reason: Reason for selling
            
        Returns:
            True if signal was generated, False otherwise
        """
        try:
            signal = create_signal(
                token_id=token.id,
                signal_type="sell",
                price_usd=current_price,
                market_cap=token.market_cap,
                confidence_score=token.confidence_score,
                reason=reason
            )
            
            if signal:
                # Update token status
                token.signal_status = "sell"
                token.signal_time = datetime.now()
                db.session.commit()
                
                logger.info(f"Generated SELL signal for {token.symbol} at ${current_price}: {reason}")
                return True
            else:
                logger.error(f"Failed to create SELL signal for {token.symbol}")
                return False
        except Exception as e:
            logger.error(f"Error creating SELL signal for {token.symbol}: {e}")
            db.session.rollback()
            return False
    
    def _meets_buy_criteria(self, token: Token) -> bool:
        """
        Check if token meets buy criteria
        
        Args:
            token: Token to check
            
        Returns:
            True if token meets buy criteria, False otherwise
        """
        # Check confidence score (initial screen)
        if not token.confidence_score or token.confidence_score < self.confidence_threshold:
            return False
        
        # Check market cap
        if not token.market_cap or token.market_cap < self.min_market_cap:
            return False
        
        # Check social score
        if not token.social_score or token.social_score < self.min_social_score:
            return False
        
        # Check risk level
        if not token.risk_level or token.risk_level > self.max_risk_level:
            return False
        
        return True
    
    def _calculate_confidence_score(self, token: Token) -> int:
        """
        Calculate confidence score for a token
        
        Args:
            token: Token to calculate confidence for
            
        Returns:
            Confidence score (0-100)
        """
        # If token already has a confidence score, use it
        if token.confidence_score:
            return token.confidence_score
        
        # Otherwise, calculate based on security and social scores
        security_score = token.security_score or 0
        social_score = token.social_score or 0
        risk_level = token.risk_level or 5
        
        # Weighted average of scores, with penalty for high risk
        confidence = (security_score * 0.4) + (social_score * 0.4) + ((6 - risk_level) * 5)
        
        # Cap between 0 and 100
        return max(0, min(100, int(confidence)))
    
    async def _get_current_price(self, token: Token) -> float:
        """
        Get current price for a token (would be from API in real implementation)
        
        Args:
            token: Token to get price for
            
        Returns:
            Current price in USD
        """
        # In a real implementation, fetch from API
        # For now, use the latest price we have
        if token.price_usd:
            return token.price_usd
        else:
            return 0.0001  # Default value for testing
    
    def _should_sell(self, token: Token, current_price: float) -> bool:
        """
        Check if a token should be sold based on price/volume changes
        
        Args:
            token: Token to check
            current_price: Current token price
            
        Returns:
            True if token should be sold, False otherwise
        """
        # In a real implementation, this would analyze price movements over time
        # and check for sustained downward trends
        
        # For this prototype, we'll just use a simple check based on metrics in token.metrics_data
        if not token.metrics_data:
            return False
        
        # Check for historical data
        historical_data = token.metrics_data.get('historical_data', [])
        if len(historical_data) < 2:
            return False
        
        # Get last two data points
        latest = historical_data[-1]
        previous = historical_data[-2]
        
        # Calculate price change rate
        latest_price = latest.get('price_usd', 0)
        previous_price = previous.get('price_usd', 0)
        
        if previous_price == 0:
            return False
        
        # Parse timestamps
        try:
            latest_time = datetime.fromisoformat(latest.get('timestamp').replace('Z', '+00:00'))
            previous_time = datetime.fromisoformat(previous.get('timestamp').replace('Z', '+00:00'))
            
            # Calculate time difference in minutes
            time_diff = (latest_time - previous_time).total_seconds() / 60
            
            if time_diff == 0:
                return False
            
            # Calculate price change rate per minute
            price_change_rate = ((latest_price - previous_price) / previous_price) / time_diff * 100
            
            # Calculate volume change
            latest_volume = latest.get('volume_24h', 0)
            previous_volume = previous.get('volume_24h', 0)
            
            if previous_volume == 0:
                volume_change_pct = 0
            else:
                volume_change_pct = ((latest_volume - previous_volume) / previous_volume) * 100
            
            # Check against thresholds
            return (price_change_rate <= self.sell_price_drop_rate and 
                    volume_change_pct <= self.sell_volume_change)
        except Exception as e:
            logger.error(f"Error checking sell conditions: {e}")
            return False

async def run_signal_generation():
    """Run the signal generation process"""
    logger.info("Starting signal generation process")
    
    with app.app_context():
        signal_generator = SignalGenerator()
        
        # Process verified tokens for buy signals
        await signal_generator.process_verified_tokens()
        
        # Process tokens with active signals for take_profit/sell signals
        await signal_generator.process_active_tokens()
        
        logger.info("Signal generation process complete")

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Generate trading signals')
    parser.add_argument('--buy-only', action='store_true',
                        help='Only generate buy signals for verified tokens')
    parser.add_argument('--monitor-only', action='store_true',
                        help='Only process tokens with active signals')
    
    args = parser.parse_args()
    
    # Run signal generation with appropriate options
    async def run():
        with app.app_context():
            signal_generator = SignalGenerator()
            
            if args.buy_only:
                await signal_generator.process_verified_tokens()
            elif args.monitor_only:
                await signal_generator.process_active_tokens()
            else:
                # Run both by default
                await signal_generator.process_verified_tokens()
                await signal_generator.process_active_tokens()
    
    asyncio.run(run())

if __name__ == '__main__':
    main()
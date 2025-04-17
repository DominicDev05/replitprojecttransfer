"""
Token Tracker Module

Tracks tokens that have received buy signals and generates take profit/sell signals.
"""

import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set, Tuple

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.models.schemas import Token, TokenStatus, PipelineStage, AuditLog, TokenSnapshot, SignalType, Signal
from solana_token_discovery.database.mongodb.client import mongodb_client
from solana_token_discovery.api.birdeye.client import BirdEyeAPIClient

logger = Logger("tracker")

class TokenTracker:
    """
    Tracks tokens that have received buy signals and generates
    take profit/sell signals based on price action.
    """
    
    def __init__(self):
        """Initialize the token tracker component"""
        self.birdeye_client = BirdEyeAPIClient(pipeline="tracking")
        self.db = mongodb_client
        
        # Initialize tracking settings from config
        self.take_profit_percentage = settings.pipeline.take_profit_percentage
        self.stop_loss_percentage = settings.pipeline.stop_loss_percentage
        self.price_decline_threshold = settings.pipeline.price_decline_threshold
        self.volume_decline_threshold = settings.pipeline.volume_decline_threshold
        
        # Tracking intervals
        self.initial_check_interval = settings.pipeline.initial_check_interval_seconds
        self.standard_check_interval = settings.pipeline.standard_check_interval_seconds
        self.low_priority_check_interval = settings.pipeline.low_priority_check_interval_seconds
        
        # Cache for signals that were already generated
        self.generated_signals: Set[str] = set()
        
        logger.info("Initialized token tracker component", 
                   take_profit_percentage=self.take_profit_percentage,
                   stop_loss_percentage=self.stop_loss_percentage,
                   price_decline_threshold=self.price_decline_threshold,
                   volume_decline_threshold=self.volume_decline_threshold)
    
    async def track_tokens(self) -> Tuple[List[Signal], List[Signal]]:
        """
        Track tokens and generate take profit/sell signals.
        
        Returns:
            Tuple of (take_profit_signals, sell_signals)
        """
        logger.info("Starting token tracking")
        
        # Get tokens that are in tracking stage
        tokens = self.db.get_tokens_by_status(TokenStatus.TRACKING, limit=50)
        
        # Filter out tokens that don't need to be checked yet
        now = datetime.utcnow()
        tokens_to_check = []
        
        for token in tokens:
            last_checked = token.get('last_checked')
            check_frequency = token.get('check_frequency', self.standard_check_interval)
            
            if last_checked:
                # Convert ISO string to datetime if needed
                if isinstance(last_checked, str):
                    last_checked = datetime.fromisoformat(last_checked.replace('Z', '+00:00'))
                
                # Check if enough time has passed since last check
                time_since_check = (now - last_checked).total_seconds()
                if time_since_check < check_frequency:
                    continue
            
            tokens_to_check.append(token)
        
        if not tokens_to_check:
            logger.info("No tokens need checking at this time")
            return [], []
        
        take_profit_signals = []
        sell_signals = []
        
        for token_data in tokens_to_check:
            token_address = token_data['address']
            token_name = token_data['name']
            token_symbol = token_data['symbol']
            
            # Get latest price and metrics
            tracking_metrics = await self._get_tracking_metrics(token_address)
            
            # Skip if we couldn't get metrics
            if not tracking_metrics:
                continue
            
            # Extract current price and high prices
            current_price = tracking_metrics.get('price_usd', 0)
            entry_price = token_data.get('entry_price', 0)
            highest_price = max(token_data.get('highest_price', 0), current_price)
            
            # Update highest price if current price is higher
            if current_price > token_data.get('highest_price', 0):
                tracking_metrics['highest_price'] = current_price
            
            # Calculate price change percentages
            price_change_from_entry = 0
            if entry_price > 0:
                price_change_from_entry = ((current_price / entry_price) - 1) * 100
            
            price_change_from_high = 0
            if highest_price > 0:
                price_change_from_high = ((current_price / highest_price) - 1) * 100
            
            # Add price changes to metrics
            tracking_metrics['price_change_from_entry'] = price_change_from_entry
            tracking_metrics['price_change_from_high'] = price_change_from_high
            
            # Update last checked time and metrics
            tracking_metrics['last_checked'] = now
            self.db.update_token(token_address, tracking_metrics)
            
            # Create token snapshot
            snapshot = TokenSnapshot(
                token_address=token_address,
                token_symbol=token_symbol,
                pipeline_stage=PipelineStage.TRACKING,
                price_usd=current_price,
                volume_5min=tracking_metrics.get('volume_5min', 0),
                raw_data=tracking_metrics
            )
            self.db.insert_token_snapshot(snapshot)
            
            # Check for take profit signal
            take_profit_signal = self._check_take_profit(token_data, tracking_metrics)
            if take_profit_signal:
                take_profit_signals.append(take_profit_signal)
                
                # Update token status
                self.db.update_token(token_address, {
                    'status': TokenStatus.TAKE_PROFIT_TRIGGERED,
                    'take_profits_triggered': token_data.get('take_profits_triggered', []) + [current_price]
                })
                
                # Create audit log
                audit_log = AuditLog(
                    action="take_profit_signal_generated",
                    pipeline_stage=PipelineStage.TRACKING,
                    token_address=token_address,
                    token_symbol=token_symbol,
                    details={
                        "current_price": current_price,
                        "entry_price": entry_price,
                        "price_change_percent": price_change_from_entry,
                        "take_profit_percentage": self.take_profit_percentage
                    }
                )
                self.db.insert_audit_log(audit_log)
                
                logger.info(
                    f"Generated take profit signal",
                    token_address=token_address,
                    symbol=token_symbol,
                    current_price=current_price,
                    entry_price=entry_price,
                    price_change_percent=price_change_from_entry
                )
                
                # After take profit, continue tracking at lower frequency
                self.db.update_token(token_address, {
                    'check_frequency': self.low_priority_check_interval
                })
                continue
            
            # Check for sell signal
            sell_signal = self._check_sell(token_data, tracking_metrics)
            if sell_signal:
                sell_signals.append(sell_signal)
                
                # Update token status
                self.db.update_token(token_address, {
                    'status': TokenStatus.SELL_SIGNAL_TRIGGERED
                })
                
                # Create audit log
                audit_log = AuditLog(
                    action="sell_signal_generated",
                    pipeline_stage=PipelineStage.TRACKING,
                    token_address=token_address,
                    token_symbol=token_symbol,
                    details={
                        "current_price": current_price,
                        "highest_price": highest_price,
                        "price_change_from_high": price_change_from_high,
                        "volume_change": tracking_metrics.get('volume_change_5min', 0)
                    }
                )
                self.db.insert_audit_log(audit_log)
                
                logger.info(
                    f"Generated sell signal",
                    token_address=token_address,
                    symbol=token_symbol,
                    current_price=current_price,
                    highest_price=highest_price,
                    price_change_from_high=price_change_from_high
                )
                
                # After sell signal, track at lowest frequency
                self.db.update_token(token_address, {
                    'check_frequency': self.low_priority_check_interval
                })
                continue
            
            # Update checking frequency based on price action
            updated_frequency = self._determine_check_frequency(token_data, tracking_metrics)
            if updated_frequency != token_data.get('check_frequency'):
                self.db.update_token(token_address, {
                    'check_frequency': updated_frequency
                })
        
        logger.info(
            f"Token tracking completed",
            total_checked=len(tokens_to_check),
            take_profit_signals=len(take_profit_signals),
            sell_signals=len(sell_signals)
        )
        
        return take_profit_signals, sell_signals
    
    async def _get_tracking_metrics(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get tracking metrics for a token.
        
        Args:
            token_address: Token address
            
        Returns:
            Tracking metrics or None if error
        """
        try:
            # Get token price from BirdEye
            price_data = self.birdeye_client.get_token_price(token_address)
            price_usd = float(price_data.get('value', 0))
            
            # Get recent price history to calculate price change
            price_history = self.birdeye_client.get_token_price_history(token_address, interval='5m', limit=12)
            
            # Calculate 5-minute volume and price changes
            volume_5min = 0
            volume_change_5min = 0
            price_change_5min = 0
            
            if price_history and len(price_history) >= 2:
                # Most recent 5-minute volume
                latest_volume = float(price_history[0].get('v', 0))
                volume_5min = latest_volume
                
                # Price change over last 5 minutes
                latest_close = float(price_history[0].get('c', 0))
                previous_close = float(price_history[1].get('c', 0))
                
                if previous_close > 0:
                    price_change_5min = ((latest_close / previous_close) - 1) * 100
                
                # Volume change over last 5 minutes
                previous_volume = float(price_history[1].get('v', 0))
                if previous_volume > 0:
                    volume_change_5min = ((latest_volume / previous_volume) - 1) * 100
            
            # Compile metrics
            metrics = {
                'price_usd': price_usd,
                'current_price': price_usd,
                'volume_5min': volume_5min,
                'price_change_5min': price_change_5min,
                'volume_change_5min': volume_change_5min
            }
            
            return metrics
        except Exception as e:
            logger.error(
                f"Error getting tracking metrics",
                token_address=token_address,
                error=str(e)
            )
            return None
    
    def _check_take_profit(self, token_data: Dict[str, Any], metrics: Dict[str, Any]) -> Optional[Signal]:
        """
        Check if token meets take profit criteria.
        
        Args:
            token_data: Token data
            metrics: Tracking metrics
            
        Returns:
            Take profit signal or None
        """
        token_address = token_data['address']
        token_name = token_data['name']
        token_symbol = token_data['symbol']
        
        # Check if we already generated a take profit signal for this token
        take_profit_key = f"take_profit_{token_address}"
        if take_profit_key in self.generated_signals:
            return None
        
        # Get prices
        current_price = metrics.get('price_usd', 0)
        entry_price = token_data.get('entry_price', 0)
        
        # Calculate price change percentage
        price_change_percent = 0
        if entry_price > 0:
            price_change_percent = ((current_price / entry_price) - 1) * 100
        
        # Check if we hit take profit target
        if price_change_percent >= self.take_profit_percentage:
            # Create take profit signal
            signal = Signal(
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_symbol,
                signal_type=SignalType.TAKE_PROFIT,
                price_usd=current_price,
                market_cap=token_data.get('market_cap', 0),
                confidence_score=100,  # High confidence for take profit
                justification=self._generate_take_profit_justification(
                    token_symbol, price_change_percent, entry_price, current_price
                ),
                source="system"
            )
            
            # Insert signal into database
            self.db.insert_signal(signal)
            self.generated_signals.add(take_profit_key)
            
            return signal
        
        return None
    
    def _check_sell(self, token_data: Dict[str, Any], metrics: Dict[str, Any]) -> Optional[Signal]:
        """
        Check if token meets sell criteria.
        
        Args:
            token_data: Token data
            metrics: Tracking metrics
            
        Returns:
            Sell signal or None
        """
        token_address = token_data['address']
        token_name = token_data['name']
        token_symbol = token_data['symbol']
        
        # Check if we already generated a sell signal for this token
        sell_key = f"sell_{token_address}"
        if sell_key in self.generated_signals:
            return None
        
        # Get prices
        current_price = metrics.get('price_usd', 0)
        highest_price = max(token_data.get('highest_price', 0), current_price)
        
        # Calculate price decline from highest
        price_decline_percent = 0
        if highest_price > 0:
            price_decline_percent = ((current_price / highest_price) - 1) * 100
        
        # Get price and volume change in last 5 minutes
        price_change_5min = metrics.get('price_change_5min', 0)
        volume_change_5min = metrics.get('volume_change_5min', 0)
        
        # Check for rapid price decline with volume drop (panic selling)
        rapid_decline = (
            price_change_5min <= -self.price_decline_threshold and
            volume_change_5min <= -self.volume_decline_threshold
        )
        
        # Check for substantial drop from peak
        peak_decline = price_decline_percent <= -self.stop_loss_percentage
        
        # Generate sell signal if either condition is met
        if rapid_decline or peak_decline:
            # Create sell signal
            signal = Signal(
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_symbol,
                signal_type=SignalType.SELL,
                price_usd=current_price,
                market_cap=token_data.get('market_cap', 0),
                confidence_score=90,  # High confidence for sell signals
                justification=self._generate_sell_justification(
                    token_symbol, price_decline_percent, price_change_5min, 
                    volume_change_5min, rapid_decline, peak_decline
                ),
                source="system"
            )
            
            # Insert signal into database
            self.db.insert_signal(signal)
            self.generated_signals.add(sell_key)
            
            return signal
        
        return None
    
    def _determine_check_frequency(self, token_data: Dict[str, Any], metrics: Dict[str, Any]) -> int:
        """
        Determine how frequently to check token based on current conditions.
        
        Args:
            token_data: Token data
            metrics: Tracking metrics
            
        Returns:
            Check frequency in seconds
        """
        # By default, use standard check interval
        check_frequency = self.standard_check_interval
        
        # Get price changes
        price_change_5min = metrics.get('price_change_5min', 0)
        price_change_from_entry = metrics.get('price_change_from_entry', 0)
        
        # Check more frequently if:
        # 1. Price is moving rapidly in either direction
        if abs(price_change_5min) >= 5:
            check_frequency = self.initial_check_interval
        # 2. Price is getting close to take profit target
        elif price_change_from_entry >= (self.take_profit_percentage * 0.7):
            check_frequency = self.initial_check_interval
        # 3. Price is dropping significantly from entry
        elif price_change_from_entry <= -10:
            check_frequency = self.initial_check_interval
        
        return check_frequency
    
    def _generate_take_profit_justification(self, token_symbol: str, 
                                          price_change_percent: float,
                                          entry_price: float,
                                          current_price: float) -> str:
        """
        Generate a justification for the take profit signal.
        
        Args:
            token_symbol: Token symbol
            price_change_percent: Price change percentage from entry
            entry_price: Entry price
            current_price: Current price
            
        Returns:
            Justification text
        """
        return (
            f"TAKE PROFIT signal for {token_symbol} - Price increased by {price_change_percent:.1f}% "
            f"from entry (${entry_price:.6f} → ${current_price:.6f}). Target gain of "
            f"{self.take_profit_percentage:.1f}% reached!"
        )
    
    def _generate_sell_justification(self, token_symbol: str,
                                   price_decline_percent: float,
                                   price_change_5min: float,
                                   volume_change_5min: float,
                                   rapid_decline: bool,
                                   peak_decline: bool) -> str:
        """
        Generate a justification for the sell signal.
        
        Args:
            token_symbol: Token symbol
            price_decline_percent: Price decline percentage from highest
            price_change_5min: Price change in last 5 minutes
            volume_change_5min: Volume change in last 5 minutes
            rapid_decline: Whether rapid decline triggered the signal
            peak_decline: Whether decline from peak triggered the signal
            
        Returns:
            Justification text
        """
        reasons = []
        
        if rapid_decline:
            reasons.append(
                f"Rapid price decline of {abs(price_change_5min):.1f}% "
                f"with {abs(volume_change_5min):.1f}% volume drop in 5 minutes"
            )
        
        if peak_decline:
            reasons.append(
                f"Price dropped {abs(price_decline_percent):.1f}% from peak"
            )
        
        return f"SELL signal for {token_symbol} - {'; '.join(reasons)}"

# Create a global token tracker instance
token_tracker = TokenTracker()
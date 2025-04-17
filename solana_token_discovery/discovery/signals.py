"""
Signal Generator Module

Generates buy/sell/take profit signals for verified tokens.
"""

import time
from datetime import datetime
from typing import List, Dict, Any, Optional, Set, Tuple

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.models.schemas import Token, TokenStatus, PipelineStage, AuditLog, TokenSnapshot, SignalType, Signal
from solana_token_discovery.database.mongodb.client import mongodb_client

logger = Logger("signals")

class SignalGenerator:
    """
    Generates trading signals for verified tokens.
    """
    
    def __init__(self):
        """Initialize the signal generator component"""
        self.db = mongodb_client
        
        # Cache for signals that were already generated
        self.generated_signals: Set[str] = set()
        
        logger.info("Initialized signal generator component")
    
    async def generate_buy_signals(self) -> List[Signal]:
        """
        Generate buy signals for fully verified tokens.
        
        Returns:
            List of generated buy signals
        """
        logger.info("Starting buy signal generation")
        
        # Get fully verified tokens that haven't been moved to tracking yet
        tokens = self.db.get_tokens_by_status(TokenStatus.FULLY_VERIFIED, limit=20)
        tokens = [t for t in tokens if t['pipeline_stage'] == PipelineStage.SIGNAL_GENERATION]
        
        # Filter out tokens we already generated signals for
        tokens_to_check = [
            token for token in tokens 
            if f"buy_{token['address']}" not in self.generated_signals
        ]
        
        if not tokens_to_check:
            logger.info("No new tokens for buy signals")
            return []
        
        generated_signals = []
        
        for token_data in tokens_to_check:
            token_address = token_data['address']
            token_name = token_data['name']
            token_symbol = token_data['symbol']
            signal_key = f"buy_{token_address}"
            
            # Check if we already generated a buy signal for this token
            existing_signal = self.db.get_latest_signal(token_address, SignalType.BUY)
            if existing_signal:
                self.generated_signals.add(signal_key)
                continue
            
            # Generate buy signal
            price_usd = token_data.get('price_usd', 0)
            market_cap = token_data.get('market_cap', 0)
            confidence_score = token_data.get('confidence_score', 0)
            
            # Create signal model
            signal = Signal(
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_symbol,
                signal_type=SignalType.BUY,
                price_usd=price_usd,
                market_cap=market_cap,
                confidence_score=confidence_score,
                justification=self._generate_buy_justification(token_data),
                source="system"
            )
            
            # Insert signal into database
            self.db.insert_signal(signal)
            generated_signals.append(signal)
            self.generated_signals.add(signal_key)
            
            # Update token status and add entry price
            self.db.update_token(token_address, {
                'status': TokenStatus.TRACKING,
                'pipeline_stage': PipelineStage.TRACKING,
                'entry_price': price_usd,
                'current_price': price_usd,
                'highest_price': price_usd,
                'last_checked': datetime.utcnow(),
                'check_frequency': settings.pipeline.initial_check_interval_seconds
            })
            
            # Create audit log
            audit_log = AuditLog(
                action="buy_signal_generated",
                pipeline_stage=PipelineStage.SIGNAL_GENERATION,
                token_address=token_address,
                token_symbol=token_symbol,
                details={
                    "price_usd": price_usd,
                    "market_cap": market_cap,
                    "confidence_score": confidence_score
                }
            )
            self.db.insert_audit_log(audit_log)
            
            logger.info(
                f"Generated buy signal",
                token_address=token_address,
                symbol=token_symbol,
                price_usd=price_usd,
                confidence_score=confidence_score
            )
        
        logger.info(
            f"Buy signal generation completed",
            total_checked=len(tokens_to_check),
            signals_generated=len(generated_signals)
        )
        
        return generated_signals
    
    def _generate_buy_justification(self, token_data: Dict[str, Any]) -> str:
        """
        Generate a justification for the buy signal.
        
        Args:
            token_data: Token data
            
        Returns:
            Justification text
        """
        # Extract relevant metrics
        market_cap = token_data.get('market_cap', 0)
        volume_24h = token_data.get('volume_24h', 0)
        volume_5min = token_data.get('volume_5min', 0)
        volume_change_24h = token_data.get('volume_change_24h', 0)
        liquidity = token_data.get('liquidity_usd', 0)
        risk_level = token_data.get('risk_level', 5)
        top_holder_percentage = token_data.get('top_holder_percentage', 0)
        mention_count = token_data.get('mention_count_24h', 0)
        
        # Format numbers for display
        market_cap_str = f"${market_cap:,.0f}" if market_cap >= 1000 else f"${market_cap:.2f}"
        volume_24h_str = f"${volume_24h:,.0f}" if volume_24h >= 1000 else f"${volume_24h:.2f}"
        volume_5min_str = f"${volume_5min:,.0f}" if volume_5min >= 1000 else f"${volume_5min:.2f}"
        liquidity_str = f"${liquidity:,.0f}" if liquidity >= 1000 else f"${liquidity:.2f}"
        
        # Reasons for the buy signal
        reasons = []
        
        # Market cap in good range
        if 70000 <= market_cap <= 11000000:
            reasons.append(f"Market cap is in optimal range at {market_cap_str}")
        
        # Good liquidity
        if liquidity >= 25000:
            reasons.append(f"Strong liquidity of {liquidity_str}")
        
        # High 5-minute volume
        if volume_5min >= 1000:
            reasons.append(f"High 5-minute volume of {volume_5min_str}")
        
        # High 24-hour volume
        if volume_24h >= 50000:
            reasons.append(f"Solid 24-hour volume of {volume_24h_str}")
        
        # Volume growth
        if volume_change_24h >= 50:
            reasons.append(f"Volume increased by {volume_change_24h:.1f}% in 24 hours")
        
        # Low risk level
        if risk_level <= 2:
            reasons.append(f"Low risk security profile (level {risk_level}/5)")
        
        # Decent holder distribution
        if top_holder_percentage <= 35:
            reasons.append(f"Top holder owns only {top_holder_percentage:.1f}% of supply")
        
        # Social mentions
        if mention_count >= 10:
            reasons.append(f"{mention_count} social media mentions in 24 hours")
        
        # If we have at least 3 reasons, use those
        if len(reasons) >= 3:
            justification_text = f"BUY signal generated due to: {reasons[0]}; {reasons[1]}; {reasons[2]}"
            if len(reasons) > 3:
                justification_text += f"; and {len(reasons) - 3} more factors"
        else:
            # Generic justification if we don't have enough specific reasons
            justification_text = "BUY signal generated based on overall pattern recognition and momentum indicators"
        
        return justification_text

# Create a global signal generator instance
signal_generator = SignalGenerator()
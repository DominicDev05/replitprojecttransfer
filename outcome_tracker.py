#!/usr/bin/env python3
"""
Outcome Tracker System
Tracks actual token performance and updates historical learning database
"""

import asyncio
import aiohttp
import logging
import json
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from pathlib import Path

# Configure logging
logger = logging.getLogger("outcome_tracker")

class OutcomeTracker:
    """
    System to track actual token outcomes and feed back into learning system
    """
    
    def __init__(self):
        """Initialize outcome tracker"""
        self.session = None
        self.tracked_signals = {}
        self.update_interval = 3600  # Check every hour
        self.outcome_file = "tracked_outcomes.json"
        self._load_tracked_signals()
        logger.info("📊 Outcome Tracker initialized")
    
    def _load_tracked_signals(self):
        """Load previously tracked signals from file"""
        try:
            if Path(self.outcome_file).exists():
                with open(self.outcome_file, 'r') as f:
                    self.tracked_signals = json.load(f)
                logger.info(f"📂 Loaded {len(self.tracked_signals)} tracked signals")
            else:
                self.tracked_signals = {}
        except Exception as e:
            logger.error(f"Failed to load tracked signals: {e}")
            self.tracked_signals = {}
    
    def _save_tracked_signals(self):
        """Save tracked signals to file"""
        try:
            with open(self.outcome_file, 'w') as f:
                json.dump(self.tracked_signals, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save tracked signals: {e}")
    
    async def ensure_session(self):
        """Ensure we have an active HTTP session"""
        if not self.session:
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15))
    
    async def close_session(self):
        """Close HTTP session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    def register_signal(self, token_data: Dict[str, Any], signal_type: str, conviction_score: int) -> bool:
        """
        Register a new signal for outcome tracking
        
        Args:
            token_data: Complete token information
            signal_type: SNIPER/EARLY_ENTRY
            conviction_score: Conviction score used
            
        Returns:
            Success boolean
        """
        try:
            token_address = token_data.get('address', '')
            token_name = token_data.get('name', 'Unknown')
            
            if not token_address:
                logger.warning(f"No address provided for {token_name}")
                return False
            
            # Create tracking record
            tracking_record = {
                'token_address': token_address,
                'token_name': token_name,
                'token_symbol': token_data.get('symbol', ''),
                'signal_timestamp': datetime.now().isoformat(),
                'signal_type': signal_type,
                'conviction_score': conviction_score,
                'entry_price': float(token_data.get('price', 0)),
                'entry_market_cap': float(token_data.get('market_cap', 0)),
                'entry_liquidity': float(token_data.get('liquidity', 0)),
                'entry_volume_24h': float(token_data.get('volume_24h', 0)),
                'age_hours_at_signal': float(token_data.get('age_hours', 0)),
                'social_score_at_signal': int(token_data.get('social_score', 0)),
                'chart_pattern': token_data.get('chart_pattern', 'unknown'),
                'trend_direction': token_data.get('trend_direction', 'unknown'),
                'volume_trend': token_data.get('volume_trend', 'unknown'),
                
                # Outcome tracking fields
                'outcome_checks': 0,
                'best_price': float(token_data.get('price', 0)),
                'worst_price': float(token_data.get('price', 0)),
                'outcome_10m': None,
                'outcome_30m': None,
                'outcome_1h': None,
                'outcome_4h': None,
                'outcome_24h': None,
                'final_outcome_category': None,
                'last_check': None,
                'tracking_complete': False
            }
            
            # Add to tracked signals
            self.tracked_signals[token_address] = tracking_record
            self._save_tracked_signals()
            
            logger.info(f"🎯 Registered signal for tracking: {token_name} ({signal_type}, conviction {conviction_score})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to register signal: {e}")
            return False
    
    async def update_all_outcomes(self) -> Dict[str, Any]:
        """
        Update outcomes for all tracked signals
        
        Returns:
            Update summary statistics
        """
        try:
            logger.info("🔄 Starting outcome update cycle...")
            
            active_signals = {addr: signal for addr, signal in self.tracked_signals.items() 
                            if not signal.get('tracking_complete', False)}
            
            if not active_signals:
                logger.info("No active signals to track")
                return {'updated': 0, 'completed': 0, 'failed': 0}
            
            updated = 0
            completed = 0
            failed = 0
            
            await self.ensure_session()
            
            for token_address, signal_record in active_signals.items():
                try:
                    # Get current token price
                    current_price = await self._get_current_price(token_address)
                    
                    if current_price > 0:
                        # Calculate outcomes at various timeframes
                        updated_record = await self._update_signal_outcomes(
                            signal_record, current_price
                        )
                        
                        # Check if tracking is complete (24+ hours)
                        signal_time = datetime.fromisoformat(signal_record['signal_timestamp'])
                        hours_elapsed = (datetime.now() - signal_time).total_seconds() / 3600
                        
                        if hours_elapsed >= 24:
                            updated_record['tracking_complete'] = True
                            completed += 1
                            
                            # Update historical memory
                            await self._update_historical_memory(updated_record)
                            
                            logger.info(f"✅ Completed tracking: {updated_record['token_name']} "
                                      f"(24h: {updated_record['outcome_24h']:+.1f}%)")
                        
                        self.tracked_signals[token_address] = updated_record
                        updated += 1
                        
                    else:
                        logger.warning(f"No price data for {signal_record['token_name']}")
                        failed += 1
                    
                    # Small delay to avoid rate limiting
                    await asyncio.sleep(0.5)
                    
                except Exception as e:
                    logger.error(f"Failed to update {signal_record.get('token_name', 'Unknown')}: {e}")
                    failed += 1
            
            # Save updated data
            self._save_tracked_signals()
            
            summary = {
                'updated': updated,
                'completed': completed,
                'failed': failed,
                'total_active': len(active_signals),
                'total_tracked': len(self.tracked_signals),
                'update_timestamp': datetime.now().isoformat()
            }
            
            logger.info(f"📊 Update complete: {updated} updated, {completed} completed, {failed} failed")
            return summary
            
        except Exception as e:
            logger.error(f"Outcome update cycle failed: {e}")
            return {'error': str(e)}
        finally:
            await self.close_session()
    
    async def _get_current_price(self, token_address: str) -> float:
        """Get current token price from DexScreener"""
        try:
            await self.ensure_session()
            
            url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    pairs = data.get('pairs', [])
                    
                    if pairs:
                        for pair in pairs:
                            if pair.get('chainId') == 'solana':
                                price_usd = float(pair.get('priceUsd', 0))
                                if price_usd > 0:
                                    return price_usd
                
                return 0.0
                
        except Exception as e:
            logger.error(f"Error getting current price for {token_address}: {e}")
            return 0.0
    
    async def _update_signal_outcomes(self, signal_record: Dict[str, Any], current_price: float) -> Dict[str, Any]:
        """Update outcome percentages for different timeframes"""
        try:
            entry_price = signal_record['entry_price']
            signal_time = datetime.fromisoformat(signal_record['signal_timestamp'])
            hours_elapsed = (datetime.now() - signal_time).total_seconds() / 3600
            
            # Calculate current ROI
            current_roi = ((current_price - entry_price) / entry_price * 100) if entry_price > 0 else 0
            
            # Update best/worst prices
            signal_record['best_price'] = max(signal_record.get('best_price', entry_price), current_price)
            signal_record['worst_price'] = min(signal_record.get('worst_price', entry_price), current_price)
            
            # Update outcomes at specific timeframes
            if hours_elapsed >= 0.17 and signal_record['outcome_10m'] is None:  # 10 minutes
                signal_record['outcome_10m'] = current_roi
            
            if hours_elapsed >= 0.5 and signal_record['outcome_30m'] is None:  # 30 minutes
                signal_record['outcome_30m'] = current_roi
            
            if hours_elapsed >= 1.0 and signal_record['outcome_1h'] is None:  # 1 hour
                signal_record['outcome_1h'] = current_roi
            
            if hours_elapsed >= 4.0 and signal_record['outcome_4h'] is None:  # 4 hours
                signal_record['outcome_4h'] = current_roi
            
            if hours_elapsed >= 24.0 and signal_record['outcome_24h'] is None:  # 24 hours
                signal_record['outcome_24h'] = current_roi
                signal_record['final_outcome_category'] = self._categorize_outcome(current_roi)
            
            signal_record['outcome_checks'] = signal_record.get('outcome_checks', 0) + 1
            signal_record['last_check'] = datetime.now().isoformat()
            signal_record['current_roi'] = current_roi
            
            return signal_record
            
        except Exception as e:
            logger.error(f"Error updating signal outcomes: {e}")
            return signal_record
    
    def _categorize_outcome(self, roi: float) -> str:
        """Categorize the final outcome"""
        if roi >= 50:
            return "major_winner"
        elif roi >= 30:
            return "winner"
        elif roi >= 10:
            return "small_gain"
        elif roi >= -10:
            return "neutral"
        elif roi >= -30:
            return "small_loss"
        elif roi >= -50:
            return "loss"
        else:
            return "major_loss"
    
    async def _update_historical_memory(self, completed_record: Dict[str, Any]):
        """Update historical memory with completed outcome"""
        try:
            # Import here to avoid circular imports
            from historical_memory import historical_memory
            
            # Update the outcome in historical database
            success = historical_memory.update_token_outcome(
                completed_record['token_address'],
                completed_record['outcome_24h']
            )
            
            if success:
                logger.info(f"📚 Updated historical memory for {completed_record['token_name']}")
            else:
                logger.warning(f"Failed to update historical memory for {completed_record['token_name']}")
                
        except Exception as e:
            logger.error(f"Error updating historical memory: {e}")
    
    def get_tracking_summary(self) -> Dict[str, Any]:
        """Get summary of tracking performance"""
        try:
            total_signals = len(self.tracked_signals)
            completed_signals = sum(1 for s in self.tracked_signals.values() if s.get('tracking_complete', False))
            active_signals = total_signals - completed_signals
            
            if completed_signals > 0:
                completed_outcomes = [s['outcome_24h'] for s in self.tracked_signals.values() 
                                   if s.get('outcome_24h') is not None]
                
                winners = sum(1 for roi in completed_outcomes if roi >= 30)
                major_losses = sum(1 for roi in completed_outcomes if roi <= -50)
                avg_roi = sum(completed_outcomes) / len(completed_outcomes)
                success_rate = (winners / len(completed_outcomes)) * 100
                
                return {
                    'total_signals': total_signals,
                    'completed_signals': completed_signals,
                    'active_signals': active_signals,
                    'success_rate': round(success_rate, 1),
                    'average_roi': round(avg_roi, 2),
                    'winners': winners,
                    'major_losses': major_losses,
                    'tracking_effectiveness': round((completed_signals / total_signals) * 100, 1) if total_signals > 0 else 0
                }
            else:
                return {
                    'total_signals': total_signals,
                    'completed_signals': 0,
                    'active_signals': active_signals,
                    'message': 'No completed tracking data yet'
                }
                
        except Exception as e:
            logger.error(f"Error generating tracking summary: {e}")
            return {'error': str(e)}
    
    async def run_continuous_tracking(self):
        """Run continuous outcome tracking in background"""
        logger.info("🚀 Starting continuous outcome tracking...")
        
        try:
            while True:
                try:
                    # Update all outcomes
                    summary = await self.update_all_outcomes()
                    
                    # Log summary
                    if 'error' not in summary:
                        logger.info(f"⏰ Tracking cycle complete: {summary}")
                    
                    # Wait for next update cycle
                    await asyncio.sleep(self.update_interval)
                    
                except Exception as e:
                    logger.error(f"Error in tracking cycle: {e}")
                    await asyncio.sleep(300)  # Wait 5 minutes on error
                    
        except KeyboardInterrupt:
            logger.info("🛑 Outcome tracking stopped by user")
        except Exception as e:
            logger.error(f"Fatal error in continuous tracking: {e}")
        finally:
            await self.close_session()

# Global instance
outcome_tracker = OutcomeTracker()

# Convenience functions
def register_signal_for_tracking(token_data: Dict[str, Any], signal_type: str, conviction_score: int) -> bool:
    """Register a signal for outcome tracking"""
    return outcome_tracker.register_signal(token_data, signal_type, conviction_score)

async def update_outcomes():
    """Update all tracked outcomes"""
    return await outcome_tracker.update_all_outcomes()

def get_tracking_stats():
    """Get tracking statistics"""
    return outcome_tracker.get_tracking_summary()
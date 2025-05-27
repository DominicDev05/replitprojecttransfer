"""
Performance Tracker Module

Background service that monitors signal performance and updates the database
with real-time price data for all active signals.
"""

import asyncio
import time
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any
from signal_tracker import signal_tracker
from models import SignalHistory
import aiohttp
import json

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class PerformanceTracker:
    """
    Background tracker that monitors signal performance
    """
    
    def __init__(self):
        """Initialize the performance tracker"""
        self.logger = logger
        self.session = None
        self.is_running = False
        
    async def ensure_session(self):
        """Ensure we have an active HTTP session"""
        if not self.session:
            self.session = aiohttp.ClientSession()
    
    async def close_session(self):
        """Close the HTTP session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    async def get_token_price(self, token_address: str) -> float:
        """
        Get current token price from DexScreener API
        
        Args:
            token_address: Token address to get price for
            
        Returns:
            Current price or 0.0 if failed
        """
        try:
            await self.ensure_session()
            
            url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            
            async with self.session.get(url, timeout=10) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    if data.get('pairs'):
                        # Get the first Solana pair
                        for pair in data['pairs']:
                            if pair.get('chainId') == 'solana':
                                price_usd = float(pair.get('priceUsd', 0))
                                if price_usd > 0:
                                    return price_usd
                    
                    self.logger.warning(f"No valid price found for {token_address}")
                    return 0.0
                else:
                    self.logger.warning(f"API error for {token_address}: {response.status}")
                    return 0.0
                    
        except Exception as e:
            self.logger.error(f"Error getting price for {token_address}: {e}")
            return 0.0
    
    async def update_all_signals(self) -> Dict[str, Any]:
        """
        Update performance data for all active signals
        
        Returns:
            Summary of update results
        """
        try:
            # Get all active signals
            active_signals = signal_tracker.get_active_signals()
            
            if not active_signals:
                self.logger.info("No active signals to update")
                return {'updated': 0, 'failed': 0, 'total': 0}
            
            self.logger.info(f"🔄 Updating {len(active_signals)} active signals...")
            
            updated_count = 0
            failed_count = 0
            
            for signal in active_signals:
                try:
                    # Get current price
                    current_price = await self.get_token_price(signal.token_address)
                    
                    if current_price > 0:
                        # Update signal performance
                        success = signal_tracker.update_signal_performance(
                            signal.token_address, 
                            current_price
                        )
                        
                        if success:
                            updated_count += 1
                            self.logger.info(f"✅ Updated {signal.symbol}: ${current_price} ({signal.pnl_percentage:.1f}%)")
                        else:
                            failed_count += 1
                            self.logger.warning(f"❌ Failed to update {signal.symbol}")
                    else:
                        failed_count += 1
                        self.logger.warning(f"⚠️ No price data for {signal.symbol}")
                    
                    # Small delay to avoid rate limiting
                    await asyncio.sleep(0.5)
                    
                except Exception as e:
                    failed_count += 1
                    self.logger.error(f"❌ Error updating {signal.symbol}: {e}")
            
            # Archive old signals
            archived = signal_tracker.archive_old_signals(days_old=30)
            
            summary = {
                'updated': updated_count,
                'failed': failed_count,
                'total': len(active_signals),
                'archived': archived,
                'timestamp': datetime.utcnow().isoformat()
            }
            
            self.logger.info(f"📊 Update complete: {updated_count}/{len(active_signals)} signals updated, {archived} archived")
            return summary
            
        except Exception as e:
            self.logger.error(f"❌ Error updating signals: {e}")
            return {'updated': 0, 'failed': 0, 'total': 0, 'error': str(e)}
    
    async def run_background_tracker(self, update_interval_minutes: int = 60):
        """
        Run the background performance tracker
        
        Args:
            update_interval_minutes: How often to update signals (default: 60 minutes)
        """
        self.logger.info(f"🚀 Starting background performance tracker (update every {update_interval_minutes} minutes)")
        self.is_running = True
        
        try:
            while self.is_running:
                try:
                    # Update all signals
                    summary = await self.update_all_signals()
                    
                    # Log performance summary
                    perf_summary = signal_tracker.get_performance_summary()
                    if perf_summary:
                        self.logger.info(f"📈 Performance Summary: {perf_summary['total_signals']} total signals, "
                                       f"{perf_summary['win_rate']:.1f}% win rate, "
                                       f"{perf_summary['active_signals']} active")
                    
                    # Wait for next update
                    self.logger.info(f"⏰ Next update in {update_interval_minutes} minutes...")
                    await asyncio.sleep(update_interval_minutes * 60)
                    
                except Exception as e:
                    self.logger.error(f"❌ Error in background tracker loop: {e}")
                    await asyncio.sleep(60)  # Wait 1 minute before retrying
                    
        except KeyboardInterrupt:
            self.logger.info("🛑 Background tracker stopped by user")
        except Exception as e:
            self.logger.error(f"❌ Fatal error in background tracker: {e}")
        finally:
            self.is_running = False
            await self.close_session()
            self.logger.info("🔚 Background performance tracker stopped")
    
    def stop_tracker(self):
        """Stop the background tracker"""
        self.is_running = False
        self.logger.info("🛑 Stopping background tracker...")

# Global instance
performance_tracker = PerformanceTracker()

# Convenience function to run tracker
async def start_performance_tracking(update_interval_minutes: int = 60):
    """
    Start the background performance tracker
    
    Args:
        update_interval_minutes: Update interval in minutes
    """
    await performance_tracker.run_background_tracker(update_interval_minutes)

if __name__ == "__main__":
    # Run tracker directly
    asyncio.run(start_performance_tracking())
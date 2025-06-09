"""
Simple Signal Tracker

JSON-based signal tracking system for ROI analysis without database dependencies.
"""

import json
import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import aiohttp
import os

logger = logging.getLogger(__name__)

SIGNALS_FILE = "tracked_signals.json"
METRICS_FILE = "signal_metrics.json"

class SimpleSignalTracker:
    """
    Simple JSON-based signal tracker for performance monitoring
    """
    
    def __init__(self):
        """Initialize the signal tracker"""
        self.signals_file = SIGNALS_FILE
        self.metrics_file = METRICS_FILE
        self.session = None
        
        # Load existing data
        self.signals = self._load_signals()
        self.metrics = self._load_metrics()
    
    def _load_signals(self) -> List[Dict[str, Any]]:
        """Load signals from JSON file"""
        try:
            if os.path.exists(self.signals_file):
                with open(self.signals_file, 'r') as f:
                    return json.load(f)
            return []
        except Exception as e:
            logger.error(f"Error loading signals: {e}")
            return []
    
    def _save_signals(self) -> bool:
        """Save signals to JSON file"""
        try:
            with open(self.signals_file, 'w') as f:
                json.dump(self.signals, f, indent=2, default=str)
            return True
        except Exception as e:
            logger.error(f"Error saving signals: {e}")
            return False
    
    def _load_metrics(self) -> Dict[str, Any]:
        """Load metrics from JSON file"""
        try:
            if os.path.exists(self.metrics_file):
                with open(self.metrics_file, 'r') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"Error loading metrics: {e}")
            return {}
    
    def _save_metrics(self) -> bool:
        """Save metrics to JSON file"""
        try:
            with open(self.metrics_file, 'w') as f:
                json.dump(self.metrics, f, indent=2, default=str)
            return True
        except Exception as e:
            logger.error(f"Error saving metrics: {e}")
            return False
    
    async def ensure_session(self):
        """Ensure we have an active HTTP session"""
        if not self.session:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        """Close the HTTP session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    def save_signal(self, token_data: Dict[str, Any], signal_type: str, conviction_score: int) -> bool:
        """
        Save a new signal for tracking
        
        Args:
            token_data: Token data dictionary
            signal_type: SNIPER or EARLY_ENTRY
            conviction_score: Conviction score (0-12)
            
        Returns:
            Success status
        """
        try:
            token_address = token_data.get('address', '')
            
            # Check if signal already exists
            existing = next((s for s in self.signals if s.get('token_address') == token_address), None)
            if existing:
                logger.info(f"Signal already tracked for {token_data.get('name', 'Unknown')}")
                return True
            
            # Create new signal record
            signal = {
                'id': len(self.signals) + 1,
                'token_name': token_data.get('name', 'Unknown'),
                'token_symbol': token_data.get('symbol', 'UNK'),
                'token_address': token_address,
                'signal_timestamp': datetime.utcnow().isoformat(),
                'signal_type': signal_type,
                'conviction_score': conviction_score,
                'confidence_percentage': conviction_score * 8.33,
                
                # Market data at signal time
                'market_cap_at_signal': float(token_data.get('market_cap', 0)),
                'volume_5min_at_signal': float(token_data.get('volume_5min', 0)),
                'liquidity_at_signal': float(token_data.get('liquidity', 0)),
                'price_at_signal': float(token_data.get('price', 0)) if token_data.get('price') else None,
                
                # Social metrics
                'tweet_count': token_data.get('tweet_count'),
                'unique_users': token_data.get('unique_users'),
                'avg_engagement': token_data.get('avg_engagement'),
                'social_score': token_data.get('social_score'),
                
                # Performance tracking (to be updated)
                'price_10m': None,
                'price_30m': None,
                'price_1h': None,
                'price_24h': None,
                'roi_10m': None,
                'roi_30m': None,
                'roi_1h': None,
                'roi_24h': None,
                'last_price_update': None,
                'is_active': True
            }
            
            self.signals.append(signal)
            success = self._save_signals()
            
            if success:
                logger.info(f"Signal saved: {signal['token_name']} ({signal_type}) - Score: {conviction_score}/12")
            
            return success
            
        except Exception as e:
            logger.error(f"Error saving signal: {e}")
            return False
    
    async def get_current_price(self, token_address: str) -> Optional[float]:
        """
        Get current token price using DexScreener API
        
        Args:
            token_address: Token contract address
            
        Returns:
            Current price or None
        """
        try:
            await self.ensure_session()
            
            # Use DexScreener API for price data
            url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            
            async with self.session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    pairs = data.get('pairs', [])
                    
                    if pairs:
                        # Get the pair with highest liquidity
                        best_pair = max(pairs, key=lambda p: float(p.get('liquidity', {}).get('usd', 0)))
                        price = float(best_pair.get('priceUsd', 0))
                        return price if price > 0 else None
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting current price for {token_address}: {e}")
            return None
    
    def calculate_roi(self, signal: Dict[str, Any], current_price: float, timeframe: str) -> float:
        """
        Calculate ROI for a given timeframe
        
        Args:
            signal: Signal dictionary
            current_price: Current token price
            timeframe: Time period (10m, 30m, 1h, 24h)
            
        Returns:
            ROI percentage
        """
        initial_price = signal.get('price_at_signal')
        if not initial_price or initial_price == 0:
            return 0.0
        
        roi = ((current_price - initial_price) / initial_price) * 100
        
        # Update the signal with new data
        signal[f'price_{timeframe}'] = current_price
        signal[f'roi_{timeframe}'] = roi
        signal['last_price_update'] = datetime.utcnow().isoformat()
        
        return roi
    
    async def update_signal_performance(self, signal: Dict[str, Any]) -> bool:
        """
        Update performance metrics for a single signal
        
        Args:
            signal: Signal dictionary to update
            
        Returns:
            Success status
        """
        try:
            token_address = signal.get('token_address')
            if not token_address:
                return False
            
            # Get current price
            current_price = await self.get_current_price(token_address)
            if not current_price:
                return False
            
            # Calculate time since signal
            signal_time = datetime.fromisoformat(signal['signal_timestamp'])
            time_diff = datetime.utcnow() - signal_time
            
            # Update appropriate timeframes based on elapsed time
            updated = False
            
            if time_diff >= timedelta(minutes=10) and signal.get('roi_10m') is None:
                self.calculate_roi(signal, current_price, '10m')
                updated = True
                
            if time_diff >= timedelta(minutes=30) and signal.get('roi_30m') is None:
                self.calculate_roi(signal, current_price, '30m')
                updated = True
                
            if time_diff >= timedelta(hours=1) and signal.get('roi_1h') is None:
                self.calculate_roi(signal, current_price, '1h')
                updated = True
                
            if time_diff >= timedelta(hours=24) and signal.get('roi_24h') is None:
                self.calculate_roi(signal, current_price, '24h')
                signal['is_active'] = False  # Deactivate after 24h
                updated = True
            
            return updated
            
        except Exception as e:
            logger.error(f"Error updating signal performance: {e}")
            return False
    
    async def update_all_active_signals(self) -> int:
        """
        Update performance for all active signals
        
        Returns:
            Number of signals updated
        """
        try:
            active_signals = [s for s in self.signals if s.get('is_active', True)]
            updated_count = 0
            
            for signal in active_signals:
                success = await self.update_signal_performance(signal)
                if success:
                    updated_count += 1
            
            # Save updated signals
            if updated_count > 0:
                self._save_signals()
            
            logger.info(f"Updated {updated_count}/{len(active_signals)} active signals")
            return updated_count
            
        except Exception as e:
            logger.error(f"Error updating active signals: {e}")
            return 0
    
    def generate_performance_summary(self, days: int = 7) -> Dict[str, Any]:
        """
        Generate performance summary for the last N days
        
        Args:
            days: Number of days to analyze
            
        Returns:
            Performance summary dictionary
        """
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            
            # Filter signals from the specified period
            recent_signals = []
            for signal in self.signals:
                # Handle both old and new signal formats
                timestamp_field = signal.get('signal_timestamp') or signal.get('timestamp')
                if timestamp_field:
                    if isinstance(timestamp_field, (int, float)):
                        signal_time = datetime.fromtimestamp(timestamp_field)
                    else:
                        signal_time = datetime.fromisoformat(timestamp_field)
                    
                    if signal_time >= cutoff_date:
                        recent_signals.append(signal)
            
            if not recent_signals:
                return {"error": "No signals found in the specified period"}
            
            # Calculate statistics - handle both old and new formats
            total_signals = len(recent_signals)
            sniper_count = 0
            early_entry_count = 0
            
            for signal in recent_signals:
                signal_type = signal.get('signal_type')
                if not signal_type:
                    # For old format, assume EARLY_ENTRY as default
                    early_entry_count += 1
                elif signal_type == 'SNIPER':
                    sniper_count += 1
                else:
                    early_entry_count += 1
            
            # ROI statistics
            roi_24h_data = [s.get('roi_24h') for s in recent_signals if s.get('roi_24h') is not None]
            roi_1h_data = [s.get('roi_1h') for s in recent_signals if s.get('roi_1h') is not None]
            
            # Calculate average conviction score with fallback
            conviction_scores = []
            for signal in recent_signals:
                score = signal.get('conviction_score', 0)
                if score == 0:
                    # Try to estimate from old format confidence or use default
                    score = signal.get('confidence_percentage', 75) / 8.33
                conviction_scores.append(score)
            
            avg_conviction = sum(conviction_scores) / len(conviction_scores) if conviction_scores else 0
            
            summary = {
                "period_days": days,
                "total_signals": total_signals,
                "sniper_signals": sniper_count,
                "early_entry_signals": early_entry_count,
                "avg_conviction_score": avg_conviction,
                "signals_with_24h_data": len(roi_24h_data),
                "signals_with_1h_data": len(roi_1h_data)
            }
            
            if roi_24h_data:
                summary.update({
                    "avg_roi_24h": sum(roi_24h_data) / len(roi_24h_data),
                    "success_rate_24h": len([x for x in roi_24h_data if x > 0]) / len(roi_24h_data) * 100,
                    "best_roi_24h": max(roi_24h_data),
                    "worst_roi_24h": min(roi_24h_data)
                })
            
            if roi_1h_data:
                summary.update({
                    "avg_roi_1h": sum(roi_1h_data) / len(roi_1h_data),
                    "success_rate_1h": len([x for x in roi_1h_data if x > 0]) / len(roi_1h_data) * 100
                })
            
            return summary
            
        except Exception as e:
            logger.error(f"Error generating performance summary: {e}")
            return {"error": str(e)}
    
    def get_top_performers(self, timeframe: str = '24h', limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get top performing signals for a given timeframe
        
        Args:
            timeframe: Time period (1h, 24h)
            limit: Maximum number of results
            
        Returns:
            List of top performing signals
        """
        try:
            # Filter signals with ROI data for the timeframe
            valid_signals = [
                s for s in self.signals 
                if s.get(f'roi_{timeframe}') is not None
            ]
            
            # Sort by ROI (descending)
            valid_signals.sort(key=lambda s: s.get(f'roi_{timeframe}', 0), reverse=True)
            
            # Return top performers
            return valid_signals[:limit]
            
        except Exception as e:
            logger.error(f"Error getting top performers: {e}")
            return []

# Global tracker instance
signal_tracker = SimpleSignalTracker()
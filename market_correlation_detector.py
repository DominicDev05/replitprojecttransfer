"""
Market Correlation Detector
Tracks similar tokens and detects sector-wide market movements
"""

import logging
import time
from typing import Dict, List, Optional, Any
import json
import os

logger = logging.getLogger(__name__)

class MarketCorrelationDetector:
    """Detects when similar tokens are dumping simultaneously"""
    
    def __init__(self):
        self.tracked_tokens: Dict[str, Dict[str, Any]] = {}
        self.storage_file = "data/market_correlation_tracking.json"
        self.load_tracked_tokens()
        
    def load_tracked_tokens(self):
        """Load tracked tokens from storage"""
        try:
            if os.path.exists(self.storage_file):
                with open(self.storage_file, 'r') as f:
                    self.tracked_tokens = json.load(f)
                logger.info(f"📊 Loaded {len(self.tracked_tokens)} tokens for market correlation")
        except Exception as e:
            logger.error(f"Error loading tracked tokens: {e}")
            self.tracked_tokens = {}
    
    def save_tracked_tokens(self):
        """Save tracked tokens to storage"""
        try:
            os.makedirs(os.path.dirname(self.storage_file), exist_ok=True)
            with open(self.storage_file, 'w') as f:
                json.dump(self.tracked_tokens, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving tracked tokens: {e}")
    
    def update_token_snapshot(self, address: str, market_cap: int, price: float, liquidity: int):
        """Update snapshot for a token"""
        current_time = time.time()
        
        if address not in self.tracked_tokens:
            self.tracked_tokens[address] = {
                'snapshots': [],
                'market_cap_range': self._get_market_cap_range(market_cap)
            }
        
        token_data = self.tracked_tokens[address]
        
        # Add new snapshot
        token_data['snapshots'].append({
            'timestamp': current_time,
            'market_cap': market_cap,
            'price': price,
            'liquidity': liquidity
        })
        
        # Keep only last 24 hours of snapshots
        cutoff_time = current_time - (24 * 3600)
        token_data['snapshots'] = [
            s for s in token_data['snapshots'] 
            if s['timestamp'] > cutoff_time
        ]
        
        # Update periodically
        if len(self.tracked_tokens) % 10 == 0:
            self.save_tracked_tokens()
    
    def _get_market_cap_range(self, market_cap: int) -> str:
        """Categorize market cap into ranges"""
        if market_cap < 100000:
            return "micro"  # <100K
        elif market_cap < 500000:
            return "small"  # 100K-500K
        elif market_cap < 2000000:
            return "medium"  # 500K-2M
        else:
            return "large"  # >2M
    
    def detect_sector_dump(self, current_token_address: str, current_market_cap: int) -> Dict[str, Any]:
        """Detect if similar tokens are dumping (Market Correlation Detection)"""
        result = {
            'similar_tokens_tracked': 0,
            'tokens_dumping': 0,
            'dump_percentage': 0.0,
            'sector_bearish': False,
            'correlation_strength': 0.0
        }
        
        try:
            current_range = self._get_market_cap_range(current_market_cap)
            similar_tokens = []
            
            # Find similar tokens (same market cap range)
            for address, token_data in self.tracked_tokens.items():
                if address == current_token_address:
                    continue
                
                if token_data.get('market_cap_range') == current_range:
                    snapshots = token_data.get('snapshots', [])
                    if len(snapshots) >= 2:
                        similar_tokens.append({
                            'address': address,
                            'snapshots': snapshots
                        })
            
            if len(similar_tokens) < 3:
                # Not enough data for correlation
                return result
            
            result['similar_tokens_tracked'] = len(similar_tokens)
            
            # Analyze recent price movements (last 15 minutes)
            current_time = time.time()
            lookback_time = current_time - (15 * 60)  # 15 minutes
            
            dumping_count = 0
            total_analyzed = 0
            total_decline = 0.0
            
            for token in similar_tokens:
                snapshots = token['snapshots']
                
                # Find snapshots in lookback period
                recent = [s for s in snapshots if s['timestamp'] > lookback_time]
                
                if len(recent) < 2:
                    continue
                
                # Calculate price change
                earliest = min(recent, key=lambda x: x['timestamp'])
                latest = max(recent, key=lambda x: x['timestamp'])
                
                if earliest['price'] > 0:
                    price_change_pct = ((latest['price'] - earliest['price']) / earliest['price']) * 100
                    total_decline += price_change_pct
                    total_analyzed += 1
                    
                    # Dumping if >5% decline in 15 min
                    if price_change_pct < -5:
                        dumping_count += 1
            
            if total_analyzed > 0:
                result['tokens_dumping'] = dumping_count
                result['dump_percentage'] = (dumping_count / total_analyzed) * 100
                
                # Average decline across all similar tokens
                avg_decline = total_decline / total_analyzed
                result['correlation_strength'] = max(0, min(1, abs(avg_decline) / 20))
                
                # Sector bearish if 60%+ dumping OR avg decline >10%
                if result['dump_percentage'] >= 60 or avg_decline < -10:
                    result['sector_bearish'] = True
            
            return result
            
        except Exception as e:
            logger.error(f"Error detecting sector dump: {e}")
            return result
    
    def cleanup_old_data(self):
        """Remove tokens with no recent data"""
        current_time = time.time()
        cutoff_time = current_time - (24 * 3600)
        
        addresses_to_remove = []
        for address, token_data in self.tracked_tokens.items():
            snapshots = token_data.get('snapshots', [])
            if not snapshots or snapshots[-1]['timestamp'] < cutoff_time:
                addresses_to_remove.append(address)
        
        for address in addresses_to_remove:
            del self.tracked_tokens[address]
        
        if addresses_to_remove:
            logger.info(f"🧹 Cleaned up {len(addresses_to_remove)} stale tokens from correlation tracking")
            self.save_tracked_tokens()

# Global instance
market_correlation_detector = MarketCorrelationDetector()

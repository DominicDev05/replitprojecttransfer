#!/usr/bin/env python3
"""
Simple Rejection Tracking System
Logs token rejections to JSON files for analysis without database dependencies.
"""

import os
import json
import logging
from datetime import datetime, date, timedelta
from typing import Dict, Any, Optional
import traceback

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rejection_tracker")

class SimpleRejectionTracker:
    """
    Simple file-based rejection tracker for bottleneck analysis.
    """
    
    def __init__(self, data_dir: str = "rejection_data"):
        """Initialize the rejection tracker"""
        self.data_dir = data_dir
        os.makedirs(data_dir, exist_ok=True)
        
        self.session_stats = {
            'tokens_processed': 0,
            'rejections_logged': 0,
            'start_time': datetime.utcnow().isoformat()
        }
        
        # Daily files
        today = date.today().isoformat()
        self.rejection_file = os.path.join(data_dir, f"rejections_{today}.json")
        self.stats_file = os.path.join(data_dir, f"stats_{today}.json")
        self.patterns_file = os.path.join(data_dir, "rejection_patterns.json")
        
        logger.info(f"Rejection tracker initialized: {data_dir}")
    
    def log_rejection(self, token_data: Dict[str, Any], stage: str, reason: str, 
                     chart_data: Optional[Dict] = None) -> None:
        """
        Log a token rejection with comprehensive metrics.
        
        Args:
            token_data: Token information dictionary
            stage: Processing stage where rejection occurred
            reason: Detailed rejection reason
            chart_data: Chart analysis data if available
        """
        try:
            # Extract token metrics
            token_address = token_data.get('mint', token_data.get('address', ''))[:64]
            token_name = token_data.get('name', 'Unknown')[:200]
            token_symbol = token_data.get('symbol', '')[:50]
            
            market_cap = float(token_data.get('market_cap', 0) or token_data.get('fdv', 0) or 0)
            liquidity = float(token_data.get('liquidity', 0) or 0)
            volume_24h = float(token_data.get('volume_24h', 0) or 0)
            volume_5m = float(token_data.get('volume_5m', 0) or 0)
            price = float(token_data.get('price', 0) or 0)
            
            # Calculate ratios
            volume_mc_ratio = volume_24h / market_cap if market_cap > 0 else 0
            liquidity_mc_ratio = liquidity / market_cap if market_cap > 0 else 0
            
            # Extract chart data
            chart_trend = None
            chart_score = None
            chart_stage = None
            
            if chart_data:
                chart_trend = chart_data.get('trend_direction', 'neutral')
                chart_score = chart_data.get('trend_score', 0)
                chart_stage = chart_data.get('lifecycle_stage', 'unknown')
            
            # Calculate token age
            created_at = token_data.get('created_at', 0) or token_data.get('createdAt', 0)
            token_age_hours = 0
            if created_at:
                if created_at > 1000000000000:  # Milliseconds
                    created_at = created_at / 1000
                age_seconds = datetime.utcnow().timestamp() - created_at
                token_age_hours = age_seconds / 3600
            
            # Create rejection record
            rejection_record = {
                'timestamp': datetime.utcnow().isoformat(),
                'token_address': token_address,
                'token_name': token_name,
                'token_symbol': token_symbol,
                'rejection_stage': stage,
                'rejection_reason': reason[:500],
                'market_cap': market_cap,
                'liquidity': liquidity,
                'volume_24h': volume_24h,
                'volume_5m': volume_5m,
                'price': price,
                'chart_trend': chart_trend,
                'chart_score': chart_score,
                'chart_stage': chart_stage,
                'volume_mc_ratio': volume_mc_ratio,
                'liquidity_mc_ratio': liquidity_mc_ratio,
                'token_age_hours': token_age_hours
            }
            
            # Save to daily rejection file
            self._append_to_json_file(self.rejection_file, rejection_record)
            
            # Update session stats
            self.session_stats['rejections_logged'] += 1
            
            # Update daily processing stats
            self._update_daily_stats(stage)
            
            # Update analytics patterns
            self._update_analytics_pattern(stage, reason, market_cap, liquidity, volume_24h)
            
            # 🔥 Also log to database for SQL analysis (ENTRY_GATES, AI_ANALYSIS, CONVICTION only)
            self._log_to_database(
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_symbol,
                stage=stage,
                reason=reason[:500],
                market_cap=market_cap
            )
            
            logger.debug(f"Logged rejection: {token_name} at {stage} - {reason[:100]}")
                
        except Exception as e:
            logger.error(f"Failed to log rejection for {token_data.get('name', 'Unknown')}: {e}")
    
    def _append_to_json_file(self, filename: str, record: Dict[str, Any]) -> None:
        """Append record to JSON file (one record per line for easy processing)"""
        try:
            with open(filename, 'a') as f:
                f.write(json.dumps(record) + '\n')
        except Exception as e:
            logger.error(f"Failed to write to {filename}: {e}")
    
    def _update_daily_stats(self, rejection_stage: str) -> None:
        """Update daily processing statistics"""
        try:
            # Load existing stats
            stats = {}
            if os.path.exists(self.stats_file):
                try:
                    with open(self.stats_file, 'r') as f:
                        stats = json.load(f)
                except:
                    stats = {}
            
            # Initialize stats if needed
            if 'date' not in stats:
                stats = {
                    'date': date.today().isoformat(),
                    'tokens_processed': 0,
                    'hard_filter_rejections': 0,
                    'bot_volume_rejections': 0,
                    'chart_filter_rejections': 0,
                    'market_validation_rejections': 0,
                    'security_rejections': 0,
                    'social_rejections': 0,
                    'tokens_reaching_social': 0,
                    'signals_generated': 0,
                    'updated_at': datetime.utcnow().isoformat()
                }
            
            # Update rejection counts by stage
            if rejection_stage == 'HARD_FILTER':
                stats['hard_filter_rejections'] += 1
            elif rejection_stage == 'BOT_VOLUME':
                stats['bot_volume_rejections'] += 1
            elif rejection_stage == 'CHART_FILTER':
                stats['chart_filter_rejections'] += 1
            elif rejection_stage == 'MARKET_VALIDATION':
                stats['market_validation_rejections'] += 1
            elif rejection_stage == 'SECURITY':
                stats['security_rejections'] += 1
            elif rejection_stage == 'SOCIAL':
                stats['social_rejections'] += 1
            
            stats['tokens_processed'] += 1
            stats['updated_at'] = datetime.utcnow().isoformat()
            
            # Save updated stats
            with open(self.stats_file, 'w') as f:
                json.dump(stats, f, indent=2)
            
        except Exception as e:
            logger.error(f"Failed to update daily stats: {e}")
    
    def _update_analytics_pattern(self, stage: str, reason: str, market_cap: float, 
                                 liquidity: float, volume_24h: float) -> None:
        """Update rejection pattern analytics"""
        try:
            # Load existing patterns
            patterns = {}
            if os.path.exists(self.patterns_file):
                try:
                    with open(self.patterns_file, 'r') as f:
                        patterns = json.load(f)
                except:
                    patterns = {}
            
            # Create pattern key
            pattern_key = f"{stage}_{self._extract_pattern_key(reason)}"
            
            if pattern_key in patterns:
                # Update existing pattern
                pattern = patterns[pattern_key]
                pattern['count'] += 1
                pattern['last_seen'] = datetime.utcnow().isoformat()
                
                # Update averages
                old_count = pattern['count'] - 1
                pattern['avg_market_cap'] = ((pattern['avg_market_cap'] * old_count) + market_cap) / pattern['count']
                pattern['avg_liquidity'] = ((pattern['avg_liquidity'] * old_count) + liquidity) / pattern['count']
                pattern['avg_volume_24h'] = ((pattern['avg_volume_24h'] * old_count) + volume_24h) / pattern['count']
            else:
                # Create new pattern
                patterns[pattern_key] = {
                    'rejection_pattern': pattern_key,
                    'count': 1,
                    'avg_market_cap': market_cap,
                    'avg_liquidity': liquidity,
                    'avg_volume_24h': volume_24h,
                    'first_seen': datetime.utcnow().isoformat(),
                    'last_seen': datetime.utcnow().isoformat()
                }
            
            # Save updated patterns
            with open(self.patterns_file, 'w') as f:
                json.dump(patterns, f, indent=2)
            
        except Exception as e:
            logger.error(f"Failed to update analytics pattern: {e}")
    
    def _extract_pattern_key(self, reason: str) -> str:
        """Extract key pattern from rejection reason"""
        reason_lower = reason.lower()
        
        if 'liquidity' in reason_lower:
            return 'LOW_LIQUIDITY'
        elif 'market cap' in reason_lower or 'market_cap' in reason_lower:
            return 'MARKET_CAP_THRESHOLD'
        elif 'volume' in reason_lower and 'bot' in reason_lower:
            return 'BOT_VOLUME'
        elif 'volume' in reason_lower:
            return 'LOW_VOLUME'
        elif 'chart' in reason_lower or 'drop' in reason_lower:
            return 'CHART_PATTERN'
        elif 'trading' in reason_lower:
            return 'NO_TRADING_ACTIVITY'
        elif 'security' in reason_lower or 'honeypot' in reason_lower:
            return 'SECURITY_RISK'
        elif 'social' in reason_lower:
            return 'SOCIAL_REQUIREMENTS'
        else:
            return 'OTHER'
    
    def _log_to_database(self, token_address: str, token_name: str, token_symbol: str,
                         stage: str, reason: str, market_cap: float) -> bool:
        """
        Log rejection to database for SQL analysis.
        Only logs ENTRY_GATES, AI_ANALYSIS, and CONVICTION stages.
        Uses Flask app context to ensure database operations work from any thread.
        """
        # Map internal stages to database stages
        stage_mapping = {
            'ENTRY_GATE': 'ENTRY_GATES',
            'ENTRY_GATE_HARD_BLOCK': 'ENTRY_GATES',
            'ENTRY_GATE_ERROR': 'ENTRY_GATES',
            'SUPER_AI_REJECT': 'AI_ANALYSIS',
            'SUPER_AI_ERROR': 'AI_ANALYSIS',
            'CONVICTION': 'CONVICTION'
        }
        
        db_stage = stage_mapping.get(stage)
        if not db_stage:
            return False
        
        try:
            from app import app, db
            from models import TokenRejection
            
            # Use app context to ensure database operations work from any thread
            with app.app_context():
                rejection = TokenRejection(
                    token_address=token_address,
                    token_name=token_name,
                    token_symbol=token_symbol,
                    rejection_stage=db_stage,
                    rejection_reason=reason,
                    rejection_timestamp=datetime.utcnow(),
                    market_cap=float(market_cap) if market_cap else 0.0
                )
                
                db.session.add(rejection)
                db.session.commit()
            
            logger.info(f"[DB_REJECTION] ✅ Saved: {token_symbol} | {db_stage}")
            return True
            
        except Exception as e:
            logger.error(f"[DB_REJECTION] ❌ Failed: {token_symbol} | {e}")
            try:
                from app import app, db
                with app.app_context():
                    db.session.rollback()
            except:
                pass
            return False
    
    def get_rejection_summary(self, days: int = 1) -> Dict[str, Any]:
        """
        Get comprehensive rejection summary for analysis.
        
        Args:
            days: Number of days to analyze (default 1 for today)
            
        Returns:
            Dictionary with rejection statistics and patterns
        """
        try:
            summary = {
                'total_rejections': 0,
                'stage_breakdown': {},
                'top_rejection_reasons': [],
                'pattern_analysis': [],
                'analysis_period': f"{days} day{'s' if days != 1 else ''}",
                'session_stats': self.session_stats,
                'files_analyzed': []
            }
            
            # Analyze rejection files for the specified days
            for i in range(days):
                target_date = (date.today() - timedelta(days=i)).isoformat()
                rejection_file = os.path.join(self.data_dir, f"rejections_{target_date}.json")
                
                if os.path.exists(rejection_file):
                    summary['files_analyzed'].append(rejection_file)
                    
                    with open(rejection_file, 'r') as f:
                        for line in f:
                            try:
                                rejection = json.loads(line.strip())
                                summary['total_rejections'] += 1
                                
                                # Update stage breakdown
                                stage = rejection.get('rejection_stage', 'UNKNOWN')
                                summary['stage_breakdown'][stage] = summary['stage_breakdown'].get(stage, 0) + 1
                                
                            except:
                                continue
            
            # Load pattern analysis
            if os.path.exists(self.patterns_file):
                with open(self.patterns_file, 'r') as f:
                    patterns = json.load(f)
                    
                # Sort patterns by count
                pattern_list = []
                for pattern_key, pattern_data in patterns.items():
                    pattern_list.append(pattern_data)
                
                summary['pattern_analysis'] = sorted(pattern_list, 
                                                   key=lambda x: x['count'], 
                                                   reverse=True)[:10]
            
            return summary
                
        except Exception as e:
            logger.error(f"Failed to generate rejection summary: {e}")
            return {'error': str(e)}
    
    def log_success(self, token_data: Dict[str, Any], stage: str) -> None:
        """
        Log successful progression through a stage.
        
        Args:
            token_data: Token information
            stage: Stage successfully completed
        """
        try:
            # Load existing stats
            stats = {}
            if os.path.exists(self.stats_file):
                try:
                    with open(self.stats_file, 'r') as f:
                        stats = json.load(f)
                except:
                    pass
            
            if 'date' not in stats:
                return
            
            if stage == 'SOCIAL_VERIFICATION':
                stats['tokens_reaching_social'] = stats.get('tokens_reaching_social', 0) + 1
            elif stage == 'SIGNAL_GENERATED':
                stats['signals_generated'] = stats.get('signals_generated', 0) + 1
            
            stats['updated_at'] = datetime.utcnow().isoformat()
            
            # Save updated stats
            with open(self.stats_file, 'w') as f:
                json.dump(stats, f, indent=2)
                
            logger.debug(f"Logged success: {token_data.get('name', 'Unknown')} completed {stage}")
                
        except Exception as e:
            logger.error(f"Failed to log success: {e}")

# Global tracker instance
rejection_tracker = SimpleRejectionTracker()

if __name__ == "__main__":
    # Test the tracker
    print("Testing Simple Rejection Tracker...")
    
    test_token = {
        'name': 'TestToken',
        'address': '1234567890abcdef',
        'symbol': 'TEST',
        'market_cap': 100000,
        'liquidity': 5000,
        'volume_24h': 50000
    }
    
    rejection_tracker.log_rejection(test_token, 'HARD_FILTER', 'liquidity $5,000 < $10K minimum')
    
    summary = rejection_tracker.get_rejection_summary()
    print(f"Summary: {summary}")
    print("Test completed!")
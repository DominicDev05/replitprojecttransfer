#!/usr/bin/env python3
"""
Token Rejection Tracking System
Comprehensive logging and analysis of token rejection patterns for bottleneck identification.
"""

import os
import logging
from datetime import datetime, date
from typing import Dict, Any, Optional
from sqlalchemy import func
from models import app, db, TokenRejection, TokenProcessingStats, RejectionAnalytics

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rejection_tracker")

class RejectionTracker:
    """
    Tracks token rejections with comprehensive metrics for bottleneck analysis.
    """
    
    def __init__(self):
        """Initialize the rejection tracker"""
        self.session_stats = {
            'tokens_processed': 0,
            'rejections_logged': 0,
            'start_time': datetime.utcnow()
        }
    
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
            with app.app_context():
                # Extract token metrics
                token_address = token_data.get('mint', token_data.get('address', ''))
                token_name = token_data.get('name', 'Unknown')
                token_symbol = token_data.get('symbol', '')
                
                market_cap = float(token_data.get('market_cap', 0) or 0)
                liquidity = float(token_data.get('liquidity', 0) or 0)
                volume_24h = float(token_data.get('volume_24h', 0) or 0)
                volume_5m = float(token_data.get('volume_5m', 0) or 0)
                price = float(token_data.get('price', 0) or 0)
                
                # Calculate ratios
                volume_mc_ratio = volume_24h / market_cap if market_cap > 0 else 0
                liquidity_mc_ratio = liquidity / market_cap if market_cap > 0 else 0
                
                # Extract chart data if available
                chart_trend = None
                chart_score = None
                chart_stage = None
                
                if chart_data:
                    chart_trend = chart_data.get('trend_direction', 'neutral')
                    chart_score = chart_data.get('trend_score', 0)
                    chart_stage = chart_data.get('stage', 'unknown')
                
                # Calculate token age
                created_at = token_data.get('created_at', 0) or token_data.get('createdAt', 0)
                token_age_hours = 0
                if created_at:
                    if created_at > 1000000000000:  # Milliseconds
                        created_at = created_at / 1000
                    age_seconds = datetime.utcnow().timestamp() - created_at
                    token_age_hours = age_seconds / 3600
                
                # Create rejection record
                rejection = TokenRejection(
                    token_address=token_address[:64],  # Truncate if too long
                    token_name=token_name[:200],
                    token_symbol=token_symbol[:50],
                    rejection_stage=stage,
                    rejection_reason=reason[:500],
                    market_cap=market_cap,
                    liquidity=liquidity,
                    volume_24h=volume_24h,
                    volume_5m=volume_5m,
                    price=price,
                    chart_trend=chart_trend,
                    chart_score=chart_score,
                    chart_stage=chart_stage,
                    volume_mc_ratio=volume_mc_ratio,
                    liquidity_mc_ratio=liquidity_mc_ratio,
                    token_age_hours=token_age_hours
                )
                
                db.session.add(rejection)
                db.session.commit()
                
                # Update session stats
                self.session_stats['rejections_logged'] += 1
                
                # Update daily processing stats
                self.update_daily_stats(stage)
                
                # Update analytics patterns
                self.update_analytics_pattern(stage, reason, market_cap, liquidity, volume_24h)
                
                logger.debug(f"✅ Logged rejection: {token_name} at {stage} - {reason[:100]}")
                
        except Exception as e:
            logger.error(f"❌ Failed to log rejection for {token_data.get('name', 'Unknown')}: {e}")
    
    def update_daily_stats(self, rejection_stage: str) -> None:
        """Update daily processing statistics"""
        try:
            today = date.today()
            
            # Get or create today's stats
            stats = TokenProcessingStats.query.filter_by(date=today).first()
            if not stats:
                stats = TokenProcessingStats(date=today)
                db.session.add(stats)
            
            # Update rejection counts by stage
            if rejection_stage == 'HARD_FILTER':
                stats.hard_filter_rejections += 1
            elif rejection_stage == 'BOT_VOLUME':
                stats.bot_volume_rejections += 1
            elif rejection_stage == 'CHART_FILTER':
                stats.chart_filter_rejections += 1
            elif rejection_stage == 'MARKET_VALIDATION':
                stats.market_validation_rejections += 1
            elif rejection_stage == 'SECURITY':
                stats.security_rejections += 1
            elif rejection_stage == 'SOCIAL':
                stats.social_rejections += 1
            
            stats.tokens_processed += 1
            stats.updated_at = datetime.utcnow()
            
            db.session.commit()
            
        except Exception as e:
            logger.error(f"Failed to update daily stats: {e}")
    
    def update_analytics_pattern(self, stage: str, reason: str, market_cap: float, 
                                liquidity: float, volume_24h: float) -> None:
        """Update rejection pattern analytics"""
        try:
            # Create pattern key combining stage and key reason
            pattern_key = f"{stage}_{self.extract_pattern_key(reason)}"
            
            # Get or create pattern record
            pattern = RejectionAnalytics.query.filter_by(rejection_pattern=pattern_key).first()
            
            if pattern:
                # Update existing pattern
                pattern.pattern_count += 1
                pattern.last_seen = datetime.utcnow()
                
                # Update averages (simple moving average)
                pattern.avg_market_cap = ((pattern.avg_market_cap * (pattern.pattern_count - 1)) + market_cap) / pattern.pattern_count
                pattern.avg_liquidity = ((pattern.avg_liquidity * (pattern.pattern_count - 1)) + liquidity) / pattern.pattern_count
                pattern.avg_volume_24h = ((pattern.avg_volume_24h * (pattern.pattern_count - 1)) + volume_24h) / pattern.pattern_count
            else:
                # Create new pattern
                pattern = RejectionAnalytics(
                    rejection_pattern=pattern_key,
                    pattern_count=1,
                    avg_market_cap=market_cap,
                    avg_liquidity=liquidity,
                    avg_volume_24h=volume_24h,
                    first_seen=datetime.utcnow(),
                    last_seen=datetime.utcnow()
                )
                db.session.add(pattern)
            
            db.session.commit()
            
        except Exception as e:
            logger.error(f"Failed to update analytics pattern: {e}")
    
    def extract_pattern_key(self, reason: str) -> str:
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
    
    def get_rejection_summary(self, days: int = 1) -> Dict[str, Any]:
        """
        Get comprehensive rejection summary for analysis.
        
        Args:
            days: Number of days to analyze (default 1 for today)
            
        Returns:
            Dictionary with rejection statistics and patterns
        """
        try:
            with app.app_context():
                # Calculate date range
                end_date = datetime.utcnow()
                start_date = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
                if days > 1:
                    start_date = start_date.replace(day=start_date.day - (days - 1))
                
                # Get rejection counts by stage
                stage_counts = db.session.query(
                    TokenRejection.rejection_stage,
                    func.count(TokenRejection.id).label('count')
                ).filter(
                    TokenRejection.rejection_timestamp >= start_date,
                    TokenRejection.rejection_timestamp <= end_date
                ).group_by(TokenRejection.rejection_stage).all()
                
                # Get top rejection reasons
                top_reasons = db.session.query(
                    TokenRejection.rejection_reason,
                    func.count(TokenRejection.id).label('count')
                ).filter(
                    TokenRejection.rejection_timestamp >= start_date,
                    TokenRejection.rejection_timestamp <= end_date
                ).group_by(TokenRejection.rejection_reason).order_by(
                    func.count(TokenRejection.id).desc()
                ).limit(10).all()
                
                # Get analytics patterns
                patterns = RejectionAnalytics.query.order_by(
                    RejectionAnalytics.pattern_count.desc()
                ).limit(10).all()
                
                # Calculate efficiency metrics
                total_rejections = sum([count for _, count in stage_counts])
                
                return {
                    'total_rejections': total_rejections,
                    'stage_breakdown': {stage: count for stage, count in stage_counts},
                    'top_rejection_reasons': [(reason, count) for reason, count in top_reasons],
                    'pattern_analysis': [
                        {
                            'pattern': p.rejection_pattern,
                            'count': p.pattern_count,
                            'avg_market_cap': p.avg_market_cap,
                            'avg_liquidity': p.avg_liquidity,
                            'first_seen': p.first_seen,
                            'last_seen': p.last_seen
                        } for p in patterns
                    ],
                    'analysis_period': f"{start_date.strftime('%Y-%m-%d')} to {end_date.strftime('%Y-%m-%d')}",
                    'session_stats': self.session_stats
                }
                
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
            with app.app_context():
                today = date.today()
                stats = TokenProcessingStats.query.filter_by(date=today).first()
                
                if not stats:
                    stats = TokenProcessingStats(date=today)
                    db.session.add(stats)
                
                if stage == 'SOCIAL_VERIFICATION':
                    stats.tokens_reaching_social += 1
                elif stage == 'SIGNAL_GENERATED':
                    stats.signals_generated += 1
                
                stats.updated_at = datetime.utcnow()
                db.session.commit()
                
                logger.debug(f"✅ Logged success: {token_data.get('name', 'Unknown')} completed {stage}")
                
        except Exception as e:
            logger.error(f"Failed to log success: {e}")

# Global tracker instance
rejection_tracker = RejectionTracker()
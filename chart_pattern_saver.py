#!/usr/bin/env python3
"""
Chart Pattern & Monitoring Session Database Persistence
========================================================
Helper functions to save entry/exit chart patterns and monitoring sessions 
to the database for AI learning.

This module bridges the gap between chart analysis and database persistence,
ensuring the AI can learn from historical chart patterns and monitoring sessions.
"""

import logging
from datetime import datetime
from typing import Dict, Any, Optional
from app import app, db
from models import EntryChartPatterns, ExitChartPatterns, MonitoringSession

logger = logging.getLogger(__name__)


def derive_whale_activity_tier(holder_concentration: float, top5_concentration: float = 0) -> tuple:
    """
    🆕 Dec 9, 2025: Derive whale activity tier from holder concentration data.
    
    Whale activity tiers indicate large holder behavior patterns:
    - 'accumulation': Whales are accumulating (low concentration, healthy distribution)
    - 'neutral': Normal whale activity (moderate concentration)
    - 'distribution': Whales are distributing/selling (high concentration in few hands)
    
    Args:
        holder_concentration: Top holder concentration percentage (0-100)
        top5_concentration: Top 5 holders combined concentration (0-100)
        
    Returns:
        tuple: (whale_activity_tier: str, whale_buy_ratio: float)
               whale_buy_ratio: 0-1 where 0.5=balanced, >0.5=more buys, <0.5=more sells
    """
    # Normalize to 0-100 scale if provided as 0-1
    if holder_concentration <= 1:
        holder_concentration = holder_concentration * 100
    if top5_concentration <= 1:
        top5_concentration = top5_concentration * 100
    
    # Determine tier based on concentration levels
    # Low concentration = whales are accumulating (healthy)
    # High concentration = whales might be distributing (risky)
    if holder_concentration <= 20 and top5_concentration <= 40:
        tier = 'accumulation'
        buy_ratio = 0.7  # High buy ratio indicates accumulation
    elif holder_concentration <= 35 and top5_concentration <= 60:
        tier = 'neutral'
        buy_ratio = 0.5  # Balanced
    else:
        tier = 'distribution'
        buy_ratio = 0.3  # Low buy ratio indicates distribution
    
    logger.debug(f"🐋 Whale tier: {tier} (top1={holder_concentration:.1f}%, top5={top5_concentration:.1f}%)")
    return tier, buy_ratio


def save_entry_chart_pattern(
    token_address: str,
    token_symbol: str,
    signal_type: str,
    chart_data: Dict[str, Any],
    signal_timestamp: Optional[datetime] = None
) -> bool:
    """
    Save entry chart pattern to database for AI learning.
    
    Args:
        token_address: Token contract address
        token_symbol: Token symbol
        signal_type: Signal type (BUY, LEARNING, SNIPER)
        chart_data: Dictionary containing chart analysis results with keys:
            - candlestick_pattern: Pattern name (doji, hammer, etc.)
            - candlestick_confidence: Confidence 0-1
            - chart_formation: Formation name (head_shoulders, triangle, etc.)
            - formation_signal: bullish, bearish, neutral
            - formation_confidence: Confidence 0-1
            - rsi: RSI value
            - rsi_signal: overbought, oversold, neutral
            - trend_direction: bullish, bearish, neutral
            - trend_strength: Strength 0-1
            - support_level: Support price level
            - resistance_level: Resistance price level
            - entry_position: at_support, at_resistance, mid_range
            - distance_from_support_pct: % distance from support
            - distance_from_resistance_pct: % distance from resistance
            - fibonacci_retracement: Fibonacci level (0.236, 0.382, etc.)
            - at_fibonacci_level: Boolean
            - volume_trend: increasing, decreasing, stable
            - volume_breakout: Boolean
            - entry_quality: GOOD, FAIR, POOR
            - overextended_signals: Count of overextension warnings
        signal_timestamp: When the signal was generated (defaults to now)
    
    Returns:
        bool: True if saved successfully, False otherwise
    """
    try:
        # Create entry chart pattern record
        # 🔥 FIX (Dec 2, 2025): Generate primary_pattern from candlestick + trend for AI learning
        candlestick = chart_data.get('candlestick_pattern', '')
        trend = chart_data.get('trend_direction', '')
        formation = chart_data.get('chart_formation', '')
        
        # Build consolidated primary_pattern string for AI learning
        pattern_parts = []
        if candlestick:
            pattern_parts.append(candlestick)
        if trend:
            pattern_parts.append(f"trend_{trend}")
        if formation:
            pattern_parts.append(formation)
        primary_pattern = "_".join(pattern_parts) if pattern_parts else None
        
        pattern = EntryChartPatterns(
            token_address=token_address,
            token_symbol=token_symbol,
            signal_timestamp=signal_timestamp or datetime.utcnow(),
            signal_type=signal_type,
            
            # Candlestick patterns
            candlestick_pattern=chart_data.get('candlestick_pattern'),
            candlestick_confidence=chart_data.get('candlestick_confidence'),
            
            # Chart formations
            chart_formation=chart_data.get('chart_formation'),
            formation_signal=chart_data.get('formation_signal'),
            formation_confidence=chart_data.get('formation_confidence'),
            
            # Technical indicators
            rsi=chart_data.get('rsi'),
            rsi_signal=chart_data.get('rsi_signal'),
            trend_direction=chart_data.get('trend_direction'),
            trend_strength=chart_data.get('trend_strength'),
            
            # Support/Resistance
            support_level=chart_data.get('support_level'),
            resistance_level=chart_data.get('resistance_level'),
            entry_position=chart_data.get('entry_position'),
            distance_from_support_pct=chart_data.get('distance_from_support_pct'),
            distance_from_resistance_pct=chart_data.get('distance_from_resistance_pct'),
            
            # Fibonacci
            fibonacci_retracement=chart_data.get('fibonacci_retracement'),
            at_fibonacci_level=chart_data.get('at_fibonacci_level'),
            
            # Volume
            volume_trend=chart_data.get('volume_trend'),
            volume_breakout=chart_data.get('volume_breakout'),
            
            # Entry quality
            entry_quality=chart_data.get('entry_quality'),
            overextended_signals=chart_data.get('overextended_signals', 0),
            
            # 🔥 NEW (Dec 2, 2025): Missing AI learning fields
            primary_pattern=primary_pattern,
            ai_confidence=chart_data.get('ai_confidence'),
            conviction_score=chart_data.get('conviction_score'),
            entry_confidence=chart_data.get('entry_confidence'),
            momentum_score=chart_data.get('momentum_score'),
            volatility=chart_data.get('volatility'),
            lifecycle_stage=chart_data.get('lifecycle_stage'),
            peak_distance_pct=chart_data.get('peak_distance_pct'),
            h1_change=chart_data.get('h1_change'),
            volume_profile=chart_data.get('volume_profile'),
            
            # 🆕 Dec 9, 2025: New AI learning sub-factors (expanding from 22 to 25)
            whale_activity_tier=chart_data.get('whale_activity_tier'),
            whale_buy_ratio=chart_data.get('whale_buy_ratio'),
            dex_pair_count=chart_data.get('dex_pair_count'),
            price_velocity_h1=chart_data.get('price_velocity_h1'),
            price_velocity_h6=chart_data.get('price_velocity_h6'),
            
            # 🆕 Dec 26, 2025: Diagonal trendline analysis for AI learning
            diagonal_pressure=chart_data.get('diagonal_pressure'),
            descending_resistance=chart_data.get('descending_resistance'),
            descending_resistance_slope=chart_data.get('descending_resistance_slope'),
            ascending_support=chart_data.get('ascending_support'),
            ascending_support_slope=chart_data.get('ascending_support_slope'),
            diagonal_breakout_type=chart_data.get('diagonal_breakout_type'),
            resistance_proximity=chart_data.get('resistance_proximity'),
            support_proximity=chart_data.get('support_proximity')
        )
        
        # Add to session and commit to persist data
        from app import db
        db.session.add(pattern)
        db.session.flush()  # Write to PostgreSQL buffer
        db.session.commit()  # 🔥 CRITICAL FIX: Commit transaction to persist data!
        
        logger.info(f"✅ [ENTRY_CHART_PATTERN] Saved for {token_symbol} ({token_address[:8]}...)")
        logger.info(f"   Pattern: {chart_data.get('candlestick_pattern')} | Formation: {chart_data.get('chart_formation')}")
        logger.info(f"   RSI: {chart_data.get('rsi')} | Trend: {chart_data.get('trend_direction')}")
        
        # 🆕 Dec 26, 2025: Log diagonal trendline data
        diagonal_pressure = chart_data.get('diagonal_pressure')
        if diagonal_pressure is not None:
            logger.info(f"   📐 Diagonal: pressure={diagonal_pressure:.2f} | desc_res={chart_data.get('descending_resistance')} | asc_sup={chart_data.get('ascending_support')}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ [ENTRY_CHART_PATTERN] Failed to save for {token_symbol}: {e}")
        try:
            from app import db
            db.session.rollback()
        except:
            pass
        return False


def save_exit_chart_pattern(
    token_address: str,
    token_symbol: str,
    exit_type: str,
    roi_at_exit: float,
    chart_data: Dict[str, Any],
    exit_timestamp: Optional[datetime] = None
) -> bool:
    """
    Save exit chart pattern to database for AI learning.
    
    Args:
        token_address: Token contract address
        token_symbol: Token symbol
        exit_type: Exit type (TAKE_PROFIT, SELL, AI_PARTIAL, AI_FULL)
        roi_at_exit: ROI percentage at exit
        chart_data: Dictionary containing chart analysis results with keys:
            - candlestick_pattern: Pattern at exit
            - chart_formation: Formation at exit
            - trend_direction: Trend at exit
            - trend_structure: Trend structure (uptrend, downtrend, etc.)
            - reversal_risk: High, Medium, Low
            - momentum_direction: bullish, bearish, neutral
            - momentum_strength: 0-1
            - rsi: RSI value
            - support_level: Support price
            - resistance_level: Resistance price
            - is_at_support_in_uptrend: Boolean
            - nearest_support_price: Nearest support
            - nearest_resistance_price: Nearest resistance
            - dump_severity: None, MINOR, MODERATE, SEVERE
            - recovery_potential: High, Medium, Low
            - market_state: bullish_pump, bearish_dump, sideways, volatile
            - action_recommendation: HOLD, EXIT, TAKE_PROFIT
            - hold_boost_applied: Boolean
            - market_cap_at_exit: Market cap at exit
            - liquidity_at_exit: Liquidity at exit
            - volume_24h_at_exit: 24h volume at exit
        exit_timestamp: When the exit happened (defaults to now)
    
    Returns:
        bool: True if saved successfully, False otherwise
    """
    try:
        with app.app_context():
            # Create exit chart pattern record
            pattern = ExitChartPatterns(
                token_address=token_address,
                token_symbol=token_symbol,
                exit_timestamp=exit_timestamp or datetime.utcnow(),
                exit_type=exit_type,
                roi_at_exit=roi_at_exit,
                
                # Chart patterns
                candlestick_pattern=chart_data.get('candlestick_pattern'),
                chart_formation=chart_data.get('chart_formation'),
                
                # Trend analysis
                trend_direction=chart_data.get('trend_direction'),
                trend_structure=chart_data.get('trend_structure'),
                reversal_risk=chart_data.get('reversal_risk'),
                
                # Momentum
                momentum_direction=chart_data.get('momentum_direction'),
                momentum_strength=chart_data.get('momentum_strength'),
                
                # Technical indicators
                rsi=chart_data.get('rsi'),
                
                # Support/Resistance
                support_level=chart_data.get('support_level'),
                resistance_level=chart_data.get('resistance_level'),
                is_at_support_in_uptrend=chart_data.get('is_at_support_in_uptrend', False),
                nearest_support_price=chart_data.get('nearest_support_price'),
                nearest_resistance_price=chart_data.get('nearest_resistance_price'),
                
                # Market state
                dump_severity=chart_data.get('dump_severity'),
                recovery_potential=chart_data.get('recovery_potential'),
                market_state=chart_data.get('market_state'),
                
                # AI decision
                action_recommendation=chart_data.get('action_recommendation'),
                hold_boost_applied=chart_data.get('hold_boost_applied', False),
                
                # Context
                market_cap_at_exit=chart_data.get('market_cap_at_exit'),
                liquidity_at_exit=chart_data.get('liquidity_at_exit'),
                volume_24h_at_exit=chart_data.get('volume_24h_at_exit')
            )
            
            db.session.add(pattern)
            db.session.flush()  # Write to PostgreSQL buffer
            db.session.commit()  # 🔥 CRITICAL FIX: Commit transaction to persist data!
            
            logger.info(f"✅ [EXIT_CHART_PATTERN] Saved for {token_symbol} ({token_address[:8]}...)")
            logger.info(f"   Exit Type: {exit_type} | ROI: {roi_at_exit:.1f}%")
            logger.info(f"   Pattern: {chart_data.get('candlestick_pattern')} | Trend: {chart_data.get('trend_direction')}")
            logger.info(f"   Action: {chart_data.get('action_recommendation')} | Reversal Risk: {chart_data.get('reversal_risk')}")
            
            return True
            
    except Exception as e:
        logger.error(f"❌ [EXIT_CHART_PATTERN] Failed to save for {token_symbol}: {e}")
        if app.app_context:
            try:
                db.session.rollback()
            except:
                pass
        return False


def update_entry_pattern_outcome(
    token_address: str,
    final_roi: float,
    max_roi: float,
    was_profitable: bool,
    hit_target: bool,
    was_rug: bool
) -> bool:
    """
    Update entry chart pattern with final outcome for AI learning.
    
    Args:
        token_address: Token contract address
        final_roi: Final ROI achieved
        max_roi: Maximum ROI hit
        was_profitable: True if ROI > 0%
        hit_target: True if ROI > 100%
        was_rug: True if ROI < -50%
    
    Returns:
        bool: True if updated successfully, False otherwise
    """
    try:
        with app.app_context():
            # Find the entry pattern record
            pattern = EntryChartPatterns.query.filter_by(
                token_address=token_address
            ).order_by(EntryChartPatterns.signal_timestamp.desc()).first()
            
            if not pattern:
                logger.warning(f"⚠️ [ENTRY_PATTERN_UPDATE] No entry pattern found for {token_address[:8]}...")
                return False
            
            # Update outcome fields
            pattern.final_roi = final_roi
            pattern.max_roi = max_roi
            pattern.was_profitable = was_profitable
            pattern.hit_target = hit_target
            pattern.was_rug = was_rug
            pattern.pattern_led_to_success = was_profitable and not was_rug
            
            db.session.flush()  # 🔥 FIX: Use flush() not commit() to prevent retry-wrapper conflicts
            
            logger.info(f"✅ [ENTRY_PATTERN_UPDATE] Updated outcomes for {token_address[:8]}...")
            logger.info(f"   Final ROI: {final_roi:.1f}% | Max: {max_roi:.1f}% | Success: {pattern.pattern_led_to_success}")
            
            return True
            
    except Exception as e:
        logger.error(f"❌ [ENTRY_PATTERN_UPDATE] Failed to update for {token_address[:8]}...: {e}")
        if app.app_context:
            try:
                db.session.rollback()
            except:
                pass
        return False


def update_exit_pattern_outcome(
    token_address: str,
    exit_timestamp: datetime,
    roi_1h_after: Optional[float] = None,
    roi_4h_after: Optional[float] = None,
    roi_24h_after: Optional[float] = None,
    price_1h_after: Optional[float] = None,
    price_4h_after: Optional[float] = None,
    price_24h_after: Optional[float] = None,
    was_premature_exit: bool = False,
    missed_upside_pct: float = 0.0,
    exit_quality_score: float = 0.0,
    pattern_predicted_correctly: bool = False
) -> bool:
    """
    Update exit chart pattern with post-exit outcomes for AI learning.
    
    Args:
        token_address: Token contract address
        exit_timestamp: When the exit happened
        roi_1h_after: ROI 1h after exit
        roi_4h_after: ROI 4h after exit
        roi_24h_after: ROI 24h after exit
        price_1h_after: Price 1h after exit
        price_4h_after: Price 4h after exit
        price_24h_after: Price 24h after exit
        was_premature_exit: True if token pumped >20% after exit
        missed_upside_pct: % upside missed by exiting
        exit_quality_score: Quality score 0-1
        pattern_predicted_correctly: True if AI's prediction was correct
    
    Returns:
        bool: True if updated successfully, False otherwise
    """
    try:
        with app.app_context():
            # Find the exit pattern record
            pattern = ExitChartPatterns.query.filter_by(
                token_address=token_address,
                exit_timestamp=exit_timestamp
            ).first()
            
            if not pattern:
                logger.warning(f"⚠️ [EXIT_PATTERN_UPDATE] No exit pattern found for {token_address[:8]}...")
                return False
            
            # Update post-exit outcome fields
            pattern.roi_1h_after_exit = roi_1h_after
            pattern.roi_4h_after_exit = roi_4h_after
            pattern.roi_24h_after_exit = roi_24h_after
            pattern.price_1h_after_exit = price_1h_after
            pattern.price_4h_after_exit = price_4h_after
            pattern.price_24h_after_exit = price_24h_after
            pattern.was_premature_exit = was_premature_exit
            pattern.missed_upside_pct = missed_upside_pct
            pattern.exit_quality_score = exit_quality_score
            pattern.pattern_predicted_correctly = pattern_predicted_correctly
            
            db.session.flush()  # 🔥 FIX: Use flush() not commit() to prevent retry-wrapper conflicts
            
            logger.info(f"✅ [EXIT_PATTERN_UPDATE] Updated post-exit outcomes for {token_address[:8]}...")
            logger.info(f"   ROI 1h after: {roi_1h_after:.1f}% | Premature: {was_premature_exit}")
            logger.info(f"   Quality Score: {exit_quality_score:.2f} | Prediction Correct: {pattern_predicted_correctly}")
            
            return True
            
    except Exception as e:
        logger.error(f"❌ [EXIT_PATTERN_UPDATE] Failed to update for {token_address[:8]}...: {e}")
        if app.app_context:
            try:
                db.session.rollback()
            except:
                pass
        return False


def save_monitoring_session(
    monitoring_session_id: str,
    token_address: str,
    token_name: str,
    token_symbol: str,
    entry_price: float,
    entry_market_cap: float,
    entry_liquidity: float,
    signal_type: str,
    conviction_score: int,
    ai_confidence: float,
    tp1_target: Optional[float] = None,
    tp2_target: Optional[float] = None,
    tp3_target: Optional[float] = None
) -> bool:
    """
    Save monitoring session to database when monitoring starts.
    
    Args:
        monitoring_session_id: Unique session ID (UUID)
        token_address: Token contract address
        token_name: Token name
        token_symbol: Token symbol
        entry_price: Entry price
        entry_market_cap: Market cap at entry
        entry_liquidity: Liquidity at entry
        signal_type: Signal type (BUY, LEARNING, SNIPER)
        conviction_score: Conviction score 0-15
        ai_confidence: AI confidence 0-100
        tp1_target: First take-profit target price
        tp2_target: Second take-profit target price
        tp3_target: Third take-profit target price
    
    Returns:
        bool: True if saved successfully, False otherwise
    """
    try:
        with app.app_context():
            # Check if session already exists (prevent duplicates)
            existing = MonitoringSession.query.filter_by(
                monitoring_session_id=monitoring_session_id
            ).first()
            
            if existing:
                logger.warning(f"⚠️ [MONITORING_SESSION] Session {monitoring_session_id[:8]}... already exists for {token_symbol}")
                return False
            
            # Create monitoring session record
            session = MonitoringSession(
                monitoring_session_id=monitoring_session_id,
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_symbol,
                entry_price=entry_price,
                entry_market_cap=entry_market_cap,
                entry_liquidity=entry_liquidity,
                entry_timestamp=datetime.utcnow(),
                signal_type=signal_type,
                conviction_score=conviction_score,
                ai_confidence=ai_confidence,
                monitoring_active=True,
                tp_count=0,
                tp1_target=tp1_target,
                tp2_target=tp2_target,
                tp3_target=tp3_target,
                all_time_high_price=entry_price,
                all_time_high_roi=0.0,
                all_time_high_timestamp=datetime.utcnow(),
                last_heartbeat_at=datetime.utcnow()
            )
            
            db.session.add(session)
            db.session.flush()  # Write to PostgreSQL buffer
            db.session.commit()  # 🔥 CRITICAL FIX: Commit transaction to persist data!
            
            logger.info(f"✅ [MONITORING_SESSION] Saved session for {token_symbol} ({token_address[:8]}...)")
            logger.info(f"   Session ID: {monitoring_session_id[:16]}...")
            logger.info(f"   Entry: ${entry_price:.8f} | MC: ${entry_market_cap:,.0f} | Signal: {signal_type}")
            
            return True
            
    except Exception as e:
        logger.error(f"❌ [MONITORING_SESSION] Failed to save session for {token_symbol}: {e}")
        if app.app_context:
            try:
                db.session.rollback()
            except:
                pass
        return False


def update_monitoring_session_heartbeat(monitoring_session_id: str) -> bool:
    """
    Update monitoring session heartbeat timestamp for zombie detection.
    
    Args:
        monitoring_session_id: Session ID to update
    
    Returns:
        bool: True if updated successfully, False otherwise
    """
    try:
        with app.app_context():
            session = MonitoringSession.query.filter_by(
                monitoring_session_id=monitoring_session_id
            ).first()
            
            if not session:
                return False
            
            session.last_heartbeat_at = datetime.utcnow()
            db.session.flush()  # 🔥 FIX: Use flush() not commit() to prevent retry-wrapper conflicts
            
            return True
            
    except Exception as e:
        logger.error(f"❌ [MONITORING_HEARTBEAT] Failed to update heartbeat: {e}")
        if app.app_context:
            try:
                db.session.rollback()
            except:
                pass
        return False


def stop_monitoring_session(
    monitoring_session_id: str,
    stop_reason: str,
    final_roi: float,
    tp_count: int
) -> bool:
    """
    Mark monitoring session as stopped with final metrics.
    
    Args:
        monitoring_session_id: Session ID to stop
        stop_reason: Reason for stopping (SELL_SIGNAL, MAX_TAKE_PROFITS, etc.)
        final_roi: Final ROI percentage
        tp_count: Number of TP signals sent
    
    Returns:
        bool: True if updated successfully, False otherwise
    """
    try:
        with app.app_context():
            session = MonitoringSession.query.filter_by(
                monitoring_session_id=monitoring_session_id
            ).first()
            
            if not session:
                logger.warning(f"⚠️ [MONITORING_STOP] Session {monitoring_session_id[:8]}... not found")
                return False
            
            session.monitoring_active = False
            session.stop_reason = stop_reason
            session.stopped_at = datetime.utcnow()
            session.tp_count = tp_count
            
            db.session.flush()  # 🔥 FIX: Use flush() not commit() to prevent retry-wrapper conflicts
            
            logger.info(f"✅ [MONITORING_STOP] Stopped session {monitoring_session_id[:8]}...")
            logger.info(f"   Reason: {stop_reason} | Final ROI: {final_roi:.1f}% | TPs: {tp_count}")
            
            return True
            
    except Exception as e:
        logger.error(f"❌ [MONITORING_STOP] Failed to stop session: {e}")
        if app.app_context:
            try:
                db.session.rollback()
            except:
                pass
        return False


def update_monitoring_ath(
    monitoring_session_id: str,
    ath_price: float,
    ath_roi: float
) -> bool:
    """
    Update monitoring session all-time high metrics.
    
    Args:
        monitoring_session_id: Session ID to update
        ath_price: New all-time high price
        ath_roi: New all-time high ROI
    
    Returns:
        bool: True if updated successfully, False otherwise
    """
    try:
        with app.app_context():
            session = MonitoringSession.query.filter_by(
                monitoring_session_id=monitoring_session_id
            ).first()
            
            if not session:
                return False
            
            session.all_time_high_price = ath_price
            session.all_time_high_roi = ath_roi
            session.all_time_high_timestamp = datetime.utcnow()
            session.last_heartbeat_at = datetime.utcnow()  # Also update heartbeat
            
            db.session.flush()  # 🔥 FIX: Use flush() not commit() to prevent retry-wrapper conflicts
            
            return True
            
    except Exception as e:
        logger.error(f"❌ [MONITORING_ATH] Failed to update ATH: {e}")
        if app.app_context:
            try:
                db.session.rollback()
            except:
                pass
        return False

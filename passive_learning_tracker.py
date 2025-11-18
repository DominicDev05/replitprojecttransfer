"""
Passive Learning Tracker - Post-Exit Token Monitoring for AI Learning

Tracks tokens AFTER sell/TP signals to learn if we exited too early/late.
Uses hourly checks (not minute-by-minute) to conserve resources.
Smart stopping logic decides when to end learning based on token activity.

Author: AI Trading Bot
"""

import asyncio
import time
import json
import logging
from pathlib import Path
from typing import Dict, List, Optional
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from enum import Enum

logger = logging.getLogger("passive_learning")

class LearningStatus(Enum):
    """Status of passive learning tracking"""
    ACTIVE = "active"           # Actively tracking for learning
    STOPPED_DEAD = "stopped_dead"     # Stopped: token is dead
    STOPPED_LEARNED = "stopped_learned"  # Stopped: collected enough data
    STOPPED_ERROR = "stopped_error"    # Stopped: too many errors

@dataclass
class PassiveLearningState:
    """State of a token being tracked for post-exit learning"""
    # Token identification
    address: str
    symbol: str
    name: str
    
    # Exit information (when active monitoring stopped)
    exit_time: float
    exit_price: float
    exit_market_cap: float
    exit_roi_pct: float
    exit_reason: str  # "TAKE_PROFIT", "SELL_SIGNAL", etc.
    
    # Entry information (for reference)
    entry_price: float
    entry_market_cap: float
    entry_time: float
    
    # Learning tracking
    learning_start_time: float
    last_check_time: float
    check_count: int = 0
    
    # Current state
    current_price: float = 0.0
    current_market_cap: float = 0.0
    current_roi_vs_exit: float = 0.0  # How much it moved since we exited
    peak_price_after_exit: float = 0.0
    peak_mc_after_exit: float = 0.0
    
    # Movement tracking for "dead" detection
    last_significant_movement_time: float = 0.0
    hours_stagnant: float = 0.0
    
    # API failure tracking (prevent premature delisting)
    consecutive_api_failures: int = 0
    max_consecutive_failures: int = 35  # 🎯 FIX: Track for full 7 days even with API issues (35 failures = ~8.75 hours of retries)
    
    # Status
    status: LearningStatus = LearningStatus.ACTIVE
    stop_reason: Optional[str] = None
    
    # AI learning outcome
    learning_outcome: Optional[str] = None  # "sold_too_early", "sold_perfectly", "held_too_long"
    
    # 🌙 MOONSHOT TRACKING: Learn from missed 10x-100x opportunities
    moonshot_confidence_at_exit: float = 0.0  # What was the moonshot confidence when we exited?
    moonshot_classification_at_exit: str = "UNKNOWN"  # Was this classified as a moonshot?
    moonshot_signals_at_exit: Optional[Dict] = None  # What signals did we see at exit?
    missed_moonshot: bool = False  # Did token do 10x+ after we exited?
    max_roi_after_exit: float = 0.0  # Maximum ROI achieved after exit (for learning)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for JSON storage"""
        data = asdict(self)
        data['status'] = self.status.value
        return data
    
    @classmethod
    def from_dict(cls, data: dict) -> 'PassiveLearningState':
        """Create from dictionary"""
        if 'status' in data and isinstance(data['status'], str):
            data['status'] = LearningStatus(data['status'])
        return cls(**data)


class PassiveLearningTracker:
    """Manages passive learning tracking for post-exit tokens"""
    
    def __init__(self, storage_dir: str = "data/passive_learning"):
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        self.learning_states: Dict[str, PassiveLearningState] = {}
        
        # 🎯 ADAPTIVE CHECK INTERVALS (per architect recommendation)
        # Fast checks when hot, slower when stabilized
        self.check_interval_fast = 900    # 15 minutes for first 6 hours / high activity
        self.check_interval_medium = 1800  # 30 minutes for moderate activity
        self.check_interval_slow = 3600    # 60 minutes (1 hour) for stabilized tokens
        self.check_interval = self.check_interval_slow  # Default to slow (will be adaptive per token)
        
        # Smart stopping thresholds
        self.dead_mc_threshold = 20000  # Below $20K = likely dead
        self.dead_stagnant_hours = 24   # No movement for 24h = dead
        self.significant_movement_pct = 10.0  # 10% move = significant
        self.max_learning_days = 7      # Track for max 7 days
        
        # Load existing states from disk
        self._load_states()
        
        logger.info("🎓 Passive Learning Tracker initialized")
        logger.info(f"   Adaptive check intervals: 15min (hot) → 30min (warm) → 60min (cold)")
        logger.info(f"   Dead token threshold: ${self.dead_mc_threshold:,} MC")
        logger.info(f"   Stagnant timeout: {self.dead_stagnant_hours}h")
        
        if self.learning_states:
            logger.info(f"   📂 Loaded {len(self.learning_states)} active learning states from storage")
    
    def start_learning(self, state_data: dict):
        """
        Start passive learning for a token that just exited active monitoring
        
        Args:
            state_data: Dict with exit info and entry reference data
        """
        address = state_data['address']
        
        # Create learning state
        # 🌙 Extract moonshot data from state_data (if available from exit context)
        moonshot_confidence = state_data.get('moonshot_confidence', 0.0)
        moonshot_classification = state_data.get('moonshot_classification', 'UNKNOWN')
        moonshot_signals = state_data.get('moonshot_signals', {})
        
        learning_state = PassiveLearningState(
            address=address,
            symbol=state_data['symbol'],
            name=state_data['name'],
            exit_time=time.time(),
            exit_price=state_data.get('final_price', state_data.get('current_price', 0)),
            exit_market_cap=state_data.get('final_market_cap', state_data.get('current_market_cap', 0)),
            exit_roi_pct=state_data.get('final_roi_pct', 0),
            exit_reason=state_data.get('stop_reason', 'UNKNOWN'),
            entry_price=state_data.get('entry_price', 0),
            entry_market_cap=state_data.get('entry_market_cap', 0),
            entry_time=state_data.get('entry_time', time.time()),
            learning_start_time=time.time(),
            last_check_time=time.time(),
            last_significant_movement_time=time.time(),
            # 🌙 Moonshot tracking for learning
            moonshot_confidence_at_exit=moonshot_confidence,
            moonshot_classification_at_exit=moonshot_classification,
            moonshot_signals_at_exit=moonshot_signals
        )
        
        self.learning_states[address] = learning_state
        self._save_state(learning_state)
        
        logger.info(f"🎓 Started passive learning for {learning_state.symbol}")
        logger.info(f"   Exit: ${learning_state.exit_market_cap:,.0f} MC at {learning_state.exit_roi_pct:+.1f}% ROI")
        interval = self._get_adaptive_check_interval(learning_state)
        logger.info(f"   Will track every {interval//60}min (adaptive) to learn if we exited too early/late")
    
    def _calculate_roi_pct(self, current_value: float, base_value: float) -> float:
        """
        Zero-safe ROI calculation helper
        Returns percentage change from base_value to current_value
        """
        if base_value <= 0:
            return 0.0
        return ((current_value / base_value) - 1) * 100
    
    def _get_adaptive_check_interval(self, state: PassiveLearningState) -> int:
        """
        🎯 Determine adaptive check interval based on time since exit and activity
        
        Returns interval in seconds:
        - 900s (15min): First 6 hours OR high recent movement
        - 1800s (30min): Moderate activity
        - 3600s (60min): Stabilized/cold tokens
        """
        hours_since_exit = (time.time() - state.exit_time) / 3600
        
        # Fast checks for first 6 hours (catch early pumps/dumps)
        if hours_since_exit < 6:
            return self.check_interval_fast  # 15 minutes
        
        # Check recent movement velocity
        hours_since_movement = (time.time() - state.last_significant_movement_time) / 3600
        
        # If token had significant movement recently, check more frequently
        if hours_since_movement < 2:
            return self.check_interval_medium  # 30 minutes
        
        # Stabilized token - slow checks
        return self.check_interval_slow  # 60 minutes
    
    async def check_learning_tokens(self):
        """Check learning tokens with adaptive intervals per token"""
        if not self.learning_states:
            return
        
        tokens_to_check = []
        tokens_skipped = []
        
        # Determine which tokens are due for checking based on their adaptive intervals
        for address, state in list(self.learning_states.items()):
            if state.status != LearningStatus.ACTIVE:
                continue
            
            # Get adaptive interval for this token
            adaptive_interval = self._get_adaptive_check_interval(state)
            time_since_check = time.time() - state.last_check_time
            
            if time_since_check >= adaptive_interval:
                tokens_to_check.append((address, state, adaptive_interval))
            else:
                tokens_skipped.append((state.symbol, adaptive_interval, time_since_check))
        
        if tokens_to_check:
            logger.info(f"🔍 Checking {len(tokens_to_check)}/{len(self.learning_states)} learning tokens (adaptive intervals)")
        
        if tokens_skipped:
            # Log skipped tokens for observability
            for symbol, interval, time_elapsed in tokens_skipped[:3]:  # Show first 3
                remaining = int((interval - time_elapsed) / 60)
                logger.debug(f"⏰ Skipping {symbol} - next check in {remaining}min")
        
        for address, state, interval in tokens_to_check:
            try:
                logger.info(f"📊 Checking {state.symbol} (interval: {interval//60}min)")
                await self._check_token(state)
            except Exception as e:
                logger.error(f"❌ Error checking {state.symbol}: {e}")
                state.check_count += 1
                
                # Stop after too many errors
                if state.check_count > 10:
                    state.status = LearningStatus.STOPPED_ERROR
                    state.stop_reason = f"Too many check errors: {e}"
                    self._finalize_learning(state)
    
    async def _check_token(self, state: PassiveLearningState):
        """Check a single token and update learning state"""
        from dexscreener_data_verifier import get_token_from_dexscreener
        
        # Get current price/MC from DexScreener
        token_data = await get_token_from_dexscreener(state.address)
        
        if not token_data or token_data.get('market_cap', 0) == 0:
            # API failure or token temporarily unlisted
            state.consecutive_api_failures += 1
            logger.warning(f"⚠️ No data for {state.symbol} (failure {state.consecutive_api_failures}/{state.max_consecutive_failures})")
            
            # Only mark as delisted after MULTIPLE consecutive failures
            if state.consecutive_api_failures >= state.max_consecutive_failures:
                logger.warning(f"🚫 {state.symbol} failed {state.max_consecutive_failures} checks - marking as delisted")
                
                # Mark as delisted and finalize learning with last known data
                state.status = LearningStatus.STOPPED_DEAD
                state.stop_reason = f"Token delisted from DexScreener after {state.max_consecutive_failures} failed checks (last MC: ${state.current_market_cap:,.0f})"
                state.check_count += 1
                
                # Use last known data for learning outcome
                state.learning_outcome = "token_delisted"
                
                # Save final state with all historical data intact
                self._save_state(state)
                
                # Feed to AI for learning (patterns from delisted tokens are valuable!)
                self._feed_to_exit_ai(state)
                self._feed_to_buy_signal_ai(state)
                
                # Remove from active tracking
                if state.address in self.learning_states:
                    del self.learning_states[state.address]
                
                logger.info(f"✅ Stopped tracking delisted token {state.symbol} - data saved for AI learning")
            else:
                # Temporary failure - keep tracking, save state for persistence
                logger.info(f"⏳ {state.symbol}: Temporary API failure, will retry next hour")
                self._save_state(state)
            
            return
        
        # Successfully got data - reset failure counter
        state.consecutive_api_failures = 0
        
        # Update current state
        state.current_price = token_data.get('price', 0)
        state.current_market_cap = token_data.get('market_cap', 0)
        state.last_check_time = time.time()
        state.check_count += 1
        
        # Calculate ROI since exit (using zero-safe helper)
        state.current_roi_vs_exit = self._calculate_roi_pct(state.current_market_cap, state.exit_market_cap)
        
        # Track peak after exit
        if state.current_market_cap > state.peak_mc_after_exit:
            old_peak_mc = state.peak_mc_after_exit
            state.peak_mc_after_exit = state.current_market_cap
            state.peak_price_after_exit = state.current_price
            
            # 🎯 DATABASE UPDATE: Update max_roi_pct in exit_signals table (using zero-safe helper)
            peak_roi_pct = self._calculate_roi_pct(state.peak_mc_after_exit, state.exit_market_cap)
            self._update_database_peak_roi(state.address, peak_roi_pct, state.current_market_cap)
            
            # 🔔 MISSED OPPORTUNITY ALERT: Log when token pumps significantly after exit
            if peak_roi_pct > state.exit_roi_pct + 20:  # >20% higher than our exit
                missed_profit = peak_roi_pct - state.exit_roi_pct
                logger.warning(f"🚀 MISSED OPPORTUNITY: {state.symbol} pumped to +{peak_roi_pct:.1f}% (we exited at +{state.exit_roi_pct:.1f}%)")
                logger.warning(f"   Missed Profit: +{missed_profit:.1f}% | Exit MC: ${state.exit_market_cap:,.0f} → Peak MC: ${state.current_market_cap:,.0f}")
                logger.warning(f"   📝 This data will be used by AI to avoid early exits in future!")
                
                # 🌙 MOONSHOT MISSED OPPORTUNITY: Check if we missed a 10x+ move (moonshot territory)
                if peak_roi_pct >= 1000:  # 10x+ from exit = we missed a moonshot!
                    state.missed_moonshot = True
                    state.max_roi_after_exit = peak_roi_pct
                    logger.error(f"")
                    logger.error(f"🌙🚨 CRITICAL MOONSHOT MISSED 🚨🌙")
                    logger.error(f"   Token: {state.symbol}")
                    logger.error(f"   We exited at: +{state.exit_roi_pct:.1f}% ROI")
                    logger.error(f"   Token reached: +{peak_roi_pct:.1f}% ROI (10x+ move!)")
                    logger.error(f"   Moonshot confidence at exit: {state.moonshot_confidence_at_exit:.0%}")
                    logger.error(f"   Classification at exit: {state.moonshot_classification_at_exit}")
                    logger.error(f"   🎓 AI LEARNING: This is EXACTLY the pattern we need to hold longer!")
                    logger.error(f"")
        
        # Check for significant movement
        if abs(state.current_roi_vs_exit) >= self.significant_movement_pct:
            state.last_significant_movement_time = time.time()
            state.hours_stagnant = 0
        else:
            hours_since_movement = (time.time() - state.last_significant_movement_time) / 3600
            state.hours_stagnant = hours_since_movement
        
        # Calculate peak ROI safely using helper
        peak_roi_pct = self._calculate_roi_pct(state.peak_mc_after_exit, state.exit_market_cap)
        logger.info(f"📊 {state.symbol}: ${state.current_market_cap:,.0f} MC ({state.current_roi_vs_exit:+.1f}% vs exit) | Peak: +{peak_roi_pct:.1f}%")
        
        # Check if we should stop learning
        should_stop, reason = self._should_stop_learning(state)
        
        if should_stop:
            state.status = LearningStatus.STOPPED_LEARNED
            state.stop_reason = reason
            self._finalize_learning(state)
        else:
            self._save_state(state)
    
    def _should_stop_learning(self, state: PassiveLearningState) -> tuple[bool, Optional[str]]:
        """
        Decide if we should stop learning from this token
        
        Returns: (should_stop, reason)
        """
        # Check 1: Token is dead (low MC + no movement)
        if state.current_market_cap < self.dead_mc_threshold:
            if state.hours_stagnant >= self.dead_stagnant_hours:
                return True, f"Token dead: ${state.current_market_cap:,.0f} MC, no movement for {state.hours_stagnant:.1f}h"
        
        # Check 2: Maximum learning time reached
        learning_hours = (time.time() - state.learning_start_time) / 3600
        if learning_hours >= (self.max_learning_days * 24):
            return True, f"Max learning time reached: {learning_hours:.1f}h ({self.max_learning_days} days)"
        
        # Check 3: Stagnant for too long (regardless of MC)
        if state.hours_stagnant >= self.dead_stagnant_hours:
            return True, f"No significant movement for {state.hours_stagnant:.1f}h"
        
        # Continue learning
        return False, None
    
    def _finalize_learning(self, state: PassiveLearningState):
        """Finalize learning and determine outcome"""
        # Determine learning outcome (using zero-safe helper)
        peak_roi_after_exit = self._calculate_roi_pct(state.peak_mc_after_exit, state.exit_market_cap)
        
        if peak_roi_after_exit >= 100:  # Went up 2x+ after we sold
            state.learning_outcome = "sold_too_early"
            logger.warning(f"📚 LEARNING: {state.symbol} - SOLD TOO EARLY! Went +{peak_roi_after_exit:.0f}% after exit")
        elif peak_roi_after_exit <= -30:  # Crashed 30%+ after we sold
            state.learning_outcome = "sold_perfectly"
            logger.info(f"📚 LEARNING: {state.symbol} - SOLD PERFECTLY! Crashed {peak_roi_after_exit:.0f}% after exit")
        elif -30 < peak_roi_after_exit < 50:  # Moderate movement
            state.learning_outcome = "sold_at_good_time"
            logger.info(f"📚 LEARNING: {state.symbol} - Good exit timing ({peak_roi_after_exit:+.0f}% after)")
        else:  # 50-100% gain after exit
            state.learning_outcome = "could_have_held_longer"
            logger.info(f"📚 LEARNING: {state.symbol} - Could have held longer (+{peak_roi_after_exit:.0f}% after exit)")
        
        # Save final state
        self._save_state(state)
        
        # 💾 UPDATE DATABASE: Write learning results to exit_signals table
        self._update_exit_signals_database(state, peak_roi_after_exit)
        
        # Feed to BOTH Exit AI and Buy Signal AI for comprehensive learning
        self._feed_to_exit_ai(state)
        self._feed_to_buy_signal_ai(state)
        
        # Remove from active tracking
        if state.address in self.learning_states:
            del self.learning_states[state.address]
        
        logger.info(f"✅ Stopped learning from {state.symbol}: {state.stop_reason}")
    
    def _update_exit_signals_database(self, state: PassiveLearningState, peak_roi_after_exit: float):
        """
        Update exit_signals table with passive learning results
        
        This writes back the 7-day tracking data to enable AI learning from post-exit performance
        """
        try:
            from models import app, db, ExitSignal
            from datetime import datetime
            
            with app.app_context():
                # Find exit_signals row(s) for this token
                # Note: There might be multiple TP signals, update the latest one
                exit_signal = ExitSignal.query.filter_by(
                    token_address=state.address
                ).order_by(ExitSignal.exit_timestamp.desc()).first()
                
                if exit_signal:
                    # Calculate metrics
                    missed_roi = peak_roi_after_exit - state.exit_roi_pct  # Negative = sold too early
                    
                    # Calculate exit quality score (0-100)
                    if state.learning_outcome == "sold_perfectly":
                        exit_quality = 100.0  # Perfect - avoided crash
                    elif state.learning_outcome == "sold_at_good_time":
                        exit_quality = 80.0  # Good timing
                    elif state.learning_outcome == "could_have_held_longer":
                        exit_quality = 60.0  # Decent but missed some upside
                    elif state.learning_outcome == "sold_too_early":
                        exit_quality = 30.0  # Poor - missed major gains
                    else:
                        exit_quality = 50.0  # Unknown
                    
                    # Update fields
                    exit_signal.roi_7d_later = state.exit_roi_pct + peak_roi_after_exit  # Total ROI if held
                    exit_signal.missed_roi_pct = missed_roi
                    exit_signal.exit_quality_score = exit_quality
                    exit_signal.ai_learned_at = datetime.utcnow()
                    
                    db.session.commit()
                    
                    logger.info(f"💾 Updated exit_signals for {state.symbol}:")
                    logger.info(f"   ROI 7d later: {exit_signal.roi_7d_later:+.1f}%")
                    logger.info(f"   Missed ROI: {missed_roi:+.1f}%")
                    logger.info(f"   Exit quality: {exit_quality:.0f}/100")
                    
                    # Log prominent warning for missed opportunities
                    if missed_roi > 20:
                        logger.warning(f"⚠️ MISSED OPPORTUNITY: {state.symbol} pumped {missed_roi:+.1f}% after our exit!")
                        logger.warning(f"   We exited at {state.exit_roi_pct:+.1f}%, could have had {exit_signal.roi_7d_later:+.1f}%")
                    
                else:
                    logger.warning(f"⚠️ No exit_signals found for {state.symbol} - skipping database update")
                    
        except Exception as e:
            logger.error(f"❌ Failed to update exit_signals database: {e}", exc_info=True)
            # Don't raise - passive learning should continue even if DB update fails
    
    def _feed_to_exit_ai(self, state: PassiveLearningState):
        """Feed learning outcome to exit AI for improved future decisions"""
        try:
            from exit_strategy_ai_learning import exit_strategy_ai
            
            # 📊 Fetch exit chart patterns from database (if available)
            chart_patterns = self._fetch_exit_chart_patterns(state.address)
            
            # Build enriched outcome data with chart pattern context
            outcome_data = {
                'token_address': state.address,
                'symbol': state.symbol,
                'entry_mc': state.entry_market_cap,
                'exit_mc': state.exit_market_cap,
                'exit_roi': state.exit_roi_pct,
                'peak_mc_after_exit': state.peak_mc_after_exit,
                'peak_roi_after_exit': self._calculate_roi_pct(state.peak_mc_after_exit, state.exit_market_cap),
                'learning_outcome': state.learning_outcome,
                'exit_reason': state.exit_reason,
                'days_tracked': (time.time() - state.learning_start_time) / 86400,
                # 🎯 CHART PATTERN CONTEXT: Enables AI to learn which patterns led to early/late exits
                'exit_chart_patterns': chart_patterns
            }
            
            exit_strategy_ai.record_post_exit_learning(outcome_data)
            
            if chart_patterns:
                pattern_name = chart_patterns.get('candlestick_pattern', 'unknown')
                logger.info(f"✅ Fed learning outcome to exit AI: {state.learning_outcome} (pattern: {pattern_name})")
            else:
                logger.info(f"✅ Fed learning outcome to exit AI: {state.learning_outcome}")
            
        except Exception as e:
            logger.error(f"❌ Failed to feed learning to exit AI: {e}")
    
    def _feed_to_buy_signal_ai(self, state: PassiveLearningState):
        """Feed learning outcome to buy signal AI to improve entry pattern recognition"""
        try:
            from buy_signal_ai_learning import buy_signal_ai
            
            # Build enriched outcome data
            outcome_data = {
                'token_address': state.address,
                'symbol': state.symbol,
                'entry_mc': state.entry_market_cap,
                'exit_mc': state.exit_market_cap,
                'exit_roi': state.exit_roi_pct,
                'peak_mc_after_exit': state.peak_mc_after_exit,
                'peak_roi_after_exit': self._calculate_roi_pct(state.peak_mc_after_exit, state.exit_market_cap),
                'learning_outcome': state.learning_outcome,
                'exit_reason': state.exit_reason,
                'days_tracked': (time.time() - state.learning_start_time) / 86400
            }
            
            buy_signal_ai.record_post_exit_learning(outcome_data)
            logger.info(f"✅ Fed learning outcome to buy signal AI: {state.learning_outcome}")
            
        except Exception as e:
            logger.error(f"❌ Failed to feed learning to buy signal AI: {e}")
    
    def _fetch_exit_chart_patterns(self, token_address: str) -> dict:
        """
        🎯 FETCH EXIT CHART PATTERNS FROM DATABASE
        Retrieves chart pattern context from the exit decision to enable pattern-based learning
        
        Returns dict with chart pattern data if available, empty dict otherwise
        """
        try:
            from app import app, db
            from models import ExitChartPatterns
            
            # 🔧 CRITICAL: Run query inside Flask app context to avoid RuntimeError
            with app.app_context():
                # Get the most recent exit pattern for this token
                pattern = db.session.query(ExitChartPatterns).filter_by(
                    token_address=token_address
                ).order_by(ExitChartPatterns.exit_timestamp.desc()).first()
                
                if pattern:
                    return {
                        'candlestick_pattern': pattern.candlestick_pattern,
                        'candlestick_signal': pattern.candlestick_signal,
                        'candlestick_confidence': pattern.candlestick_confidence,
                        'chart_formation': pattern.chart_formation,
                        'rsi': pattern.rsi,
                        'rsi_signal': pattern.rsi_signal,
                        'trend_direction': pattern.trend_direction,
                        'trend_strength': pattern.trend_strength,
                        'momentum_score': pattern.momentum_score,
                        'support_level': pattern.support_level,
                        'resistance_level': pattern.resistance_level,
                        'reversal_signals_count': pattern.reversal_signals_count  # Fixed typo: signals not signal
                    }
                else:
                    logger.debug(f"No exit chart patterns found in database for {token_address[:8]}...")
                    return {}
                
        except Exception as e:
            logger.debug(f"Failed to fetch exit chart patterns: {e}")
            return {}
    
    def _update_database_peak_roi(self, token_address: str, peak_roi_pct: float, peak_market_cap: float):
        """
        🎯 UPDATE DATABASE WITH POST-EXIT PEAK ROI
        This fixes the issue where database shows max_roi_pct=41% but token actually reached 100%
        """
        try:
            from app import db
            from models import ExitSignal
            
            # Update all exit_signals for this token (there may be multiple TPs)
            exit_signals = db.session.query(ExitSignal).filter_by(token_address=token_address).all()
            
            if exit_signals:
                for signal in exit_signals:
                    # Only update if new peak is higher
                    if signal.max_roi_pct is None or peak_roi_pct > signal.max_roi_pct:
                        signal.max_roi_pct = peak_roi_pct
                        logger.info(f"   📝 DATABASE: Updated {signal.token_symbol} max_roi_pct: {signal.max_roi_pct:.1f}% → {peak_roi_pct:.1f}%")
                
                db.session.commit()
                logger.info(f"   ✅ Database updated with new peak ROI for {token_address[:8]}...")
            else:
                logger.debug(f"   ⚠️ No exit_signals found for {token_address[:8]}... (may not have been written yet)")
                
        except Exception as e:
            logger.error(f"   ❌ Failed to update database peak ROI: {e}")
            try:
                from app import db as db_instance
                db_instance.session.rollback()
            except:
                pass
    
    def _save_state(self, state: PassiveLearningState):
        """Save learning state to disk"""
        file_path = self.storage_dir / f"{state.address}.json"
        try:
            with open(file_path, 'w') as f:
                json.dump(state.to_dict(), f, indent=2)
            logger.info(f"💾 Passive learning state saved for {state.symbol}")
        except Exception as e:
            logger.error(f"❌ Failed to save learning state for {state.symbol}: {e}")
    
    def _load_states(self):
        """Load all learning states from disk on startup"""
        if not self.storage_dir.exists():
            return
        
        for file_path in self.storage_dir.glob("*.json"):
            try:
                with open(file_path, 'r') as f:
                    data = json.load(f)
                    state = PassiveLearningState.from_dict(data)
                    
                    # Only load active states
                    if state.status == LearningStatus.ACTIVE:
                        self.learning_states[state.address] = state
                        logger.info(f"📂 Loaded learning state for {state.symbol}")
            except Exception as e:
                logger.error(f"❌ Failed to load learning state from {file_path}: {e}")
    
    async def run(self):
        """Main loop - check learning tokens hourly"""
        logger.info("🎓 Passive learning tracker started")
        
        # Load existing states
        self._load_states()
        
        while True:
            try:
                await self.check_learning_tokens()
                
                # Log status
                if self.learning_states:
                    logger.info(f"🎓 Currently learning from {len(self.learning_states)} tokens")
                
                # Wait 1 hour
                await asyncio.sleep(self.check_interval)
                
            except Exception as e:
                logger.error(f"❌ Passive learning error: {e}")
                await asyncio.sleep(60)


# Global instance
passive_learning_tracker = PassiveLearningTracker()

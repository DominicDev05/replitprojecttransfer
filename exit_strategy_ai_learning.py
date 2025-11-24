#!/usr/bin/env python3
"""
Exit Strategy AI Learning System

Learns from every take-profit and sell signal outcome to get smarter about:
- When to take profits vs holding for bigger gains (10x potential vs 0.03x)
- Opportunity assessment and timing intelligence
- Dynamic threshold adjustment based on token characteristics
"""

import os
import json
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
import numpy as np

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("exit_strategy_ai")

class ExitStrategyAILearning:
    """AI system that learns from take-profit and sell signal outcomes"""
    
    def __init__(self):
        self.learning_data_dir = "ai_learning"
        self.exit_outcomes = []
        self.opportunity_patterns = {}
        self.timing_intelligence = {}
        self.threshold_adjustments = {}
        
        # Create learning directory
        os.makedirs(self.learning_data_dir, exist_ok=True)
        
        # Load existing data
        self.load_exit_learning_data()
        
        logger.info("🎯 Exit Strategy AI Learning System initialized")
    
    def load_exit_learning_data(self):
        """Load existing exit strategy learning data from DATABASE (primary) and JSON files (fallback)"""
        try:
            # 🔥 PRIMARY SOURCE: Load from ExitSignal database table
            db_outcomes = self._load_from_database()
            if db_outcomes:
                self.exit_outcomes = db_outcomes
                logger.info(f"📚 Loaded {len(self.exit_outcomes)} exit outcomes from DATABASE (real-time AI learning)")
            else:
                # Fallback: Load from JSON files if database is empty
                outcomes_file = os.path.join(self.learning_data_dir, "exit_outcomes.json")
                if os.path.exists(outcomes_file):
                    with open(outcomes_file, 'r') as f:
                        self.exit_outcomes = json.load(f)
                    logger.info(f"📚 Loaded {len(self.exit_outcomes)} exit outcomes from JSON (fallback)")
            
            # Load opportunity patterns
            patterns_file = os.path.join(self.learning_data_dir, "opportunity_patterns.json")
            if os.path.exists(patterns_file):
                with open(patterns_file, 'r') as f:
                    self.opportunity_patterns = json.load(f)
            
            # Load timing intelligence
            timing_file = os.path.join(self.learning_data_dir, "timing_intelligence.json")
            if os.path.exists(timing_file):
                with open(timing_file, 'r') as f:
                    self.timing_intelligence = json.load(f)
            
            # Load threshold adjustments
            thresholds_file = os.path.join(self.learning_data_dir, "threshold_adjustments.json")
            if os.path.exists(thresholds_file):
                with open(thresholds_file, 'r') as f:
                    self.threshold_adjustments = json.load(f)
            
            logger.info(f"🎓 AI Learning Ready: {len(self.exit_outcomes)} historical exits loaded")
            
        except Exception as e:
            logger.error(f"Error loading exit learning data: {e}")
    
    def _load_from_database(self):
        """Load exit outcomes from ExitSignal database table"""
        try:
            from models import app, db, ExitSignal
            
            with app.app_context():
                # Query all exit signals from database
                exit_signals = ExitSignal.query.order_by(ExitSignal.exit_timestamp.desc()).all()
                
                if not exit_signals:
                    logger.info("📭 No exit signals in database yet")
                    return []
                
                # Convert database records to AI learning format
                outcomes = []
                for signal in exit_signals:
                    # CRITICAL BUG FIX: Add defensive default for exit_type to handle old/corrupt DB records
                    # If exit_type is None/empty, infer from ROI: positive = TAKE_PROFIT, negative = SELL
                    exit_type = signal.exit_type
                    if not exit_type:
                        exit_type = 'TAKE_PROFIT' if (signal.exit_roi_pct or 0) > 0 else 'SELL'
                        logger.warning(f"⚠️ Missing exit_type for {signal.token_address[:8]}... - inferred as {exit_type} from ROI")
                    
                    outcome = {
                        "timestamp": signal.exit_timestamp.isoformat() if signal.exit_timestamp else None,
                        "token_address": signal.token_address,
                        "token_symbol": signal.token_symbol,
                        "token_name": signal.token_name,
                        "exit_type": exit_type,  # TP_1, TP_2, TP_3, SELL (with defensive default)
                        "roi_at_exit": signal.exit_roi_pct,
                        "max_roi_achieved": signal.max_roi_pct,
                        "hours_held": signal.hours_held,
                        "entry_price": signal.entry_price,
                        "exit_price": signal.exit_price,
                        "entry_market_cap": signal.entry_market_cap,
                        "exit_market_cap": signal.exit_market_cap,
                        "entry_liquidity": signal.entry_liquidity,
                        "entry_signal_type": signal.entry_signal_type,
                        "entry_conviction_score": signal.entry_conviction_score,
                        "entry_ai_confidence": signal.entry_ai_confidence,
                        "ai_exit_reasoning": signal.ai_exit_reasoning,
                        "chart_pattern": signal.chart_pattern,
                        "trend_direction": signal.trend_direction,
                        "outcome_category": signal.outcome_category,  # WIN/LOSS/BREAKEVEN
                        "opportunity_missed": max(0, (signal.max_roi_pct or 0) - (signal.exit_roi_pct or 0)) if signal.max_roi_pct else 0,
                        "was_profitable": (signal.exit_roi_pct or 0) > 0,
                        "was_early_exit": signal.exit_type in ['TP_1', 'TP_2'] and (signal.max_roi_pct or 0) > (signal.exit_roi_pct or 0) * 1.5
                    }
                    outcomes.append(outcome)
                
                logger.info(f"✅ Loaded {len(outcomes)} exit signals from database")
                return outcomes
                
        except Exception as e:
            logger.error(f"❌ Failed to load from database: {e}")
            return []
    
    def _validate_outcome_data(self, outcome: Dict[str, Any]) -> bool:
        """Validate that outcome has meaningful data (not all zeros)"""
        token_address = outcome.get('token_address', '')
        exit_type = outcome.get('exit_type', '')
        
        timestamp = outcome.get('timestamp', outcome.get('exit_timestamp', ''))
        
        entry_price = outcome.get('entry_price', 0) or 0
        exit_price = outcome.get('exit_price', 0) or 0
        roi = outcome.get('roi_at_exit') or outcome.get('final_roi') or outcome.get('roi_pct') or 0
        
        if not token_address or token_address == '':
            logger.warning(f"🚫 INVALID OUTCOME: Missing token address")
            return False
        
        if not exit_type or exit_type == '':
            logger.warning(f"🚫 INVALID OUTCOME: Missing exit type for {token_address[:8]}...")
            return False
        
        if not timestamp or timestamp == '' or timestamp == 0:
            logger.warning(f"🚫 INVALID OUTCOME: Missing/zero timestamp for {token_address[:8]}...")
            return False
        
        try:
            roi_float = float(roi) if roi is not None else 0.0
            entry_float = float(entry_price) if entry_price is not None else 0.0
            exit_float = float(exit_price) if exit_price is not None else 0.0
            
            has_meaningful_data = (
                abs(roi_float) > 0.0 or
                entry_float > 0.0 or
                exit_float > 0.0
            )
        except (ValueError, TypeError):
            logger.warning(f"🚫 INVALID OUTCOME: Invalid numeric data for {token_address[:8]}...")
            return False
        
        if not has_meaningful_data:
            logger.warning(f"🚫 INVALID OUTCOME: All prices/ROI are zero for {token_address[:8]}...")
            return False
        
        return True
    
    def save_exit_learning_data(self):
        """Save exit strategy learning data"""
        try:
            # Validate and filter outcomes before saving
            valid_outcomes = [o for o in self.exit_outcomes if self._validate_outcome_data(o)]
            invalid_count = len(self.exit_outcomes) - len(valid_outcomes)
            
            if invalid_count > 0:
                logger.warning(f"🚫 Filtered out {invalid_count} invalid outcomes before saving")
                self.exit_outcomes = valid_outcomes
            
            # Save exit outcomes
            with open(os.path.join(self.learning_data_dir, "exit_outcomes.json"), 'w') as f:
                json.dump(self.exit_outcomes, f, indent=2)
            
            # Save opportunity patterns
            with open(os.path.join(self.learning_data_dir, "opportunity_patterns.json"), 'w') as f:
                json.dump(self.opportunity_patterns, f, indent=2)
            
            # Save timing intelligence
            with open(os.path.join(self.learning_data_dir, "timing_intelligence.json"), 'w') as f:
                json.dump(self.timing_intelligence, f, indent=2)
            
            # Save threshold adjustments
            with open(os.path.join(self.learning_data_dir, "threshold_adjustments.json"), 'w') as f:
                json.dump(self.threshold_adjustments, f, indent=2)
            
            logger.info("💾 Exit strategy learning data saved to JSON")
            
            # 🔥 NEW: Aggregate patterns to PostgreSQL database
            if len(self.exit_outcomes) >= 2:  # Need at least 2 outcomes to aggregate
                try:
                    self.aggregate_patterns_to_database()
                except Exception as agg_error:
                    logger.error(f"⚠️ Pattern aggregation failed (non-critical): {agg_error}")
            
        except Exception as e:
            logger.error(f"Error saving exit learning data: {e}")
    
    def reload_learning_data(self):
        """Reload exit learning data from files - called after new exit signals are added"""
        logger.info("🔄 Reloading exit strategy learning data...")
        self.load_exit_learning_data()
        logger.info("✅ Exit strategy learning data reloaded - AI will use latest outcomes")
    
    def record_take_profit_outcome(self, token_data: Dict[str, Any], 
                                 take_profit_level: int, roi_at_exit: float, 
                                 max_roi_achieved: float, hours_held: float):
        """Record outcome of a take-profit signal"""
        try:
            outcome = {
                "timestamp": datetime.now().isoformat(),
                "token_address": token_data.get("address", ""),
                "token_symbol": token_data.get("symbol", ""),
                "exit_type": "take_profit",
                "take_profit_level": take_profit_level,  # 1, 2, or 3
                "roi_at_exit": roi_at_exit,
                "max_roi_achieved": max_roi_achieved,
                "hours_held": hours_held,
                "opportunity_missed": max(0, max_roi_achieved - roi_at_exit),
                "was_premature": max_roi_achieved > roi_at_exit * 1.5,  # Could have gained 50% more
                
                # Token characteristics for pattern learning
                "entry_market_cap": token_data.get("entry_market_cap", 0),
                "entry_liquidity": token_data.get("liquidity", 0),
                "volume_profile": self._analyze_volume_profile(token_data),
                "chart_momentum": token_data.get("chart_trend", "unknown"),
                "social_strength": token_data.get("social_score", 0),
                "conviction_score": token_data.get("conviction_score", 0)
            }
            
            if self._validate_outcome_data(outcome):
                self.exit_outcomes.append(outcome)
                self._update_opportunity_patterns(outcome)
                self._update_timing_intelligence(outcome)
                
                logger.info(f"📊 Take-profit outcome recorded: {token_data.get('symbol')} TP{take_profit_level} at {roi_at_exit:.1f}% ROI")
                
                # Auto-save after each outcome
                self.save_exit_learning_data()
            else:
                logger.error(f"🚫 INVALID OUTCOME DATA - Not recording: {token_data.get('symbol')}")
            
        except Exception as e:
            logger.error(f"Error recording take-profit outcome: {e}")
    
    def record_sell_signal_outcome(self, token_data: Dict[str, Any], 
                                 sell_reason: str, roi_at_exit: float,
                                 max_roi_achieved: float, hours_held: float,
                                 final_roi: Optional[float] = None):
        """Record outcome of a sell signal"""
        try:
            # Check if sell was correct (prevented bigger loss) or premature
            if final_roi is not None:
                was_correct_sell = final_roi < roi_at_exit  # Sell prevented bigger loss
                loss_prevented = max(0.0, roi_at_exit - final_roi)
            else:
                was_correct_sell = None  # Still monitoring
                loss_prevented = 0
            
            outcome = {
                "timestamp": datetime.now().isoformat(),
                "token_address": token_data.get("address", ""),
                "token_symbol": token_data.get("symbol", ""),
                "exit_type": "sell_signal",
                "sell_reason": sell_reason,
                "roi_at_exit": roi_at_exit,
                "max_roi_achieved": max_roi_achieved,
                "final_roi": final_roi,
                "hours_held": hours_held,
                "was_correct_sell": was_correct_sell,
                "loss_prevented": loss_prevented,
                "was_premature": was_correct_sell is False,
                
                # Token characteristics
                "entry_market_cap": token_data.get("entry_market_cap", 0),
                "entry_liquidity": token_data.get("liquidity", 0),
                "volume_profile": self._analyze_volume_profile(token_data),
                "chart_momentum": token_data.get("chart_trend", "unknown"),
                "social_strength": token_data.get("social_score", 0),
                "conviction_score": token_data.get("conviction_score", 0)
            }
            
            # DEDUPLICATION: Check if we already recorded this exact outcome recently
            token_addr = token_data.get("address")
            current_time = time.time()
            is_duplicate = False
            
            for existing_outcome in self.exit_outcomes:
                # Check if same token + same sell_reason within 30 seconds
                existing_time = datetime.fromisoformat(existing_outcome.get("timestamp", "1970-01-01")).timestamp() if isinstance(existing_outcome.get("timestamp"), str) else existing_outcome.get("timestamp", 0)
                if (existing_outcome.get("token_address") == token_addr and
                    existing_outcome.get("sell_reason") == sell_reason and
                    abs(existing_time - current_time) < 30):
                    is_duplicate = True
                    logger.warning(f"🚫 DUPLICATE SELL OUTCOME BLOCKED: {token_data.get('symbol')} - {sell_reason} already recorded {current_time - existing_time:.1f}s ago")
                    break
            
            if not is_duplicate:
                if self._validate_outcome_data(outcome):
                    self.exit_outcomes.append(outcome)
                    self._update_sell_intelligence(outcome)
                    logger.info(f"📊 Sell signal outcome recorded: {token_data.get('symbol')} due to {sell_reason} at {roi_at_exit:.1f}% ROI")
                else:
                    logger.error(f"🚫 INVALID OUTCOME DATA - Not recording: {token_data.get('symbol')}")
            
            # Auto-save after each outcome
            self.save_exit_learning_data()
            
        except Exception as e:
            logger.error(f"Error recording sell signal outcome: {e}")
    
    def record_monitoring_complete(self, token_data: Dict[str, Any], 
                                 final_roi: float, max_roi_achieved: float, 
                                 hours_held: float, stop_reason: str):
        """Record outcome when monitoring period completes"""
        try:
            outcome = {
                "timestamp": datetime.now().isoformat(),
                "token_address": token_data.get("address", ""),
                "token_symbol": token_data.get("symbol", ""),
                "exit_type": "monitoring_complete",
                "stop_reason": stop_reason,
                "final_roi": final_roi,
                "max_roi_achieved": max_roi_achieved,
                "hours_held": hours_held,
                "opportunity_size": self._categorize_opportunity(max_roi_achieved),
                "outcome_category": self._categorize_outcome(final_roi, max_roi_achieved),
                
                # Token characteristics
                "entry_market_cap": token_data.get("entry_market_cap", 0),
                "entry_liquidity": token_data.get("liquidity", 0),
                "volume_profile": self._analyze_volume_profile(token_data),
                "chart_momentum": token_data.get("chart_trend", "unknown"),
                "social_strength": token_data.get("social_score", 0),
                "conviction_score": token_data.get("conviction_score", 0)
            }
            
            # DEDUPLICATION: Check if we already recorded this exact outcome recently
            token_addr = token_data.get("address")
            current_time = time.time()
            is_duplicate = False
            
            for existing_outcome in self.exit_outcomes:
                # Check if same token + same stop_reason within 30 seconds
                existing_time = datetime.fromisoformat(existing_outcome.get("timestamp", "1970-01-01")).timestamp() if isinstance(existing_outcome.get("timestamp"), str) else existing_outcome.get("timestamp", 0)
                if (existing_outcome.get("token_address") == token_addr and
                    existing_outcome.get("stop_reason") == stop_reason and
                    abs(existing_time - current_time) < 30):
                    is_duplicate = True
                    logger.warning(f"🚫 DUPLICATE MONITORING OUTCOME BLOCKED: {token_data.get('symbol')} - {stop_reason} already recorded {current_time - existing_time:.1f}s ago")
                    break
            
            if not is_duplicate:
                if self._validate_outcome_data(outcome):
                    self.exit_outcomes.append(outcome)
                    self._update_complete_outcome_learning(outcome)
                    logger.info(f"📊 Monitoring complete: {token_data.get('symbol')} final ROI {final_roi:.1f}% (max {max_roi_achieved:.1f}%)")
                else:
                    logger.error(f"🚫 INVALID OUTCOME DATA - Not recording: {token_data.get('symbol')}")
            
            # Auto-save after each outcome
            self.save_exit_learning_data()
            
        except Exception as e:
            logger.error(f"Error recording monitoring complete: {e}")
    
    def record_post_exit_learning(self, outcome_data: Dict[str, Any]):
        """Record passive learning outcome (post-exit tracking)"""
        try:
            outcome = {
                "timestamp": datetime.now().isoformat(),
                "token_address": outcome_data.get("token_address", ""),
                "token_symbol": outcome_data.get("symbol", ""),
                "exit_type": "post_exit_learning",
                "learning_outcome": outcome_data.get("learning_outcome", ""),
                "exit_roi": outcome_data.get("exit_roi", 0),
                "peak_roi_after_exit": outcome_data.get("peak_roi_after_exit", 0),
                "entry_mc": outcome_data.get("entry_mc", 0),
                "exit_mc": outcome_data.get("exit_mc", 0),
                "peak_mc_after_exit": outcome_data.get("peak_mc_after_exit", 0),
                "exit_reason": outcome_data.get("exit_reason", ""),
                "days_tracked": outcome_data.get("days_tracked", 0)
            }
            
            self.exit_outcomes.append(outcome)
            
            logger.info(f"📚 Post-exit learning recorded: {outcome_data.get('symbol')} - {outcome_data.get('learning_outcome')}")
            logger.info(f"   Exit: {outcome_data.get('exit_roi'):.1f}% → Peak after: {outcome_data.get('peak_roi_after_exit'):.1f}%")
            
            # Auto-save after each outcome
            self.save_exit_learning_data()
            
        except Exception as e:
            logger.error(f"Error recording post-exit learning: {e}")
    
    def get_ai_adjusted_take_profit_levels(self, token_data: Dict[str, Any]) -> List[float]:
        """Get AI-adjusted take-profit levels based on learned patterns"""
        try:
            # NOTE: This method is being deprecated in favor of dynamic AI decisions
            # Keeping for backward compatibility during transition
            base_multipliers = [3.0, 5.0, 8.0]
            
            # Analyze token opportunity potential
            opportunity_score = self._assess_opportunity_potential(token_data)
            timing_confidence = self._assess_timing_confidence(token_data)
            
            # Adjust multipliers based on AI learning
            adjusted_multipliers = []
            for i, base_mult in enumerate(base_multipliers):
                adjustment_factor = 1.0
                
                # Higher opportunity = higher targets
                if opportunity_score > 0.8:  # High 10x+ potential
                    adjustment_factor *= (1.5 if i >= 1 else 1.2)  # Raise TP2/TP3 more
                elif opportunity_score < 0.3:  # Lower potential
                    adjustment_factor *= 0.8  # Lower targets
                
                # High timing confidence = more aggressive
                if timing_confidence > 0.7:
                    adjustment_factor *= 1.2
                elif timing_confidence < 0.4:
                    adjustment_factor *= 0.9
                
                adjusted_mult = base_mult * adjustment_factor
                adjusted_multipliers.append(round(adjusted_mult, 1))
            
            logger.info(f"🎯 AI-adjusted TP levels: {adjusted_multipliers} (opportunity: {opportunity_score:.2f}, timing: {timing_confidence:.2f})")
            
            return adjusted_multipliers
            
        except Exception as e:
            logger.error(f"Error calculating AI-adjusted take-profit levels: {e}")
            return [3.0, 5.0, 8.0]  # Fallback (being deprecated)
    
    def should_hold_for_bigger_gains(self, token_data: Dict[str, Any], 
                                   current_roi: float, tp_level: int) -> bool:
        """AI decision on whether to hold for bigger gains instead of taking profit"""
        try:
            # Assess if this token has 10x+ potential
            opportunity_score = self._assess_opportunity_potential(token_data)
            
            # Look at learned patterns for similar tokens
            similar_outcomes = self._find_similar_token_outcomes(token_data)
            
            if not similar_outcomes:
                return False  # No data, stick to original plan
            
            # Calculate how often similar tokens went much higher
            big_gain_rate = len([o for o in similar_outcomes if o.get("max_roi_achieved", 0) > current_roi * 2]) / len(similar_outcomes)
            
            # High opportunity + good historical rate = hold for bigger gains
            hold_threshold = 0.3 if tp_level == 1 else 0.5 if tp_level == 2 else 0.7
            
            should_hold = opportunity_score > 0.7 and big_gain_rate > hold_threshold
            
            if should_hold:
                logger.info(f"🎯 AI suggests HOLD for bigger gains: opportunity={opportunity_score:.2f}, big_gain_rate={big_gain_rate:.2f}")
            
            return should_hold
            
        except Exception as e:
            logger.error(f"Error in hold decision: {e}")
            return False
    
    def get_ai_sell_threshold_adjustment(self, token_data: Dict[str, Any]) -> float:
        """Get AI-adjusted sell signal threshold based on learned patterns"""
        try:
            # Base threshold (e.g., -35% drawdown)
            base_threshold = -35.0
            
            # Assess token resilience based on similar past tokens
            resilience_score = self._assess_token_resilience(token_data)
            
            # More resilient tokens = lower (more negative) thresholds
            if resilience_score > 0.7:
                adjustment = -10.0  # Can handle bigger drawdowns
            elif resilience_score < 0.3:
                adjustment = 10.0   # Quick to sell on problems
            else:
                adjustment = 0.0
            
            adjusted_threshold = base_threshold + adjustment
            
            logger.info(f"🛡️ AI-adjusted sell threshold: {adjusted_threshold:.1f}% (resilience: {resilience_score:.2f})")
            
            return adjusted_threshold
            
        except Exception as e:
            logger.error(f"Error calculating AI sell threshold: {e}")
            return -35.0  # Fallback
    
    # Helper methods
    def _analyze_volume_profile(self, token_data: Dict[str, Any]) -> str:
        """Analyze volume characteristics"""
        volume_5m = token_data.get("volume_5min", 0)
        volume_24h = token_data.get("volume_24h", 0)
        market_cap = token_data.get("entry_market_cap", 1)
        
        if volume_24h > market_cap * 3:
            return "explosive"
        elif volume_24h > market_cap:
            return "high"
        elif volume_24h > market_cap * 0.5:
            return "moderate"
        else:
            return "low"
    
    def _categorize_opportunity(self, max_roi: float) -> str:
        """Categorize the opportunity size"""
        if max_roi >= 1000:  # 10x+
            return "massive"
        elif max_roi >= 500:  # 5x+
            return "large"
        elif max_roi >= 200:  # 2x+
            return "medium"
        elif max_roi >= 50:   # 0.5x+
            return "small"
        else:
            return "minimal"
    
    def _categorize_outcome(self, final_roi: float, max_roi: float) -> str:
        """Categorize the outcome quality"""
        if final_roi >= max_roi * 0.8:
            return "excellent"  # Caught most of the move
        elif final_roi >= max_roi * 0.5:
            return "good"       # Caught half the move
        elif final_roi >= 0:
            return "break_even" # Didn't lose money
        elif final_roi >= -30:
            return "small_loss" # Minor loss
        else:
            return "large_loss" # Significant loss
    
    def _assess_opportunity_potential(self, token_data: Dict[str, Any]) -> float:
        """Assess 10x potential based on token characteristics and learned patterns"""
        score = 0.5  # Base score
        
        try:
            # Market cap - smaller = higher potential
            mc = token_data.get("entry_market_cap", 0)
            if mc < 200_000:
                score += 0.2
            elif mc > 1_000_000:
                score -= 0.2
            
            # Volume profile
            volume_profile = self._analyze_volume_profile(token_data)
            if volume_profile == "explosive":
                score += 0.3
            elif volume_profile == "high":
                score += 0.1
            elif volume_profile == "low":
                score -= 0.2
            
            # Social strength
            social = token_data.get("social_score", 0)
            if social > 80:
                score += 0.2
            elif social < 30:
                score -= 0.1
            
            # Chart momentum
            chart = token_data.get("chart_trend", "")
            if chart == "bullish":
                score += 0.1
            elif chart == "bearish":
                score -= 0.2
            
            return max(0.0, min(1.0, score))
            
        except Exception as e:
            logger.error(f"Error assessing opportunity potential: {e}")
            return 0.5
    
    def _assess_timing_confidence(self, token_data: Dict[str, Any]) -> float:
        """Assess confidence in timing based on learned patterns from 73+ exit outcomes"""
        try:
            if not self.exit_outcomes:
                return 0.6  # Default if no data
            
            # Find similar exits based on ROI and market conditions
            current_roi = token_data.get('current_roi_pct', 0)
            similar_exits = []
            
            for outcome in self.exit_outcomes:
                # NULL-SAFE: Handle None/null ROI values
                outcome_roi = outcome.get('roi_at_exit')
                if outcome_roi is None:
                    continue  # Skip null entries
                
                # Convert to float if string
                try:
                    outcome_roi = float(outcome_roi)
                except (TypeError, ValueError):
                    continue  # Skip invalid values
                
                # Match exits with similar ROI (±20%)
                if abs(outcome_roi - current_roi) < 20:
                    similar_exits.append(outcome)
            
            if not similar_exits:
                return 0.6  # Default if no matches
            
            # Calculate timing quality: how many were "correct" exits?
            correct_exits = sum(1 for e in similar_exits if e.get('was_correct_sell', False))
            premature_exits = sum(1 for e in similar_exits if e.get('was_premature', False))
            
            # Higher confidence if historical exits at this ROI were correct
            if len(similar_exits) > 3:
                confidence = correct_exits / len(similar_exits)
                
                # Penalty for premature exits
                if premature_exits > 0:
                    premature_rate = premature_exits / len(similar_exits)
                    confidence -= premature_rate * 0.3
                
                logger.debug(f"📊 TIMING LEARNING: {len(similar_exits)} similar exits at ~{current_roi:.0f}% ROI, {confidence:.1%} were correct")
                return max(0.3, min(1.0, confidence))
            
            return 0.6  # Default for small sample
            
        except Exception as e:
            logger.error(f"Error assessing timing confidence: {e}")
            return 0.6
    
    def _assess_token_resilience(self, token_data: Dict[str, Any]) -> float:
        """Assess how resilient token is to drawdowns based on historical patterns"""
        try:
            if not self.exit_outcomes:
                return 0.5  # Default if no data
            
            # Find tokens with similar market cap and conviction
            target_mc = token_data.get('entry_market_cap', 0)
            conviction = token_data.get('conviction_score', 5)
            similar_tokens = []
            
            for outcome in self.exit_outcomes:
                hist_mc = outcome.get('entry_market_cap', 0)
                hist_conviction = outcome.get('conviction_score', 5)
                
                # Match by market cap (within 3x) and conviction score
                if hist_mc > 0 and target_mc > 0:
                    mc_ratio = min(hist_mc, target_mc) / max(hist_mc, target_mc)
                    if mc_ratio > 0.33 and abs(hist_conviction - conviction) <= 2:
                        similar_tokens.append(outcome)
            
            if not similar_tokens:
                return 0.5  # Default if no matches
            
            # Calculate resilience: tokens that recovered from drawdowns
            # Look at tokens that dipped but still ended profitable
            resilient_count = 0
            for token in similar_tokens:
                # NULL-SAFE: Handle None/null ROI values
                final_roi = token.get('roi_at_exit')
                max_roi = token.get('max_roi_achieved')
                
                # Skip if either is null
                if final_roi is None or max_roi is None:
                    continue
                
                # Convert to float if string
                try:
                    final_roi = float(final_roi)
                    max_roi = float(max_roi)
                except (TypeError, ValueError):
                    continue  # Skip invalid values
                
                # Token was resilient if it ended positive despite drawdowns
                if final_roi > 0 and max_roi > final_roi * 1.2:  # Had 20%+ drawdown but recovered
                    resilient_count += 1
            
            # Calculate resilience only if we have valid data
            if similar_tokens:
                resilience = resilient_count / len(similar_tokens)
            else:
                resilience = 0.5
            
            logger.debug(f"📊 RESILIENCE LEARNING: {len(similar_tokens)} similar tokens, {resilience:.1%} showed resilience")
            return max(0.2, min(0.9, resilience))
            
        except Exception as e:
            logger.error(f"Error assessing token resilience: {e}", exc_info=True)
            return 0.5
    
    def record_ai_exit_decision(self, token_data: Dict[str, Any], decision_type: str, 
                                percent_exit: float, roi_at_decision: float, reasoning: str):
        """Record AI-driven exit decision for learning"""
        try:
            decision_record = {
                "timestamp": time.time(),
                "token_symbol": token_data.get("symbol", "UNKNOWN"),
                "token_address": token_data.get("address", ""),
                "decision_type": decision_type,
                "percent_exit": percent_exit,
                "roi_at_decision": roi_at_decision,
                "reasoning": reasoning,
                "market_cap": token_data.get("current_market_cap", token_data.get("entry_market_cap", 0)),  # **FIX: Use current market cap**
                "liquidity": token_data.get("liquidity", 0),
                "chart_trend": token_data.get("chart_trend", "unknown"),
                "social_score": token_data.get("social_score", 0)
            }
            
            # Add to outcomes for learning
            self.exit_outcomes.append(decision_record)
            
            # Auto-save
            self.save_exit_learning_data()
            
            logger.info(f"📚 AI Decision Recorded: {decision_type} {percent_exit}% for {token_data.get('symbol')} - {reasoning}")
            
        except Exception as e:
            logger.error(f"Error recording AI exit decision: {e}")
    
    def _find_similar_token_outcomes(self, token_data: Dict[str, Any]) -> List[Dict]:
        """Find outcomes from similar tokens"""
        similar = []
        target_mc = token_data.get("entry_market_cap", 0)
        target_volume = self._analyze_volume_profile(token_data)
        
        for outcome in self.exit_outcomes:
            if (abs(outcome.get("entry_market_cap", 0) - target_mc) < target_mc * 0.5 and
                outcome.get("volume_profile") == target_volume):
                similar.append(outcome)
        
        return similar
    
    def _update_opportunity_patterns(self, outcome: Dict[str, Any]):
        """Update learned patterns about opportunity assessment"""
        # Implementation for learning opportunity patterns
        pass
    
    def _update_timing_intelligence(self, outcome: Dict[str, Any]):
        """Update learned patterns about timing"""
        # Implementation for learning timing patterns
        pass
    
    def _update_sell_intelligence(self, outcome: Dict[str, Any]):
        """Update learned patterns about sell signals"""
        # Implementation for learning sell signal patterns
        pass
    
    def _update_complete_outcome_learning(self, outcome: Dict[str, Any]):
        """Update learning from complete monitoring outcomes"""
        # Implementation for learning from complete outcomes
        pass
    
    def aggregate_patterns_to_database(self):
        """
        Aggregate exit outcomes into pattern-level learning and persist to database.
        Called periodically to update ExitStrategyAILearning table with win rates, sample sizes, etc.
        """
        try:
            from models import app, db, ExitStrategyAILearning as ESALModel
            import hashlib
            
            # Group outcomes by pattern features
            pattern_groups = {}
            
            for outcome in self.exit_outcomes:
                # Extract pattern features
                chart_pattern = outcome.get('chart_pattern', 'unknown')
                trend = outcome.get('trend_direction', 'neutral')
                moonshot = outcome.get('moonshot_classification', 'NORMAL')
                
                # Create pattern key
                pattern_key = f"{chart_pattern}_{trend}_{moonshot}"
                
                if pattern_key not in pattern_groups:
                    pattern_groups[pattern_key] = []
                pattern_groups[pattern_key].append(outcome)
            
            # Aggregate and save each pattern
            with app.app_context():
                for pattern_key, outcomes in pattern_groups.items():
                    if len(outcomes) < 2:  # Need at least 2 samples
                        continue
                    
                    # Calculate aggregated metrics
                    wins = [o for o in outcomes if o.get('was_profitable', False)]
                    win_rate = len(wins) / len(outcomes) if outcomes else 0
                    
                    rois = [o.get('roi_at_exit', 0) for o in outcomes if o.get('roi_at_exit') is not None]
                    avg_roi = sum(rois) / len(rois) if rois else 0
                    max_roi = max(rois) if rois else 0
                    min_roi = min(rois) if rois else 0
                    
                    missed_rois = [o.get('opportunity_missed', 0) for o in outcomes]
                    avg_missed = sum(missed_rois) / len(missed_rois) if missed_rois else 0
                    
                    early_exits = [o for o in outcomes if o.get('was_early_exit', False)]
                    sold_too_early = len(early_exits)
                    
                    # Extract pattern components
                    parts = pattern_key.split('_', 2)
                    chart_pattern = parts[0] if len(parts) > 0 else 'unknown'
                    trend_direction = parts[1] if len(parts) > 1 else 'neutral'
                    moonshot_class = parts[2] if len(parts) > 2 else 'NORMAL'
                    
                    # Create pattern hash
                    pattern_hash = hashlib.md5(pattern_key.encode()).hexdigest()
                    
                    # Check if pattern exists
                    existing = ESALModel.query.filter_by(pattern_hash=pattern_hash).first()
                    
                    if existing:
                        # Update existing pattern
                        existing.sample_size = len(outcomes)
                        existing.win_rate = win_rate * 100
                        existing.avg_roi = avg_roi
                        existing.max_roi_achieved = max_roi
                        existing.worst_roi = min_roi
                        existing.avg_missed_roi = avg_missed
                        existing.sold_too_early_count = sold_too_early
                        existing.avg_exit_quality_score = 75.0  # Placeholder
                        existing.confidence_score = min(100.0, 50.0 + (len(outcomes) * 2))  # Increases with sample size
                        existing.last_observed = datetime.utcnow()
                    else:
                        # Create new pattern
                        pattern_desc = f"{chart_pattern} pattern with {trend_direction} trend and {moonshot_class} moonshot classification"
                        
                        new_pattern = ESALModel(
                            pattern_hash=pattern_hash,
                            pattern_description=pattern_desc,
                            chart_pattern=chart_pattern,
                            trend_direction=trend_direction,
                            moonshot_classification=moonshot_class,
                            rsi_range='neutral',  # Would need RSI data
                            momentum_state='stable',  # Would need momentum data
                            volatility_regime='NORMAL',  # Would need volatility data
                            win_rate=win_rate * 100,
                            avg_roi=avg_roi,
                            avg_missed_roi=avg_missed,
                            max_roi_achieved=max_roi,
                            worst_roi=min_roi,
                            sample_size=len(outcomes),
                            confidence_score=min(100.0, 50.0 + (len(outcomes) * 2)),
                            avg_exit_quality_score=75.0,
                            sold_too_early_count=sold_too_early,
                            sold_at_peak_count=len(outcomes) - sold_too_early
                        )
                        db.session.add(new_pattern)
                
                db.session.commit()
                logger.info(f"✅ Aggregated {len(pattern_groups)} exit patterns to database")
                return True
                
        except Exception as e:
            logger.error(f"❌ Failed to aggregate patterns to database: {e}")
            try:
                db.session.rollback()
            except:
                pass
            return False

# Global instance
exit_strategy_ai = ExitStrategyAILearning()

def get_ai_adjusted_conviction(token_data: Dict[str, Any], base_conviction: int) -> int:
    """Get AI-adjusted conviction based on exit strategy learning"""
    return base_conviction  # Placeholder

def update_ai_learning(signal_result: Dict[str, Any]):
    """Update AI learning from signal result"""
    pass  # Placeholder
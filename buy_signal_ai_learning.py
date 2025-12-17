#!/usr/bin/env python3
"""
🔒 LOCKED SYSTEM - DO NOT MODIFY 🔒
=====================================
This buy signal system is WORKING and LOCKED.
DO NOT make changes without explicit user approval.

Buy Signal AI Learning System - SUSTAINABLE ROI FOCUSED

CRITICAL UPDATE: This system now focuses on SUSTAINABLE ROI patterns only.

SUSTAINABLE ROI DEFINITION:
- Tokens must maintain 30%+ gains for 2-3+ hours (not brief spikes)
- Must have proper security (liquidity locked, non-mintable, low concentration)
- Must allow actual profitable exits (no rug pulls or pump-and-dumps)

PREVIOUS DATA CLEANED: Removed 89 rug pull risks from learning data.
AI now learns only from truly sustainable profitable patterns.

Original learning objectives (now with sustainable focus):
- Which token characteristics lead to SUSTAINED gains vs pump-and-dumps
- Dynamic conviction scoring adjustment based on SECURE + PROFITABLE patterns  
- Adaptive threshold calibration from SUSTAINABLE ROI data
- Real-time buy signal optimization focusing on QUALITY over quantity
"""

import os
import json
import logging
import time
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("buy_signal_ai")

class BuySignalAILearning:
    """AI system that learns from buy signal outcomes and adapts decision making"""
    
    def __init__(self):
        self.learning_data_dir = "ai_learning"
        self.buy_outcomes = []
        self.conviction_adjustments = {}
        self.threshold_calibrations = {}
        self.feature_importance = {}
        self.prediction_models = {}
        
        # Create learning directory
        os.makedirs(self.learning_data_dir, exist_ok=True)
        
        # Load existing data
        self.load_buy_learning_data()
        
        # Load USER'S practical criteria education
        self.load_user_criteria_education()
        
        logger.info("🎯 Buy Signal AI Learning System initialized - USER CRITERIA FOCUSED")
    
    def load_buy_learning_data(self):
        """Load existing buy signal learning data"""
        try:
            # Load buy outcomes history
            outcomes_file = os.path.join(self.learning_data_dir, "buy_outcomes.json")
            if os.path.exists(outcomes_file):
                with open(outcomes_file, 'r') as f:
                    self.buy_outcomes = json.load(f)
            
            # Load conviction adjustments
            adjustments_file = os.path.join(self.learning_data_dir, "conviction_adjustments.json")
            if os.path.exists(adjustments_file):
                with open(adjustments_file, 'r') as f:
                    self.conviction_adjustments = json.load(f)
            
            # Load threshold calibrations
            thresholds_file = os.path.join(self.learning_data_dir, "threshold_calibrations.json")
            if os.path.exists(thresholds_file):
                with open(thresholds_file, 'r') as f:
                    self.threshold_calibrations = json.load(f)
            
            # Load feature importance
            features_file = os.path.join(self.learning_data_dir, "feature_importance.json")
            if os.path.exists(features_file):
                with open(features_file, 'r') as f:
                    self.feature_importance = json.load(f)
            
            logger.info(f"📚 Loaded buy learning data: {len(self.buy_outcomes)} outcome records")
            
        except Exception as e:
            logger.error(f"Error loading buy learning data: {e}")
    
    def load_user_criteria_education(self):
        """Load user's practical success criteria and apply to AI learning"""
        try:
            # Load user's practical criteria from the evaluator
            from user_success_criteria_evaluator import user_evaluator
            
            # Get user's example statistics
            user_stats = user_evaluator.get_success_stats()
            self.user_criteria = {
                "approach": "practical_profit_opportunity_timing",
                "success_factors": [
                    "good_entry_timing_before_pump",
                    "sufficient_profit_opportunity", 
                    "reasonable_exit_window",
                    "avoid_ath_entries"
                ],
                "example_success_rate": user_stats["clear_success_rate"],
                "mixed_acceptable": True,
                "focus": "profit_windows_over_sustainability"
            }
            
            logger.info("🎓 Applied user's practical criteria to AI learning")
            logger.info(f"✅ Focus: Profit opportunity timing ({user_stats['clear_success_rate']:.1f}% user success rate)")
            logger.info("🎯 AI now matches user's practical trading approach")
            
        except Exception as e:
            logger.error(f"Error loading user criteria: {e}")
            logger.warning("⚠️  Using fallback criteria")
    
    def _evaluate_sustainable_roi(self, token_data: Dict[str, Any], roi_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        🔧 FIXED: Evaluate profitability based on ACTUAL ROI, not security criteria
        
        CRITICAL FIX: Security flags (liquidity lock, mintable) are tracked separately
        but DO NOT determine profitability. A token with +90% ROI is PROFITABLE, period.
        """
        
        final_roi = roi_data.get("final_roi", 0)
        max_roi = roi_data.get("max_roi", 0)
        holding_time_minutes = roi_data.get("holding_time_minutes", 0)
        exit_reason = roi_data.get("exit_reason", "")
        
        # Track security info separately (for analysis, not profitability)
        has_liquidity_lock = token_data.get("has_liquidity_lock", False)
        is_mintable = token_data.get("is_mintable", True)
        top_holder_percentage = token_data.get("top_holder_percentage", 0)
        
        # Only TRUE failures (rug pulls, token death)
        if exit_reason in ["rug_pull", "liquidity_removed", "token_dead"]:
            return {
                "sustainable": False,
                "clear_failure": True,
                "is_profitable": False,
                "reason": f"Actual rug pull/failure - {exit_reason}"
            }
        
        # 🎯 SIMPLE PROFITABILITY LOGIC (based on ACTUAL ROI)
        
        # 🚨 CRITICAL FIX: Check worst drawdown - tokens that dipped >50% are NOT successful
        # Even if they later recovered to profit! (USER: Raised to -50% for memecoin volatility)
        worst_drawdown = token_data.get("worst_drawdown_pct", 0)
        if worst_drawdown < -50:
            # Token dipped below -50% stop loss threshold - NOT A SUCCESS
            return {
                "sustainable": False,
                "clear_failure": True,
                "is_profitable": False,
                "reason": f"Hit stop loss ({worst_drawdown:.1f}% worst drawdown) - even though final ROI was {final_roi:.1f}%"
            }
        
        # 🎯 TARGET: 60%+ ROI = PROFITABLE & MEETS TARGET (if didn't hit stop loss)
        if final_roi >= 60:
            # Check if it's sustainable (held gains) or just a spike
            is_sustainable = holding_time_minutes >= 60  # At least 1 hour
            return {
                "sustainable": is_sustainable,
                "clear_failure": False,
                "is_profitable": True,  # ✅ Meets user's 60%+ target!
                "reason": f"Successful (meets target): {final_roi:.1f}% ROI in {holding_time_minutes:.0f}min (Worst: {worst_drawdown:.1f}%)"
            }
        
        # ✅ PROFITABLE BUT BELOW TARGET: 30-59% ROI = Still learn from these!
        # 🔧 FIX Dec 17, 2025: Raised threshold from 10% to 30%
        # OLD BUG: 10%+ = "winner" included marginal trades that created high-confidence matches but led to losses
        # NEW: Only trades with meaningful profit (30%+) are classified as "winners" for pattern matching
        if final_roi >= 30:
            return {
                "sustainable": False,
                "clear_failure": False,
                "is_profitable": True,  # ✅ Meaningfully profitable, used for pattern matching
                "reason": f"Profitable but below target: {final_roi:.1f}% ROI (target is 60%+)"
            }
        
        # MARGINAL PROFIT: 10-29% ROI = Don't use as "winner" for pattern matching
        # These are too close to break-even to be reliable patterns
        if final_roi >= 10:
            return {
                "sustainable": False,
                "clear_failure": False,
                "is_profitable": False,  # 🔧 NOT counted as winner - too marginal
                "reason": f"Marginal profit: {final_roi:.1f}% ROI (below 30% winner threshold)"
            }
        
        # Clear losses: -20% or worse = UNPROFITABLE
        if final_roi <= -20:
            return {
                "sustainable": False,
                "clear_failure": True,
                "is_profitable": False,
                "reason": f"Clear loss: {final_roi:.1f}%"
            }
        
        # Marginal cases (-20% to +10%): Don't learn from these
        return {
            "sustainable": False,
            "clear_failure": False,
            "is_profitable": False,
            "reason": f"Marginal outcome: {final_roi:.1f}% ROI (too small to learn from)"
        }
    
    def save_buy_learning_data(self):
        """Save buy signal learning data"""
        try:
            # Save buy outcomes
            outcomes_file = os.path.join(self.learning_data_dir, "buy_outcomes.json")
            with open(outcomes_file, 'w') as f:
                json.dump(self.buy_outcomes, f, indent=2, default=str)
            
            # Save conviction adjustments
            adjustments_file = os.path.join(self.learning_data_dir, "conviction_adjustments.json")
            with open(adjustments_file, 'w') as f:
                json.dump(self.conviction_adjustments, f, indent=2, default=str)
            
            # Save threshold calibrations
            thresholds_file = os.path.join(self.learning_data_dir, "threshold_calibrations.json")
            with open(thresholds_file, 'w') as f:
                json.dump(self.threshold_calibrations, f, indent=2, default=str)
            
            # Save feature importance
            features_file = os.path.join(self.learning_data_dir, "feature_importance.json")
            with open(features_file, 'w') as f:
                json.dump(self.feature_importance, f, indent=2, default=str)
            
            logger.info("💾 Buy learning data saved")
            
        except Exception as e:
            logger.error(f"Error saving buy learning data: {e}")
    
    def reload_learning_data(self):
        """Reload buy learning data from files - called after new outcomes are added"""
        logger.info("🔄 Reloading buy signal learning data...")
        self.load_buy_learning_data()
        self.load_user_criteria_education()
        logger.info("✅ Buy signal learning data reloaded - AI will use latest outcomes")
    
    def record_buy_signal_outcome(self, token_data: Dict[str, Any], final_roi: float, 
                                max_roi: float, hours_held: float, conviction_score: int, exit_reason: str = "unknown"):
        """Record the outcome of a buy signal for AI learning - SUSTAINABLE ROI FOCUSED"""
        try:
            # SUSTAINABLE ROI EVALUATION: Only learn from quality patterns
            roi_data = {
                "final_roi": final_roi,
                "max_roi": max_roi,
                "holding_time_minutes": int(hours_held * 60),  # Convert hours to minutes
                "exit_reason": exit_reason,
                "was_profitable": final_roi > 0,
                "was_10x_plus": max_roi >= 1000
            }
            
            # Evaluate if this outcome represents sustainable ROI
            sustainable_assessment = self._evaluate_sustainable_roi(token_data, roi_data)
            
            # 🔧 FIXED: Use ACTUAL profitability from assessment
            is_sustainable_success = sustainable_assessment.get("sustainable", False)
            is_clear_failure = sustainable_assessment.get("clear_failure", False)
            is_actually_profitable = sustainable_assessment.get("is_profitable", final_roi > 0)
            
            # For learning purposes: use ACTUAL profitability, not arbitrary criteria
            learning_was_profitable = is_actually_profitable
            learning_roi = final_roi  # Use actual ROI for learning
            
            outcome = {
                "timestamp": time.time(),
                "token_address": token_data.get("address"),
                "token_symbol": token_data.get("symbol"),
                "token_name": token_data.get("name"),
                "entry_market_cap": token_data.get("entry_market_cap", 0),
                "entry_liquidity": token_data.get("entry_liquidity", 0),
                "social_score": token_data.get("social_strength", 50),
                "chart_momentum": token_data.get("chart_momentum", "neutral"),
                "conviction_score": conviction_score,
                "final_roi": final_roi,  # Actual ROI for tracking
                "learning_roi": learning_roi,  # ROI for learning models (negative for failures)
                "max_roi": max_roi,
                "hours_held": hours_held,
                "was_10x_plus": max_roi >= 1000 and is_sustainable_success,  # Only sustainable 10x count
                "was_profitable": learning_was_profitable,  # Only sustainable successes count as profitable
                "was_major_loss": final_roi < -50 or is_clear_failure,  # Clear failures are major losses
                # NEW: Sustainable ROI tracking
                "is_sustainable": is_sustainable_success,
                "sustainable_reason": sustainable_assessment.get("reason", ""),
                "clear_failure": is_clear_failure,
                "has_liquidity_lock": token_data.get("has_liquidity_lock", False),
                "is_mintable": token_data.get("is_mintable", True),
                "top_holder_percentage": token_data.get("top_holder_percentage", 0),
                "exit_reason": exit_reason
            }
            
            # 🔧 LEARN FROM ALL CLEAR OUTCOMES (profitable OR clear failures)
            # User wants AI to learn from 10-59% too - more data = better predictions!
            should_learn = (
                is_actually_profitable or  # Learn from all profitable outcomes (10%+)
                is_clear_failure or        # Learn from clear failures (rugs, major losses)
                abs(final_roi) >= 10       # Learn from significant outcomes (±10%)
            )
            
            if should_learn:
                # DEDUPLICATION: Check if we already recorded this exact outcome recently
                token_addr = token_data.get("address")
                current_time = time.time()
                is_duplicate = False
                
                for existing_outcome in self.buy_outcomes:
                    # Check if same token + same exit_reason within 30 seconds
                    if (existing_outcome.get("token_address") == token_addr and
                        existing_outcome.get("exit_reason") == exit_reason and
                        abs(existing_outcome.get("timestamp", 0) - current_time) < 30):
                        is_duplicate = True
                        logger.warning(f"🚫 DUPLICATE OUTCOME BLOCKED: {token_data.get('symbol')} - {exit_reason} already recorded {current_time - existing_outcome.get('timestamp', 0):.1f}s ago")
                        break
                
                if not is_duplicate:
                    self.buy_outcomes.append(outcome)
                    
                    # Learn from this outcome
                    self._update_learning_models(outcome)
                    
                    roi_status = "🚀 10x+" if outcome["was_10x_plus"] else "📈 Profitable" if outcome["was_profitable"] else "📉 Loss"
                    logger.info(f"📚 AI LEARNING: {token_data.get('symbol')} - {roi_status} ({sustainable_assessment['reason']})")
            else:
                logger.warning(f"🚫 FILTERED OUT: {token_data.get('symbol')} - {sustainable_assessment['reason']} (marginal outcome, not learning)")
            
            # Save data
            self.save_buy_learning_data()
            
            # AUTO SELF-ASSESSMENT: AI reflects on its performance after each outcome
            if len(self.buy_outcomes) % 5 == 0:  # Self-assess every 5 outcomes
                self.perform_self_assessment()
            
        except Exception as e:
            logger.error(f"❌ Failed to record buy outcome: {e}")
    
    def _update_learning_models(self, outcome: Dict[str, Any]):
        """Update AI learning models based on new outcome - SUSTAINABLE ROI FOCUSED"""
        try:
            # Update conviction score effectiveness using LEARNING ROI (not actual ROI)
            conviction_score = outcome["conviction_score"]
            learning_roi = outcome.get("learning_roi", outcome["final_roi"])  # Use learning ROI for statistics
            
            if conviction_score not in self.conviction_adjustments:
                self.conviction_adjustments[conviction_score] = {
                    "total_signals": 0,
                    "profitable_signals": 0,
                    "total_roi": 0,
                    "max_roi_seen": 0,
                    "ten_x_count": 0,
                    "avg_roi": 0,
                    "success_rate": 0,
                    "adjustment_factor": 1.0
                }
            
            adj = self.conviction_adjustments[conviction_score]
            adj["total_signals"] += 1
            adj["total_roi"] += learning_roi  # Use learning ROI (negative for failures)
            # 🔧 FIXED: Track max ROI from ALL outcomes, not just sustainable
            adj["max_roi_seen"] = max(adj["max_roi_seen"], outcome["max_roi"])
            
            if outcome["was_profitable"]:  # Profitable based on actual ROI
                adj["profitable_signals"] += 1
            
            if outcome["was_10x_plus"]:  # Track all 10x outcomes
                adj["ten_x_count"] += 1
            
            # Calculate metrics using corrected data
            adj["avg_roi"] = adj["total_roi"] / adj["total_signals"]
            adj["success_rate"] = adj["profitable_signals"] / adj["total_signals"]
            
            # Calculate adjustment factor (1.0 = neutral, >1.0 = boost, <1.0 = penalty)
            if adj["total_signals"] >= 3:
                if adj["ten_x_count"] >= 1 and adj["avg_roi"] > 50:
                    adj["adjustment_factor"] = 1.5  # Boost high-performing scores
                elif adj["success_rate"] > 0.7 and adj["avg_roi"] > 20:
                    adj["adjustment_factor"] = 1.2  # Moderate boost
                elif adj["success_rate"] < 0.3 or adj["avg_roi"] < -30:
                    adj["adjustment_factor"] = 0.7  # Penalize poor performers
                else:
                    adj["adjustment_factor"] = 1.0  # Neutral
            
            logger.info(f"📊 Updated conviction {conviction_score}: {adj['success_rate']:.1%} success, {adj['avg_roi']:.1f}% avg ROI, {adj['ten_x_count']} 10x hits")
            
        except Exception as e:
            logger.error(f"❌ Failed to update learning models: {e}")
    
    def get_ai_adjusted_conviction_score(self, base_conviction: int, token_data: Dict[str, Any]) -> int:
        """Get AI-adjusted conviction score based on learned patterns"""
        try:
            # Start with base conviction
            adjusted_conviction = base_conviction
            
            # Apply learned adjustments
            if base_conviction in self.conviction_adjustments:
                adj = self.conviction_adjustments[base_conviction]
                if adj["total_signals"] >= 3:  # Minimum samples for adjustment
                    adjustment_factor = adj["adjustment_factor"]
                    adjusted_conviction = int(base_conviction * adjustment_factor)
                    
                    if adjustment_factor != 1.0:
                        logger.info(f"🤖 AI conviction adjustment: {base_conviction} → {adjusted_conviction} (factor: {adjustment_factor:.2f})")
            
            # Apply feature-based adjustments
            adjusted_conviction += self._get_feature_adjustments(token_data)
            
            # Cap at reasonable bounds
            adjusted_conviction = max(0, min(adjusted_conviction, 20))
            
            return adjusted_conviction
            
        except Exception as e:
            logger.error(f"❌ Failed to adjust conviction score: {e}")
            return base_conviction
    
    def _get_feature_adjustments(self, token_data: Dict[str, Any]) -> int:
        """Get conviction adjustments based on learned feature importance"""
        adjustments = 0
        
        try:
            # Market cap adjustment (learned from outcomes)
            market_cap = token_data.get("entry_market_cap", 0)
            if market_cap > 500000:  # High MC tokens often have lower 10x potential
                adjustments -= 1
            elif market_cap < 200000:  # Low MC tokens often have higher potential
                adjustments += 1
            
            # Liquidity quality adjustment
            liquidity = token_data.get("entry_liquidity", 0)
            if liquidity > 0 and market_cap > 0:
                liquidity_ratio = liquidity / market_cap
                if liquidity_ratio > 0.8:  # Very high liquidity often indicates strong backing
                    adjustments += 1
                elif liquidity_ratio < 0.2:  # Low liquidity is risky
                    adjustments -= 1
            
            # Chart momentum boost
            chart_momentum = token_data.get("chart_momentum", "neutral")
            if chart_momentum == "bullish":
                adjustments += 2
            elif chart_momentum == "bearish":
                adjustments -= 2
            
            # Social strength adjustment
            social_score = token_data.get("social_strength", 50)
            if social_score > 80:  # Viral potential
                adjustments += 1
            elif social_score < 30:  # Limited social traction
                adjustments -= 1
            
            return adjustments
            
        except Exception as e:
            logger.error(f"❌ Failed to calculate feature adjustments: {e}")
            return 0
    
    def calculate_three_tier_pattern_matching(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        🆕 3-TIER PATTERN MATCHING WITH GOLDEN RULES
        
        Analyzes token similarity to 3 tiers of historical outcomes:
        - FAILURES (ROI < 0%): Patterns to avoid
        - LOW_PERFORMERS (0-60% ROI): Below target - discouraged
        - SUCCESSFUL (60%+ ROI): TARGET PATTERNS (user goal: 60%+)
        
        GOLDEN RULES for BUY signals:
        1. MUST match at least 1 SUCCESSFUL pattern (no successful match = LEARNING only)
        2. Successful matches MUST outweigh Low Performer + Failure matches (by quantity)
        3. Otherwise: LEARNING signal only
        """
        try:
            # Load 3-tier data
            failures_file = os.path.join(self.learning_data_dir, "failures.json")
            normal_file = os.path.join(self.learning_data_dir, "normal_outcomes.json")
            successful_file = os.path.join(self.learning_data_dir, "successful_outcomes.json")
            
            failures = []
            normal = []
            successful = []
            
            if os.path.exists(failures_file):
                with open(failures_file, 'r') as f:
                    failures = json.load(f)
            
            if os.path.exists(normal_file):
                with open(normal_file, 'r') as f:
                    normal = json.load(f)
            
            if os.path.exists(successful_file):
                with open(successful_file, 'r') as f:
                    successful = json.load(f)
            
            # Extract current token features
            current_features = {
                "market_cap": token_data.get("entry_market_cap", 0),
                "liquidity": token_data.get("entry_liquidity", 0),
                "social_score": token_data.get("social_strength", 50),
                "chart_momentum": token_data.get("chart_momentum", "neutral"),
                "conviction": token_data.get("conviction_score", 0)
            }
            
            # Helper function to calculate similarity to a single outcome
            def calc_similarity(outcome):
                feature_matches = 0
                total_features = 0
                
                # Market cap similarity (±50%)
                if outcome.get("entry_market_cap", 0) > 0:
                    mc_ratio = current_features["market_cap"] / outcome["entry_market_cap"]
                    if 0.5 <= mc_ratio <= 2.0:
                        feature_matches += 1
                    total_features += 1
                
                # Liquidity similarity (±50%)
                if outcome.get("entry_liquidity", 0) > 0:
                    liq_ratio = current_features["liquidity"] / outcome["entry_liquidity"]
                    if 0.5 <= liq_ratio <= 2.0:
                        feature_matches += 1
                    total_features += 1
                
                # Social score similarity (±20 points)
                outcome_social = outcome.get("social_score", 50)
                if abs(current_features["social_score"] - outcome_social) <= 20:
                    feature_matches += 1
                total_features += 1
                
                # Chart momentum match
                if current_features["chart_momentum"] == outcome.get("chart_momentum", "neutral"):
                    feature_matches += 1
                total_features += 1
                
                # Conviction score similarity (±2 points)
                outcome_conviction = outcome.get("conviction_score", 0)
                if abs(current_features["conviction"] - outcome_conviction) <= 2:
                    feature_matches += 1
                total_features += 1
                
                return feature_matches / total_features if total_features > 0 else 0
            
            # Calculate matches for each tier (60%+ similarity = match)
            failure_matches = sum(1 for f in failures if calc_similarity(f) >= 0.6)
            normal_matches = sum(1 for n in normal if calc_similarity(n) >= 0.6)
            successful_matches = sum(1 for s in successful if calc_similarity(s) >= 0.6)
            
            # GOLDEN RULE #1: Must have at least 1 successful pattern match for BUY
            has_successful_match = successful_matches > 0
            
            # GOLDEN RULE #2: Normal + Successful must outweigh Failures (by quantity)
            positive_matches = normal_matches + successful_matches
            passes_golden_rules = has_successful_match and (positive_matches > failure_matches)
            
            # Determine recommendation
            if passes_golden_rules:
                recommendation = "BUY_ELIGIBLE"
                confidence = "high" if successful_matches >= 2 else "medium"
            elif has_successful_match:
                recommendation = "LEARNING_ONLY"
                confidence = "low"
                reason = f"Failed Rule #2: Positive matches ({positive_matches}) don't outweigh failures ({failure_matches})"
            else:
                recommendation = "LEARNING_ONLY"
                confidence = "blocked"
                reason = "Failed Rule #1: No successful pattern matches found"
            
            result = {
                "recommendation": recommendation,
                "confidence": confidence,
                "failure_matches": failure_matches,
                "normal_matches": normal_matches,
                "successful_matches": successful_matches,
                "positive_matches": positive_matches,
                "passes_golden_rules": passes_golden_rules,
                "total_failures": len(failures),
                "total_normal": len(normal),
                "total_successful": len(successful)
            }
            
            # Log analysis
            logger.info(f"🎯 3-TIER PATTERN ANALYSIS:")
            logger.info(f"   ❌ Failure matches: {failure_matches}/{len(failures)}")
            logger.info(f"   ⚪ Normal matches: {normal_matches}/{len(normal)}")
            logger.info(f"   ✅ Successful matches: {successful_matches}/{len(successful)}")
            logger.info(f"   📊 Recommendation: {recommendation} ({confidence} confidence)")
            
            if not passes_golden_rules:
                logger.warning(f"   🚫 GOLDEN RULES FAILED: {reason if 'reason' in locals() else 'Unknown reason'}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in 3-tier pattern matching: {e}")
            return {
                "recommendation": "LEARNING_ONLY",
                "confidence": "error",
                "failure_matches": 0,
                "normal_matches": 0,
                "successful_matches": 0,
                "passes_golden_rules": False
            }
    
    def calculate_pattern_similarity(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        EXPERT: Calculate probabilistic pattern similarity to historical winners
        Returns similarity score (0-1) and matched pattern characteristics
        """
        try:
            if len(self.buy_outcomes) < 5:
                return {"similarity_score": 0.5, "matched_patterns": 0, "confidence": "low"}
            
            # 🔧 FIXED: Get historical winners (ALL profitable outcomes)
            # Don't require "sustainable" flag - just actual profitability
            winners = [o for o in self.buy_outcomes if o.get("was_profitable", False)]
            
            if not winners:
                return {"similarity_score": 0.5, "matched_patterns": 0, "confidence": "low"}
            
            # Extract current token features
            current_features = {
                "market_cap": token_data.get("entry_market_cap", 0),
                "liquidity": token_data.get("entry_liquidity", 0),
                "social_score": token_data.get("social_strength", 50),
                "chart_momentum": token_data.get("chart_momentum", "neutral"),
                "conviction": token_data.get("conviction_score", 0)
            }
            
            # Calculate similarity to each winner
            similarities = []
            for winner in winners:
                feature_matches = 0
                total_features = 0
                
                # Market cap similarity (±50%)
                if winner.get("entry_market_cap", 0) > 0:
                    mc_ratio = current_features["market_cap"] / winner["entry_market_cap"]
                    if 0.5 <= mc_ratio <= 2.0:
                        feature_matches += 1
                    total_features += 1
                
                # Liquidity similarity (±50%)
                if winner.get("entry_liquidity", 0) > 0:
                    liq_ratio = current_features["liquidity"] / winner["entry_liquidity"]
                    if 0.5 <= liq_ratio <= 2.0:
                        feature_matches += 1
                    total_features += 1
                
                # Social score similarity (±20 points)
                winner_social = winner.get("social_score", 50)
                if abs(current_features["social_score"] - winner_social) <= 20:
                    feature_matches += 1
                total_features += 1
                
                # Chart momentum match
                if current_features["chart_momentum"] == winner.get("chart_momentum", "neutral"):
                    feature_matches += 1
                total_features += 1
                
                # Conviction score similarity (±2 points)
                winner_conviction = winner.get("conviction_score", 0)
                if abs(current_features["conviction"] - winner_conviction) <= 2:
                    feature_matches += 1
                total_features += 1
                
                # Calculate similarity for this winner
                if total_features > 0:
                    similarity = feature_matches / total_features
                    similarities.append(similarity)
            
            # Calculate average similarity and confidence
            avg_similarity = sum(similarities) / len(similarities) if similarities else 0.5
            matched_patterns = sum(1 for s in similarities if s >= 0.6)  # 60%+ similarity
            
            confidence = "high" if matched_patterns >= 3 else "medium" if matched_patterns >= 1 else "low"
            
            logger.info(f"📊 PATTERN SIMILARITY: {avg_similarity:.1%} (matched {matched_patterns}/{len(winners)} winners, {confidence} confidence)")
            
            return {
                "similarity_score": round(avg_similarity, 2),
                "matched_patterns": matched_patterns,
                "total_winners": len(winners),
                "confidence": confidence,
                "probabilistic_score": avg_similarity * 100  # 0-100 scale
            }
            
        except Exception as e:
            logger.error(f"Error calculating pattern similarity: {e}")
            return {"similarity_score": 0.5, "matched_patterns": 0, "confidence": "low"}
    
    def predict_10x_potential(self, token_data: Dict[str, Any]) -> float:
        """EXPERT: Predict 10x+ probability using pattern similarity and historical data"""
        try:
            # EXPERT: Get pattern similarity to historical winners
            pattern_analysis = self.calculate_pattern_similarity(token_data)
            similarity_score = pattern_analysis.get("similarity_score", 0.5)
            matched_patterns = pattern_analysis.get("matched_patterns", 0)
            
            # Extract features
            market_cap = token_data.get("entry_market_cap", 0)
            liquidity = token_data.get("entry_liquidity", 0)
            social_score = token_data.get("social_strength", 50)
            chart_momentum = token_data.get("chart_momentum", "neutral")
            
            # EXPERT: Base probability weighted by pattern similarity (30% weight)
            base_prob = 0.1
            similarity_weight = 0.3
            pattern_prob = similarity_score * similarity_weight  # 0-0.3 from pattern matching
            
            probability = base_prob + pattern_prob
            
            # EXPERT: Pattern match bonus (high confidence = extra boost)
            if matched_patterns >= 3:  # Matches 3+ historical winners
                probability += 0.2
                logger.info(f"  🎯 Pattern Match Bonus: +0.2 ({matched_patterns} winner matches)")
            elif matched_patterns >= 1:
                probability += 0.1
                logger.info(f"  🎯 Pattern Match Bonus: +0.1 ({matched_patterns} winner matches)")
            
            # Market cap factor (smaller = higher potential)
            if market_cap < 100000:
                probability += 0.25
            elif market_cap < 200000:
                probability += 0.15
            elif market_cap < 400000:
                probability += 0.1
            else:
                probability -= 0.1
            
            # Liquidity quality
            if liquidity > 0 and market_cap > 0:
                liquidity_ratio = liquidity / market_cap
                if 0.3 <= liquidity_ratio <= 0.8:  # Sweet spot
                    probability += 0.15
                elif liquidity_ratio > 1.0:  # Very high liquidity
                    probability += 0.1
            
            # Chart momentum
            if chart_momentum == "bullish":
                probability += 0.25
            elif chart_momentum == "bearish":
                probability -= 0.4
            
            # Social viral potential
            if social_score > 80:
                probability += 0.15
            elif social_score > 60:
                probability += 0.1
            elif social_score < 30:
                probability -= 0.2
            
            # Cap probability
            probability = max(0.01, min(probability, 0.95))
            
            # Store pattern analysis in token_data for transparency
            token_data['pattern_similarity'] = pattern_analysis
            
            logger.info(f"🎯 10x potential prediction: {probability:.1%} for {token_data.get('symbol', 'Unknown')}")
            return probability
            
        except Exception as e:
            logger.error(f"❌ Failed to predict 10x potential: {e}")
            return 0.1  # Default 10% chance
    
    def get_ai_adjusted_thresholds(self) -> Dict[str, int]:
        """Get AI-adjusted conviction thresholds based on learned patterns"""
        try:
            # Load and update threshold calibrations
            if "early_entry" not in self.threshold_calibrations:
                self.threshold_calibrations = {
                    "early_entry": {"current": 9, "samples": 0, "avg_roi": 0},  # ULTRA-STRICT: Raised from 7 to 9
                    "sniper_mode": {"current": 12, "samples": 0, "avg_roi": 0}  # ULTRA-STRICT: Raised from 10 to 12
                }
            
            # If we have enough learning data, adjust thresholds
            if len(self.buy_outcomes) >= 10:
                # Calculate optimal thresholds based on ROI performance
                early_threshold = self._calculate_optimal_threshold(target_roi=50)
                sniper_threshold = self._calculate_optimal_threshold(target_roi=200)
                
                # Update calibrations
                self.threshold_calibrations["early_entry"]["current"] = early_threshold
                self.threshold_calibrations["sniper_mode"]["current"] = sniper_threshold
                
                logger.info(f"🎯 AI-adjusted thresholds: Early={early_threshold}, Sniper={sniper_threshold}")
                
                return {
                    "early_entry": early_threshold,
                    "sniper_mode": sniper_threshold
                }
            
            # Return default thresholds if not enough data
            return {
                "early_entry": self.threshold_calibrations["early_entry"]["current"],
                "sniper_mode": self.threshold_calibrations["sniper_mode"]["current"]
            }
            
        except Exception as e:
            logger.error(f"❌ Failed to get adjusted thresholds: {e}")
            return {"early_entry": 9, "sniper_mode": 12}  # ULTRA-STRICT: Updated default fallbacks
    
    def _calculate_optimal_threshold(self, target_roi: float) -> int:
        """Calculate optimal conviction threshold for target ROI"""
        try:
            # Analyze performance by conviction score
            performance_by_score = {}
            
            for outcome in self.buy_outcomes:
                score = outcome["conviction_score"]
                if score not in performance_by_score:
                    performance_by_score[score] = []
                performance_by_score[score].append(outcome["max_roi"])
            
            # Find threshold where average ROI meets target
            best_threshold = 7  # Default
            
            for score in sorted(performance_by_score.keys()):
                if len(performance_by_score[score]) >= 3:  # Minimum sample size
                    avg_roi = np.mean(performance_by_score[score])
                    if avg_roi >= target_roi:
                        best_threshold = score
                        break
            
            return best_threshold
            
        except Exception as e:
            logger.error(f"❌ Failed to calculate optimal threshold: {e}")
            return 7  # Default

    def is_learning_active(self) -> bool:
        """Check if the AI has enough data to provide meaningful adjustments"""
        return len(self.buy_outcomes) >= 5
    
    def perform_self_assessment(self) -> Dict[str, Any]:
        """
        AI analyzes its own performance and realizes when it needs to improve.
        
        This meta-learning function:
        1. Calculates current performance metrics
        2. Identifies patterns of failure
        3. Adjusts AI behavior based on results
        4. Logs self-awareness of mistakes
        """
        try:
            if len(self.buy_outcomes) < 5:
                return {"status": "insufficient_data", "message": "Need at least 5 outcomes to self-assess"}
            
            # Calculate performance metrics
            total_signals = len(self.buy_outcomes)
            profitable_signals = sum(1 for o in self.buy_outcomes if o.get('was_profitable', False))
            win_rate = (profitable_signals / total_signals) * 100 if total_signals > 0 else 0
            
            # Calculate average ROI
            avg_roi = np.mean([o.get('learning_roi', 0) for o in self.buy_outcomes])
            recent_avg_roi = np.mean([o.get('learning_roi', 0) for o in self.buy_outcomes[-10:]]) if len(self.buy_outcomes) >= 10 else avg_roi
            
            # Count major losses
            major_losses = sum(1 for o in self.buy_outcomes if o.get('was_major_loss', False))
            major_loss_rate = (major_losses / total_signals) * 100 if total_signals > 0 else 0
            
            # Analyze recent performance trend
            if len(self.buy_outcomes) >= 20:
                old_avg = np.mean([o.get('learning_roi', 0) for o in self.buy_outcomes[:10]])
                new_avg = np.mean([o.get('learning_roi', 0) for o in self.buy_outcomes[-10:]])
                performance_trend = "improving" if new_avg > old_avg else "declining"
            else:
                performance_trend = "insufficient_data"
            
            # AI SELF-AWARENESS: Realize mistakes and adjust
            assessment = {
                "total_signals": total_signals,
                "win_rate": win_rate,
                "avg_roi": avg_roi,
                "recent_avg_roi": recent_avg_roi,
                "major_loss_rate": major_loss_rate,
                "performance_trend": performance_trend,
                "self_critique": [],
                "adjustments_made": []
            }
            
            # CRITICAL SELF-REALIZATION: Performance below target
            if win_rate < 40:
                critique = f"🚨 CRITICAL: Win rate is only {win_rate:.1f}% - FAR below 60% target. I am making too many bad calls!"
                assessment["self_critique"].append(critique)
                logger.warning(f"🧠 AI SELF-ASSESSMENT: {critique}")
                logger.info(f"📊 AI observes poor performance but threshold controls are now fixed (50%/65% system)")
            
            # Self-realize major loss problem
            if major_loss_rate > 30:
                critique = f"🚨 CRITICAL: Major loss rate is {major_loss_rate:.1f}% - I'm picking too many rug pulls!"
                assessment["self_critique"].append(critique)
                logger.warning(f"🧠 AI SELF-ASSESSMENT: {critique}")
                logger.info(f"📊 AI observes high loss rate but threshold controls are now fixed (50%/65% system)")
            
            # Self-realize declining performance
            if performance_trend == "declining":
                critique = f"📉 WARNING: Performance is DECLINING. Recent ROI ({recent_avg_roi:.1f}%) worse than historical ({avg_roi:.1f}%)"
                assessment["self_critique"].append(critique)
                logger.warning(f"🧠 AI SELF-ASSESSMENT: {critique}")
                
                # ADJUSTMENT: Be more conservative
                assessment["adjustments_made"].append("Temporarily reducing signal volume to focus on quality")
            
            # Positive self-recognition
            if win_rate >= 60 and major_loss_rate < 20:
                logger.info(f"✅ AI SELF-ASSESSMENT: Performing well - {win_rate:.1f}% win rate, {major_loss_rate:.1f}% major losses")
                assessment["self_critique"].append(f"✅ Good performance - maintaining current strategy")
            
            # Log comprehensive self-assessment
            logger.info(f"""
╔═══════════════════════════════════════════════════╗
║           AI SELF-ASSESSMENT REPORT               ║
╠═══════════════════════════════════════════════════╣
║ Total Signals: {total_signals}
║ Win Rate: {win_rate:.1f}% (Target: 60%+)
║ Avg ROI: {avg_roi:.1f}%
║ Recent ROI: {recent_avg_roi:.1f}%
║ Major Loss Rate: {major_loss_rate:.1f}% (Target: <20%)
║ Trend: {performance_trend}
╠═══════════════════════════════════════════════════╣
║ SELF-CRITIQUE:
║ {chr(10).join(['║ ' + c for c in assessment["self_critique"]])}
╠═══════════════════════════════════════════════════╣
║ ADJUSTMENTS MADE:
║ {chr(10).join(['║ ' + a for a in assessment["adjustments_made"]]) if assessment["adjustments_made"] else "║ None - performance acceptable"}
╚═══════════════════════════════════════════════════╝
            """)
            
            return assessment
            
        except Exception as e:
            logger.error(f"❌ AI self-assessment failed: {e}")
            return {"status": "error", "message": str(e)}
    
    def record_post_exit_learning(self, outcome_data: Dict[str, Any]):
        """
        Learn from post-exit token performance tracked by passive learning system.
        
        This connects the Buy Signal AI to real-world token longevity:
        - "sold_too_early" = Token had LASTING MOMENTUM (excellent buy signal!)
        - "could_have_held_longer" = Moderate lasting momentum (good buy signal)
        - "sold_perfectly" = We exited before crash (neutral - good exit timing)
        - "sold_at_good_time" = Normal behavior (neutral)
        """
        try:
            learning_outcome = outcome_data.get('learning_outcome', '')
            peak_roi_after_exit = outcome_data.get('peak_roi_after_exit', 0)
            exit_roi = outcome_data.get('exit_roi', 0)
            
            # Find the original buy outcome to enrich it with post-exit data
            token_address = outcome_data.get('token_address', '')
            
            # Search for matching buy outcome
            for buy_outcome in self.buy_outcomes:
                if buy_outcome.get('token_address') == token_address:
                    # Enrich with post-exit learning data
                    buy_outcome['post_exit_learning'] = {
                        'learning_outcome': learning_outcome,
                        'peak_roi_after_exit': peak_roi_after_exit,
                        'exit_roi': exit_roi,
                        'days_tracked': outcome_data.get('days_tracked', 0)
                    }
                    
                    # Adjust learning ROI based on post-exit performance
                    if learning_outcome == "sold_too_early":
                        # Token had lasting momentum - BOOST this pattern's learning value
                        buy_outcome['has_lasting_momentum'] = True
                        buy_outcome['learning_roi'] = max(buy_outcome.get('learning_roi', 0), 50)  # Treat as at least 50% success
                        logger.info(f"🚀 POST-EXIT LEARNING: {outcome_data.get('symbol')} had LASTING MOMENTUM - boosting pattern")
                        
                    elif learning_outcome == "could_have_held_longer":
                        # Moderate lasting momentum - REWARD this pattern
                        buy_outcome['has_lasting_momentum'] = True
                        buy_outcome['learning_roi'] = max(buy_outcome.get('learning_roi', 0), 30)  # Treat as at least 30% success
                        logger.info(f"📈 POST-EXIT LEARNING: {outcome_data.get('symbol')} had moderate momentum - rewarding pattern")
                        
                    elif learning_outcome == "sold_perfectly":
                        # We caught the top - exit was good, entry was risky (neutral adjustment)
                        logger.info(f"✅ POST-EXIT LEARNING: {outcome_data.get('symbol')} - exit timing was perfect")
                        
                    # Re-update learning models with enriched data
                    self._update_learning_models(buy_outcome)
                    
                    # Save updated data
                    self.save_buy_learning_data()
                    
                    logger.info(f"📚 Buy AI learned from post-exit: {outcome_data.get('symbol')} - {learning_outcome}")
                    return
            
            # If we didn't find a matching buy outcome, log it
            logger.warning(f"⚠️ No matching buy outcome found for post-exit learning: {outcome_data.get('symbol')}")
            
        except Exception as e:
            logger.error(f"❌ Failed to record post-exit learning in Buy AI: {e}")


# Global instance - Export for use in other modules
buy_signal_ai = BuySignalAILearning()
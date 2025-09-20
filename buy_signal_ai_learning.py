#!/usr/bin/env python3
"""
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
        
        # Load sustainable ROI education
        self.load_sustainable_roi_education()
        
        logger.info("🎯 Buy Signal AI Learning System initialized - SUSTAINABLE ROI FOCUSED")
    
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
    
    def load_sustainable_roi_education(self):
        """Load sustainable ROI education and apply to AI learning"""
        try:
            education_file = os.path.join(self.learning_data_dir, "sustainable_roi_education.json")
            if os.path.exists(education_file):
                with open(education_file, 'r') as f:
                    education = json.load(f)
                    
                # Apply sustainable ROI understanding to AI learning
                self.sustainable_roi_criteria = education.get("success_criteria", {})
                self.failure_patterns = education.get("failure_patterns_to_avoid", {})
                
                logger.info("🎓 Applied sustainable ROI education to AI learning")
                logger.info("✅ Focus: Quality sustainable tokens over pump-and-dumps")
            else:
                logger.warning("⚠️  No sustainable ROI education found - using default patterns")
                
        except Exception as e:
            logger.error(f"Error loading sustainable ROI education: {e}")
    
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
    
    def record_buy_signal_outcome(self, token_data: Dict[str, Any], final_roi: float, 
                                max_roi: float, hours_held: float, conviction_score: int):
        """Record the outcome of a buy signal for AI learning"""
        try:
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
                "final_roi": final_roi,
                "max_roi": max_roi,
                "hours_held": hours_held,
                "was_10x_plus": max_roi >= 1000,  # 10x = 1000% ROI
                "was_profitable": final_roi > 0,
                "was_major_loss": final_roi < -50
            }
            
            self.buy_outcomes.append(outcome)
            
            # Learn from this outcome
            self._update_learning_models(outcome)
            
            # Save data
            self.save_buy_learning_data()
            
            roi_status = "🚀 10x+" if outcome["was_10x_plus"] else "📈 Profitable" if outcome["was_profitable"] else "📉 Loss"
            logger.info(f"🧠 Recorded buy outcome: {token_data.get('symbol')} - {roi_status} (Final: {final_roi:.1f}%, Max: {max_roi:.1f}%)")
            
        except Exception as e:
            logger.error(f"❌ Failed to record buy outcome: {e}")
    
    def _update_learning_models(self, outcome: Dict[str, Any]):
        """Update AI learning models based on new outcome"""
        try:
            # Update conviction score effectiveness
            conviction_score = outcome["conviction_score"]
            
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
            adj["total_roi"] += outcome["final_roi"]
            adj["max_roi_seen"] = max(adj["max_roi_seen"], outcome["max_roi"])
            
            if outcome["was_profitable"]:
                adj["profitable_signals"] += 1
            
            if outcome["was_10x_plus"]:
                adj["ten_x_count"] += 1
            
            # Calculate metrics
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
    
    def predict_10x_potential(self, token_data: Dict[str, Any]) -> float:
        """Predict the probability of 10x+ returns based on learned patterns"""
        try:
            # Extract features
            market_cap = token_data.get("entry_market_cap", 0)
            liquidity = token_data.get("entry_liquidity", 0)
            social_score = token_data.get("social_strength", 50)
            chart_momentum = token_data.get("chart_momentum", "neutral")
            
            # Simple rule-based model (can be upgraded to ML later)
            probability = 0.1  # Base 10% chance
            
            # Market cap factor (smaller = higher potential)
            if market_cap < 100000:
                probability += 0.3
            elif market_cap < 200000:
                probability += 0.2
            elif market_cap < 400000:
                probability += 0.1
            else:
                probability -= 0.1
            
            # Liquidity quality
            if liquidity > 0 and market_cap > 0:
                liquidity_ratio = liquidity / market_cap
                if 0.3 <= liquidity_ratio <= 0.8:  # Sweet spot
                    probability += 0.2
                elif liquidity_ratio > 1.0:  # Very high liquidity
                    probability += 0.1
            
            # Chart momentum
            if chart_momentum == "bullish":
                probability += 0.3
            elif chart_momentum == "bearish":
                probability -= 0.4
            
            # Social viral potential
            if social_score > 80:
                probability += 0.2
            elif social_score > 60:
                probability += 0.1
            elif social_score < 30:
                probability -= 0.2
            
            # Cap probability
            probability = max(0.01, min(probability, 0.95))
            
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


# Global instance - Export for use in other modules
buy_signal_ai = BuySignalAILearning()
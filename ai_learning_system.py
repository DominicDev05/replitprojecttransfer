"""
AI Learning System for Signal Performance

Learns from historical signal performance to improve future selections.
"""

import os
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
import numpy as np

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_learning")

class AILearningSystem:
    """AI system that learns from signal performance to improve future selections"""
    
    def __init__(self):
        self.learning_data_dir = "ai_learning"
        self.performance_history = []
        self.pattern_weights = {}
        self.conviction_performance = {}
        
        # Ensure learning directory exists
        os.makedirs(self.learning_data_dir, exist_ok=True)
        
        # Load existing learning data
        self.load_learning_data()
        
        logger.info("🤖 AI Learning System initialized")
    
    def load_learning_data(self):
        """Load existing AI learning data"""
        try:
            # Load performance history
            history_file = os.path.join(self.learning_data_dir, "performance_history.json")
            if os.path.exists(history_file):
                with open(history_file, 'r') as f:
                    self.performance_history = json.load(f)
            
            # Load pattern weights
            weights_file = os.path.join(self.learning_data_dir, "pattern_weights.json")
            if os.path.exists(weights_file):
                with open(weights_file, 'r') as f:
                    self.pattern_weights = json.load(f)
            
            # Load conviction performance
            conviction_file = os.path.join(self.learning_data_dir, "conviction_performance.json")
            if os.path.exists(conviction_file):
                with open(conviction_file, 'r') as f:
                    self.conviction_performance = json.load(f)
            
            logger.info(f"📚 Loaded learning data: {len(self.performance_history)} historical records")
            
        except Exception as e:
            logger.error(f"Error loading learning data: {e}")
    
    def save_learning_data(self):
        """Save AI learning data"""
        try:
            # Save performance history
            with open(os.path.join(self.learning_data_dir, "performance_history.json"), 'w') as f:
                json.dump(self.performance_history, f, indent=2)
            
            # Save pattern weights
            with open(os.path.join(self.learning_data_dir, "pattern_weights.json"), 'w') as f:
                json.dump(self.pattern_weights, f, indent=2)
            
            # Save conviction performance
            with open(os.path.join(self.learning_data_dir, "conviction_performance.json"), 'w') as f:
                json.dump(self.conviction_performance, f, indent=2)
            
            logger.info("💾 AI learning data saved")
            
        except Exception as e:
            logger.error(f"Error saving learning data: {e}")
    
    def analyze_signal_patterns(self, signal: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze patterns in a signal that correlate with performance"""
        patterns = {}
        
        try:
            # Market cap patterns
            mc = signal.get("market_cap", 0)
            if mc > 0:
                if mc < 200000:
                    patterns["mc_range"] = "low"
                elif mc < 500000:
                    patterns["mc_range"] = "mid"
                else:
                    patterns["mc_range"] = "high"
            
            # Liquidity patterns
            liquidity = signal.get("liquidity", 0)
            if liquidity > 0:
                liq_mc_ratio = liquidity / max(mc, 1)
                if liq_mc_ratio > 2.0:
                    patterns["liquidity_ratio"] = "high"
                elif liq_mc_ratio > 1.0:
                    patterns["liquidity_ratio"] = "mid"
                else:
                    patterns["liquidity_ratio"] = "low"
            
            # Age patterns
            age_hours = signal.get("age_hours", 0)
            if age_hours < 6:
                patterns["age_category"] = "very_new"
            elif age_hours < 24:
                patterns["age_category"] = "new"
            else:
                patterns["age_category"] = "established"
            
            # Volume patterns
            volume = signal.get("volume_5min", 0)
            if volume > 500000:
                patterns["volume_level"] = "high"
            elif volume > 100000:
                patterns["volume_level"] = "mid"
            else:
                patterns["volume_level"] = "low"
            
            # Conviction score
            conviction = signal.get("conviction_score", 0)
            patterns["conviction_score"] = conviction
            
            return patterns
            
        except Exception as e:
            logger.error(f"Error analyzing signal patterns: {e}")
            return {}
    
    def update_performance_learning(self, signals_with_roi: List[Dict[str, Any]]):
        """Update AI learning based on signal performance"""
        try:
            logger.info("🧠 Updating AI learning from signal performance...")
            
            for signal in signals_with_roi:
                roi = signal.get("current_roi", 0)
                conviction = signal.get("conviction_score", 0)
                
                # Update conviction score performance
                conviction_key = str(conviction)
                if conviction_key not in self.conviction_performance:
                    self.conviction_performance[conviction_key] = {"total": 0, "profitable": 0, "avg_roi": 0, "rois": []}
                
                self.conviction_performance[conviction_key]["total"] += 1
                self.conviction_performance[conviction_key]["rois"].append(roi)
                
                if roi > 0:
                    self.conviction_performance[conviction_key]["profitable"] += 1
                
                # Update average ROI
                rois = self.conviction_performance[conviction_key]["rois"]
                self.conviction_performance[conviction_key]["avg_roi"] = sum(rois) / len(rois)
                
                # Analyze patterns
                patterns = self.analyze_signal_patterns(signal)
                
                # Update pattern weights based on performance
                for pattern_type, pattern_value in patterns.items():
                    pattern_key = f"{pattern_type}_{pattern_value}"
                    
                    if pattern_key not in self.pattern_weights:
                        self.pattern_weights[pattern_key] = {"count": 0, "total_roi": 0, "avg_roi": 0}
                    
                    self.pattern_weights[pattern_key]["count"] += 1
                    self.pattern_weights[pattern_key]["total_roi"] += roi
                    self.pattern_weights[pattern_key]["avg_roi"] = (
                        self.pattern_weights[pattern_key]["total_roi"] / 
                        self.pattern_weights[pattern_key]["count"]
                    )
            
            # Add to performance history
            performance_record = {
                "timestamp": datetime.now().isoformat(),
                "signals_analyzed": len(signals_with_roi),
                "avg_roi": sum([s.get("current_roi", 0) for s in signals_with_roi]) / len(signals_with_roi),
                "profitable_signals": len([s for s in signals_with_roi if s.get("current_roi", 0) > 0])
            }
            
            self.performance_history.append(performance_record)
            
            # Keep only last 100 records
            if len(self.performance_history) > 100:
                self.performance_history = self.performance_history[-100:]
            
            # Save learning data
            self.save_learning_data()
            
            logger.info(f"🎯 AI learning updated: {len(signals_with_roi)} signals analyzed")
            
        except Exception as e:
            logger.error(f"Error updating AI learning: {e}")
    
    def get_conviction_score_adjustment(self, base_conviction: int) -> int:
        """Get AI-adjusted conviction score based on historical performance"""
        try:
            conviction_key = str(base_conviction)
            
            if conviction_key in self.conviction_performance:
                perf = self.conviction_performance[conviction_key]
                
                # If this conviction score has poor performance, reduce it
                if perf["total"] >= 3:  # Need at least 3 samples
                    success_rate = perf["profitable"] / perf["total"]
                    avg_roi = perf["avg_roi"]
                    
                    # Reduce conviction for poor performers
                    if success_rate < 0.3 or avg_roi < -20:
                        adjustment = -2
                        logger.info(f"🧠 AI reduced conviction {base_conviction} by 2 (success rate: {success_rate:.1%}, avg ROI: {avg_roi:+.1f}%)")
                        return max(0, base_conviction + adjustment)
                    
                    # Boost conviction for strong performers
                    elif success_rate > 0.7 and avg_roi > 30:
                        adjustment = +1
                        logger.info(f"🧠 AI boosted conviction {base_conviction} by 1 (success rate: {success_rate:.1%}, avg ROI: {avg_roi:+.1f}%)")
                        return min(11, base_conviction + adjustment)
            
            return base_conviction
            
        except Exception as e:
            logger.error(f"Error getting conviction adjustment: {e}")
            return base_conviction
    
    def get_pattern_score_adjustment(self, signal_data: Dict[str, Any]) -> int:
        """Get pattern-based score adjustment"""
        try:
            patterns = self.analyze_signal_patterns(signal_data)
            adjustment = 0
            
            for pattern_type, pattern_value in patterns.items():
                if pattern_type == "conviction_score":
                    continue  # Skip conviction score in pattern analysis
                
                pattern_key = f"{pattern_type}_{pattern_value}"
                
                if pattern_key in self.pattern_weights:
                    weight = self.pattern_weights[pattern_key]
                    
                    if weight["count"] >= 3:  # Need at least 3 samples
                        avg_roi = weight["avg_roi"]
                        
                        # Positive adjustment for good patterns
                        if avg_roi > 30:
                            adjustment += 1
                        # Negative adjustment for bad patterns  
                        elif avg_roi < -20:
                            adjustment -= 1
            
            if adjustment != 0:
                logger.info(f"🧠 AI pattern adjustment: {adjustment:+d} for {signal_data.get('token_name', 'Unknown')}")
            
            return adjustment
            
        except Exception as e:
            logger.error(f"Error getting pattern adjustment: {e}")
            return 0
    
    def generate_learning_summary(self) -> Dict[str, Any]:
        """Generate a summary of AI learning insights"""
        try:
            summary = {
                "timestamp": datetime.now().isoformat(),
                "total_signals_learned": len(self.performance_history),
                "conviction_insights": {},
                "pattern_insights": {},
                "recommendations": []
            }
            
            # Conviction score insights
            for conviction, perf in self.conviction_performance.items():
                if perf["total"] >= 3:
                    success_rate = perf["profitable"] / perf["total"]
                    summary["conviction_insights"][conviction] = {
                        "total_signals": perf["total"],
                        "success_rate": success_rate,
                        "avg_roi": perf["avg_roi"]
                    }
            
            # Pattern insights
            best_patterns = sorted(
                [(k, v) for k, v in self.pattern_weights.items() if v["count"] >= 3],
                key=lambda x: x[1]["avg_roi"],
                reverse=True
            )[:5]
            
            for pattern, data in best_patterns:
                summary["pattern_insights"][pattern] = {
                    "count": data["count"],
                    "avg_roi": data["avg_roi"]
                }
            
            # Generate recommendations
            if summary["conviction_insights"]:
                best_conviction = max(
                    summary["conviction_insights"].items(),
                    key=lambda x: x[1]["success_rate"]
                )
                summary["recommendations"].append(
                    f"Best performing conviction score: {best_conviction[0]} "
                    f"({best_conviction[1]['success_rate']:.1%} success rate)"
                )
            
            return summary
            
        except Exception as e:
            logger.error(f"Error generating learning summary: {e}")
            return {}

# Global AI learning instance
ai_learning = AILearningSystem()

# Integration functions
def update_ai_learning(signals_with_roi: List[Dict[str, Any]]):
    """Update AI learning with signal performance data"""
    ai_learning.update_performance_learning(signals_with_roi)

def get_ai_adjusted_conviction(signal_data: Dict[str, Any], base_conviction: int) -> int:
    """Get AI-adjusted conviction score"""
    conviction_adj = ai_learning.get_conviction_score_adjustment(base_conviction)
    pattern_adj = ai_learning.get_pattern_score_adjustment(signal_data)
    
    final_conviction = max(0, min(11, conviction_adj + pattern_adj))
    
    if final_conviction != base_conviction:
        logger.info(f"🤖 AI adjusted conviction: {base_conviction} → {final_conviction}")
    
    return final_conviction

def make_ai_final_decision(token_data: Dict[str, Any], conviction_score: int) -> Tuple[bool, str]:
    """
    AI makes final buy/no-buy decision based on historical patterns.
    Does NOT change any filter settings - only final yes/no decision.
    
    Args:
        token_data: Complete token information after all filtering
        conviction_score: Final conviction score (unchanged by AI)
    
    Returns:
        (approved: bool, reasoning: str)
    """
    try:
        # Get historical performance for this conviction score
        conviction_key = str(conviction_score)
        conviction_history = ai_learning.conviction_performance.get(conviction_key, {})
        
        # Basic decision logic based on historical performance
        if len(ai_learning.performance_history) < 3:
            # Not enough data - approve
            return True, "Insufficient historical data - approved"
        
        # Check conviction score performance
        if conviction_key in ai_learning.conviction_performance:
            total_signals = conviction_history.get("total", 0)
            profitable_signals = conviction_history.get("profitable", 0)
            
            if total_signals >= 3:  # Need minimum data for decisions
                success_rate = profitable_signals / total_signals
                avg_roi = conviction_history.get("avg_roi", 0)
                
                # AI decision logic based on historical performance
                if success_rate < 0.2:  # Less than 20% success rate
                    return False, f"Low success rate for conviction {conviction_score}: {success_rate:.1%} ({profitable_signals}/{total_signals})"
                elif success_rate > 0.6:  # High success rate
                    return True, f"Strong performance for conviction {conviction_score}: {success_rate:.1%} success rate"
                elif avg_roi < -30:  # Average losses too high
                    return False, f"High average losses for conviction {conviction_score}: {avg_roi:.1f}% avg ROI"
                else:
                    return True, f"Acceptable performance for conviction {conviction_score}: {success_rate:.1%} success rate"
        
        # Check for similar token patterns
        market_cap = token_data.get('market_cap', 0)
        liquidity = token_data.get('liquidity', 0)
        social_score = token_data.get('social_score', 0)
        
        # Look for similar patterns in historical data
        similar_patterns = 0
        positive_outcomes = 0
        
        for signal in ai_learning.performance_history[-20:]:  # Check last 20 signals
            signal_mc = signal.get('market_cap', 0)
            signal_liq = signal.get('liquidity', 0)
            signal_social = signal.get('social_score', 0)
            signal_roi = signal.get('max_roi_24h', 0)
            
            # Check if similar (within 50% range)
            if (abs(market_cap - signal_mc) < market_cap * 0.5 and
                abs(liquidity - signal_liq) < liquidity * 0.5 and
                abs(social_score - signal_social) < 20):
                similar_patterns += 1
                if signal_roi > 30:  # 30%+ gain
                    positive_outcomes += 1
        
        if similar_patterns >= 3:
            success_rate = positive_outcomes / similar_patterns
            if success_rate < 0.3:
                return False, f"Similar patterns underperformed: {positive_outcomes}/{similar_patterns} successful"
            else:
                return True, f"Similar patterns performed well: {positive_outcomes}/{similar_patterns} successful"
        
        # Default: approve (conservative approach)
        return True, "No strong historical pattern against - approved"
        
    except Exception as e:
        logger.error(f"AI final decision error: {e}")
        # Fail-safe: approve on error
        return True, f"AI decision error - approved by default"

def get_learning_summary() -> Dict[str, Any]:
    """Get AI learning summary"""
    return ai_learning.generate_learning_summary()
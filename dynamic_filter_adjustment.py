#!/usr/bin/env python3
"""
Dynamic Filter Adjustment System

Automatically adjusts filtering thresholds based on comprehensive AI learning
to maintain protection while capturing more opportunities.
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dynamic_filter_adjustment")

class DynamicFilterAdjustment:
    """System for dynamically adjusting filters based on AI learning outcomes"""
    
    def __init__(self):
        self.learning_dir = "ai_learning"
        self.current_adjustments = {}
        self.adjustment_history = []
        
        # Load existing adjustments
        self.load_current_adjustments()
        
        logger.info("🔧 Dynamic Filter Adjustment System initialized")
    
    def load_current_adjustments(self):
        """Load current filter adjustments"""
        try:
            adjustments_file = os.path.join(self.learning_dir, "current_filter_adjustments.json")
            if os.path.exists(adjustments_file):
                with open(adjustments_file, 'r') as f:
                    self.current_adjustments = json.load(f)
            else:
                self.current_adjustments = {
                    "liquidity_threshold": 10000,  # Default: $10K
                    "volume_mc_ratio_max": 4.0,     # Default: 4x
                    "chart_score_min": -3,          # Default: reject if score <= -3
                    "conviction_threshold": 7,       # Default: min 7 for signals
                    "age_min_hours": 2,             # Default: min 2 hours old
                    "age_max_hours": 24,            # Default: max 24 hours old
                    "social_score_min": 70,         # Default: min social score 70
                    "risk_level_max": 3             # Default: max risk level 3
                }
            
            logger.info("📊 Filter adjustments loaded")
            
        except Exception as e:
            logger.error(f"Error loading filter adjustments: {e}")
            self.current_adjustments = {}
    
    def save_current_adjustments(self):
        """Save current filter adjustments"""
        try:
            adjustments_file = os.path.join(self.learning_dir, "current_filter_adjustments.json")
            with open(adjustments_file, 'w') as f:
                json.dump(self.current_adjustments, f, indent=2)
            
            # Also save to history
            history_entry = {
                "timestamp": datetime.now().isoformat(),
                "adjustments": self.current_adjustments.copy(),
                "reason": "Dynamic adjustment based on AI learning"
            }
            self.adjustment_history.append(history_entry)
            
            # Keep only last 50 entries
            if len(self.adjustment_history) > 50:
                self.adjustment_history = self.adjustment_history[-50:]
            
            history_file = os.path.join(self.learning_dir, "filter_adjustment_history.json")
            with open(history_file, 'w') as f:
                json.dump(self.adjustment_history, f, indent=2)
            
            logger.info("💾 Filter adjustments saved")
            
        except Exception as e:
            logger.error(f"Error saving filter adjustments: {e}")
    
    def analyze_learning_for_adjustments(self) -> Dict[str, Any]:
        """Analyze comprehensive learning data to determine needed adjustments"""
        try:
            # Load latest comprehensive analysis
            latest_analysis_file = os.path.join(self.learning_dir, "latest_comprehensive_analysis.json")
            if not os.path.exists(latest_analysis_file):
                logger.warning("No comprehensive analysis data found")
                return {}
            
            with open(latest_analysis_file, 'r') as f:
                analysis_data = json.load(f)
            
            adjustment_recommendations = {
                "timestamp": datetime.now().isoformat(),
                "analysis_summary": {
                    "total_analyzed": analysis_data.get("analyzed_count", 0),
                    "decision_accuracy": analysis_data.get("performance_summary", {}).get("decision_accuracy_percentage", 0),
                    "missed_opportunities": analysis_data.get("performance_summary", {}).get("incorrect_rejections", 0),
                    "correct_rejections": analysis_data.get("performance_summary", {}).get("correct_rejections", 0)
                },
                "recommended_adjustments": {},
                "confidence_scores": {}
            }
            
            # Analyze filter effectiveness
            filter_effectiveness = analysis_data.get("filter_effectiveness", {})
            
            for filter_key, filter_data in filter_effectiveness.items():
                if filter_data["total_rejections"] >= 3:  # Need meaningful sample size
                    effectiveness = filter_data["effectiveness_percentage"]
                    avg_roi_missed = filter_data["avg_roi_of_rejected"]
                    
                    # Determine adjustment recommendations
                    if effectiveness < 60 and avg_roi_missed > 15:
                        # Filter is missing too many profitable opportunities
                        adjustment_recommendations["recommended_adjustments"][filter_key] = {
                            "action": "relax",
                            "reason": f"Low effectiveness ({effectiveness:.1f}%) and high missed ROI ({avg_roi_missed:+.1f}%)",
                            "confidence": min(filter_data["total_rejections"] / 5.0, 1.0)
                        }
                    elif effectiveness > 95 and avg_roi_missed < -20:
                        # Filter is working excellently
                        adjustment_recommendations["recommended_adjustments"][filter_key] = {
                            "action": "maintain",
                            "reason": f"Excellent effectiveness ({effectiveness:.1f}%) preventing losses",
                            "confidence": min(filter_data["total_rejections"] / 5.0, 1.0)
                        }
                    elif 70 <= effectiveness <= 85:
                        # Filter needs fine-tuning
                        adjustment_recommendations["recommended_adjustments"][filter_key] = {
                            "action": "fine_tune",
                            "reason": f"Moderate effectiveness ({effectiveness:.1f}%) - room for improvement",
                            "confidence": min(filter_data["total_rejections"] / 5.0, 1.0)
                        }
            
            # Analyze pattern performance for specific adjustments
            pattern_performance = analysis_data.get("pattern_performance", {})
            
            for pattern_id, pattern_data in pattern_performance.items():
                if pattern_data["total_count"] >= 3:
                    profitable_rate = (pattern_data["profitable_rejections"] / pattern_data["total_count"]) * 100
                    avg_roi = pattern_data["avg_roi"]
                    
                    if profitable_rate > 40 and avg_roi > 20:
                        # This pattern is often profitable but being rejected
                        adjustment_recommendations["recommended_adjustments"][f"pattern_{pattern_id}"] = {
                            "action": "relax_for_pattern",
                            "reason": f"Pattern often profitable ({profitable_rate:.1f}% rate, {avg_roi:+.1f}% avg ROI)",
                            "confidence": min(pattern_data["total_count"] / 5.0, 1.0),
                            "pattern_details": pattern_data
                        }
            
            return adjustment_recommendations
            
        except Exception as e:
            logger.error(f"Error analyzing learning for adjustments: {e}")
            return {}
    
    def apply_dynamic_adjustments(self, recommendations: Dict[str, Any]) -> Dict[str, Any]:
        """Apply dynamic adjustments based on recommendations"""
        applied_adjustments = {}
        
        try:
            for adjustment_key, adjustment_data in recommendations.get("recommended_adjustments", {}).items():
                confidence = adjustment_data.get("confidence", 0)
                
                if confidence < 0.6:  # Only apply high-confidence adjustments
                    continue
                
                action = adjustment_data["action"]
                reason = adjustment_data["reason"]
                
                # Apply specific adjustments based on filter type
                if "HARD_FILTER" in adjustment_key and "liquidity" in adjustment_key.lower():
                    if action == "relax":
                        old_threshold = self.current_adjustments["liquidity_threshold"]
                        new_threshold = max(5000, old_threshold * 0.8)  # Reduce by 20%, min $5K
                        if new_threshold != old_threshold:
                            self.current_adjustments["liquidity_threshold"] = new_threshold
                            applied_adjustments["liquidity_threshold"] = {
                                "old": old_threshold,
                                "new": new_threshold,
                                "reason": reason
                            }
                
                elif "BOT_VOLUME" in adjustment_key:
                    if action == "relax":
                        old_ratio = self.current_adjustments["volume_mc_ratio_max"]
                        new_ratio = min(8.0, old_ratio * 1.3)  # Increase by 30%, max 8x
                        if new_ratio != old_ratio:
                            self.current_adjustments["volume_mc_ratio_max"] = new_ratio
                            applied_adjustments["volume_mc_ratio_max"] = {
                                "old": old_ratio,
                                "new": new_ratio,
                                "reason": reason
                            }
                
                elif "CHART_FILTER" in adjustment_key:
                    if action == "relax":
                        old_min = self.current_adjustments["chart_score_min"]
                        new_min = max(-5, old_min - 1)  # Make more lenient
                        if new_min != old_min:
                            self.current_adjustments["chart_score_min"] = new_min
                            applied_adjustments["chart_score_min"] = {
                                "old": old_min,
                                "new": new_min,
                                "reason": reason
                            }
                
                elif "CONVICTION" in adjustment_key:
                    if action == "relax":
                        old_threshold = self.current_adjustments["conviction_threshold"]
                        new_threshold = max(5, old_threshold - 1)  # Lower threshold
                        if new_threshold != old_threshold:
                            self.current_adjustments["conviction_threshold"] = new_threshold
                            applied_adjustments["conviction_threshold"] = {
                                "old": old_threshold,
                                "new": new_threshold,
                                "reason": reason
                            }
                
                # Pattern-specific adjustments
                elif "pattern_" in adjustment_key:
                    pattern_details = adjustment_data.get("pattern_details", {})
                    if "age_tier" in adjustment_key:
                        # Adjust age requirements based on pattern learning
                        if action == "relax_for_pattern" and "very_new" in adjustment_key:
                            old_min = self.current_adjustments["age_min_hours"]
                            new_min = max(0.5, old_min * 0.5)  # Allow newer tokens
                            if new_min != old_min:
                                self.current_adjustments["age_min_hours"] = new_min
                                applied_adjustments["age_min_hours"] = {
                                    "old": old_min,
                                    "new": new_min,
                                    "reason": f"Pattern learning: {reason}"
                                }
            
            # Save adjustments if any were applied
            if applied_adjustments:
                self.save_current_adjustments()
                
                logger.info("🔧 DYNAMIC ADJUSTMENTS APPLIED:")
                for adj_key, adj_data in applied_adjustments.items():
                    logger.info(f"   • {adj_key}: {adj_data['old']} → {adj_data['new']}")
                    logger.info(f"     Reason: {adj_data['reason']}")
            else:
                logger.info("✅ No adjustments needed - current settings optimal")
            
            return applied_adjustments
            
        except Exception as e:
            logger.error(f"Error applying dynamic adjustments: {e}")
            return {}
    
    def get_current_filter_values(self) -> Dict[str, Any]:
        """Get current filter values for use in main bot"""
        return self.current_adjustments.copy()
    
    def run_dynamic_adjustment_cycle(self) -> Dict[str, Any]:
        """Run complete dynamic adjustment cycle"""
        logger.info("🔄 Running dynamic filter adjustment cycle...")
        
        try:
            # Analyze learning data
            recommendations = self.analyze_learning_for_adjustments()
            
            if not recommendations:
                logger.warning("No adjustment recommendations generated")
                return {}
            
            # Apply adjustments
            applied_adjustments = self.apply_dynamic_adjustments(recommendations)
            
            # Generate summary
            summary = {
                "timestamp": datetime.now().isoformat(),
                "analysis_summary": recommendations.get("analysis_summary", {}),
                "adjustments_applied": applied_adjustments,
                "current_filter_values": self.current_adjustments
            }
            
            # Save summary
            summary_file = os.path.join(self.learning_dir, "latest_adjustment_summary.json")
            with open(summary_file, 'w') as f:
                json.dump(summary, f, indent=2)
            
            logger.info("✅ Dynamic adjustment cycle complete")
            return summary
            
        except Exception as e:
            logger.error(f"Error in dynamic adjustment cycle: {e}")
            return {}

# Global instance
dynamic_adjuster = DynamicFilterAdjustment()

def run_dynamic_adjustments():
    """Main function to run dynamic filter adjustments"""
    return dynamic_adjuster.run_dynamic_adjustment_cycle()

def get_current_filter_settings():
    """Get current dynamically adjusted filter settings"""
    return dynamic_adjuster.get_current_filter_values()

if __name__ == "__main__":
    run_dynamic_adjustments()
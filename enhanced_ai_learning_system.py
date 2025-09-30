#!/usr/bin/env python3
"""
Enhanced AI Learning System

Integrates comprehensive rejection analysis with the existing AI learning system
to create complete learning from all decisions.
"""

import os
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from ai_learning_system import AILearningSystem
from comprehensive_rejection_tracker import comprehensive_tracker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("enhanced_ai_learning")

class EnhancedAILearning(AILearningSystem):
    """Enhanced AI learning system that learns from ALL token outcomes"""
    
    def __init__(self):
        super().__init__()
        self.comprehensive_data = {}
        self.filter_adjustments = {}
        self.pattern_insights = {}
        
        # Load existing comprehensive data
        self.load_comprehensive_data()
        
        logger.info("🧠 Enhanced AI Learning System initialized")
    
    def load_comprehensive_data(self):
        """Load comprehensive learning data"""
        try:
            comprehensive_file = os.path.join(self.learning_data_dir, "comprehensive_learning_data.json")
            if os.path.exists(comprehensive_file):
                with open(comprehensive_file, 'r') as f:
                    self.comprehensive_data = json.load(f)
            else:
                self.comprehensive_data = {
                    "decision_matrix": {
                        "true_negatives": [],
                        "false_negatives": [],
                        "true_positives": [],
                        "false_positives": []
                    },
                    "learning_insights": {},
                    "filter_adjustments": {},
                    "pattern_learnings": {}
                }
                
            logger.info("📚 Comprehensive learning data loaded")
            
        except Exception as e:
            logger.error(f"Error loading comprehensive data: {e}")
            self.comprehensive_data = {"decision_matrix": {"true_negatives": [], "false_negatives": [], "true_positives": [], "false_positives": []}, "learning_insights": {}, "filter_adjustments": {}, "pattern_learnings": {}}
    
    def save_comprehensive_data(self):
        """Save comprehensive learning data"""
        try:
            comprehensive_file = os.path.join(self.learning_data_dir, "comprehensive_learning_data.json")
            with open(comprehensive_file, 'w') as f:
                json.dump(self.comprehensive_data, f, indent=2)
            
            logger.info("💾 Comprehensive learning data saved")
            
        except Exception as e:
            logger.error(f"Error saving comprehensive data: {e}")
    
    def update_from_rejection_analysis(self):
        """Update AI learning from comprehensive rejection analysis"""
        logger.info("🔄 Updating AI learning from rejection analysis...")
        
        try:
            # Run comprehensive rejection analysis
            rejection_analysis = comprehensive_tracker.analyze_all_rejection_outcomes()
            
            if not rejection_analysis:
                logger.warning("No rejection analysis data available")
                return
            
            # Extract decision matrix data
            decision_matrix = rejection_analysis.get("decision_matrix", {})
            
            # Update true negatives (correctly rejected tokens)
            true_negatives = decision_matrix.get("true_negatives", [])
            self.comprehensive_data["decision_matrix"]["true_negatives"].extend(true_negatives)
            
            # Update false negatives (missed opportunities)
            false_negatives = decision_matrix.get("false_negatives", [])
            self.comprehensive_data["decision_matrix"]["false_negatives"].extend(false_negatives)
            
            # Learn from patterns
            pattern_performance = rejection_analysis.get("pattern_performance", {})
            for pattern_id, pattern_data in pattern_performance.items():
                if pattern_id not in self.comprehensive_data["pattern_learnings"]:
                    self.comprehensive_data["pattern_learnings"][pattern_id] = {
                        "total_samples": 0,
                        "profitable_count": 0,
                        "unprofitable_count": 0,
                        "avg_roi": 0,
                        "learning_confidence": 0,
                        "recommended_action": "maintain"
                    }
                
                learning_data = self.comprehensive_data["pattern_learnings"][pattern_id]
                learning_data["total_samples"] = pattern_data["total_count"]
                learning_data["profitable_count"] = pattern_data["profitable_rejections"]
                learning_data["unprofitable_count"] = pattern_data["unprofitable_rejections"]
                learning_data["avg_roi"] = pattern_data["avg_roi"]
                learning_data["learning_confidence"] = min(pattern_data["total_count"] / 5.0, 1.0)  # Max confidence at 5+ samples
                
                # Determine recommended action
                if pattern_data["total_count"] >= 3:
                    if pattern_data["profitable_rejections"] >= 2 and pattern_data["avg_roi"] > 20:
                        learning_data["recommended_action"] = "relax_filter"  # We're rejecting profitable tokens
                    elif pattern_data["unprofitable_rejections"] >= 3 and pattern_data["avg_roi"] < -30:
                        learning_data["recommended_action"] = "strengthen_filter"  # Good rejection
                    else:
                        learning_data["recommended_action"] = "maintain"
            
            # Learn from filter effectiveness
            filter_effectiveness = rejection_analysis.get("filter_effectiveness", {})
            for filter_key, filter_data in filter_effectiveness.items():
                if filter_key not in self.comprehensive_data["filter_adjustments"]:
                    self.comprehensive_data["filter_adjustments"][filter_key] = {
                        "effectiveness_percentage": 0,
                        "total_rejections": 0,
                        "missed_opportunities": 0,
                        "avg_roi_missed": 0,
                        "recommended_adjustment": "maintain"
                    }
                
                adj_data = self.comprehensive_data["filter_adjustments"][filter_key]
                adj_data["effectiveness_percentage"] = filter_data["effectiveness_percentage"]
                adj_data["total_rejections"] = filter_data["total_rejections"]
                adj_data["missed_opportunities"] = filter_data["missed_opportunities"]
                adj_data["avg_roi_missed"] = filter_data["avg_roi_of_rejected"]
                
                # Determine adjustment recommendation
                if filter_data["total_rejections"] >= 3:
                    if filter_data["effectiveness_percentage"] < 60:  # Less than 60% effective
                        adj_data["recommended_adjustment"] = "relax"
                    elif filter_data["effectiveness_percentage"] > 90:  # Very effective
                        adj_data["recommended_adjustment"] = "maintain"
                    else:
                        adj_data["recommended_adjustment"] = "fine_tune"
            
            # Save updated data
            self.save_comprehensive_data()
            
            # Generate learning insights
            self.generate_learning_insights(rejection_analysis)
            
            logger.info("✅ AI learning updated from rejection analysis")
            
        except Exception as e:
            logger.error(f"Error updating from rejection analysis: {e}")
    
    def generate_learning_insights(self, rejection_analysis: Dict[str, Any]):
        """Generate actionable learning insights"""
        insights = {
            "timestamp": datetime.now().isoformat(),
            "decision_accuracy": rejection_analysis.get("performance_summary", {}).get("decision_accuracy_percentage", 0),
            "key_learnings": [],
            "filter_recommendations": [],
            "pattern_adjustments": []
        }
        
        try:
            # Analyze false negatives (missed opportunities)
            false_negatives = self.comprehensive_data["decision_matrix"]["false_negatives"]
            if len(false_negatives) >= 2:
                # Find common patterns in missed opportunities
                missed_patterns = {}
                for fn in false_negatives[-10:]:  # Look at recent missed opportunities
                    for pattern_key, pattern_value in fn.get("patterns", {}).items():
                        pattern_id = f"{pattern_key}_{pattern_value}"
                        missed_patterns[pattern_id] = missed_patterns.get(pattern_id, 0) + 1
                
                # Identify frequent patterns in missed opportunities
                for pattern_id, count in missed_patterns.items():
                    if count >= 2:
                        insights["key_learnings"].append(f"Pattern '{pattern_id}' frequently appears in missed profitable tokens ({count} times)")
            
            # Analyze filter effectiveness
            for filter_key, filter_data in self.comprehensive_data["filter_adjustments"].items():
                if filter_data["total_rejections"] >= 3:
                    effectiveness = filter_data["effectiveness_percentage"]
                    if effectiveness < 70:
                        insights["filter_recommendations"].append({
                            "filter": filter_key,
                            "current_effectiveness": effectiveness,
                            "recommendation": "Consider relaxing - missing profitable opportunities",
                            "missed_roi": filter_data["avg_roi_missed"]
                        })
                    elif effectiveness > 95:
                        insights["filter_recommendations"].append({
                            "filter": filter_key,
                            "current_effectiveness": effectiveness,
                            "recommendation": "Excellent filter - maintain current settings",
                            "missed_roi": filter_data["avg_roi_missed"]
                        })
            
            # Analyze pattern adjustments
            for pattern_id, pattern_data in self.comprehensive_data["pattern_learnings"].items():
                if pattern_data["learning_confidence"] > 0.6:  # High confidence
                    if pattern_data["recommended_action"] == "relax_filter":
                        insights["pattern_adjustments"].append({
                            "pattern": pattern_id,
                            "action": "Relax filtering",
                            "reason": f"Pattern shows {pattern_data['profitable_count']} profitable rejections with avg ROI {pattern_data['avg_roi']:+.1f}%",
                            "confidence": pattern_data["learning_confidence"]
                        })
            
            # Save insights
            self.comprehensive_data["learning_insights"] = insights
            
            # Log key insights
            logger.info("🔍 KEY LEARNING INSIGHTS:")
            for learning in insights["key_learnings"][:3]:
                logger.info(f"   • {learning}")
            
            for rec in insights["filter_recommendations"][:3]:
                logger.info(f"   🔧 Filter '{rec['filter']}': {rec['recommendation']} (Effectiveness: {rec['current_effectiveness']:.1f}%)")
            
        except Exception as e:
            logger.error(f"Error generating learning insights: {e}")
    
    def get_enhanced_conviction_adjustment(self, token_data: Dict[str, Any], base_conviction: int) -> int:
        """Get enhanced conviction adjustment based on comprehensive learning"""
        try:
            adjustment = 0
            
            # Get base adjustment from parent class
            base_adjustment = super().get_conviction_score_adjustment(base_conviction)
            adjustment += (base_adjustment - base_conviction)  # Convert to relative adjustment
            
            # Apply comprehensive learning adjustments
            patterns = self.analyze_signal_patterns(token_data)
            
            for pattern_key, pattern_value in patterns.items():
                pattern_id = f"{pattern_key}_{pattern_value}"
                
                if pattern_id in self.comprehensive_data["pattern_learnings"]:
                    pattern_data = self.comprehensive_data["pattern_learnings"][pattern_id]
                    
                    if pattern_data["learning_confidence"] > 0.5:  # Only apply if confident
                        if pattern_data["recommended_action"] == "relax_filter":
                            adjustment += 1  # Boost conviction for patterns we're missing
                        elif pattern_data["recommended_action"] == "strengthen_filter":
                            adjustment -= 1  # Reduce conviction for patterns that fail
            
            # Apply filter-based adjustments
            rejection_reason = token_data.get("potential_rejection_reason", "")
            if rejection_reason:
                for filter_key, filter_data in self.comprehensive_data["filter_adjustments"].items():
                    if rejection_reason in filter_key and filter_data["total_rejections"] >= 3:
                        if filter_data["effectiveness_percentage"] < 60:
                            adjustment += 1  # Relax overly strict filters
            
            final_conviction = max(0, min(12, base_conviction + adjustment))
            
            if adjustment != 0:
                logger.info(f"🧠 Enhanced AI adjustment: {token_data.get('name', 'Unknown')} conviction {base_conviction} → {final_conviction} (adj: {adjustment:+d})")
            
            return final_conviction
            
        except Exception as e:
            logger.error(f"Error getting enhanced conviction adjustment: {e}")
            return base_conviction
    
    def should_override_rejection(self, token_data: Dict[str, Any], rejection_reason: str) -> bool:
        """Determine if a rejection should be overridden based on learning"""
        try:
            # Check if this rejection reason has low effectiveness
            for filter_key, filter_data in self.comprehensive_data["filter_adjustments"].items():
                if rejection_reason in filter_key:
                    if (filter_data["total_rejections"] >= 3 and 
                        filter_data["effectiveness_percentage"] < 50 and
                        filter_data["avg_roi_missed"] > 15):
                        
                        logger.info(f"🔄 AI Override: Rejection reason '{rejection_reason}' has low effectiveness ({filter_data['effectiveness_percentage']:.1f}%)")
                        return True
            
            # Check patterns
            patterns = self.analyze_signal_patterns(token_data)
            for pattern_key, pattern_value in patterns.items():
                pattern_id = f"{pattern_key}_{pattern_value}"
                
                if pattern_id in self.comprehensive_data["pattern_learnings"]:
                    pattern_data = self.comprehensive_data["pattern_learnings"][pattern_id]
                    
                    if (pattern_data["learning_confidence"] > 0.7 and 
                        pattern_data["recommended_action"] == "relax_filter" and
                        pattern_data["avg_roi"] > 25):
                        
                        logger.info(f"🔄 AI Override: Pattern '{pattern_id}' shows high profitability potential")
                        return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking rejection override: {e}")
            return False
    
    def run_comprehensive_learning_cycle(self):
        """Run complete learning cycle including rejection analysis"""
        logger.info("🔄 Starting comprehensive learning cycle...")
        
        # Update from rejection analysis
        self.update_from_rejection_analysis()
        
        # Update from signal performance (existing functionality)
        try:
            from real_time_roi_tracker import roi_tracker
            latest_signals = roi_tracker.get_latest_roi_data()
            if latest_signals and "signals" in latest_signals:
                self.update_performance_learning(latest_signals["signals"])
        except Exception as e:
            logger.error(f"Error updating from signal performance: {e}")
        
        # Save all learning data
        self.save_learning_data()
        self.save_comprehensive_data()
        
        logger.info("✅ Comprehensive learning cycle complete")

# Global enhanced AI instance (lazy initialization to avoid startup logs)
enhanced_ai = None

def run_enhanced_learning():
    """Main function to run enhanced AI learning"""
    global enhanced_ai
    if enhanced_ai is None:
        enhanced_ai = EnhancedAILearning()
    enhanced_ai.run_comprehensive_learning_cycle()
    return enhanced_ai.comprehensive_data

if __name__ == "__main__":
    run_enhanced_learning()
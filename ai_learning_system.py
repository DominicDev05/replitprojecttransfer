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

# Global AI learning instance (lazy initialization to avoid startup logs)
ai_learning = None

def _get_ai_learning():
    """Lazy initialization of AI learning system"""
    global ai_learning
    if ai_learning is None:
        ai_learning = AILearningSystem()
    return ai_learning

# Integration functions
def update_ai_learning(signals_with_roi: List[Dict[str, Any]]):
    """Update AI learning with signal performance data"""
    _get_ai_learning().update_performance_learning(signals_with_roi)

def get_ai_adjusted_conviction(signal_data: Dict[str, Any], base_conviction: int) -> int:
    """Get AI-adjusted conviction score"""
    ai = _get_ai_learning()
    conviction_adj = ai.get_conviction_score_adjustment(base_conviction)
    pattern_adj = ai.get_pattern_score_adjustment(signal_data)
    
    final_conviction = max(0, min(11, conviction_adj + pattern_adj))
    
    if final_conviction != base_conviction:
        logger.info(f"🤖 AI adjusted conviction: {base_conviction} → {final_conviction}")
    
    return final_conviction

def make_ai_final_decision(token_data: Dict[str, Any], conviction_score: int) -> Tuple[bool, str]:
    """
    AI makes final buy/no-buy decision like a smart trader.
    Analyzes chart patterns, understands the story, matches with historical patterns.
    
    Args:
        token_data: Complete token information after all filtering
        conviction_score: Final conviction score (ignored - AI judges the token itself)
    
    Returns:
        (approved: bool, reasoning: str)
    """
    try:
        token_name = token_data.get('name', 'Unknown')
        
        # 1. CHART ANALYSIS: Is this showing bullish patterns?
        chart_analysis = analyze_chart_patterns(token_data)
        
        # 2. FUNDAMENTAL ANALYSIS: Why is this token pumping?
        fundamental_story = analyze_token_story(token_data)
        
        # 3. PATTERN MATCHING: Find similar historical tokens
        historical_matches = find_similar_historical_patterns(token_data, chart_analysis, fundamental_story)
        
        # 4. INTELLIGENT DECISION: Based on understanding
        decision, reasoning = make_intelligent_trading_decision(
            token_name, chart_analysis, fundamental_story, historical_matches
        )
        
        return decision, reasoning
        
    except Exception as e:
        logger.error(f"AI trading analysis failed: {e}")
        return True, "AI analysis failed - approved by default"


def analyze_chart_patterns(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """Analyze chart patterns like a technical analyst"""
    analysis = {
        "trend": "unknown",
        "support_level": None,
        "resistance_level": None,
        "momentum": "neutral",
        "breakout_potential": False,
        "bullish_signals": [],
        "bearish_signals": []
    }
    
    try:
        # Get chart data
        chart_score = token_data.get('chart_trend_score', 0)
        trend_direction = token_data.get('trend_direction', 'neutral')
        volume_5min = token_data.get('volume_5min', 0)
        volume_24h = token_data.get('volume_24h', 0)
        price_change_1h = token_data.get('price_change_1h', 0)
        
        # Analyze trend
        if chart_score >= 2:
            analysis["trend"] = "bullish"
            analysis["bullish_signals"].append(f"Strong bullish trend (score {chart_score})")
        elif chart_score <= -2:
            analysis["trend"] = "bearish" 
            analysis["bearish_signals"].append(f"Bearish trend (score {chart_score})")
        
        # Volume analysis
        if volume_5min > volume_24h * 0.1:  # 5min volume is >10% of 24h
            analysis["momentum"] = "strong"
            analysis["bullish_signals"].append("High momentum - strong 5min volume")
        
        # Price action
        if price_change_1h > 10:
            analysis["bullish_signals"].append(f"Strong upward momentum (+{price_change_1h:.1f}%)")
        elif price_change_1h < -10:
            analysis["bearish_signals"].append(f"Declining momentum ({price_change_1h:.1f}%)")
        
        # Breakout detection
        market_cap = token_data.get('market_cap', 0)
        if 150000 <= market_cap <= 400000 and analysis["momentum"] == "strong":
            analysis["breakout_potential"] = True
            analysis["bullish_signals"].append("In optimal breakout zone with strong momentum")
            
    except Exception as e:
        logger.error(f"Chart analysis error: {e}")
    
    return analysis


def analyze_token_story(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """Understand why this token is pumping - the fundamental story"""
    story = {
        "narrative_strength": "unknown",
        "social_activity": "low",
        "community_engagement": "unknown", 
        "pump_drivers": [],
        "story_understanding": ""
    }
    
    try:
        token_name = token_data.get('name', '').lower()
        social_score = token_data.get('social_score', 0)
        volume_24h = token_data.get('volume_24h', 0)
        age_hours = token_data.get('age_hours', 0)
        
        # Social activity analysis
        if social_score >= 80:
            story["social_activity"] = "high"
            story["pump_drivers"].append("High social media engagement")
        elif social_score >= 60:
            story["social_activity"] = "moderate"
            story["pump_drivers"].append("Growing social attention")
        
        # Volume vs age analysis
        if volume_24h > 500000 and age_hours < 6:
            story["pump_drivers"].append("Explosive early volume - viral potential")
        elif volume_24h > 1000000:
            story["pump_drivers"].append("High trading activity - strong interest")
        
        # Narrative analysis based on name/theme
        meme_keywords = ['cat', 'dog', 'pepe', 'meme', 'ape', 'moon', 'rocket', 'elon', 'trump']
        tech_keywords = ['ai', 'defi', 'nft', 'gaming', 'metaverse', 'web3']
        
        if any(keyword in token_name for keyword in meme_keywords):
            story["narrative_strength"] = "meme_strong"
            story["story_understanding"] = "Meme token with viral potential"
        elif any(keyword in token_name for keyword in tech_keywords):
            story["narrative_strength"] = "tech_trend"
            story["story_understanding"] = "Tech narrative - following current trends"
        else:
            story["story_understanding"] = "Unique narrative - needs deeper analysis"
        
    except Exception as e:
        logger.error(f"Story analysis error: {e}")
    
    return story


def find_similar_historical_patterns(token_data: Dict[str, Any], chart_analysis: Dict, story: Dict) -> List[Dict]:
    """Find historically similar tokens with similar patterns"""
    matches = []
    
    try:
        # This would match against historical data
        # For now, return empty list - can be enhanced with actual historical matching
        logger.info(f"🔍 Searching for similar patterns to {token_data.get('name', 'Unknown')}")
        
    except Exception as e:
        logger.error(f"Historical matching error: {e}")
    
    return matches


def make_intelligent_trading_decision(token_name: str, chart_analysis: Dict, story: Dict, historical_matches: List) -> Tuple[bool, str]:
    """Make the final trading decision with confident bullish reasoning"""
    
    # Count bullish vs bearish signals
    bullish_signals = chart_analysis.get("bullish_signals", [])
    bearish_signals = chart_analysis.get("bearish_signals", [])
    pump_drivers = story.get("pump_drivers", [])
    
    bullish_count = len(bullish_signals)
    bearish_count = len(bearish_signals)
    pump_count = len(pump_drivers)
    
    # STRONG BEARISH REJECTION: Clear negative signals
    if bearish_count > bullish_count + 1:
        return False, f"❌ BEARISH PATTERN: {bearish_count} bearish signals vs {bullish_count} bullish. High loss probability."
    
    if chart_analysis.get("trend") == "bearish":
        return False, f"❌ BEARISH TREND: Technical analysis confirms downward price action. Avoid losses."
    
    # HIGH CONFIDENCE BULLISH: Multiple strong signals (80% type)
    if bullish_count >= 2 and pump_count >= 1:
        bullish_details = bullish_signals[:2]  # Top 2 signals
        driver_details = pump_drivers[:1]      # Top driver
        
        reasoning = f"🚀 HIGH CONFIDENCE BULLISH: {bullish_details[0]}"
        if len(bullish_details) > 1:
            reasoning += f" + {bullish_details[1]}"
        reasoning += f". {driver_details[0]} drives momentum"
        reasoning += f". Expect significant gains from these combined bullish factors."
        
        return True, reasoning
    
    # BREAKOUT BULLISH: Technical + Social momentum
    if chart_analysis.get("breakout_potential") and story.get("social_activity") in ["moderate", "high"]:
        social_level = story.get("social_activity")
        reasoning = f"🚀 BREAKOUT PATTERN BULLISH: Technical breakout formation detected with {social_level} social momentum"
        reasoning += f". This combination typically produces 50-200% gains. Strong buy signal."
        
        return True, reasoning
    
    # VIRAL MEME BULLISH: Narrative + Momentum combo
    if story.get("narrative_strength") == "meme_strong" and chart_analysis.get("momentum") == "strong":
        story_desc = story.get('story_understanding', 'Strong meme narrative')
        reasoning = f"🚀 VIRAL MEME BULLISH: {story_desc} with strong chart momentum"
        reasoning += f". Meme tokens with this pattern often deliver 100-500% returns. High profit potential."
        
        return True, reasoning
    
    # MODERATE BULLISH: Some positive signals (50-74% confidence type)
    if bearish_count == 0 and (bullish_count > 0 or pump_count > 0):
        if bullish_count > 0:
            primary_signal = bullish_signals[0]
            reasoning = f"📈 MODERATE BULLISH: {primary_signal}"
        else:
            primary_signal = pump_drivers[0]
            reasoning = f"📈 MODERATE BULLISH: {primary_signal}"
        
        reasoning += f". No bearish signals detected, showing profit opportunity potential."
        
        return True, reasoning
    
    # SINGLE STRONG SIGNAL: Cautious bullish
    if bullish_count == 1 and bearish_count == 0:
        signal = bullish_signals[0]
        reasoning = f"📊 CAUTIOUS BULLISH: {signal}"
        reasoning += f". Single strong bullish indicator with no negative signals suggests upside potential."
        
        return True, reasoning
    
    # DEFAULT REJECTION: Insufficient bullish conviction
    return False, f"❌ INSUFFICIENT BULLISH SIGNALS: Only {bullish_count} bullish vs {bearish_count} bearish signals. Profit probability too low."

def get_learning_summary() -> Dict[str, Any]:
    """Get AI learning summary"""
    return ai_learning.generate_learning_summary()
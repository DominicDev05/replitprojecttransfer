#!/usr/bin/env python3
"""
Comprehensive Rejection Tracker

Tracks ALL rejected tokens and monitors their actual performance to create
complete learning data for the AI system.
"""

import os
import json
import requests
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
import asyncio
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("comprehensive_rejection_tracker")

class ComprehensiveRejectionTracker:
    """Tracks all rejected tokens and their actual performance outcomes"""
    
    def __init__(self):
        self.rejection_data_dir = "rejection_data"
        self.learning_dir = "ai_learning"
        self.outcome_cache = {}
        
        # Ensure directories exist
        os.makedirs(self.rejection_data_dir, exist_ok=True)
        os.makedirs(self.learning_dir, exist_ok=True)
        
        logger.info("🔍 Comprehensive Rejection Tracker initialized")
    
    def get_token_current_price(self, token_address: str) -> Optional[float]:
        """Get current token price using DexScreener API"""
        try:
            # Check cache first (avoid repeated API calls)
            if token_address in self.outcome_cache:
                cache_entry = self.outcome_cache[token_address]
                if (datetime.now() - datetime.fromisoformat(cache_entry["timestamp"])).seconds < 3600:
                    return cache_entry["price"]
            
            url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                pairs = data.get("pairs", [])
                if pairs:
                    # Get highest liquidity pair
                    best_pair = max(pairs, key=lambda x: float(x.get("liquidity", {}).get("usd", 0)))
                    current_price = best_pair.get("priceUsd")
                    if current_price:
                        price_float = float(current_price)
                        
                        # Cache the result
                        self.outcome_cache[token_address] = {
                            "price": price_float,
                            "timestamp": datetime.now().isoformat()
                        }
                        
                        return price_float
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting price for {token_address[:8]}...: {e}")
            return None
    
    def calculate_token_roi(self, token_data: Dict[str, Any]) -> Optional[float]:
        """Calculate ROI for a rejected token"""
        try:
            token_address = token_data.get("token_address", "")
            historical_price = token_data.get("price", 0)
            
            if not token_address or historical_price <= 0:
                return None
            
            current_price = self.get_token_current_price(token_address)
            if current_price is None:
                return None
            
            roi = ((current_price - historical_price) / historical_price) * 100
            return roi
            
        except Exception as e:
            logger.error(f"Error calculating ROI for {token_data.get('token_name', 'Unknown')}: {e}")
            return None
    
    def load_recent_rejections(self, days_back: int = 7) -> List[Dict[str, Any]]:
        """Load rejected tokens from recent days"""
        all_rejections = []
        
        for days_ago in range(days_back):
            date = (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")
            rejections_file = os.path.join(self.rejection_data_dir, f"rejections_{date}.json")
            
            if os.path.exists(rejections_file):
                try:
                    with open(rejections_file, 'r') as f:
                        content = f.read().strip()
                        if content:
                            lines = content.split('\n')
                            for line in lines:
                                if line.strip():
                                    try:
                                        rejection = json.loads(line.strip())
                                        all_rejections.append(rejection)
                                    except json.JSONDecodeError:
                                        continue
                except Exception as e:
                    logger.error(f"Error reading {rejections_file}: {e}")
        
        logger.info(f"📊 Loaded {len(all_rejections)} rejected tokens from last {days_back} days")
        return all_rejections
    
    def categorize_rejection_outcome(self, roi: float) -> Tuple[str, str]:
        """Categorize rejection outcome into decision matrix quadrants"""
        if roi > 10:
            decision_type = "false_negative"  # Should have accepted (missed opportunity)
            performance = "profitable"
        elif roi < -50:
            decision_type = "true_negative"   # Correctly rejected (saved from major loss)
            performance = "major_loss"
        elif roi < 0:
            decision_type = "true_negative"   # Correctly rejected (saved from loss)
            performance = "loss"
        else:
            decision_type = "true_negative"   # Correctly rejected (saved from small gain/break-even)
            performance = "minimal_gain"
        
        return decision_type, performance
    
    def extract_rejection_patterns(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract learnable patterns from rejected token data"""
        patterns = {}
        
        try:
            # Market cap patterns
            mc = token_data.get("market_cap", 0)
            if mc < 100000:
                patterns["mc_tier"] = "micro"
            elif mc < 250000:
                patterns["mc_tier"] = "small"
            elif mc < 400000:
                patterns["mc_tier"] = "medium"
            else:
                patterns["mc_tier"] = "large"
            
            # Liquidity patterns
            liquidity = token_data.get("liquidity", 0)
            if liquidity < 30000:
                patterns["liq_tier"] = "very_low"
            elif liquidity < 60000:
                patterns["liq_tier"] = "low"
            elif liquidity < 100000:
                patterns["liq_tier"] = "medium"
            else:
                patterns["liq_tier"] = "high"
            
            # Volume/MC ratio patterns
            vol_mc_ratio = token_data.get("volume_mc_ratio", 0)
            if vol_mc_ratio < 1:
                patterns["vol_ratio"] = "low"
            elif vol_mc_ratio < 3:
                patterns["vol_ratio"] = "normal"
            elif vol_mc_ratio < 6:
                patterns["vol_ratio"] = "elevated"
            else:
                patterns["vol_ratio"] = "extreme"
            
            # Age patterns
            age = token_data.get("token_age_hours", 0)
            if age < 1:
                patterns["age_tier"] = "ultra_new"
            elif age < 4:
                patterns["age_tier"] = "very_new"
            elif age < 12:
                patterns["age_tier"] = "new"
            elif age < 24:
                patterns["age_tier"] = "established"
            else:
                patterns["age_tier"] = "mature"
            
            # Rejection stage pattern
            patterns["rejection_stage"] = token_data.get("rejection_stage", "unknown")
            
            # Chart pattern (if available)
            if "chart_trend" in token_data:
                patterns["chart_trend"] = token_data["chart_trend"]
            
            return patterns
            
        except Exception as e:
            logger.error(f"Error extracting patterns: {e}")
            return {}
    
    def analyze_all_rejection_outcomes(self) -> Dict[str, Any]:
        """Analyze outcomes for ALL rejected tokens"""
        logger.info("🔍 Starting comprehensive rejection outcome analysis...")
        
        # Load recent rejections
        all_rejections = self.load_recent_rejections(days_back=7)
        
        if not all_rejections:
            logger.warning("No rejections found for analysis")
            return {}
        
        analysis_results = {
            "timestamp": datetime.now().isoformat(),
            "total_rejections": len(all_rejections),
            "analyzed_count": 0,
            "decision_matrix": {
                "true_negatives": [],      # Correctly rejected bad tokens
                "false_negatives": [],     # Wrongly rejected profitable tokens
            },
            "performance_summary": {
                "correct_rejections": 0,
                "incorrect_rejections": 0,
                "major_loss_prevented": 0,
                "opportunities_missed": 0,
                "total_roi_of_rejected": 0,
                "avg_roi_of_rejected": 0
            },
            "pattern_performance": {},
            "filter_effectiveness": {}
        }
        
        logger.info(f"📊 Analyzing {len(all_rejections)} rejected tokens...")
        
        for i, rejection in enumerate(all_rejections):
            try:
                token_name = rejection.get("token_name", "Unknown")
                token_address = rejection.get("token_address", "")
                
                if not token_address:
                    continue
                
                # Calculate current ROI
                roi = self.calculate_token_roi(rejection)
                if roi is None:
                    continue
                
                analysis_results["analyzed_count"] += 1
                analysis_results["performance_summary"]["total_roi_of_rejected"] += roi
                
                # Categorize the decision
                decision_type, performance_category = self.categorize_rejection_outcome(roi)
                
                # Extract patterns
                patterns = self.extract_rejection_patterns(rejection)
                
                # Create outcome record
                outcome_record = {
                    "token_name": token_name,
                    "token_address": token_address,
                    "rejection_reason": rejection.get("rejection_reason", "Unknown"),
                    "rejection_stage": rejection.get("rejection_stage", "Unknown"),
                    "rejection_timestamp": rejection.get("timestamp"),
                    "roi_achieved": roi,
                    "performance_category": performance_category,
                    "patterns": patterns,
                    "analysis_timestamp": datetime.now().isoformat()
                }
                
                # Add to decision matrix
                analysis_results["decision_matrix"][f"{decision_type}s"].append(outcome_record)
                
                # Update performance summary
                if decision_type == "true_negative":
                    analysis_results["performance_summary"]["correct_rejections"] += 1
                    if roi < -50:
                        analysis_results["performance_summary"]["major_loss_prevented"] += 1
                else:  # false_negative
                    analysis_results["performance_summary"]["incorrect_rejections"] += 1
                    analysis_results["performance_summary"]["opportunities_missed"] += 1
                
                # Update pattern performance tracking
                for pattern_key, pattern_value in patterns.items():
                    pattern_id = f"{pattern_key}_{pattern_value}"
                    
                    if pattern_id not in analysis_results["pattern_performance"]:
                        analysis_results["pattern_performance"][pattern_id] = {
                            "total_count": 0,
                            "profitable_rejections": 0,
                            "unprofitable_rejections": 0,
                            "total_roi": 0,
                            "avg_roi": 0,
                            "decision_accuracy": 0
                        }
                    
                    pattern_perf = analysis_results["pattern_performance"][pattern_id]
                    pattern_perf["total_count"] += 1
                    pattern_perf["total_roi"] += roi
                    pattern_perf["avg_roi"] = pattern_perf["total_roi"] / pattern_perf["total_count"]
                    
                    if roi > 10:
                        pattern_perf["profitable_rejections"] += 1
                    else:
                        pattern_perf["unprofitable_rejections"] += 1
                    
                    # Calculate accuracy (how often AI correctly rejects this pattern)
                    pattern_perf["decision_accuracy"] = (pattern_perf["unprofitable_rejections"] / pattern_perf["total_count"]) * 100
                
                # Update filter effectiveness
                filter_key = f"{rejection.get('rejection_stage', 'unknown')}_{rejection.get('rejection_reason', 'unknown')}"
                if filter_key not in analysis_results["filter_effectiveness"]:
                    analysis_results["filter_effectiveness"][filter_key] = {
                        "total_rejections": 0,
                        "correct_rejections": 0,
                        "missed_opportunities": 0,
                        "effectiveness_percentage": 0,
                        "avg_roi_of_rejected": 0,
                        "total_roi": 0
                    }
                
                filter_eff = analysis_results["filter_effectiveness"][filter_key]
                filter_eff["total_rejections"] += 1
                filter_eff["total_roi"] += roi
                filter_eff["avg_roi_of_rejected"] = filter_eff["total_roi"] / filter_eff["total_rejections"]
                
                if decision_type == "true_negative":
                    filter_eff["correct_rejections"] += 1
                else:
                    filter_eff["missed_opportunities"] += 1
                
                filter_eff["effectiveness_percentage"] = (filter_eff["correct_rejections"] / filter_eff["total_rejections"]) * 100
                
                # Log individual results
                status_icon = "✅" if decision_type == "true_negative" else "❌"
                logger.info(f"{status_icon} {token_name}: {roi:+.1f}% ({decision_type.replace('_', ' ').title()})")
                
                # Rate limiting
                time.sleep(0.5)
                
            except Exception as e:
                logger.error(f"Error analyzing rejection {rejection.get('token_name', 'Unknown')}: {e}")
        
        # Calculate final metrics
        if analysis_results["analyzed_count"] > 0:
            analysis_results["performance_summary"]["avg_roi_of_rejected"] = (
                analysis_results["performance_summary"]["total_roi_of_rejected"] / 
                analysis_results["analyzed_count"]
            )
            
            # Overall decision accuracy
            correct = analysis_results["performance_summary"]["correct_rejections"]
            total = analysis_results["analyzed_count"]
            analysis_results["performance_summary"]["decision_accuracy_percentage"] = (correct / total) * 100
        
        # Save analysis results
        self.save_analysis_results(analysis_results)
        
        # Log summary
        self.log_analysis_summary(analysis_results)
        
        return analysis_results
    
    def save_analysis_results(self, results: Dict[str, Any]):
        """Save comprehensive analysis results"""
        try:
            # Save detailed results with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            results_file = os.path.join(self.learning_dir, f"comprehensive_analysis_{timestamp}.json")
            
            with open(results_file, 'w') as f:
                json.dump(results, f, indent=2)
            
            # Save latest results
            with open(os.path.join(self.learning_dir, "latest_comprehensive_analysis.json"), 'w') as f:
                json.dump(results, f, indent=2)
            
            logger.info(f"💾 Comprehensive analysis saved to {results_file}")
            
        except Exception as e:
            logger.error(f"Error saving analysis results: {e}")
    
    def log_analysis_summary(self, results: Dict[str, Any]):
        """Log comprehensive analysis summary"""
        perf = results["performance_summary"]
        
        logger.info("🧠 COMPREHENSIVE REJECTION ANALYSIS COMPLETE")
        logger.info(f"   📊 Total analyzed: {results['analyzed_count']}")
        logger.info(f"   ✅ Correct rejections: {perf['correct_rejections']}")
        logger.info(f"   ❌ Missed opportunities: {perf['incorrect_rejections']}")
        logger.info(f"   🛡️ Major losses prevented: {perf['major_loss_prevented']}")
        logger.info(f"   📈 Average ROI of rejected: {perf['avg_roi_of_rejected']:+.1f}%")
        logger.info(f"   🎯 Decision accuracy: {perf['decision_accuracy_percentage']:.1f}%")

# Global instance
comprehensive_tracker = ComprehensiveRejectionTracker()

def run_comprehensive_analysis():
    """Main function to run comprehensive rejection analysis"""
    return comprehensive_tracker.analyze_all_rejection_outcomes()

if __name__ == "__main__":
    run_comprehensive_analysis()
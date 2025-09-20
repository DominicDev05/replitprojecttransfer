#!/usr/bin/env python3
"""
User Success Criteria Evaluator

Based on detailed user evaluation of 29 tokens, this implements the user's practical
approach to defining "successful" signals focused on profit opportunity timing.

USER'S SUCCESS PATTERN:
✅ SUCCESS: Good entry timing before pump, sufficient profit opportunity window
❌ FAILURE: Entry at ATH/after pump, no profit opportunity, immediate rugs
✅❌ MIXED: Profitable but risky/concerning patterns

Key insight: User cares about PRACTICAL exit opportunities, not long-term sustainability
"""

import json
import logging
from typing import Dict, Any, List
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("user_success_evaluator")

class UserSuccessCriteriaEvaluator:
    """
    Evaluates tokens based on the user's practical success criteria learned from their evaluations
    """
    
    def __init__(self):
        self.user_evaluations = self._load_user_examples()
        logger.info("🎯 User Success Criteria Evaluator initialized")
        logger.info("📊 Learning from user's practical profit-opportunity approach")
    
    def _load_user_examples(self) -> Dict[str, Any]:
        """Load the user's manual evaluations as training examples"""
        return {
            # ✅ CLEAR SUCCESSES (12 tokens)
            "clear_successes": [
                {"symbol": "NUNU", "entry_mc": 383000, "current_mc": 4880000, "high_mc": 8000000, "reason": "VERY PROFITABLE, excellent timing"},
                {"symbol": "PRE-RICH", "entry_mc": 220000, "current_mc": 34000, "high_mc": 800000, "reason": "Good entry, profitable but fast pump-dump"},
                {"symbol": "WLM", "entry_mc": 157000, "current_mc": 46000, "high_mc": 1180000, "reason": "VERY GOOD CALL, early potential recognition"},
                {"symbol": "POLYAGENT", "entry_mc": 319000, "current_mc": 1170000, "high_mc": 2000000, "reason": "Very good call, still strong"},
                {"symbol": "PEP", "entry_mc": 239000, "current_mc": 1060000, "high_mc": 4000000, "reason": "Perfect call, zero complaints"},
                {"symbol": "STKE", "entry_mc": 229000, "current_mc": 11000, "high_mc": 650000, "reason": "Very good entry, good profits"},
                {"symbol": "JUSTICE", "entry_mc": 154000, "current_mc": 21000, "high_mc": 600000, "reason": "Good entry, users could take profits"},
                {"symbol": "MM", "entry_mc": 217000, "current_mc": 604000, "high_mc": 2880000, "reason": "PERFECT CALL, excellent timing"},
                {"symbol": "baguette", "entry_mc": 189000, "current_mc": 60000, "high_mc": 3000000, "reason": "VERY GOOD CALL, pumped day later"},
                {"symbol": "Pfpl", "entry_mc": 177000, "current_mc": 119000, "high_mc": 700000, "reason": "PERFECT ENTRY, big profits"},
                {"symbol": "Tulpa", "entry_mc": 314000, "current_mc": 560000, "high_mc": 560000, "reason": "Good signal, profitable"},
                {"symbol": "HIEN", "entry_mc": 142000, "current_mc": 526000, "high_mc": 1000000, "reason": "Very good call, lots of profit time"}
            ],
            
            # ✅❌ MIXED RESULTS (4 tokens)
            "mixed_results": [
                {"symbol": "Solana", "entry_mc": 459000, "current_mc": 6900, "high_mc": 1200000, "reason": "Profitable but manipulated/unsafe"},
                {"symbol": "HYUNDAO", "entry_mc": 352000, "current_mc": 5200, "high_mc": 420000, "reason": "Only 15% profit for small time"},
                {"symbol": "YEE", "entry_mc": 408000, "current_mc": 27000, "high_mc": 950000, "reason": "Good entry but concerning insider dump"},
                {"symbol": "SOLCAT", "entry_mc": 412000, "current_mc": 165000, "high_mc": 650000, "reason": "Fast up and down, hard to catch"}
            ],
            
            # ❌ CLEAR FAILURES (13 tokens)
            "clear_failures": [
                {"symbol": "SAM", "entry_mc": 400000, "current_mc": 100000, "high_mc": 800000, "reason": "Called AFTER the pump"},
                {"symbol": "USELESS", "entry_mc": 264000, "current_mc": 8000, "high_mc": 264000, "reason": "Clear rug, never profitable"},
                {"symbol": "BAGWORKER", "entry_mc": 292000, "current_mc": 53000, "high_mc": 318000, "reason": "No red flags but didn't work out"},
                {"symbol": "MORPH", "entry_mc": 198000, "current_mc": 78000, "high_mc": 138000, "reason": "Suspicious candles, never recovered"},
                {"symbol": "CAL", "entry_mc": 292000, "current_mc": 7900, "high_mc": 325000, "reason": "Little to no profits"},
                {"symbol": "W Coin", "entry_mc": 290000, "current_mc": 12000, "high_mc": 290000, "reason": "Invested after pump and hype"},
                {"symbol": "trash", "entry_mc": 412000, "current_mc": 8000, "high_mc": 412000, "reason": "Invested after hype, very risky"},
                {"symbol": "FAREWELL", "entry_mc": 168000, "current_mc": 6000, "high_mc": 168000, "reason": "Rug pull, everyone sold"},
                {"symbol": "HAKU", "entry_mc": 167000, "current_mc": 10000, "high_mc": 167000, "reason": "Entry at ATH, never profitable"},
                {"symbol": "MONITOR", "entry_mc": 202000, "current_mc": 80000, "high_mc": 270000, "reason": "Little time to take profits"},
                {"symbol": "ORG", "entry_mc": 405000, "current_mc": 5000, "high_mc": 405000, "reason": "Bought at very top, rug"},
                {"symbol": "Dobby", "entry_mc": 170000, "current_mc": 6000, "high_mc": 170000, "reason": "Bought at top, everyone sold"},
                {"symbol": "Panda", "entry_mc": 153000, "current_mc": 159000, "high_mc": 300000, "reason": "Hard to take profits, mostly red"}
            ]
        }
    
    def evaluate_token_by_user_criteria(self, token_data: Dict[str, Any], roi_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate a token using the user's practical success criteria
        
        USER'S SUCCESS FACTORS:
        1. Good entry timing (before pump, not after)
        2. Sufficient profit opportunity (2x+ from entry)
        3. Reasonable time window to exit (hours to days)
        4. Avoid ATH entries and immediate rugs
        """
        
        entry_mc = token_data.get("market_cap", 0)
        final_roi = roi_data.get("final_roi", 0)
        max_roi = roi_data.get("max_roi", 0)
        holding_time_hours = roi_data.get("holding_time_minutes", 0) / 60
        exit_reason = roi_data.get("exit_reason", "")
        
        # Calculate metrics similar to user's analysis
        profit_multiplier = (max_roi / 100) + 1 if max_roi > 0 else 1  # e.g., 300% ROI = 4x
        profit_window_score = min(holding_time_hours / 24, 1.0)  # Normalize to 0-1 over 24 hours
        
        # USER PATTERN ANALYSIS
        
        # ❌ IMMEDIATE FAILURES (like user's clear failures)
        if exit_reason in ["rug_pull", "liquidity_removed"]:
            return self._create_evaluation("failure", "clear_rug", "Rug pull - matches user failure pattern")
        
        if max_roi <= 5:  # No meaningful pump
            return self._create_evaluation("failure", "no_pump", "No pump/profit opportunity - matches user failure pattern")
        
        if final_roi < -50:  # Major loss
            return self._create_evaluation("failure", "major_loss", "Major loss - matches user failure pattern")
        
        # ✅ SUCCESS PATTERNS (like user's successes) - FIXED: Relaxed time requirements per architect
        if profit_multiplier >= 3.0:  # 3x+ profits - immediate success regardless of time
            return self._create_evaluation("success", "excellent", f"Excellent: {profit_multiplier:.1f}x profits, {holding_time_hours:.1f}h window")
        
        # Handle missing time data - if high ROI but no time data, still consider success
        if profit_multiplier >= 2.0 and holding_time_hours == 0:  # High ROI but no time data
            return self._create_evaluation("success", "high_roi_no_time", f"Success: {profit_multiplier:.1f}x profits (time data missing but high ROI)")
        
        if profit_multiplier >= 2.0 and holding_time_hours >= 0.25:  # 2x+ profits with 15+ min window
            return self._create_evaluation("success", "good", f"Good: {profit_multiplier:.1f}x profits, {holding_time_hours:.1f}h window")
        
        # Handle brief but profitable spikes
        if profit_multiplier >= 2.0 and holding_time_hours < 0.25:  # Brief spike < 15 min
            return self._create_evaluation("mixed", "brief_spike", f"Mixed: {profit_multiplier:.1f}x profits but very brief window (<15min)")
        
        # ✅❌ MIXED PATTERNS (profitable but concerning) - FIXED: Lowered requirements  
        if profit_multiplier >= 1.5 and holding_time_hours >= 0.25:  # 1.5x+ with 15+ min window
            if holding_time_hours >= 2 and profit_multiplier >= 1.8:  # Promote longer holds
                return self._create_evaluation("success", "adequate", f"Adequate: {profit_multiplier:.1f}x profits with good window")
            else:
                return self._create_evaluation("mixed", "brief_profit", f"Mixed: {profit_multiplier:.1f}x profits but brief window")
        
        # ❌ INSUFFICIENT PROFIT PATTERNS
        if profit_multiplier < 1.2:  # Less than 20% profit potential
            return self._create_evaluation("failure", "insufficient_profit", "Insufficient profit opportunity")
        
        # Default to mixed for unclear cases
        return self._create_evaluation("mixed", "unclear", f"Unclear pattern: {profit_multiplier:.1f}x profits, {holding_time_hours:.1f}h")
    
    def _create_evaluation(self, category: str, subcategory: str, reason: str) -> Dict[str, Any]:
        """Create standardized evaluation result"""
        return {
            "user_success_category": category,  # success, mixed, failure
            "subcategory": subcategory,
            "reason": reason,
            "is_user_success": category == "success",
            "is_user_mixed": category == "mixed", 
            "is_user_failure": category == "failure",
            "evaluation_timestamp": datetime.now().isoformat()
        }
    
    def get_success_stats(self) -> Dict[str, Any]:
        """Get user's example success statistics"""
        total_examples = len(self.user_evaluations["clear_successes"]) + \
                        len(self.user_evaluations["mixed_results"]) + \
                        len(self.user_evaluations["clear_failures"])
        
        clear_successes = len(self.user_evaluations["clear_successes"])
        mixed_results = len(self.user_evaluations["mixed_results"])
        
        return {
            "total_evaluated": total_examples,
            "clear_successes": clear_successes,
            "mixed_results": mixed_results,
            "clear_failures": len(self.user_evaluations["clear_failures"]),
            "clear_success_rate": clear_successes / total_examples * 100,
            "success_including_mixed_rate": (clear_successes + mixed_results) / total_examples * 100,
            "user_approach": "Practical profit-opportunity timing over long-term sustainability"
        }

# Global instance
user_evaluator = UserSuccessCriteriaEvaluator()

def evaluate_with_user_criteria(token_data: Dict[str, Any], roi_data: Dict[str, Any]) -> Dict[str, Any]:
    """Convenience function to evaluate using user's criteria"""
    return user_evaluator.evaluate_token_by_user_criteria(token_data, roi_data)
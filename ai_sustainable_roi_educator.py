#!/usr/bin/env python3
"""
AI Sustainable ROI Educator & Historical Data Auditor

This module educates the AI learning system about the true definition of successful tokens:
- Sustained gains for hours, not brief spikes
- Proper security (liquidity locked, non-mintable)
- No rug pulls or pump-and-dumps

It then audits historical data to remove misleading "successful" patterns.
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sustainable_roi_educator")

class SustainableROIEducator:
    """Educates AI system about sustainable ROI and audits historical data"""
    
    def __init__(self):
        self.buy_outcomes_path = "ai_learning/buy_outcomes.json"
        self.exit_outcomes_path = "ai_learning/exit_outcomes.json" 
        self.audit_results_path = "ai_learning/audit_results.json"
        
    def educate_ai_about_sustainable_roi(self):
        """
        Create educational content for AI about what constitutes truly successful tokens
        """
        logger.info("🎓 EDUCATING AI: Sustainable ROI Definition")
        
        sustainable_roi_definition = {
            "timestamp": datetime.now().isoformat(),
            "critical_understanding": {
                "title": "SUSTAINABLE ROI vs PUMP-AND-DUMP",
                "description": "True successful tokens maintain gains for hours, not minutes"
            },
            "success_criteria": {
                "sustained_gains": {
                    "description": "Token must maintain 30%+ gains for at least 2-3 hours",
                    "why": "Brief spikes followed by crashes are not profitable trades"
                },
                "security_requirements": {
                    "liquidity_locked": "REQUIRED - prevents rug pulls",
                    "non_mintable": "REQUIRED - prevents dilution dumps", 
                    "low_concentration": "REQUIRED - prevents whale dumps",
                    "description": "Security filters protect against scams, should NOT be relaxed"
                },
                "exit_viability": {
                    "description": "Must be able to actually exit with profits",
                    "warning": "Tokens that spike then crash leave no exit opportunity"
                }
            },
            "failure_patterns_to_avoid": {
                "pump_and_dump": {
                    "pattern": "150K MC → 250K MC (spike) → 80K MC (crash)",
                    "timeframe": "Within 2-3 hours",
                    "result": "Loss despite temporary gains"
                },
                "rug_pulls": {
                    "pattern": "Liquidity removed, token becomes worthless",
                    "indicators": ["No liquidity lock", "Mintable tokens", "High concentration"]
                },
                "fake_success": {
                    "description": "Tokens that show +96% ROI but then crash -80%",
                    "reality": "These are NOT successful trades"
                }
            },
            "quality_over_quantity": {
                "principle": "Few high-quality signals > Many risky signals",
                "target": "1-3 truly sustainable tokens daily",
                "avoid": "Chasing quick pumps that lead to losses"
            }
        }
        
        # Save education content
        with open("ai_learning/sustainable_roi_education.json", "w") as f:
            json.dump(sustainable_roi_definition, f, indent=2)
            
        logger.info("✅ AI Education content saved to sustainable_roi_education.json")
        return sustainable_roi_definition
    
    def load_historical_data(self) -> Tuple[List[Dict], List[Dict]]:
        """Load existing historical outcomes data"""
        logger.info("📚 Loading historical buy and exit outcomes")
        
        buy_outcomes = []
        exit_outcomes = []
        
        try:
            with open(self.buy_outcomes_path, "r") as f:
                buy_outcomes = json.load(f)
            logger.info(f"Loaded {len(buy_outcomes)} buy outcomes")
        except FileNotFoundError:
            logger.warning("No buy outcomes file found")
        except json.JSONDecodeError:
            logger.error("Error reading buy outcomes file")
            
        try:
            with open(self.exit_outcomes_path, "r") as f:
                exit_outcomes = json.load(f)
            logger.info(f"Loaded {len(exit_outcomes)} exit outcomes")
        except FileNotFoundError:
            logger.warning("No exit outcomes file found")
        except json.JSONDecodeError:
            logger.error("Error reading exit outcomes file")
            
        return buy_outcomes, exit_outcomes
    
    def identify_unsustainable_tokens(self, buy_outcomes: List[Dict]) -> List[Dict]:
        """
        Analyze historical data to identify tokens that were pump-and-dumps or rug pulls
        """
        logger.info("🔍 AUDITING: Identifying unsustainable tokens in historical data")
        
        unsustainable_tokens = []
        
        for outcome in buy_outcomes:
            token_name = outcome.get("token_name", "Unknown")
            symbol = outcome.get("symbol", "?")
            
            # Check for pump-and-dump patterns
            is_unsustainable = False
            reasons = []
            
            # Pattern 1: Big spike followed by crash
            if self._has_pump_dump_pattern(outcome):
                is_unsustainable = True
                reasons.append("Pump-and-dump pattern detected")
            
            # Pattern 2: Security red flags
            security_issues = self._check_security_red_flags(outcome)
            if security_issues:
                is_unsustainable = True
                reasons.extend(security_issues)
            
            # Pattern 3: Unsustainable timeframes
            if self._has_unsustainable_timeframe(outcome):
                is_unsustainable = True
                reasons.append("Gains not sustained for sufficient time")
            
            if is_unsustainable:
                unsustainable_tokens.append({
                    "token_name": token_name,
                    "symbol": symbol,
                    "outcome": outcome,
                    "reasons": reasons,
                    "audit_timestamp": datetime.now().isoformat()
                })
                logger.warning(f"❌ FLAGGED: {token_name} ({symbol}) - {', '.join(reasons)}")
        
        logger.info(f"🚨 Found {len(unsustainable_tokens)} potentially unsustainable tokens")
        return unsustainable_tokens
    
    def _has_pump_dump_pattern(self, outcome: Dict) -> bool:
        """Check if outcome shows pump-and-dump pattern"""
        
        # Look for high initial gains followed by crashes
        roi_10m = outcome.get("roi_10m", 0)
        roi_30m = outcome.get("roi_30m", 0) 
        roi_1h = outcome.get("roi_1h", 0)
        roi_24h = outcome.get("roi_24h", 0)
        
        # Pattern: Quick spike then crash
        if roi_10m > 50 and roi_1h < 10:  # 50%+ spike, then down to <10%
            return True
            
        if roi_30m > 30 and roi_24h < -20:  # 30%+ gain, then -20% loss
            return True
            
        # Pattern: Massive spike then disappear
        if roi_10m > 100 and roi_24h < 0:  # 100%+ spike, then negative
            return True
            
        return False
    
    def _check_security_red_flags(self, outcome: Dict) -> List[str]:
        """Check for security issues that indicate rug pull potential"""
        red_flags = []
        
        # Check for known security issues in outcome data
        token_data = outcome.get("token_data", {})
        
        # Mintable tokens are high risk
        if token_data.get("is_mintable", False):
            red_flags.append("Mintable token - high dilution risk")
        
        # No liquidity lock
        if not token_data.get("has_liquidity_lock", False):
            red_flags.append("No liquidity lock - rug pull risk")
        
        # High concentration
        holder_concentration = token_data.get("top_holder_percentage", 0)
        if holder_concentration > 35:
            red_flags.append(f"High concentration ({holder_concentration}%) - whale dump risk")
        
        return red_flags
    
    def _has_unsustainable_timeframe(self, outcome: Dict) -> bool:
        """Check if gains were not sustained for sufficient time"""
        
        # Need at least 2-3 hours of sustained gains
        roi_1h = outcome.get("roi_1h", 0)
        roi_3h = outcome.get("roi_3h", 0)  # If available
        roi_24h = outcome.get("roi_24h", 0)
        
        # If gained quickly but lost it within hours
        if roi_1h > 20 and roi_24h < 5:  # 20%+ gain, but only 5% after 24h
            return True
            
        return False
    
    def clean_historical_data(self, unsustainable_tokens: List[Dict]) -> Dict:
        """
        Remove unsustainable tokens from historical learning data
        """
        logger.info("🧹 CLEANING: Removing unsustainable tokens from AI learning data")
        
        buy_outcomes, exit_outcomes = self.load_historical_data()
        
        # Get addresses of tokens to remove
        addresses_to_remove = set()
        for token in unsustainable_tokens:
            token_address = token["outcome"].get("address")
            if token_address:
                addresses_to_remove.add(token_address)
        
        # Filter out unsustainable tokens
        clean_buy_outcomes = [
            outcome for outcome in buy_outcomes 
            if outcome.get("address") not in addresses_to_remove
        ]
        
        clean_exit_outcomes = [
            outcome for outcome in exit_outcomes
            if outcome.get("address") not in addresses_to_remove  
        ]
        
        # Save cleaned data
        with open(f"{self.buy_outcomes_path}.backup", "w") as f:
            json.dump(buy_outcomes, f, indent=2)
        
        with open(f"{self.exit_outcomes_path}.backup", "w") as f:
            json.dump(exit_outcomes, f, indent=2)
            
        with open(self.buy_outcomes_path, "w") as f:
            json.dump(clean_buy_outcomes, f, indent=2)
            
        with open(self.exit_outcomes_path, "w") as f:
            json.dump(clean_exit_outcomes, f, indent=2)
        
        cleaning_results = {
            "timestamp": datetime.now().isoformat(),
            "original_buy_outcomes": len(buy_outcomes),
            "original_exit_outcomes": len(exit_outcomes),
            "cleaned_buy_outcomes": len(clean_buy_outcomes),
            "cleaned_exit_outcomes": len(clean_exit_outcomes),
            "removed_tokens": len(unsustainable_tokens),
            "removed_addresses": list(addresses_to_remove),
            "backup_created": True
        }
        
        logger.info(f"✅ CLEANED: Removed {len(unsustainable_tokens)} unsustainable tokens")
        logger.info(f"   Buy outcomes: {len(buy_outcomes)} → {len(clean_buy_outcomes)}")
        logger.info(f"   Exit outcomes: {len(exit_outcomes)} → {len(clean_exit_outcomes)}")
        
        return cleaning_results
    
    def generate_audit_report(self, unsustainable_tokens: List[Dict], cleaning_results: Dict):
        """Generate comprehensive audit report"""
        
        audit_report = {
            "audit_timestamp": datetime.now().isoformat(),
            "summary": {
                "purpose": "Remove pump-and-dump and rug pull tokens from AI learning data",
                "sustainable_roi_definition": "Tokens must maintain 30%+ gains for 2-3+ hours with proper security",
                "total_flagged": len(unsustainable_tokens),
                "data_cleaned": True
            },
            "flagged_tokens": unsustainable_tokens,
            "cleaning_results": cleaning_results,
            "ai_learning_improvements": {
                "before": "AI learned from tokens that spiked then crashed (false positives)",
                "after": "AI now learns only from truly sustainable profitable patterns",
                "impact": "Higher quality signals, fewer rug pulls, sustainable profits"
            }
        }
        
        with open(self.audit_results_path, "w") as f:
            json.dump(audit_report, f, indent=2)
            
        logger.info(f"📊 AUDIT REPORT: Saved comprehensive audit to {self.audit_results_path}")
        return audit_report

def run_ai_education_and_audit():
    """Main function to educate AI and audit historical data"""
    
    logger.info("🚀 STARTING AI EDUCATION & HISTORICAL DATA AUDIT")
    logger.info("=" * 60)
    
    educator = SustainableROIEducator()
    
    # Step 1: Educate AI about sustainable ROI
    logger.info("\n📚 STEP 1: Educating AI about sustainable ROI definition")
    sustainable_roi_def = educator.educate_ai_about_sustainable_roi()
    
    # Step 2: Load and audit historical data
    logger.info("\n🔍 STEP 2: Auditing historical data for unsustainable tokens")
    buy_outcomes, exit_outcomes = educator.load_historical_data()
    
    if not buy_outcomes:
        logger.warning("⚠️  No historical buy outcomes found - nothing to audit")
        return
    
    # Step 3: Identify unsustainable tokens
    unsustainable_tokens = educator.identify_unsustainable_tokens(buy_outcomes)
    
    # Step 4: Clean the data
    logger.info("\n🧹 STEP 3: Cleaning historical data")
    cleaning_results = educator.clean_historical_data(unsustainable_tokens)
    
    # Step 5: Generate audit report
    logger.info("\n📊 STEP 4: Generating audit report")
    audit_report = educator.generate_audit_report(unsustainable_tokens, cleaning_results)
    
    # Summary
    logger.info("\n✅ AI EDUCATION & AUDIT COMPLETE!")
    logger.info("=" * 40)
    logger.info(f"🎓 AI educated about sustainable ROI definition")
    logger.info(f"🧹 Removed {len(unsustainable_tokens)} unsustainable tokens")
    logger.info(f"📊 Generated comprehensive audit report")
    logger.info(f"🚀 AI now learns from truly sustainable profitable patterns only")

if __name__ == "__main__":
    run_ai_education_and_audit()
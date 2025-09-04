#!/usr/bin/env python3
"""
Multi-Factor Risk Analysis System
Replaces hard conviction banning with intelligent risk assessment
"""

import logging
from typing import Dict, Any, Tuple
from datetime import datetime

# Configure logging
logger = logging.getLogger("risk_analysis")

class MultiFactorRiskAnalyzer:
    """
    Intelligent risk analysis system that evaluates multiple factors
    instead of using rigid rejection rules
    """
    
    def __init__(self):
        """Initialize risk analysis system"""
        self.risk_thresholds = {
            "sniper_max": 3,      # 0-3 points = SNIPER signal
            "early_entry_max": 5, # 4-5 points = EARLY_ENTRY signal  
            "reject_min": 6       # 6+ points = REJECT
        }
        logger.info("🎯 Multi-Factor Risk Analyzer initialized")
    
    def evaluate_signal_risk(self, token_data: Dict[str, Any], enhanced_conviction: int) -> Tuple[bool, str]:
        """
        Comprehensive risk evaluation using multiple factors
        
        Args:
            token_data: Complete token information
            enhanced_conviction: Conviction score from system
            
        Returns:
            Tuple of (should_proceed: bool, result: str)
            result is either signal_type (SNIPER/EARLY_ENTRY) or rejection_reason
        """
        try:
            token_name = token_data.get('name', 'Unknown')
            risk_score = 0
            risk_factors = []
            
            # Factor 1: Conviction Score Risk (weighted, not banned)
            if enhanced_conviction >= 12:
                risk_score += 3
                risk_factors.append(f"High conviction {enhanced_conviction}/12")
                logger.info(f"⚠️ RISK FACTOR: {token_name} - High conviction score {enhanced_conviction}")
            elif enhanced_conviction == 11:
                risk_score += 1  # Even the "sweet spot" has slight risk
                risk_factors.append(f"Moderate conviction {enhanced_conviction}/12")
            
            # Factor 2: Market Fundamentals Risk
            market_cap = float(token_data.get("market_cap", 0))
            liquidity = float(token_data.get("liquidity", 0))
            liquidity_ratio = liquidity / market_cap if market_cap > 0 else 0
            
            if liquidity_ratio < 0.15:
                risk_score += 2
                risk_factors.append(f"Low liquidity {liquidity_ratio:.1%}")
                logger.info(f"⚠️ RISK FACTOR: {token_name} - Poor liquidity backing")
            
            # Factor 3: Token Age vs Volume Pattern (Pump Detection)
            age_hours = float(token_data.get("age_hours", 0))
            volume_24h = float(token_data.get("volume_24h", 0))
            
            if age_hours < 3 and volume_24h > market_cap * 2:
                risk_score += 2
                risk_factors.append("Suspicious pump pattern (new + high volume)")
                logger.info(f"⚠️ RISK FACTOR: {token_name} - Possible pump pattern")
            
            # Factor 4: Social Authenticity Check
            social_score = int(token_data.get("social_score", 0))
            tweet_count = int(token_data.get("tweet_count", 0))
            unique_users = int(token_data.get("unique_users", 0))
            
            # Perfect social score with low activity = suspicious
            if social_score > 80 and tweet_count < 10:
                risk_score += 2
                risk_factors.append("Artificial social signals")
                logger.info(f"⚠️ RISK FACTOR: {token_name} - Suspicious social metrics")
            
            # Very low social engagement
            if social_score < 30:
                risk_score += 1
                risk_factors.append(f"Very low social engagement {social_score}")
            
            # Factor 5: Volume/MC Ratio Extremes
            vol_mc_ratio = volume_24h / market_cap if market_cap > 0 else 0
            if vol_mc_ratio > 5:
                risk_score += 2
                risk_factors.append(f"Extreme volume ratio {vol_mc_ratio:.1f}x")
                logger.info(f"⚠️ RISK FACTOR: {token_name} - Unusual volume activity")
            
            # Factor 6: Chart Pattern Risk (if available)
            chart_pattern = token_data.get('chart_pattern', 'unknown')
            if chart_pattern in ['support_breakdown', 'downtrend']:
                risk_score += 2
                risk_factors.append(f"Bearish chart pattern: {chart_pattern}")
                logger.info(f"⚠️ RISK FACTOR: {token_name} - Bearish technical pattern")
            elif chart_pattern in ['resistance_breakout', 'support_bounce']:
                # Positive patterns reduce risk
                risk_score = max(0, risk_score - 1)
                logger.info(f"✅ POSITIVE FACTOR: {token_name} - Bullish pattern {chart_pattern}")
            
            # Factor 7: Historical Pattern Risk (if available)
            if 'historical_analysis' in token_data:
                hist_success_rate = token_data['historical_analysis'].get('success_rate', 50)
                if hist_success_rate < 30:
                    risk_score += 1
                    risk_factors.append(f"Poor historical pattern success {hist_success_rate}%")
                elif hist_success_rate > 70:
                    risk_score = max(0, risk_score - 1)
                    logger.info(f"✅ POSITIVE FACTOR: {token_name} - Strong historical pattern")
            
            # Decision Matrix based on total risk score
            logger.info(f"🎯 RISK ASSESSMENT: {token_name} - Total Risk Score: {risk_score}/10")
            logger.info(f"   Risk Factors: {', '.join(risk_factors) if risk_factors else 'None detected'}")
            
            if risk_score >= self.risk_thresholds["reject_min"]:
                # Multiple red flags = reject
                rejection_reason = f"High risk score {risk_score}/10: {', '.join(risk_factors)}"
                logger.info(f"❌ REJECTED: {token_name} - {rejection_reason}")
                return False, rejection_reason
            
            elif risk_score >= self.risk_thresholds["early_entry_max"]:
                # Moderate risk = downgrade signal type
                logger.info(f"⚠️ RISK MITIGATION: {token_name} downgraded to EARLY_ENTRY (risk: {risk_score})")
                return True, "EARLY_ENTRY"
            
            else:
                # Low risk = maintain original signal strength
                original_signal = "SNIPER" if enhanced_conviction >= 11 else "EARLY_ENTRY"
                logger.info(f"✅ LOW RISK: {token_name} maintains {original_signal} signal (risk: {risk_score})")
                return True, original_signal
            
        except Exception as e:
            logger.error(f"Risk analysis failed for token: {e}")
            return False, f"Risk analysis error: {str(e)}"
    
    def update_risk_thresholds(self, sniper_max: int = 3, early_entry_max: int = 5, reject_min: int = 6):
        """Update risk score thresholds for tuning"""
        self.risk_thresholds = {
            "sniper_max": sniper_max,
            "early_entry_max": early_entry_max,
            "reject_min": reject_min
        }
        logger.info(f"🔧 Risk thresholds updated: SNIPER≤{sniper_max}, EARLY_ENTRY≤{early_entry_max}, REJECT≥{reject_min}")
    
    def get_risk_breakdown(self, token_data: Dict[str, Any], enhanced_conviction: int) -> Dict[str, Any]:
        """
        Get detailed risk breakdown for analysis and debugging
        """
        try:
            should_proceed, result = self.evaluate_signal_risk(token_data, enhanced_conviction)
            
            return {
                'should_proceed': should_proceed,
                'result': result,
                'risk_analysis_timestamp': datetime.now().isoformat(),
                'token_name': token_data.get('name', 'Unknown'),
                'conviction_score': enhanced_conviction,
                'analysis_method': 'multi_factor_risk_assessment'
            }
            
        except Exception as e:
            logger.error(f"Risk breakdown generation failed: {e}")
            return {
                'should_proceed': False,
                'result': f"Analysis failed: {e}",
                'error': True
            }

# Global instance
multi_factor_risk_analyzer = MultiFactorRiskAnalyzer()

# Convenience function for easy integration
def evaluate_token_risk(token_data: Dict[str, Any], enhanced_conviction: int) -> Tuple[bool, str]:
    """
    Convenience function for risk evaluation
    
    Returns:
        Tuple of (should_proceed: bool, signal_type_or_reason: str)
    """
    return multi_factor_risk_analyzer.evaluate_signal_risk(token_data, enhanced_conviction)
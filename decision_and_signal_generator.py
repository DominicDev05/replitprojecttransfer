#!/usr/bin/env python3
"""
Decision and Signal Generation System

This module makes final decisions on tokens that have passed security and social
verification, then generates signals for Telegram notifications.
"""

import os
import json
import time
import logging
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("decision_signal")

# Import your existing Telegram sender
try:
    from reliable_telegram_sender import send_message
    TELEGRAM_AVAILABLE = True
    logger.info("Telegram sender successfully imported")
except ImportError:
    TELEGRAM_AVAILABLE = False
    logger.warning("Telegram sender not available")

class DecisionAndSignalGenerator:
    """
    Decision and signal generation system for tokens that have passed
    security and social verification stages.
    """
    
    def __init__(self):
        """Initialize the decision and signal generator"""
        # Decision criteria
        self.criteria = {
            "min_security_score": 70,     # Minimum security score (0-100)
            "min_social_score": 40,       # Minimum social score (0-100)
            "max_token_age_hours": 48,    # Maximum token age in hours
            "min_market_cap": 40000,      # Minimum market cap
            "max_market_cap": 10000000,   # Maximum market cap
            "min_liquidity": 2000         # Minimum liquidity
        }
        
        # Signal types
        self.signal_types = {
            "STRONG_BUY": {"emoji": "🚀", "priority": "HIGH"},
            "BUY": {"emoji": "📈", "priority": "MEDIUM"},
            "WATCH": {"emoji": "👀", "priority": "LOW"}
        }
        
        logger.info("Decision and Signal Generator initialized")
    
    def make_decision(self, token_data: Dict[str, Any]):
        """
        Make final decision on whether to generate a signal for this token.
        
        Args:
            token_data: Token data with security and social verification results
            
        Returns:
            Tuple of (should_signal, signal_type, decision_details)
        """
        try:
            token_name = token_data.get("name", "Unknown")
            logger.info(f"🎯 Making decision for {token_name}")
            
            # Safely extract verification results
            security_data = token_data.get("security", {})
            social_data = token_data.get("social", {})
            
            # Ensure we have valid data structures
            if not isinstance(security_data, dict):
                security_data = {}
            if not isinstance(social_data, dict):
                social_data = {}
            
            # Calculate decision score
            decision_score = self._calculate_decision_score(token_data, security_data, social_data)
            
            # Determine signal type
            signal_type = self._determine_signal_type(decision_score, token_data)
            
            # Check if we should generate a signal
            should_signal = decision_score >= 45  # More realistic threshold for early-stage tokens
            
            decision_details = {
                "decision_score": decision_score,
                "signal_type": signal_type,
                "timestamp": time.time(),
                "criteria_met": self._check_criteria(token_data),
                "reasoning": self._generate_reasoning(decision_score, token_data)
            }
            
            logger.info(f"Decision for {token_name}: {'✅ SIGNAL' if should_signal else '❌ NO SIGNAL'} ({signal_type}, Score: {decision_score:.1f})")
            
            return should_signal, signal_type, decision_details
            
        except Exception as e:
            logger.error(f"Error making decision for {token_data.get('name', 'Unknown')}: {e}")
            logger.error(f"Token data structure: {type(token_data)}")
            return False, "NONE", {"error": str(e)}
    
    def _calculate_decision_score(self, token_data: Dict[str, Any], 
                                  security_data: Dict[str, Any], 
                                  social_data: Dict[str, Any]) -> float:
        """
        Calculate overall decision score based on all factors.
        
        Returns:
            Decision score (0-100)
        """
        # Base scores
        security_score = security_data.get("score", 0)
        social_score = social_data.get("social_score", 0)
        
        # Market metrics
        market_cap = token_data.get("market_cap", 0)
        liquidity = token_data.get("liquidity", 0)
        age_hours = token_data.get("age_hours", 999)
        
        # Calculate component scores - more balanced for early tokens
        security_component = security_score * 0.3     # 30% weight (reduced from 40%)
        social_component = social_score * 0.5         # 50% weight (increased from 30%)
        
        # Market cap score (prefer mid-range)
        if 100000 <= market_cap <= 5000000:
            market_cap_score = 100
        elif 50000 <= market_cap <= 100000:
            market_cap_score = 80
        elif market_cap > 5000000:
            market_cap_score = 60
        else:
            market_cap_score = 40
        
        market_component = market_cap_score * 0.2     # 20% weight
        
        # Age score (prefer newer tokens)
        if age_hours <= 12:
            age_score = 100
        elif age_hours <= 24:
            age_score = 80
        elif age_hours <= 48:
            age_score = 60
        else:
            age_score = 30
        
        age_component = age_score * 0.1               # 10% weight
        
        # Final decision score
        decision_score = security_component + social_component + market_component + age_component
        
        return min(100, max(0, decision_score))
    
    def _determine_signal_type(self, decision_score: float, token_data: Dict[str, Any]) -> str:
        """
        Determine the type of signal to generate based on decision score.
        
        Returns:
            Signal type string
        """
        if decision_score >= 65:
            return "STRONG_BUY"
        elif decision_score >= 50:
            return "BUY"
        elif decision_score >= 45:
            return "WATCH"
        else:
            return "NONE"
    
    def _check_criteria(self, token_data: Dict[str, Any]) -> Dict[str, bool]:
        """
        Check if token meets all basic criteria.
        
        Returns:
            Dictionary of criteria and whether they're met
        """
        security_score = token_data.get("security", {}).get("score", 0)
        social_score = token_data.get("social", {}).get("social_score", 0)
        market_cap = token_data.get("market_cap", 0)
        liquidity = token_data.get("liquidity", 0)
        age_hours = token_data.get("age_hours", 999)
        
        return {
            "security_score": security_score >= self.criteria["min_security_score"],
            "social_score": social_score >= self.criteria["min_social_score"],
            "market_cap": (self.criteria["min_market_cap"] <= market_cap <= self.criteria["max_market_cap"]),
            "liquidity": liquidity >= self.criteria["min_liquidity"],
            "age": age_hours <= self.criteria["max_token_age_hours"]
        }
    
    def _generate_reasoning(self, decision_score: float, token_data: Dict[str, Any]) -> str:
        """
        Generate human-readable reasoning for the decision.
        
        Returns:
            Reasoning string
        """
        if decision_score >= 65:
            return "Strong token with excellent social momentum and security fundamentals"
        elif decision_score >= 50:
            return "Promising early-stage token with growing social activity"
        elif decision_score >= 45:
            return "Quality token meeting minimum criteria with potential upside"
        else:
            return "Token does not meet minimum thresholds"
    
    def generate_telegram_signal(self, token_data: Dict[str, Any], 
                                 signal_type: str, 
                                 decision_details: Dict[str, Any]) -> str:
        """
        Generate formatted Telegram signal message.
        
        Args:
            token_data: Token information
            signal_type: Type of signal to generate
            decision_details: Decision analysis details
            
        Returns:
            Formatted Telegram message
        """
        try:
            if signal_type == "NONE":
                return ""
            
            # Get signal info
            signal_info = self.signal_types.get(signal_type, {"emoji": "📊", "priority": "UNKNOWN"})
            emoji = signal_info["emoji"]
            priority = signal_info["priority"]
            
            # Extract token info
            name = token_data.get("name", "Unknown")
            symbol = token_data.get("symbol", "???")
            address = token_data.get("address", "")
            market_cap = token_data.get("market_cap", 0)
            liquidity = token_data.get("liquidity", 0)
            age_hours = token_data.get("age_hours", 0)
            
            # Extract scores - fix security score extraction
            security_data = token_data.get("security", {})
            # Convert risk score (0-10) to security score (0-100) - lower risk = higher security
            risk_score = security_data.get("risk_score", 10)
            security_score = max(0, 100 - (risk_score * 10))  # Convert 5.0 risk -> 50 security
            
            social_score = token_data.get("social", {}).get("social_score", 0)
            decision_score = decision_details.get("decision_score", 0)
            
            # Format message for Telegram (clean formatting)
            message = f"""{emoji} {signal_type} - {name} ({symbol})

🏷️ Token Info:
📍 Address: {address[:8]}...{address[-8:]}
💰 Market Cap: ${market_cap:,.0f}
💧 Liquidity: ${liquidity:,.0f}
⏰ Age: {age_hours:.1f} hours

📊 Scores:
🔒 Security: {security_score:.0f}/100
🐦 Social: {social_score:.1f}/100
🎯 Decision: {decision_score:.1f}/100

⚡ Priority: {priority}
🕐 Time: {datetime.now().strftime('%H:%M:%S')}

💡 Analysis: {decision_details.get('reasoning', 'Token meets minimum thresholds')}"""

            # Actually send the message to Telegram
            if TELEGRAM_AVAILABLE:
                try:
                    success = send_message(message)
                    if success:
                        logger.info(f"📤 Successfully sent Telegram signal for {name}")
                    else:
                        logger.error(f"❌ Failed to send Telegram signal for {name}")
                except Exception as e:
                    logger.error(f"❌ Error sending Telegram message: {e}")
            else:
                logger.warning("📵 Telegram sender not available - signal not sent")
            
            return message
            
        except Exception as e:
            logger.error(f"Error generating Telegram signal: {e}")
            return f"Error generating signal for {token_data.get('name', 'Unknown')}"
    
    def save_signal(self, signal_data: Dict[str, Any]):
        """
        Save generated signal to file for tracking.
        
        Args:
            signal_data: Complete signal information
        """
        try:
            filename = f"data/generated_signals_{int(time.time())}.json"
            os.makedirs(os.path.dirname(filename), exist_ok=True)
            
            with open(filename, 'w') as f:
                json.dump(signal_data, f, indent=2)
            
            logger.info(f"💾 Saved signal to {filename}")
            
        except Exception as e:
            logger.error(f"Error saving signal: {e}")


# Test function
def test_decision_generator():
    """Test the decision and signal generator"""
    generator = DecisionAndSignalGenerator()
    
    # Test token data
    test_token = {
        "name": "Test Token",
        "symbol": "TEST",
        "address": "TestAddress123456789",
        "market_cap": 500000,
        "liquidity": 5000,
        "age_hours": 12,
        "security": {"score": 85},
        "social": {"social_score": 75}
    }
    
    # Make decision
    should_signal, signal_type, decision_details = generator.make_decision(test_token)
    
    print(f"Should signal: {should_signal}")
    print(f"Signal type: {signal_type}")
    print(f"Decision details: {decision_details}")
    
    if should_signal:
        message = generator.generate_telegram_signal(test_token, signal_type, decision_details)
        print(f"\nTelegram message:\n{message}")


if __name__ == "__main__":
    test_decision_generator()
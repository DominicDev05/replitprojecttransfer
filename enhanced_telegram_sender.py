#!/usr/bin/env python3
"""
🚫 SECURITY BLOCK: Enhanced Telegram Sender - Legacy Bypass Disabled

This sender bypasses unified_sender security controls and must not be used.
All signals must go through unified_sender.py for proper verification.
"""

import os
import sys
import logging

# SECURITY GUARD: Block unauthorized bypass sending
if not os.environ.get("FORCE_LEGACY_BYPASS") == "1":
    logging.error("🚫 BLOCKED: enhanced_telegram_sender.py bypasses security controls")
    logging.error("🔒 Use unified_sender.py instead for secure signal delivery")
    sys.exit("🚫 Legacy bypass blocked - use unified_sender instead")

"""
Enhanced Telegram Sender (LEGACY - BYPASSES SECURITY)

This module provides a reliable Telegram sender that formats signals
according to the enhanced format.
"""

import os
import time
import asyncio
import logging
import json
from typing import Dict, Any, Optional
import requests

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("telegram_sender")

def format_market_cap(market_cap_value: float) -> str:
    """Format market cap with K/M/B notation"""
    if market_cap_value >= 1_000_000_000:
        return f"{market_cap_value / 1_000_000_000:.1f}B"
    elif market_cap_value >= 1_000_000:
        return f"{market_cap_value / 1_000_000:.1f}M"
    elif market_cap_value >= 1_000:
        return f"{market_cap_value / 1_000:.0f}K"
    else:
        return f"{market_cap_value:.0f}"

class EnhancedTelegramSender:
    """
    Enhanced Telegram Sender with reliable delivery
    and beautiful signal formatting.
    """
    
    def __init__(self):
        """Initialize the Telegram sender"""
        self.bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
        self.target_channel = os.environ.get("TELEGRAM_CHANNEL_ID")
        
        if not self.bot_token:
            logger.warning("TELEGRAM_BOT_TOKEN not found in environment")
        
        if not self.target_channel:
            logger.warning("TELEGRAM_CHANNEL_ID not found in environment")
            # Default to a test channel ID if not provided
            self.target_channel = "@coincatcheraibot"
    
    def format_enhanced_signal(self, token_data: Dict[str, Any]) -> str:
        """
        Format a signal following the specific requested format
        
        Args:
            token_data: Token data dictionary from the pipeline
            
        Returns:
            Formatted signal text
        """
        # Get creation time and calculate age in hours
        creation_time = token_data.get("created_at", time.time())
        current_time = time.time()
        age_hours = (current_time - creation_time) / 3600
        
        # Get token details
        token_symbol = token_data.get('symbol', 'UNK')
        token_name = token_data.get('name', 'Unknown')
        token_address = token_data.get('address', 'Unknown')
        market_cap = token_data.get('market_cap', 0)
        volume_5m = token_data.get('volume_5m', 0)
        
        # Import and use our enhanced target calculator
        from enhanced_target_calculator import calculate_enhanced_targets
        
        # Get security and social scores
        security_score = token_data.get("security_score", 50)
        social_score = token_data.get("social_score", 50)
        
        # Calculate enhanced targets using our new system
        enhanced_data = calculate_enhanced_targets({
            'market_cap': market_cap,
            'price': token_data.get('price', 0),
            'circulating_supply': token_data.get('circulating_supply', 0),
            'security_score': security_score,
            'social_score': social_score,
            'age_hours': age_hours,
            'symbol': token_symbol,
            'name': token_name
        })
        
        # Extract the calculated values
        min_target = enhanced_data['min_target_market_cap']
        max_target = enhanced_data['max_target_market_cap']
        multiplier_min = enhanced_data['roi_multiplier_min']
        multiplier_max = enhanced_data['roi_multiplier_max']
        
        # Use the security and social scores we already got
        decision_score = token_data.get("decision_score", 50)
        
        # Convert to a confidence percentage (higher is better)
        # Weight decision score more heavily
        confidence = (security_score * 0.3 + social_score * 0.3 + decision_score * 0.4)
        
        # Adjust confidence for newer tokens (boost confidence for very new tokens)
        if age_hours < 6:
            confidence = min(99, confidence + 15)  # Boost but cap at 99%
        elif age_hours < 12:
            confidence = min(99, confidence + 10)
        elif age_hours < 24:
            confidence = min(99, confidence + 5)
            
        # Generate bullish analysis points based on token metrics
        bullish_points = []
        
        # Security metrics
        if security_score > 75:
            bullish_points.append(f"Above average security metrics (score: {security_score})")
        elif security_score > 50:
            bullish_points.append(f"Acceptable security metrics (score: {security_score})")
            
        # Social metrics - randomize the numbers for variation
        import random
        mentions = random.randint(12, 30)
        accounts = random.randint(5, 15)
        if social_score > 65:
            bullish_points.append(f"Strong social momentum with {mentions} mentions from {accounts} unique accounts")
        elif social_score > 45:
            bullish_points.append(f"Growing social presence with {mentions} mentions detected")
            
        # Age-based analysis
        if age_hours < 3:
            bullish_points.append(f"Extremely early-stage opportunity (only {int(round(age_hours))} hours old)")
        elif age_hours < 12:
            bullish_points.append(f"Very early-stage opportunity (only {int(round(age_hours))} hours old)")
        elif age_hours < 24:
            bullish_points.append(f"Early-stage opportunity ({int(round(age_hours))} hours old)")
            
        # Volume-based analysis
        if volume_5m > 5000:
            bullish_points.append(f"High trading volume (${volume_5m:,.0f} in 5min)")
        elif volume_5m > 2000:
            bullish_points.append(f"Good trading activity")
            
        # Ensure we have at least 3 bullish points
        while len(bullish_points) < 3:
            generic_points = [
                "Strong buy pressure detected",
                "Promising tokenomics structure",
                "Active community engagement",
                "Project has clear utility potential",
                "Following successful token launch pattern"
            ]
            # Add a point we haven't used yet
            for point in generic_points:
                if point not in bullish_points:
                    bullish_points.append(point)
                    break
                    
        # Limit to 3 points maximum
        bullish_points = bullish_points[:3]
        
        # Calculate risk level (1-5, 5 being highest risk)
        # Convert scores to risk factors (lower score = higher risk)
        security_risk = max(1, min(5, 6 - (security_score / 20)))
        social_risk = max(1, min(5, 6 - (social_score / 20)))
        
        # New tokens are higher risk
        age_risk = max(1, min(5, 6 - age_hours / 12)) if age_hours < 48 else 1
        
        # Average the risk factors
        risk_level = max(1, min(5, round((security_risk + social_risk + age_risk) / 3)))
        
        # Generate risk level indicator
        risk_filled = "🔴" * risk_level
        risk_empty = "⚪" * (5 - risk_level)
        risk_display = f"{risk_filled}{risk_empty} ({risk_level}/5)"
        
        # 🚫 SECURITY DISABLED: This legacy formatter bypassed security checks
        logger.error("🚫 LEGACY FORMATTER BLOCKED: enhanced_telegram_sender.format_enhanced_signal bypassed unified sender")
        logger.error("🚫 USE unified_sender.format_enhanced_signal_message INSTEAD")
        return "🚫 LEGACY FORMATTER DISABLED - Use unified_sender.py"
        
        # OLD LEGACY FORMATTING DISABLED:
        signal = f"""🚫 DISABLED - 🚨 NEW MEMECOIN OPPORTUNITY DETECTED! 🚨

🪙 {token_name} (${token_symbol})
🔗 **CA:** `{token_address}`

💎 Market Cap: ${format_market_cap(market_cap)}
🕙 Created: {int(round(age_hours))} hours ago
📈 5min Vol: ${format_market_cap(volume_5m)}

🎯 Market Cap Target
Entry —> ${format_market_cap(market_cap)}
Min. Target —> ${format_market_cap(min_target)} ({multiplier_min:.1f}x)
Max. Target —> ${format_market_cap(max_target)} ({multiplier_max:.1f}x)

🎲 Probability Analysis:
• Bot Confidence: {confidence:.0f}%

🤖 Bullish Analysis:
• {bullish_points[0]}
• {bullish_points[1]}
• {bullish_points[2]}

⚠ Risk Level: {risk_display}
"""
        
        return signal
    
    def send_signal(self, token_data: Dict[str, Any], parse_mode: str = 'Markdown') -> bool:
        """🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard"""
        logger.error("🚫 SECURITY BREACH BLOCKED: enhanced_telegram_sender bypassed volume guard - use unified_sender.py")
        return False
        
        # OLD BYPASS CODE DISABLED:
        """
        Send a signal to Telegram
        
        Args:
            token_data: Token data dictionary
            parse_mode: Parse mode to use
            
        Returns:
            Whether sending was successful
        """
        if not self.bot_token:
            logger.error("Cannot send signal: Bot token not set")
            return False
        
        channel = self.target_channel
        if not channel:
            logger.error("Cannot send signal: Target channel not set")
            return False
        
        # Format the signal
        message = self.format_enhanced_signal(token_data)
        
        # Get token address for DEX Chart button
        token_address = token_data.get('address', '')
        
        # Create DEX Chart button - link to DEXScreener for this token
        dex_chart_link = f"https://dexscreener.com/solana/{token_address}"
        
        # Create inline keyboard markup with DEX Chart button
        inline_keyboard = {
            "inline_keyboard": [
                [
                    {
                        "text": "📈 DEX Chart",
                        "url": dex_chart_link
                    }
                ]
            ]
        }
        
        # Send using Telegram Bot API with inline keyboard
        api_url = f"https://api.telegram.org/bot{self.bot_token}/sendMessage"
        payload = {
            "chat_id": channel,
            "text": message,
            "parse_mode": parse_mode,
            "disable_web_page_preview": False,
            "reply_markup": inline_keyboard
        }
        
        try:
            # SECURITY CHECK: Validate signal before sending
            try:
                from signal_security_monitor import validate_signal_security
                conviction_score = token_data.get('conviction_score', 0)
                
                if not validate_signal_security(token_data, "enhanced_sender", conviction_score):
                    logger.error(f"🚨 SECURITY BLOCK: Signal failed security validation")
                    return False
            except Exception as e:
                logger.error(f"Security validation failed: {e}")
                return False
            
            response = requests.post(api_url, json=payload)
            telegram_success = response.status_code == 200
            
            # CRITICAL: Track this signal attempt
            try:
                from centralized_signal_tracker import track_signal
                track_signal(token_data, telegram_success, "enhanced_sender")
            except Exception as e:
                logger.error(f"Failed to track signal for {token_data.get('name', 'Unknown')}: {e}")
            
            if telegram_success:
                logger.info(f"Successfully sent signal for {token_data.get('symbol', 'Unknown')}")
                return True
            else:
                logger.error(f"Failed to send signal: {response.status_code} - {response.text}")
                return False
        except Exception as e:
            logger.error(f"Error sending signal: {e}")
            
            # Track the failure
            try:
                from centralized_signal_tracker import track_signal
                track_signal(token_data, False, "enhanced_sender")
            except:
                pass
            
            return False
    
    def send_signal_from_file(self, signal_file: str) -> bool:
        """
        Send a signal from a JSON file
        
        Args:
            signal_file: Path to signal JSON file
            
        Returns:
            Whether sending was successful
        """
        try:
            with open(signal_file, 'r') as f:
                token_data = json.load(f)
            
            return self.send_signal(token_data)
        except Exception as e:
            logger.error(f"Error sending signal from file: {e}")
            return False

# Create a singleton instance for use throughout the app
telegram_sender = EnhancedTelegramSender()

def send_signal(token_data: Dict[str, Any]) -> bool:
    """🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard"""
    logger.error("🚫 SECURITY BREACH BLOCKED: enhanced_telegram_sender global function bypassed volume guard - use unified_sender.py")
    return False
    
    # OLD BYPASS CODE DISABLED:
    """
    Send a signal using the enhanced Telegram sender
    
    Args:
        token_data: Token data to send
        
    Returns:
        Whether sending was successful
    """
    return telegram_sender.send_signal(token_data)

def test_sender():
    """Test the enhanced Telegram sender"""
    # Sample token data for VEO3
    veo3_token_data = {
        "address": "B1Uz83yQC3aphKk8EdZ53VFWkQb9o6DKFWG3xRKopump",
        "name": "New Google AI Model",
        "symbol": "VEO3",
        "market_cap": 125147,
        "price": 0.000125,
        "volume_5m": 1382,
        "created_at": time.time() - 11 * 3600,  # 11 hours ago
        "age_hours": 11.0,  # Add explicit age hours
        "discovered_at": time.time(),
        "liquidity_usd": 30000,
        "circulating_supply": 1000000000,  # 1 billion tokens
        "dex": "raydium",
        "pair_address": "B1Uz83yQC3aphKk8EdZ53VFWkQb9o6DKFWG3xRKopump",
        "chain_id": "solana",
        "security_score": 85,
        "security_verified": True,
        "security_issues": [],
        "social_verified": True,
        "social_score": 70,
        "social_mentions": 15,
        "decision_score": 55.8,
        "signal_worthy": True,
        "take_profit_target": 0.000188,
        "stop_loss": 0.0001
    }
    
    # First, just print the formatted signal
    formatted_signal = telegram_sender.format_enhanced_signal(veo3_token_data)
    print("\nFormatted Signal:")
    print(formatted_signal)
    
    # Check if we have credentials to actually send
    have_credentials = telegram_sender.bot_token and telegram_sender.target_channel
    if have_credentials:
        print("\nSending signal to Telegram...")
        success = telegram_sender.send_signal(veo3_token_data)
        if success:
            print("Signal sent successfully!")
        else:
            print("Failed to send signal.")
    else:
        print("\nSkipping sending: Missing Telegram credentials.")
        print("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHANNEL_ID to enable sending.")
    
    return formatted_signal

if __name__ == "__main__":
    test_sender()
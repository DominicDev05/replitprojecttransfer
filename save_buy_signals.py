"""
Save Buy Signals

This module saves buy signals to a local file for manual posting.
"""

import os
import sys
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("buy_signals.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("save_signals")

# File to save signals to
SIGNALS_FILE = "pending_buy_signals.json"

def format_buy_signal(token_data: Dict[str, Any]) -> str:
    """
    Format a buy signal message
    
    Args:
        token_data: Token data dictionary
        
    Returns:
        Formatted message
    """
    try:
        # Extract token data
        symbol = token_data.get('symbol', 'UNKNOWN')
        name = token_data.get('name', 'Unknown Token')
        address = token_data.get('address', '')
        confidence = token_data.get('confidence_score', 75)
        market_cap = token_data.get('market_cap', 0)
        volume_5min = token_data.get('volume_5min', 0)
        liquidity = token_data.get('liquidity', 0)
        created_hours_ago = token_data.get('age_hours', 24)
        social_score = token_data.get('social_score', 0)
        risk_level = token_data.get('risk_level', 3)
        
        # Format created time
        if created_hours_ago <= 1:
            created_time = "just now"
        elif created_hours_ago < 24:
            created_time = f"{created_hours_ago:.1f} hours ago"
        else:
            days = created_hours_ago / 24
            created_time = f"{days:.1f} days ago"
        
        # Format risk level display - lower number means LESS risky
        # So 1 circle = low risk, 5 circles = high risk
        risk_display = "🔴" * min(risk_level, 5) + "⚪" * (5 - min(risk_level, 5))
        
        # Calculate market cap targets based on historical performance
        # More advanced models would look at similar tokens and their performance
        if market_cap < 100000:
            # Micro cap tokens have higher potential
            min_target_mc = market_cap * 8  # 8x
            max_target_mc = market_cap * 20  # 20x
        elif market_cap < 500000:
            # Small cap tokens
            min_target_mc = market_cap * 5  # 5x
            max_target_mc = market_cap * 15  # 15x
        elif market_cap < 2000000:
            # Medium cap tokens
            min_target_mc = market_cap * 3  # 3x
            max_target_mc = market_cap * 10  # 10x
        else:
            # Larger cap tokens
            min_target_mc = market_cap * 2  # 2x
            max_target_mc = market_cap * 5  # 5x
            
        # Calculate min target multiplier
        min_target_multiplier = min_target_mc / market_cap
        
        # Generate bullish reasons based on token data
        bullish_reasons = []
        
        if volume_5min > 20000:
            bullish_reasons.append("High trading activity")
        
        if created_hours_ago < 24:
            bullish_reasons.append("Fresh launch with momentum")
        
        if social_score > 70:
            bullish_reasons.append("Strong social media presence")
            
        if market_cap < 500000 and liquidity > 50000:
            bullish_reasons.append("Good liquidity for market cap")
            
        # If no specific reasons, use a general one
        if not bullish_reasons:
            if social_score > 50:
                bullish_reasons.append("Growing community interest")
            else:
                bullish_reasons.append("Early discovery opportunity")
        
        # Limit to top 3 reasons
        bullish_reasons = bullish_reasons[:3]
        
        # Format the bullish analysis section
        bullish_analysis = "\n".join([f"• {reason}" for reason in bullish_reasons])
        
        # Determine if token is DEX-promoted
        dex_promoted = "No"  # Default
        # In a real implementation, we would check if this token has paid promotion
        
        # Format the message
        message = (
            f"🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨\n\n"
            f"🪙 {name} (${symbol})\n"
            f"└`{address}`\n\n"
            f"💎 Market Cap: ${market_cap:,.0f}\n"
            f"🕙 Created: {created_time}\n"
            f"📈 5min Vol: ${volume_5min:,.0f}\n\n"
            f"🎯 *Market Cap Target*\n"
            f"Entry —> ${market_cap:,.0f}\n"
            f"Min. Target —> ${min_target_mc:,.0f} ({min_target_multiplier:.1f}x)\n"
            f"Max. Target —> ${max_target_mc:,.0f} ({max_target_mc/market_cap:.1f}x)\n\n"
            f"🎲 *Probability Analysis:*\n"
            f"• Bot Confidence: {confidence}%\n\n"
            f"🤖 *Bullish Analysis:*\n"
            f"{bullish_analysis}\n\n"
            f"⚠️ Risk Level: {risk_display}\n\n"
            f"🔄 *Take Profit Target:* +100%\n"
            f"🛑 *Stop Loss:* -10% with -0.5%/min rate\n\n"
            f"💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={address})"
        )
        
        return message
        
    except Exception as e:
        logger.error(f"Error formatting buy signal: {e}")
        return ""

def save_buy_signal(token_data: Dict[str, Any]) -> bool:
    """
    Save a buy signal to the local file
    
    Args:
        token_data: Token data dictionary
        
    Returns:
        Success status
    """
    try:
        # Format message
        message = format_buy_signal(token_data)
        if not message:
            return False
        
        # Create signal data
        signal = {
            "token": token_data,
            "message": message,
            "timestamp": datetime.now().isoformat(),
            "sent": False,
            "token_symbol": token_data.get("symbol", "UNKNOWN"),
            "token_name": token_data.get("name", "Unknown"),
            "token_address": token_data.get("address", "")
        }
        
        # Load existing signals
        signals = []
        if os.path.exists(SIGNALS_FILE):
            try:
                with open(SIGNALS_FILE, 'r') as f:
                    signals = json.load(f)
            except:
                signals = []
        
        # Add new signal
        signals.append(signal)
        
        # Save signals
        with open(SIGNALS_FILE, 'w') as f:
            json.dump(signals, f, indent=2)
        
        logger.info(f"Saved buy signal for {token_data.get('symbol', 'UNKNOWN')}")
        
        # Also save a text file with just the message for easy copying
        signal_file = f"signal_{token_data.get('symbol', 'unknown').lower()}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        with open(signal_file, 'w') as f:
            f.write(message)
        
        logger.info(f"Saved message to {signal_file}")
        
        return True
        
    except Exception as e:
        logger.error(f"Error saving buy signal: {e}")
        return False

def get_pending_signals() -> List[Dict[str, Any]]:
    """
    Get all pending signals
    
    Returns:
        List of pending signals
    """
    if not os.path.exists(SIGNALS_FILE):
        return []
    
    try:
        with open(SIGNALS_FILE, 'r') as f:
            signals = json.load(f)
        
        return [s for s in signals if not s.get("sent", False)]
    except Exception as e:
        logger.error(f"Error loading pending signals: {e}")
        return []

def mark_signal_sent(index: int) -> bool:
    """
    Mark a signal as sent
    
    Args:
        index: Index of the signal
        
    Returns:
        Success status
    """
    if not os.path.exists(SIGNALS_FILE):
        return False
    
    try:
        with open(SIGNALS_FILE, 'r') as f:
            signals = json.load(f)
        
        if index >= len(signals):
            return False
        
        signals[index]["sent"] = True
        
        with open(SIGNALS_FILE, 'w') as f:
            json.dump(signals, f, indent=2)
        
        return True
    except Exception as e:
        logger.error(f"Error marking signal as sent: {e}")
        return False

def test():
    """Run a quick test"""
    # Test data
    token_data = {
        'symbol': 'TEST',
        'name': 'Test Token',
        'address': 'Soln3Ah3XVVdS5YKRmTJagw6G7FKzk5ZWj3CeLSKSKNS',
        'confidence_score': 88,
        'market_cap': 850000,
        'volume_5min': 45000,
        'liquidity': 80000,
        'age_hours': 7,
        'social_score': 80,
        'risk_level': 1
    }
    
    # Save buy signal
    success = save_buy_signal(token_data)
    
    if success:
        logger.info("Test buy signal saved successfully!")
        # Show pending signals
        pending = get_pending_signals()
        logger.info(f"Pending signals: {len(pending)}")
        return True
    else:
        logger.error("Failed to save test buy signal!")
        return False

if __name__ == "__main__":
    # Run the test
    if test():
        print("\n✅ Save signals test SUCCESSFUL!")
        print("A file has been created with the buy signal.")
        print("You can manually copy and paste this to your Telegram channel.")
    else:
        print("\n❌ Save signals test FAILED!")
        print("See the log output above for details on what went wrong.")
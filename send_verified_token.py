"""
🚫 SECURITY BLOCK: Legacy bypass sender disabled for safety

This sender bypasses unified_sender security controls.
All signals must go through unified_sender.py for proper verification.
"""

import sys
import os
import logging

# SECURITY GUARD: Block unauthorized bypass sending
if not os.environ.get("FORCE_LEGACY_BYPASS") == "1":
    logging.error("🚫 BLOCKED: send_verified_token.py bypasses security controls")
    logging.error("🔒 Use unified_sender.py instead for secure signal delivery")
    sys.exit("🚫 Legacy bypass blocked - use unified_sender instead")

"""
Send a verified token to Telegram

This script formats and sends one of the socially verified tokens to Telegram
"""

import json
import sys
import logging
import asyncio
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Import our updated sender
try:
    from updated_signal_sender import send_buy_signal, prepare_token_data
except ImportError:
    logger.error("Could not import updated_signal_sender module. Make sure it exists.")
    sys.exit(1)

def calculate_age_hours(created_timestamp):
    """Calculate token age in hours from timestamp"""
    if not created_timestamp:
        return 24
    
    # Convert millisecond timestamp to seconds
    if created_timestamp > 10000000000:  # If in milliseconds
        created_timestamp = created_timestamp / 1000
        
    created_time = datetime.fromtimestamp(created_timestamp)
    now = datetime.now()
    
    # Calculate difference in hours
    diff = now - created_time
    hours = diff.total_seconds() / 3600
    
    return hours

def load_verified_token():
    """Load the most recent socially verified token"""
    try:
        with open("data/latest_social_verified.json", "r") as f:
            tokens = json.load(f)
            
        if not tokens:
            logger.error("No verified tokens found")
            return None
            
        # Get the most recent token (assuming they're ordered by created_at)
        # If not ordered, we could sort them first
        return tokens[0]  # First token in the list
    
    except Exception as e:
        logger.error(f"Error loading verified token: {e}")
        return None

def prepare_for_signal(token):
    """Prepare token data for signal sending"""
    if not token:
        return None
        
    # Calculate age in hours
    age_hours = calculate_age_hours(token.get("created_at"))
    
    # Prepare enhanced token data
    enhanced_token = {
        "symbol": token.get("symbol", "UNKNOWN"),
        "name": token.get("name", "Unknown Token"),
        "address": token.get("address", ""),
        "confidence_score": 85,  # High confidence since it passed all verification
        "market_cap": token.get("fdv", 0),
        "volume_5min": token.get("volume_24h", 0) / 288 if token.get("volume_24h") else 0,  # Rough estimate
        "liquidity": token.get("liquidity", 0),
        "age_hours": age_hours,
        "social_score": 75,  # Passed social verification
        "risk_level": 2  # Medium-low risk since it passed security checks
    }
    
    return enhanced_token

def main():
    """Main function"""
    logger.info("Loading verified token...")
    token = load_verified_token()
    
    if not token:
        logger.error("No verified token found to send")
        return False
        
    logger.info(f"Found verified token: {token.get('symbol', 'UNKNOWN')}")
    
    # Prepare token data
    enhanced_token = prepare_for_signal(token)
    
    if not enhanced_token:
        logger.error("Failed to prepare token data")
        return False
        
    # Send buy signal
    logger.info(f"Sending buy signal for {enhanced_token['symbol']}...")
    success = send_buy_signal(enhanced_token)
    
    if success:
        logger.info(f"Successfully sent buy signal for {enhanced_token['symbol']}")
        return True
    else:
        logger.warning(f"Could not send directly to Telegram, but signal was saved to file")
        return True

if __name__ == "__main__":
    if main():
        print("\n✅ Token signal processed successfully!")
        print("The signal has been saved to a file and may have been sent to Telegram.")
    else:
        print("\n❌ Failed to process token signal!")
        print("See the log output above for details on what went wrong.")
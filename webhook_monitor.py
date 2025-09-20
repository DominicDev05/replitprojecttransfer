"""
Webhook Monitor

This script sets up a webhook server to receive forwarded Solbix messages.
Since bots can't directly read channel messages, this workaround allows
you to forward messages from the Solbix channel to your bot.

Instructions:
1. Start this webhook server
2. Join the Solbix channel with your regular Telegram account
3. Forward messages from Solbix to your bot
4. The bot will process and filter these messages
"""

import os
import sys
import json
import logging
import asyncio
from flask import Flask, request, jsonify
from threading import Thread
# 🚫 SECURITY DISABLED: Webhook bypassed bulletproof volume guard
# from simplified_telegram_bot import send_message, send_buy_signal
from message_parser import parse_signal_message

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("webhook_monitor.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("webhook_monitor")

# Get API credentials from environment
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID') or "7426699378"
SOLBIX_CHANNEL = "solbix_bot"  # Target channel to monitor

# Create Flask app for webhook
app = Flask(__name__)

# Global configuration
CONFIG = {
    "confidence_threshold": 70,  # Minimum confidence score (%)
    "min_market_cap": 100000,    # Minimum market cap ($)
    "max_market_cap": 11000000,  # Maximum market cap ($)
    "min_social_score": 50,      # Minimum social score
    "max_risk_level": 2,         # Maximum risk level (1-5)
    "min_volume_5min": 1000,     # Minimum 5-minute volume ($)
    "debug_mode": False,         # Print extra debugging info
}

# Store processed message IDs to avoid duplicates
processed_messages = set()

def load_processed_messages():
    """Load previously processed message IDs from file"""
    try:
        if os.path.exists('processed_messages.json'):
            with open('processed_messages.json', 'r') as f:
                return set(json.load(f))
    except Exception as e:
        logger.error(f"Error loading processed messages: {e}")
    return set()

def save_processed_messages():
    """Save processed message IDs to file"""
    try:
        with open('processed_messages.json', 'w') as f:
            json.dump(list(processed_messages), f)
    except Exception as e:
        logger.error(f"Error saving processed messages: {e}")

async def handle_signal_message(message_id, message_text, from_user=None):
    """Process and analyze a signal message"""
    try:
        # Parse the message
        token_data = parse_signal_message(message_text)
        
        if not token_data:
            logger.warning(f"Could not parse message (ID: {message_id})")
            return
            
        # Log the discovered token
        logger.info(f"Parsed token: {token_data.get('symbol')} - {token_data.get('name')} - Market Cap: ${token_data.get('market_cap')}")
        
        # Apply our filtering criteria
        if meets_criteria(token_data):
            # Analyze the token
            logger.info(f"Token {token_data.get('symbol')} meets criteria, generating buy signal")
            
            # Calculate confidence score
            confidence_score = calculate_confidence_score(token_data)
            token_data['confidence_score'] = confidence_score
            
            # Send buy signal
            await send_buy_signal(
                CHAT_ID,
                token_data.get('symbol', 'UNKNOWN'),
                token_data.get('name', 'Unknown'),
                token_data.get('contract_address', 'UNKNOWN'),
                confidence_score,
                token_data.get('market_cap', 0)
            )
                
            if from_user:
                # Send confirmation to the user who forwarded the message
                await send_message(
                    from_user,
                    f"✅ Processed signal for {token_data.get('symbol')}\n"
                    f"Confidence Score: {confidence_score}%\n"
                    f"Market Cap: ${token_data.get('market_cap', 0):,.0f}\n"
                    f"Signal sent to monitoring chat."
                )
        else:
            # Log tokens that don't meet criteria
            reasons = get_rejection_reasons(token_data)
            logger.info(f"Token {token_data.get('symbol')} rejected: {', '.join(reasons)}")
            
            if from_user:
                # Send rejection reason to the user who forwarded the message
                await send_message(
                    from_user,
                    f"❌ Rejected signal for {token_data.get('symbol')}\n"
                    f"Reason: {reasons[0] if reasons else 'Unknown'}\n"
                    f"This token doesn't meet our quality criteria."
                )
    
    except Exception as e:
        logger.error(f"Error processing signal message: {e}")
        import traceback
        logger.error(traceback.format_exc())

def meets_criteria(token_data):
    """Check if a token meets our filtering criteria"""
    
    # Extract key metrics
    market_cap = token_data.get('market_cap', 0)
    vol_5min = token_data.get('volume_5min', 0)
    social_score = token_data.get('social_score', 0)
    risk_level = token_data.get('risk_level', 5)
    top_holder_percentage = token_data.get('top_holder_percentage', 100)
    
    # Apply filtering rules
    if market_cap < CONFIG['min_market_cap']:
        return False
    
    if market_cap > CONFIG['max_market_cap']:
        return False
    
    if vol_5min < CONFIG['min_volume_5min']:
        return False
    
    if social_score < CONFIG['min_social_score']:
        return False
    
    if risk_level > CONFIG['max_risk_level']:
        return False
    
    if top_holder_percentage > 35:  # Top holder should own ≤35%
        return False
    
    return True

def get_rejection_reasons(token_data):
    """Get the reasons why a token was rejected"""
    reasons = []
    
    market_cap = token_data.get('market_cap', 0)
    vol_5min = token_data.get('volume_5min', 0) 
    social_score = token_data.get('social_score', 0)
    risk_level = token_data.get('risk_level', 5)
    top_holder_percentage = token_data.get('top_holder_percentage', 100)
    
    if market_cap < CONFIG['min_market_cap']:
        reasons.append(f"Market cap too low (${market_cap} < ${CONFIG['min_market_cap']})")
    
    if market_cap > CONFIG['max_market_cap']:
        reasons.append(f"Market cap too high (${market_cap} > ${CONFIG['max_market_cap']})")
    
    if vol_5min < CONFIG['min_volume_5min']:
        reasons.append(f"5-min volume too low (${vol_5min} < ${CONFIG['min_volume_5min']})")
    
    if social_score < CONFIG['min_social_score']:
        reasons.append(f"Social score too low ({social_score} < {CONFIG['min_social_score']})")
    
    if risk_level > CONFIG['max_risk_level']:
        reasons.append(f"Risk level too high ({risk_level} > {CONFIG['max_risk_level']})")
    
    if top_holder_percentage > 35:
        reasons.append(f"Top holder percentage too high ({top_holder_percentage}% > 35%)")
    
    return reasons

def calculate_confidence_score(token_data):
    """Calculate a confidence score for the token (0-100)"""
    score = 70  # Base score
    
    # Market cap factors
    market_cap = token_data.get('market_cap', 0)
    if market_cap < 500000:
        score -= 5
    elif market_cap > 5000000:
        score -= 10
    
    # Volume factors
    vol_5min = token_data.get('volume_5min', 0)
    if vol_5min > 50000:
        score += 5
    if vol_5min > 100000:
        score += 5
    
    # Social factors
    social_score = token_data.get('social_score', 0)
    if social_score > 70:
        score += 10
    
    # Risk factors
    risk_level = token_data.get('risk_level', 3)
    if risk_level == 1:
        score += 10
    elif risk_level == 2:
        score += 5
    
    # Age factors - newer tokens get a boost
    age_hours = token_data.get('age_hours', 48)
    if age_hours < 6:
        score += 10
    elif age_hours < 12:
        score += 5
    
    # Cap the score between 0 and 100
    return max(0, min(100, score))

@app.route('/webhook', methods=['POST'])
def webhook():
    """Handle webhook requests"""
    global processed_messages
    
    try:
        data = request.json
        logger.info(f"Received webhook: {json.dumps(data)}")
        
        # Extract message
        if 'message' in data:
            message = data['message']
            message_id = message.get('message_id')
            
            # Skip if already processed
            if message_id in processed_messages:
                return jsonify({'status': 'skipped', 'reason': 'already processed'})
            
            # Get message text
            if 'text' in message:
                message_text = message['text']
                from_id = message.get('from', {}).get('id')
                
                # Process the message
                asyncio.run(handle_signal_message(message_id, message_text, from_id))
                
                # Mark as processed
                processed_messages.add(message_id)
                save_processed_messages()
                
                return jsonify({'status': 'success'})
            # Handle forwarded messages
            elif 'forward_from_chat' in message and 'text' in message:
                forward_from = message.get('forward_from_chat', {})
                channel_id = forward_from.get('id')
                channel_title = forward_from.get('title', '')
                
                # Check if forwarded from Solbix channel
                if 'solbix' in channel_title.lower() or SOLBIX_CHANNEL in channel_title.lower():
                    message_text = message['text']
                    from_id = message.get('from', {}).get('id')
                    
                    # Process the message
                    asyncio.run(handle_signal_message(message_id, message_text, from_id))
                    
                    # Mark as processed
                    processed_messages.add(message_id)
                    save_processed_messages()
                    
                    return jsonify({'status': 'success'})
        
        return jsonify({'status': 'ignored'})
        
    except Exception as e:
        logger.error(f"Error handling webhook: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return jsonify({'status': 'error', 'message': str(e)})

def run_webhook_server():
    """Run the webhook server"""
    # Load previously processed messages
    global processed_messages
    processed_messages = load_processed_messages()
    logger.info(f"Loaded {len(processed_messages)} previously processed message IDs")
    
    # Start the Flask app
    app.run(host='0.0.0.0', port=8443)

def register_webhook():
    """Register webhook with Telegram"""
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN not set in environment")
        return False
    
    import requests
    
    # Get server IP address
    try:
        # Try to get the public IP
        response = requests.get('https://api.ipify.org')
        if response.status_code == 200:
            ip_address = response.text
            logger.info(f"Server IP address: {ip_address}")
            
            # Register webhook
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/setWebhook"
            webhook_url = f"https://{ip_address}:8443/webhook"
            data = {'url': webhook_url}
            
            response = requests.post(url, data=data)
            if response.status_code == 200:
                result = response.json()
                if result.get('ok'):
                    logger.info(f"Successfully registered webhook: {webhook_url}")
                    return True
                else:
                    logger.error(f"Failed to register webhook: {result.get('description')}")
            else:
                logger.error(f"Failed to register webhook: {response.status_code} {response.text}")
        else:
            logger.error(f"Failed to get IP address: {response.status_code} {response.text}")
    except Exception as e:
        logger.error(f"Error registering webhook: {e}")
    
    return False

def main():
    """Main function"""
    logger.info("Starting webhook monitor")
    
    # Send test message
    asyncio.run(send_message(
        CHAT_ID,
        "🤖 *Memecoin Signal Bot Webhook Monitor Started*\n\n"
        "I'm now ready to receive and process forwarded Solbix signals. "
        "Please forward messages from the Solbix channel to this bot.\n\n"
        "Monitoring with these filters:\n"
        f"- Market cap: ${CONFIG['min_market_cap']:,} to ${CONFIG['max_market_cap']:,}\n"
        f"- 5-min volume: ≥ ${CONFIG['min_volume_5min']:,}\n"
        f"- Social score: ≥ {CONFIG['min_social_score']}\n"
        f"- Risk level: ≤ {CONFIG['max_risk_level']}\n"
        f"- Top holder: ≤ 35%\n\n"
        "This monitor will filter signals based on your optimized criteria."
    ))
    
    # Register webhook if needed
    # Note: For now, we'll skip this as it requires HTTPS which is not supported in Replit
    # register_webhook()
    
    # Run webhook server
    run_webhook_server()

if __name__ == "__main__":
    main()
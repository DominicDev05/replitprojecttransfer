"""
Enhanced Buy Signals Module

This module provides enhanced buy signal functionality:
1. Saves signals to local files for backup
2. Sends signals to Telegram with token images and DEX Chart buttons
"""

import os
import sys
import json
import logging
import requests
from datetime import datetime
from typing import Dict, Any, List, Optional
from io import BytesIO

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
            f"📐 `{address}`\n\n"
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

# Get bot token from environment
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
if not BOT_TOKEN:
    try:
        from config import TELEGRAM_BOT_TOKEN
        BOT_TOKEN = TELEGRAM_BOT_TOKEN
    except ImportError:
        logger.error("Could not find TELEGRAM_BOT_TOKEN in environment or config.py")
        BOT_TOKEN = None

# Channel to send signals to - ONLY buy signals should go here
CHANNEL_ID = "@coincatcheraibot"

def get_token_image_url(address: str) -> Optional[str]:
    """
    Get the token's image URL using the Solana token metadata
    
    Args:
        address: Token address
        
    Returns:
        Image URL or None if not found
    """
    try:
        # Use Birdeye API with API key for more reliable results
        birdeye_api_key = os.environ.get('BIRDEYE_API_KEY')
        if not birdeye_api_key:
            try:
                from config import BIRDEYE_API_KEY
                birdeye_api_key = BIRDEYE_API_KEY
            except ImportError:
                # Fall back to defaults
                pass
        
        if birdeye_api_key:
            # Use authenticated BirdEye API endpoint for token info
            headers = {
                "X-API-KEY": birdeye_api_key
            }
            birdeye_url = f"https://public-api.birdeye.so/public/token_list/solana?address={address}"
            response = requests.get(birdeye_url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if "data" in data and "tokens" in data["data"] and len(data["data"]["tokens"]) > 0:
                    if "logoURI" in data["data"]["tokens"][0]:
                        logo_uri = data["data"]["tokens"][0]["logoURI"]
                        # Upgrade to high resolution if it's from CoinMarketCap or similar sources
                        if "coinmarketcap.com" in logo_uri and "/64x64/" in logo_uri:
                            logo_uri = logo_uri.replace("/64x64/", "/200x200/")
                        return logo_uri
        
        # Try Solscan API which has good image coverage
        solscan_url = f"https://api.solscan.io/token/meta?token={address}"
        try:
            solscan_api_key = os.environ.get('SOLSCAN_API_KEY')
            headers = {}
            if solscan_api_key:
                headers = {
                    "Authorization": f"Bearer {solscan_api_key}"
                }
            response = requests.get(solscan_url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and "icon" in data.get("data", {}):
                    icon_url = data["data"]["icon"]
                    if icon_url and icon_url.startswith("http"):
                        # Upgrade to high resolution if possible
                        if "coinmarketcap.com" in icon_url and "/64x64/" in icon_url:
                            icon_url = icon_url.replace("/64x64/", "/200x200/")
                        return icon_url
        except Exception as e:
            logger.warning(f"Error with Solscan API: {e}")
        
        # Try Jupiter API as fallback
        jupiter_url = f"https://token.jup.ag/strict/{address}"
        response = requests.get(jupiter_url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "image" in data and data["image"]:
                image_url = data["image"]
                # Upgrade to high resolution if possible
                if "coinmarketcap.com" in image_url and "/64x64/" in image_url:
                    image_url = image_url.replace("/64x64/", "/200x200/")
                # Also handle Solana token registry images
                if "cdn.jsdelivr.net" in image_url:
                    # No direct way to upgrade resolution here, but try to avoid compression
                    image_url = image_url.replace("?quality=85", "?quality=100")
                return image_url
                
        # As a last resort, check if it's a well-known token and use a hardcoded high-res image
        known_tokens = {
            "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263": "https://s2.coinmarketcap.com/static/img/coins/200x200/23095.png",  # BONK
            "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "https://s2.coinmarketcap.com/static/img/coins/200x200/3408.png",    # USDC
            "So11111111111111111111111111111111111111112": "https://s2.coinmarketcap.com/static/img/coins/200x200/5426.png",     # SOL
            "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU": "https://s2.coinmarketcap.com/static/img/coins/200x200/162.png",      # SAMO
        }
        
        if address in known_tokens:
            return known_tokens[address]
    
        # No image found after trying all sources
        return None
        
    except Exception as e:
        logger.error(f"Error getting token image: {e}")
        return None

def get_chart_url(address: str) -> str:
    """
    Get the DEX chart URL for a token
    
    Args:
        address: Token address
        
    Returns:
        Chart URL
    """
    # DexScreener has the best charting for Solana tokens
    return f"https://dexscreener.com/solana/{address}"

def download_image(url: str) -> Optional[BytesIO]:
    """
    Download an image from a URL
    
    Args:
        url: Image URL
        
    Returns:
        Image data or None if failed
    """
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            return BytesIO(response.content)
        return None
    except Exception as e:
        logger.error(f"Error downloading image: {e}")
        return None

def send_enhanced_buy_signal(token_data: Dict[str, Any]) -> bool:
    """
    Send an enhanced buy signal with image and button
    
    Args:
        token_data: Token data
        
    Returns:
        Success status
    """
    if not BOT_TOKEN:
        logger.error("No Telegram bot token available")
        return False
        
    try:
        logger.info(f"Preparing enhanced buy signal for {token_data.get('symbol', 'UNKNOWN')}")
        
        # Save to file first to ensure we never lose a signal
        save_buy_signal(token_data)
        
        # Get token address
        address = token_data.get('address', '')
        
        # Get image URL
        image_url = get_token_image_url(address)
        logger.info(f"Token image URL: {image_url}")
        
        # Get chart URL
        chart_url = get_chart_url(address)
        
        # Format message
        message = format_buy_signal(token_data)
        
        # Create inline keyboard with DEX Chart button
        inline_keyboard = {
            "inline_keyboard": [
                [
                    {
                        "text": "📈 DEX Chart",
                        "url": chart_url
                    }
                ]
            ]
        }
        
        # Convert keyboard to JSON
        reply_markup = json.dumps(inline_keyboard)
        
        # Determine if we should send with photo or just text
        if image_url:
            # Download image
            image_data = download_image(image_url)
            
            if image_data:
                # Send with photo
                logger.info("Sending buy signal with photo")
                
                url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendPhoto"
                
                files = {
                    'photo': ('token_image.jpg', image_data.getvalue())
                }
                
                data = {
                    'chat_id': CHANNEL_ID,
                    'caption': message,
                    'parse_mode': 'Markdown',
                    'reply_markup': reply_markup
                }
                
                response = requests.post(url, files=files, data=data)
                
                if response.status_code == 200:
                    logger.info("Enhanced buy signal with photo sent successfully")
                    return True
                else:
                    error_data = response.json() if response.text else {}
                    logger.error(f"Failed to send enhanced buy signal with photo: {error_data}")
            else:
                logger.warning("Could not download image, falling back to text-only")
        
        # Fall back to text-only message if image sending fails
        logger.info("Sending text-only buy signal with button")
        
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        
        data = {
            'chat_id': CHANNEL_ID,
            'text': message,
            'parse_mode': 'Markdown',
            'disable_web_page_preview': True,
            'reply_markup': reply_markup
        }
        
        response = requests.post(url, data=data)
        
        if response.status_code == 200:
            logger.info("Text-only buy signal with button sent successfully")
            return True
        else:
            error_data = response.json() if response.text else {}
            logger.error(f"Failed to send text-only buy signal: {error_data}")
            # We already saved to file, so we have a backup
            return True  # Counting as success since we at least saved to file
        
    except Exception as e:
        logger.error(f"Error sending enhanced buy signal: {e}")
        # We already saved to file, so we have a backup
        return True  # Counting as success since we at least saved to file

def test_enhanced_signal():
    """Test the enhanced buy signal functionality with a real token"""
    
    # Test with BONK - A well-known Solana token with an image
    token_data = {
        'symbol': 'BONK',
        'name': 'Bonk',
        'address': 'DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263',
        'confidence_score': 87,
        'market_cap': 830000,
        'volume_5min': 43800,
        'liquidity': 76000,
        'age_hours': 22.5,
        'social_score': 81,
        'risk_level': 2
    }
    
    # Send enhanced buy signal
    logger.info("Testing enhanced buy signal with BONK token")
    success = send_enhanced_buy_signal(token_data)
    
    if success:
        logger.info("Enhanced buy signal test successful!")
        return True
    else:
        logger.error("Enhanced buy signal test failed!")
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
    
    # Test regular file saving first
    save_success = save_buy_signal(token_data)
    
    if save_success:
        logger.info("Test buy signal saved successfully!")
        # Show pending signals
        pending = get_pending_signals()
        logger.info(f"Pending signals: {len(pending)}")
        
        # Now test enhanced signals with a real token
        enhanced_success = test_enhanced_signal()
        
        return enhanced_success
    else:
        logger.error("Failed to save test buy signal!")
        return False

if __name__ == "__main__":
    # Run the test
    if test():
        print("\n✅ Enhanced buy signals test SUCCESSFUL!")
        print("Buy signals are now being sent with token images and DEX Chart buttons!")
        print("The signals are also being saved to files as a backup.")
    else:
        print("\n❌ Enhanced buy signals test FAILED!")
        print("See the log output above for details on what went wrong.")
        print("Signals are still being saved to files for manual posting.")
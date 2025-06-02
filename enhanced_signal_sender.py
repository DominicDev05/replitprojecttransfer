"""
Enhanced Signal Sender with Images and Buttons

This module sends buy signals to Telegram with:
1. Token profile image
2. Formatted signal message
3. DEX Chart button
"""

import os
import sys
import json
import logging
import requests
from typing import Dict, Any, Optional
from io import BytesIO

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("enhanced_signals.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("enhanced_signals")

# Get bot token from environment
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
if not BOT_TOKEN:
    try:
        from config import TELEGRAM_BOT_TOKEN
        BOT_TOKEN = TELEGRAM_BOT_TOKEN
    except ImportError:
        logger.error("Could not find TELEGRAM_BOT_TOKEN in environment or config.py")
        BOT_TOKEN = None

# Channel to send signals to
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
                        return data["data"]["tokens"][0]["logoURI"]
        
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
                        return icon_url
        except Exception as e:
            logger.warning(f"Error with Solscan API: {e}")
        
        # Try Jupiter API as fallback
        jupiter_url = f"https://token.jup.ag/strict/{address}"
        response = requests.get(jupiter_url, timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            if "image" in data and data["image"]:
                return data["image"]
                
        # As a last resort, check if it's a well-known token and use a hardcoded image
        known_tokens = {
            "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263": "https://s2.coinmarketcap.com/static/img/coins/64x64/23095.png",  # BONK
            "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v": "https://s2.coinmarketcap.com/static/img/coins/64x64/3408.png",    # USDC
            "So11111111111111111111111111111111111111112": "https://s2.coinmarketcap.com/static/img/coins/64x64/5426.png",     # SOL
            "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU": "https://s2.coinmarketcap.com/static/img/coins/64x64/162.png",      # SAMO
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

def format_buy_signal(token_data: Dict[str, Any]) -> str:
    """
    Format the buy signal message text
    
    Args:
        token_data: Token data
        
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
            return False
        
    except Exception as e:
        logger.error(f"Error sending enhanced buy signal: {e}")
        return False

def test_with_token(address: str, name: str, symbol: str) -> bool:
    """
    Test with a real token
    
    Args:
        address: Token address
        name: Token name
        symbol: Token symbol
        
    Returns:
        Success status
    """
    # Create test token data
    token_data = {
        'symbol': symbol,
        'name': name,
        'address': address,
        'confidence_score': 87,
        'market_cap': 830000,
        'volume_5min': 43800,
        'liquidity': 76000,
        'age_hours': 22.5,
        'social_score': 81,
        'risk_level': 2
    }
    
    # Send enhanced buy signal
    return send_enhanced_buy_signal(token_data)

def main():
    """Main function"""
    # Test with BONK - A well-known Solana token with an image
    if test_with_token(
        address="DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
        name="Bonk",
        symbol="BONK"
    ):
        print("\n✅ Enhanced buy signal sent successfully!")
    else:
        print("\n❌ Failed to send enhanced buy signal!")

if __name__ == "__main__":
    main()
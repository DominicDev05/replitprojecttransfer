"""
Message Parser

This module provides utility functions for parsing Solbix channel signal messages
into structured data for analysis.
"""

import re
import logging

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def parse_signal_message(message_text):
    """
    Parse a signal message from Solbix_Bot Signals channel
    
    Parameters:
    - message_text: The text of the message to parse
    
    Returns:
    - dict: A dictionary containing parsed token information
    
    This parser has been enhanced to handle various Solbix message formats
    and to extract all relevant token metrics needed for our analysis.
    """
    # Initialize result dictionary
    result = {
        'name': None,
        'symbol': None,
        'address': None,
        'market_cap': 0,
        'vol_5min': 0,
        'top_holder_pct': 100,
        'liquidity_burned': False,
        'mint_disabled': False,
        'confidence_score': 0,
        'social_score': 0,
        'risk_level': 5,
        'token_age': 'Unknown',
        'has_viral_content': False,
        'price_correlates_social': False
    }
    
    try:
        # Extract token name and symbol
        name_symbol_match = re.search(r'\*([^*]+)\s+\(([^)]+)\)\*', message_text)
        if name_symbol_match:
            result['name'] = name_symbol_match.group(1).strip()
            result['symbol'] = name_symbol_match.group(2).strip()
        
        # Extract token address
        address_match = re.search(r'`([^`]+)`', message_text)
        if address_match:
            result['address'] = address_match.group(1).strip()
        
        # Extract market cap
        market_cap_match = re.search(r'Market\s+Cap(?:\s*[:-]?\s*|\s*:\s*)(?:[$]?)\s*([\d,]+\.?\d*[KMBkmbTt]?)', message_text, re.IGNORECASE)
        if market_cap_match:
            mc_str = market_cap_match.group(1).strip().replace(',', '')
            result['market_cap'] = parse_number_with_unit(mc_str)
            
        # Extract volume
        volume_match = re.search(r'(?:Vol(?:ume)?(?:\s+\d+min)?|5(?:\s*)min(?:\s*)vol(?:ume)?)(?:\s*[:-]?\s*|\s*:\s*)(?:[$]?)\s*([\d,]+\.?\d*[KMBkmbt]?)', message_text, re.IGNORECASE)
        if volume_match:
            vol_str = volume_match.group(1).strip().replace(',', '')
            result['vol_5min'] = parse_number_with_unit(vol_str)
        
        # Check for risk level
        risk_match = re.search(r'Risk(?:\s+Level)?(?:\s*[:-]?\s*|\s*:\s*)(?:(\d)(?:/(\d))?)', message_text, re.IGNORECASE)
        if risk_match:
            result['risk_level'] = int(risk_match.group(1))
        
        # Check for top holder
        top_holder_match = re.search(r'Top\s+Holder(?:\s*[:-]?\s*|\s*:\s*)(?:<?\s*(\d+)%|\d+\.?\d*%)', message_text, re.IGNORECASE)
        if top_holder_match:
            result['top_holder_pct'] = int(top_holder_match.group(1))
            
        # Extract token age
        age_match = re.search(r'(?:Age|Token\s+Age)(?:\s*[:-]?\s*|\s*:\s*)(?:(\d+)\s*(hour|hr|day|min|minute|second|sec|month)s?)', message_text, re.IGNORECASE)
        if age_match:
            value = int(age_match.group(1))
            unit = age_match.group(2).lower()
            if unit in ['minute', 'min']:
                result['token_age'] = f"{value} minutes"
            elif unit in ['second', 'sec']:
                result['token_age'] = f"{value} seconds"
            elif unit in ['hour', 'hr']:
                result['token_age'] = f"{value} hours"
            elif unit == 'day':
                result['token_age'] = f"{value} days"
            elif unit == 'month':
                result['token_age'] = f"{value} months"
        
        # Check for security features
        result['liquidity_burned'] = 'burn' in message_text.lower() and 'liquidity' in message_text.lower()
        result['mint_disabled'] = 'mint' in message_text.lower() and ('disabled' in message_text.lower() or 'revoked' in message_text.lower())
        
        # Check for confidence and social score
        confidence_match = re.search(r'Confidence(?:\s+Score)?(?:\s*[:-]?\s*|\s*:\s*)(?:(\d+\.?\d*)%?)', message_text, re.IGNORECASE)
        if confidence_match:
            result['confidence_score'] = float(confidence_match.group(1))
            
        social_match = re.search(r'Social(?:\s+Score)?(?:\s*[:-]?\s*|\s*:\s*)(?:(\d+\.?\d*)/?(?:\d+)?)', message_text, re.IGNORECASE)
        if social_match:
            result['social_score'] = float(social_match.group(1))
        
        # Check for viral content and price correlation
        result['has_viral_content'] = 'viral' in message_text.lower()
        result['price_correlates_social'] = 'correlation' in message_text.lower()
        
        # If we have a name, symbol, and address, consider it successful
        if result['name'] and result['symbol'] and result['address']:
            return result
        else:
            logger.warning(f"Could not extract key token information from message")
            return None
            
    except Exception as e:
        logger.error(f"Error parsing signal message: {e}")
        return None

def parse_number_with_unit(number_str):
    """
    Parse a number string with optional unit (K, M, B, T)
    
    Parameters:
    - number_str: String representation of number (e.g., "1.5M", "500K")
    
    Returns:
    - float: The parsed number value
    """
    try:
        # Remove any remaining commas
        number_str = number_str.replace(',', '')
        
        # Check if the number has a unit
        if number_str[-1].upper() in ['K', 'M', 'B', 'T']:
            unit = number_str[-1].upper()
            value = float(number_str[:-1])
            
            if unit == 'K':
                return value * 1_000
            elif unit == 'M':
                return value * 1_000_000
            elif unit == 'B':
                return value * 1_000_000_000
            elif unit == 'T':
                return value * 1_000_000_000_000
        
        # No unit, just parse as float
        return float(number_str)
        
    except Exception as e:
        logger.error(f"Error parsing number with unit: {e}")
        return 0

# Test function
def test_parser():
    """Test the message parser with a sample message"""
    sample_message = """
🚨 Solbix Signal Alert 🚨

Token: *MoonToken (MOON)*
Contract: `SOLANA123456789abcdefghijklmnopqrstuvwxyz`

📊 Market Stats:
• Market Cap: $250K
• 5min Vol: $15K
• Age: 6 hours
• Top Holder: <30%

✅ Security Checks:
• Liquidity Burned: Yes
• Mint Disabled: Yes
• Honeypot Risk: Low

🔍 Analysis:
• Risk Level: 2/5
• Confidence Score: 75%
• Social Score: 80/100
• Viral Content: Detected
• Price-Social Correlation: High

🚀 Buy on Jupiter: https://jup.ag/swap/SOL-MOON

Not financial advice. DYOR.
"""
    
    result = parse_signal_message(sample_message)
    print(f"Parsed result: {result}")
    
    return result

if __name__ == "__main__":
    # Run parser test when script is executed directly
    test_parser()
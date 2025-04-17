"""
Message Parser

This module provides utility functions for parsing Solbix channel signal messages
into structured data for analysis.
"""

import re
import logging
from datetime import datetime, timedelta

# Set up logging
logging.basicConfig(level=logging.INFO)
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
    if not message_text:
        return None
    
    try:
        # Initialize result dictionary with default values
        result = {
            'name': None,
            'symbol': None,
            'contract_address': None,
            'market_cap': 0,
            'volume_5min': 0,
            'volume_24h': 0,
            'holders': 0,
            'age_hours': 24,  # Default to 24 hours old
            'social_score': 50,  # Default social score
            'risk_level': 3,  # Default risk level (1-5)
            'top_holder_percentage': 50,  # Default to 50%
            'parsed_time': datetime.now().isoformat()
        }
        
        # Extract token name and symbol
        name_match = re.search(r'🪙\s*([^🪙\n]+)', message_text)
        if name_match:
            name_parts = name_match.group(1).strip().split('$')
            if len(name_parts) >= 2:
                result['name'] = name_parts[0].strip()
                result['symbol'] = name_parts[1].strip().split()[0].strip()
            else:
                # Try different pattern
                symbol_match = re.search(r'\$([A-Z0-9]{2,10})', message_text)
                if symbol_match:
                    result['symbol'] = symbol_match.group(1)
                    
                    # If we have symbol but no name, try to extract name
                    if not result['name']:
                        # Look for name patterns
                        alt_name_match = re.search(r'(?:Token|Name|Project):\s*([^\n$]+)', message_text, re.IGNORECASE)
                        if alt_name_match:
                            result['name'] = alt_name_match.group(1).strip()
        
        # If still no symbol, try alternate patterns
        if not result['symbol']:
            alt_symbol_match = re.search(r'(?:Token|Symbol):\s*\$?([A-Z0-9]{2,10})', message_text, re.IGNORECASE)
            if alt_symbol_match:
                result['symbol'] = alt_symbol_match.group(1)
        
        # Extract contract address
        address_match = re.search(r'(?:CA|Contract|Address):\s*([A-Za-z0-9]{30,})', message_text, re.IGNORECASE)
        if address_match:
            result['contract_address'] = address_match.group(1).strip()
        
        # Extract market cap
        mcap_match = re.search(r'(?:Market Cap|MCAP):\s*\$?([0-9,.]+[KMB]?)', message_text, re.IGNORECASE)
        if mcap_match:
            result['market_cap'] = parse_number_with_unit(mcap_match.group(1))
        
        # Extract volume
        volume_match = re.search(r'(?:Volume|Vol)(?:\(5m\))?:\s*\$?([0-9,.]+[KMB]?)', message_text, re.IGNORECASE)
        if volume_match:
            result['volume_5min'] = parse_number_with_unit(volume_match.group(1))
        
        # Extract 24h volume if available
        volume_24h_match = re.search(r'(?:24h Volume|Volume 24h):\s*\$?([0-9,.]+[KMB]?)', message_text, re.IGNORECASE)
        if volume_24h_match:
            result['volume_24h'] = parse_number_with_unit(volume_24h_match.group(1))
        
        # Extract holders
        holders_match = re.search(r'(?:Holders|HODLers):\s*([0-9,.]+)', message_text, re.IGNORECASE)
        if holders_match:
            result['holders'] = parse_number_with_unit(holders_match.group(1))
        
        # Extract token age
        age_match = re.search(r'(?:Age|Created):\s*([0-9]+)\s*(minute|minutes|min|mins|hour|hours|hr|hrs|day|days|month|months)?', message_text, re.IGNORECASE)
        if age_match:
            age_value = int(age_match.group(1))
            age_unit = age_match.group(2).lower() if age_match.group(2) else 'hours'
            
            # Convert to hours
            if 'minute' in age_unit or 'min' in age_unit:
                age_hours = age_value / 60
            elif 'hour' in age_unit or 'hr' in age_unit:
                age_hours = age_value
            elif 'day' in age_unit:
                age_hours = age_value * 24
            elif 'month' in age_unit:
                age_hours = age_value * 24 * 30
            else:
                age_hours = age_value
                
            result['age_hours'] = age_hours
        
        # Extract social score from social activity indicators
        if 'twitter' in message_text.lower() or 'telegram' in message_text.lower() or 'website' in message_text.lower():
            # Count social presence indicators
            social_indicators = 0
            social_score = 50  # Base score
            
            if re.search(r'(?:Twitter|𝕏):\s*Yes', message_text, re.IGNORECASE):
                social_indicators += 1
                social_score += 10
            
            if re.search(r'Telegram:\s*Yes', message_text, re.IGNORECASE):
                social_indicators += 1
                social_score += 15
            
            if re.search(r'Website:\s*Yes', message_text, re.IGNORECASE):
                social_indicators += 1
                social_score += 10
                
            # Adjust based on follower counts if available
            followers_match = re.search(r'(?:Followers|Members):\s*([0-9,.]+[KMB]?)', message_text, re.IGNORECASE)
            if followers_match:
                followers = parse_number_with_unit(followers_match.group(1))
                if followers > 10000:
                    social_score += 15
                elif followers > 5000:
                    social_score += 10
                elif followers > 1000:
                    social_score += 5
            
            result['social_score'] = min(100, social_score)
        
        # Calculate risk level based on extracted information
        risk_level = 3  # Default moderate risk
        
        # Lower risk for higher market cap
        if result['market_cap'] > 5000000:
            risk_level -= 1
        elif result['market_cap'] < 100000:
            risk_level += 1
            
        # Lower risk for older tokens
        if result['age_hours'] > 72:  # 3+ days old
            risk_level -= 1
        elif result['age_hours'] < 6:  # Less than 6 hours
            risk_level += 1
            
        # Lower risk for higher holder count
        if result['holders'] > 1000:
            risk_level -= 1
        elif result['holders'] < 100:
            risk_level += 1
            
        # Cap risk level between 1-5
        result['risk_level'] = max(1, min(5, risk_level))
        
        # Extract top holder percentage if available
        top_holder_match = re.search(r'(?:Top Holder|Largest Holder):\s*([0-9,.]+)%', message_text, re.IGNORECASE)
        if top_holder_match:
            result['top_holder_percentage'] = float(top_holder_match.group(1).replace(',', ''))
        
        # If we have a token name and symbol, consider it successfully parsed
        if result['symbol'] and (result['name'] or result['contract_address']):
            return result
        else:
            logger.warning("Could not extract required token information from message")
            return None
            
    except Exception as e:
        logger.error(f"Error parsing message: {e}")
        return None

def parse_number_with_unit(number_str):
    """
    Parse a number string with optional unit (K, M, B, T)
    
    Parameters:
    - number_str: String representation of number (e.g., "1.5M", "500K")
    
    Returns:
    - float: The parsed number value
    """
    if not number_str:
        return 0
        
    # Remove commas and convert to uppercase
    number_str = number_str.replace(',', '').upper()
    
    # Check for units
    multiplier = 1
    if number_str.endswith('K'):
        multiplier = 1_000
        number_str = number_str[:-1]
    elif number_str.endswith('M'):
        multiplier = 1_000_000
        number_str = number_str[:-1]
    elif number_str.endswith('B'):
        multiplier = 1_000_000_000
        number_str = number_str[:-1]
    elif number_str.endswith('T'):
        multiplier = 1_000_000_000_000
        number_str = number_str[:-1]
    
    try:
        return float(number_str) * multiplier
    except ValueError:
        return 0

def test_parser():
    """Test the message parser with a sample message"""
    test_message = """
🪙 DIMENSION $DIMA 🪙

CA: 9999FWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v

Market Cap: $2.5M
Volume(5m): $50K
Holders: 874
Age: 16 hours

Twitter: Yes
Telegram: Yes
Website: Yes
Members: 8500

Top Holder: 18%
Liquidity: Locked
    """
    
    result = parse_signal_message(test_message)
    if result:
        print("Successfully parsed message:")
        for key, value in result.items():
            print(f"{key}: {value}")
    else:
        print("Failed to parse message")

if __name__ == "__main__":
    test_parser()
"""
Message Parser

This module provides functions for parsing token data from messages.
"""

import re
import logging

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger(__name__)

def parse_contract_address(message_text):
    """
    Parse a simple contract address input
    
    Parameters:
    - message_text: Raw message text that might contain a contract address
    
    Returns:
    - str: Contract address or None if not found
    """
    # Clean up the message
    message_text = message_text.strip()
    
    # Check if it's a simple Solana address - a base58 string of 32-44 chars
    if re.match(r'^[1-9A-HJ-NP-Za-km-z]{32,44}$', message_text):
        return message_text
    
    # Check for address in the message with or without prefix
    address_match = re.search(r'(?:CA:?\s*)?([1-9A-HJ-NP-Za-km-z]{32,44})', message_text)
    if address_match:
        return address_match.group(1).strip()
    
    return None

def parse_signal_message(message_text):
    """
    Parse a formatted token message into structured data
    
    Parameters:
    - message_text: The raw message text
    
    Returns:
    - dict: Parsed token data
    """
    try:
        # Initialize empty data object
        token_data = {}
        
        # Extract token name and symbol
        # Example: "🪙 GOLDEN PEPE $GPEPE 🪙"
        name_symbol_match = re.search(r'🪙\s+([\w\s]+)\s+\$([\w]+)', message_text)
        if name_symbol_match:
            token_data['name'] = name_symbol_match.group(1).strip()
            token_data['symbol'] = name_symbol_match.group(2).strip()
        else:
            # Alternative format
            name_symbol_match = re.search(r'^\s*(\w+)\s+\$(\w+)', message_text, re.MULTILINE)
            if name_symbol_match:
                token_data['name'] = name_symbol_match.group(1).strip()
                token_data['symbol'] = name_symbol_match.group(2).strip()
            else:
                # Try to extract just the symbol with $
                symbol_match = re.search(r'\$(\w+)', message_text)
                if symbol_match:
                    token_data['symbol'] = symbol_match.group(1).strip()
                    # If no name found, use symbol as name
                    token_data['name'] = token_data['symbol']
                else:
                    logger.warning("Could not extract token name and symbol")
                    return None
        
        # Extract contract address (CA)
        # Example: "CA: EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"
        ca_match = re.search(r'CA:?\s*([A-Za-z0-9]{32,})', message_text)
        if ca_match:
            token_data['contract_address'] = ca_match.group(1).strip()
        else:
            logger.warning("Could not extract contract address")
            return None
        
        # Extract market cap
        # Example: "Market Cap: $1.8M"
        mcap_match = re.search(r'Market\s*Cap:?\s*\$?([0-9,.]+)([KMB]?)', message_text, re.IGNORECASE)
        if mcap_match:
            mcap_value = mcap_match.group(1).replace(',', '')
            mcap_unit = mcap_match.group(2).upper() if mcap_match.group(2) else ''
            
            try:
                mcap_value = float(mcap_value)
                
                # Convert units to actual values
                if mcap_unit == 'K':
                    mcap_value *= 1000
                elif mcap_unit == 'M':
                    mcap_value *= 1000000
                elif mcap_unit == 'B':
                    mcap_value *= 1000000000
                
                token_data['market_cap'] = mcap_value
            except ValueError:
                logger.warning(f"Could not convert market cap to float: {mcap_match.group(0)}")
        else:
            logger.warning("Could not extract market cap")
            token_data['market_cap'] = 0
        
        # Extract 5-minute volume
        # Example: "Volume(5m): $65K"
        vol_match = re.search(r'Volume\s*\(?5m\)?:?\s*\$?([0-9,.]+)([KMB]?)', message_text, re.IGNORECASE)
        if vol_match:
            vol_value = vol_match.group(1).replace(',', '')
            vol_unit = vol_match.group(2).upper() if vol_match.group(2) else ''
            
            try:
                vol_value = float(vol_value)
                
                # Convert units to actual values
                if vol_unit == 'K':
                    vol_value *= 1000
                elif vol_unit == 'M':
                    vol_value *= 1000000
                elif vol_unit == 'B':
                    vol_value *= 1000000000
                
                token_data['volume_5min'] = vol_value
            except ValueError:
                logger.warning(f"Could not convert volume to float: {vol_match.group(0)}")
        else:
            logger.warning("Could not extract 5-minute volume")
            token_data['volume_5min'] = 0
        
        # Extract holders count
        # Example: "Holders: 754"
        holders_match = re.search(r'Holders:?\s*([0-9,]+)', message_text, re.IGNORECASE)
        if holders_match:
            try:
                holders = int(holders_match.group(1).replace(',', ''))
                token_data['holders'] = holders
            except ValueError:
                logger.warning(f"Could not convert holders to int: {holders_match.group(0)}")
        else:
            logger.warning("Could not extract holders count")
            token_data['holders'] = 0
        
        # Extract token age
        # Example: "Age: 8 hours"
        age_match = re.search(r'Age:?\s*([0-9,.]+)\s*(minute|minutes|hour|hours|day|days)', message_text, re.IGNORECASE)
        if age_match:
            try:
                age_value = float(age_match.group(1))
                age_unit = age_match.group(2).lower()
                
                # Convert to hours
                if 'minute' in age_unit:
                    age_value /= 60  # minutes to hours
                elif 'day' in age_unit:
                    age_value *= 24  # days to hours
                
                token_data['age_hours'] = age_value
            except ValueError:
                logger.warning(f"Could not convert age to float: {age_match.group(0)}")
        else:
            logger.warning("Could not extract token age")
            token_data['age_hours'] = 48  # Default to 48 hours (2 days)
        
        # Extract social presence
        # Twitter
        twitter_match = re.search(r'Twitter:?\s*(Yes|No)', message_text, re.IGNORECASE)
        if twitter_match:
            token_data['has_twitter'] = twitter_match.group(1).lower() == 'yes'
        else:
            logger.warning("Could not extract Twitter presence")
            token_data['has_twitter'] = False
        
        # Telegram
        telegram_match = re.search(r'Telegram:?\s*(Yes|No)', message_text, re.IGNORECASE)
        if telegram_match:
            token_data['has_telegram'] = telegram_match.group(1).lower() == 'yes'
        else:
            logger.warning("Could not extract Telegram presence")
            token_data['has_telegram'] = False
        
        # Website
        website_match = re.search(r'Website:?\s*(Yes|No)', message_text, re.IGNORECASE)
        if website_match:
            token_data['has_website'] = website_match.group(1).lower() == 'yes'
        else:
            logger.warning("Could not extract Website presence")
            token_data['has_website'] = False
        
        # Extract member count
        # Example: "Members: 7500"
        members_match = re.search(r'Members:?\s*([0-9,]+)', message_text, re.IGNORECASE)
        if members_match:
            try:
                members = int(members_match.group(1).replace(',', ''))
                token_data['members'] = members
            except ValueError:
                logger.warning(f"Could not convert members to int: {members_match.group(0)}")
        else:
            logger.warning("Could not extract members count")
            token_data['members'] = 0
        
        # Extract top holder percentage
        # Example: "Top Holder: 12%"
        top_holder_match = re.search(r'Top\s*Holder:?\s*([0-9,.]+)%?', message_text, re.IGNORECASE)
        if top_holder_match:
            try:
                top_holder = float(top_holder_match.group(1))
                token_data['top_holder_percentage'] = top_holder
            except ValueError:
                logger.warning(f"Could not convert top holder to float: {top_holder_match.group(0)}")
        else:
            logger.warning("Could not extract top holder percentage")
            token_data['top_holder_percentage'] = 100  # Default to 100% (worst case)
        
        # Extract liquidity status
        # Example: "Liquidity: Locked"
        liquidity_match = re.search(r'Liquidity:?\s*(Locked|Burned|Unlocked)', message_text, re.IGNORECASE)
        if liquidity_match:
            status = liquidity_match.group(1).lower()
            token_data['liquidity_locked'] = status == 'locked' or status == 'burned'
            token_data['liquidity_burned'] = status == 'burned'
        else:
            logger.warning("Could not extract liquidity status")
            token_data['liquidity_locked'] = False
            token_data['liquidity_burned'] = False
        
        # Calculate derived metrics
        
        # Social score (0-100)
        social_score = 0
        
        if token_data.get('has_twitter', False):
            social_score += 20
        
        if token_data.get('has_telegram', False):
            social_score += 30
        
        if token_data.get('has_website', False):
            social_score += 20
        
        members = token_data.get('members', 0)
        if members > 10000:
            social_score += 30
        elif members > 5000:
            social_score += 20
        elif members > 2000:
            social_score += 10
        
        token_data['social_score'] = social_score
        
        # Risk level (1-5, lower is better)
        risk_level = 3  # Default/middle risk
        
        # Adjust risk based on top holder
        top_holder = token_data.get('top_holder_percentage', 100)
        if top_holder <= 10:
            risk_level -= 1
        elif top_holder >= 30:
            risk_level += 1
        
        # Adjust risk based on liquidity
        if token_data.get('liquidity_burned', False):
            risk_level -= 1
        elif not token_data.get('liquidity_locked', False):
            risk_level += 1
        
        # Adjust risk based on age
        age_hours = token_data.get('age_hours', 48)
        if age_hours < 1:
            risk_level += 1  # Very new tokens are riskier
        elif age_hours > 48:
            risk_level -= 1  # Older tokens are less risky
        
        # Cap risk level between 1-5
        risk_level = max(1, min(5, risk_level))
        token_data['risk_level'] = risk_level
        
        return token_data
        
    except Exception as e:
        logger.error(f"Error parsing signal message: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return None

def test_parser():
    """Test the parser with a sample message"""
    sample_message = """
🪙 GOLDEN PEPE $GPEPE 🪙

CA: EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v

Market Cap: $1.8M
Volume(5m): $65K
Holders: 754
Age: 8 hours

Twitter: Yes
Telegram: Yes
Website: Yes
Members: 7500

Top Holder: 12%
Liquidity: Locked
    """
    
    result = parse_signal_message(sample_message)
    if result:
        print(f"Parsed message successfully!")
        for key, value in result.items():
            print(f"{key}: {value}")
    else:
        print("Failed to parse message")

if __name__ == "__main__":
    test_parser()
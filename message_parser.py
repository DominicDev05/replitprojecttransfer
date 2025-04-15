import logging
import re
from datetime import datetime, timedelta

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
    try:
        # Initialize result dictionary
        result = {}
        
        # Extract token name and symbol
        name_symbol_match = re.search(r'🪙\s*([^(]+)\s*\(([^)]+)\)', message_text)
        if name_symbol_match:
            result['name'] = name_symbol_match.group(1).strip()
            result['symbol'] = name_symbol_match.group(2).strip().lstrip('$')
        else:
            logger.warning("Failed to extract token name and symbol")
            return None
        
        # Extract token address - try multiple patterns
        address_patterns = [
            r'└\s*([a-zA-Z0-9]{30,})',  # Common Solbix format
            r'Contract:[\s\n]+└\s*([a-zA-Z0-9]{30,})',  # With Contract: label
            r'🔗\s*Contract:[\s\n]+└\s*([a-zA-Z0-9]{30,})'  # With emoji
        ]
        
        for pattern in address_patterns:
            address_match = re.search(pattern, message_text)
            if address_match:
                result['address'] = address_match.group(1).strip()
                break
        
        if 'address' not in result:
            # Try to find any long alphanumeric string that could be an address
            address_match = re.search(r'[a-zA-Z0-9]{30,}', message_text)
            if address_match:
                result['address'] = address_match.group(0).strip()
            else:
                logger.warning("Failed to extract token address")
                return None
        
        # Extract market cap - try multiple patterns
        market_cap_patterns = [
            r'Market Cap:?\s*\$([0-9,.]+)',  # $XXX,XXX format
            r'Market Cap:?\s*([0-9,.]+)',     # XXX,XXX format
            r'MC:?\s*\$([0-9,.]+)',           # MC: $XXX,XXX format
            r'MC:?\s*([0-9,.]+)'              # MC: XXX,XXX format
        ]
        
        for pattern in market_cap_patterns:
            market_cap_match = re.search(pattern, message_text)
            if market_cap_match:
                market_cap_str = market_cap_match.group(1).replace(',', '')
                result['market_cap'] = float(market_cap_str)
                break
        
        # Extract token age/creation time - try multiple patterns
        created_patterns = [
            r'Created:?\s*([^💊\n]+)',
            r'Age:?\s*([^💊\n]+)',
            r'Created:?\s*(.*?)(?=\n)'
        ]
        
        for pattern in created_patterns:
            created_match = re.search(pattern, message_text)
            if created_match:
                created_str = created_match.group(1).strip()
                break
        else:
            created_str = None
            
        if created_str:
            # Try to parse the creation time
            try:
                # Handle different time formats
                if 'ago' in created_str.lower():
                    # Calculate from relative time, e.g., "3 hours ago"
                    time_ago = created_str.lower().replace('ago', '').strip()
                    
                    # Extract numbers and units
                    time_units = {'second': 0, 'minute': 0, 'hour': 0, 'day': 0}
                    for unit in time_units.keys():
                        unit_match = re.search(r'(\d+)\s*' + unit, time_ago)
                        if unit_match:
                            time_units[unit] = int(unit_match.group(1))
                    
                    # Calculate the datetime
                    delta = timedelta(
                        days=time_units['day'],
                        hours=time_units['hour'],
                        minutes=time_units['minute'],
                        seconds=time_units['second']
                    )
                    result['created_at'] = datetime.now() - delta
                    result['token_age'] = created_str
                else:
                    # Try to parse as a specific date/time
                    try:
                        result['created_at'] = datetime.strptime(created_str, '%Y-%m-%d %H:%M:%S')
                    except:
                        # Just store the string if parsing fails
                        pass
                    result['token_age'] = created_str
            except:
                # If parsing fails, just store the string
                result['token_age'] = created_str
        
        # Check if it's a pump.fun token (multiple indicators)
        pump_fun_indicators = ['💊', 'pump.fun', 'VERIFIED ON PUMP']
        result['is_pump_fun'] = any(indicator.lower() in message_text.lower() for indicator in pump_fun_indicators)
        
        # Check if it's DexScreener Paid (multiple indicators)
        dex_indicators = ['✅', 'DEXSCREENER PAID', 'DEX SCREENER PAID']
        result['is_dex_screener_paid'] = any(indicator in message_text for indicator in dex_indicators)
        
        # Extract 5min volume if available - try multiple patterns
        vol_patterns = [
            r'5min Vol:?\s*\$([0-9,.]+)',
            r'5min Volume:?\s*\$([0-9,.]+)',
            r'5m Vol:?\s*\$([0-9,.]+)'
        ]
        
        for pattern in vol_patterns:
            vol_match = re.search(pattern, message_text)
            if vol_match:
                vol_str = vol_match.group(1).replace(',', '')
                result['vol_5min'] = float(vol_str)
                break
        
        logger.info(f"Parsed token: {result['name']} ({result['symbol']})")
        return result
        
    except Exception as e:
        logger.error(f"Error parsing signal message: {e}", exc_info=True)
        return None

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
        
        # Extract token address
        address_match = re.search(r'└\s*([a-zA-Z0-9]{30,})', message_text)
        if address_match:
            result['address'] = address_match.group(1).strip()
        else:
            logger.warning("Failed to extract token address")
            return None
        
        # Extract market cap
        market_cap_match = re.search(r'Market Cap:?\s*\$([0-9,.]+)', message_text)
        if market_cap_match:
            market_cap_str = market_cap_match.group(1).replace(',', '')
            result['market_cap'] = float(market_cap_str)
        else:
            # Try alternative format
            market_cap_match = re.search(r'Market Cap:?\s*([0-9,.]+)', message_text)
            if market_cap_match:
                market_cap_str = market_cap_match.group(1).replace(',', '')
                result['market_cap'] = float(market_cap_str)
        
        # Extract token age/creation time
        created_match = re.search(r'Created:?\s*([^💊\n]+)', message_text)
        if created_match:
            created_str = created_match.group(1).strip()
            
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
                    # This is simplified and might need adjustments
                    result['created_at'] = datetime.strptime(created_str, '%Y-%m-%d %H:%M:%S')
                    result['token_age'] = created_str
            except:
                # If parsing fails, just store the string
                result['token_age'] = created_str
        
        # Check if it's a pump.fun token
        result['is_pump_fun'] = '💊' in message_text or 'pump.fun' in message_text.lower()
        
        # Check if it's DexScreener Paid
        result['is_dex_screener_paid'] = '✅' in message_text and 'DexScreener Paid' in message_text
        
        # Extract 5min volume if available
        vol_match = re.search(r'5min Vol:?\s*\$([0-9,.]+)', message_text)
        if vol_match:
            vol_str = vol_match.group(1).replace(',', '')
            result['vol_5min'] = float(vol_str)
        
        return result
        
    except Exception as e:
        logger.error(f"Error parsing signal message: {e}", exc_info=True)
        return None

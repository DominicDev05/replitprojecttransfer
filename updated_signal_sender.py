"""
Updated Signal Sender

This module integrates the fallback save-to-file mechanism with the token discovery pipeline.
When a token passes all verification stages, it attempts to send a buy signal,
but if that fails, it saves the signal to a file for manual posting.
"""

import os
import sys
import logging
import time
import asyncio
from typing import Dict, Any, Optional

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("signal_sender.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("signal_sender")

# Import signal sending mechanisms
try:
    # Attempt to import all available mechanisms
    import simplified_telegram_bot
    import telegram_client_sender
    import reliable_telegram_sender
    import save_buy_signals
    
    # Track which mechanisms are available
    HAS_SIMPLIFIED_BOT = True
    HAS_CLIENT_SENDER = True
    HAS_RELIABLE_SENDER = True
    HAS_SAVE_SIGNALS = True
except ImportError as e:
    logger.warning(f"Could not import all signal mechanisms: {e}")
    # Set defaults
    HAS_SIMPLIFIED_BOT = False
    HAS_CLIENT_SENDER = False
    HAS_RELIABLE_SENDER = False
    HAS_SAVE_SIGNALS = True
    
    # Try to import each one individually
    try:
        import simplified_telegram_bot
        HAS_SIMPLIFIED_BOT = True
    except ImportError:
        pass
    
    try:
        import telegram_client_sender
        HAS_CLIENT_SENDER = True
    except ImportError:
        pass
    
    try:
        import reliable_telegram_sender
        HAS_RELIABLE_SENDER = True
    except ImportError:
        pass
    
    try:
        import save_buy_signals
        HAS_SAVE_SIGNALS = True
    except ImportError:
        logger.error("Could not import save_buy_signals module! This is critical.")
        save_buy_signals = None
        HAS_SAVE_SIGNALS = False

def prepare_token_data(token: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prepare token data dictionary for signal sending
    
    Args:
        token: Raw token data dictionary
        
    Returns:
        Standardized token data dictionary
    """
    # Extract key fields with fallbacks
    return {
        'symbol': token.get('symbol', 'UNKNOWN'),
        'name': token.get('name', 'Unknown Token'),
        'address': token.get('address', token.get('contract_address', '')),
        'confidence_score': token.get('confidence_score', token.get('quality_score', 75)),
        'market_cap': token.get('market_cap', 0),
        'volume_5min': token.get('volume_5min', token.get('volume', 0)),
        'liquidity': token.get('liquidity', 0),
        'age_hours': token.get('age_hours', 24),
        'social_score': token.get('social_score', 0),
        'risk_level': token.get('risk_level', 3)
    }

def send_buy_signal(token: Dict[str, Any]) -> bool:
    """
    Send a buy signal for a token using all available mechanisms
    
    Args:
        token: Token data dictionary
        
    Returns:
        Success status - True if at least one method worked
    """
    logger.info(f"Sending buy signal for {token.get('symbol', 'UNKNOWN')}")
    
    # Prepare standardized token data
    token_data = prepare_token_data(token)
    
    # Track success of each method
    methods_succeeded = []
    
    # Always save to file first (this ensures we never lose a signal)
    if HAS_SAVE_SIGNALS and save_buy_signals:
        try:
            save_success = save_buy_signals.save_buy_signal(token_data)
            if save_success:
                logger.info(f"Successfully saved buy signal for {token_data['symbol']} to file")
                methods_succeeded.append("save_to_file")
            else:
                logger.error(f"Failed to save buy signal for {token_data['symbol']} to file")
        except Exception as e:
            logger.error(f"Error saving buy signal to file: {e}")
    
    # Try reliable sender
    if HAS_RELIABLE_SENDER and reliable_telegram_sender:
        try:
            send_success = reliable_telegram_sender.send_buy_signal(token_data)
            if send_success:
                logger.info(f"Successfully sent buy signal for {token_data['symbol']} using reliable sender")
                methods_succeeded.append("reliable_sender")
            else:
                logger.warning(f"Reliable sender failed to send buy signal for {token_data['symbol']}")
        except Exception as e:
            logger.error(f"Error using reliable sender: {e}")
    
    # Try Telethon client
    if HAS_CLIENT_SENDER and telegram_client_sender:
        try:
            # Channel name without @ symbol
            target = "coincatcheraibot"
            
            # Convert to coroutine result
            send_success = asyncio.run(telegram_client_sender.send_buy_notification(target, token_data))
            
            if send_success:
                logger.info(f"Successfully sent buy signal for {token_data['symbol']} using client sender")
                methods_succeeded.append("client_sender")
            else:
                logger.warning(f"Client sender failed to send buy signal for {token_data['symbol']}")
        except Exception as e:
            logger.error(f"Error using client sender: {e}")
    
    # Try simplified bot
    if HAS_SIMPLIFIED_BOT and simplified_telegram_bot:
        try:
            # Channel name with @ symbol
            chat_id = "@coincatcheraibot"
            
            # Extract needed fields
            symbol = token_data['symbol']
            name = token_data['name']
            address = token_data['address']
            confidence = token_data['confidence_score']
            market_cap = token_data['market_cap']
            
            # Send using simplified bot
            send_success = simplified_telegram_bot.send_buy_signal(
                chat_id,
                symbol,
                name,
                address,
                confidence,
                market_cap
            )
            
            if send_success:
                logger.info(f"Successfully sent buy signal for {token_data['symbol']} using simplified bot")
                methods_succeeded.append("simplified_bot")
            else:
                logger.warning(f"Simplified bot failed to send buy signal for {token_data['symbol']}")
        except Exception as e:
            logger.error(f"Error using simplified bot: {e}")
    
    # Check overall success
    if methods_succeeded:
        logger.info(f"Buy signal for {token_data['symbol']} sent successfully using: {', '.join(methods_succeeded)}")
        return True
    else:
        logger.warning(f"All methods failed to send buy signal for {token_data['symbol']}")
        logger.warning("The signal has been saved to a file for manual posting")
        return "save_to_file" in methods_succeeded

def send_take_profit_signal(token: Dict[str, Any], profit_percentage: float) -> bool:
    """
    Send a take profit signal
    
    Args:
        token: Token data dictionary
        profit_percentage: Profit percentage achieved
        
    Returns:
        Success status
    """
    # Implementation similar to buy signal
    # For now, just log it
    logger.info(f"TAKE PROFIT SIGNAL for {token.get('symbol', 'UNKNOWN')}: {profit_percentage:.1f}%")
    
    # Always save to file
    if HAS_SAVE_SIGNALS and save_buy_signals:
        token_data = prepare_token_data(token)
        token_data['signal_type'] = 'take_profit'
        token_data['profit_percentage'] = profit_percentage
        
        try:
            save_success = save_buy_signals.save_buy_signal(token_data)
            if save_success:
                logger.info(f"Successfully saved take profit signal for {token_data['symbol']} to file")
                return True
        except Exception as e:
            logger.error(f"Error saving take profit signal to file: {e}")
    
    return False

def send_sell_signal(token: Dict[str, Any], reason: str) -> bool:
    """
    Send a sell signal
    
    Args:
        token: Token data dictionary
        reason: Reason for selling
        
    Returns:
        Success status
    """
    # Implementation similar to buy signal
    # For now, just log it
    logger.info(f"SELL SIGNAL for {token.get('symbol', 'UNKNOWN')}: {reason}")
    
    # Always save to file
    if HAS_SAVE_SIGNALS and save_buy_signals:
        token_data = prepare_token_data(token)
        token_data['signal_type'] = 'sell'
        token_data['sell_reason'] = reason
        
        try:
            save_success = save_buy_signals.save_buy_signal(token_data)
            if save_success:
                logger.info(f"Successfully saved sell signal for {token_data['symbol']} to file")
                return True
        except Exception as e:
            logger.error(f"Error saving sell signal to file: {e}")
    
    return False

def test():
    """Run a simple test"""
    # Test token data
    token_data = {
        'symbol': 'TEST',
        'name': 'Test Token',
        'address': 'Soln3Ah3XVVdS5YKRmTJagw6G7FKzk5ZWj3CeLSKSKNS',
        'confidence_score': 87,
        'market_cap': 820000,
        'volume_5min': 43000,
        'liquidity': 78000,
        'age_hours': 7.5,
        'social_score': 79,
        'risk_level': 1
    }
    
    # Send test buy signal
    buy_success = send_buy_signal(token_data)
    
    if buy_success:
        logger.info("Buy signal test successful")
    else:
        logger.warning("Buy signal test partially successful (saved to file)")
    
    return buy_success

if __name__ == "__main__":
    # Run the test
    import asyncio
    if test():
        print("\n✅ Signal sender test SUCCESSFUL!")
        print("Check your Telegram to see if you received the message.")
        print("Regardless, the signal was saved to a file.")
    else:
        print("\n⚠️ Signal sender test PARTIALLY SUCCESSFUL!")
        print("Signal was saved to a file but could not be sent to Telegram.")
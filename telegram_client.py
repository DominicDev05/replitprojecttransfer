import logging
import asyncio
import threading
from datetime import datetime
from telethon import TelegramClient, events
from telethon.tl.types import PeerChannel
import time

from config import (
    TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE, 
    TARGET_CHANNEL, NOTIFICATION_TELEGRAM_ID, TELEGRAM_BOT_TOKEN
)
from message_parser import parse_signal_message
from signal_generator import (
    generate_buy_signal, generate_take_profit_signal, 
    generate_sell_signal, should_take_profit, should_sell
)
from birdeye_api import check_token_safety
from tweetscout_api import check_social_score
from token_tracker import add_token_to_tracker, update_token_performance
from ml_model import train_model, predict_performance
from app import db, Token, SignalHistory

logger = logging.getLogger(__name__)

# Global client variable
client = None

async def send_notification(message):
    """Send a notification to the specified Telegram ID"""
    try:
        if client and client.is_connected():
            await client.send_message(NOTIFICATION_TELEGRAM_ID, message)
            logger.info(f"Notification sent to {NOTIFICATION_TELEGRAM_ID}")
        else:
            logger.error("Cannot send notification: client not connected")
    except Exception as e:
        logger.error(f"Error sending notification: {e}")

async def process_signal(message):
    """Process incoming signal from the target channel"""
    try:
        # Parse the message to extract token information
        token_info = parse_signal_message(message.text)
        if not token_info:
            logger.warning("Failed to parse signal message")
            return
        
        # Extract token details
        token_address = token_info.get('address')
        token_name = token_info.get('name')
        token_symbol = token_info.get('symbol')
        market_cap = token_info.get('market_cap')
        
        logger.info(f"Processing signal for {token_name} ({token_symbol})")
        
        # Check on-chain safety using BirdEye API
        safety_check = await check_token_safety(token_address)
        if not safety_check.get('is_safe', False):
            logger.warning(f"Token {token_symbol} failed safety check: {safety_check.get('reason')}")
            return
        
        # Check social metrics using TweetScout API
        social_check = await check_social_score(token_name, token_symbol)
        social_score = social_check.get('social_score', 0)
        
        # Use ML model to predict performance and generate confidence score
        prediction = predict_performance(token_info, safety_check, social_check)
        confidence_score = prediction.get('confidence', 0)
        min_target_mc = prediction.get('min_target_mc', market_cap * 5)  # Default 5x
        max_target_mc = prediction.get('max_target_mc', market_cap * 12)  # Default 12x
        risk_level = prediction.get('risk_level', 3)
        
        # Create token entry in database
        new_token = Token(
            name=token_name,
            symbol=token_symbol,
            address=token_address,
            market_cap=market_cap,
            created_at=token_info.get('created_at', datetime.now()),
            is_pump_fun=token_info.get('is_pump_fun', False),
            is_dex_screener_paid=token_info.get('is_dex_screener_paid', False),
            vol_5min=token_info.get('vol_5min', 0),
            min_target_mc=min_target_mc,
            max_target_mc=max_target_mc,
            confidence_score=confidence_score,
            social_score=social_score,
            risk_level=risk_level,
            signal_date=datetime.now(),
            status="buy"
        )
        
        db.session.add(new_token)
        db.session.commit()
        
        # Add to tracker for performance monitoring
        add_token_to_tracker(new_token.id, token_address, market_cap)
        
        # Generate buy signal
        buy_signal = generate_buy_signal(
            token_name=token_name,
            token_symbol=token_symbol,
            token_address=token_address,
            market_cap=market_cap,
            token_age=token_info.get('token_age', 'New'),
            is_pump_fun=token_info.get('is_pump_fun', False),
            is_dex_screener_paid=token_info.get('is_dex_screener_paid', False),
            vol_5min=token_info.get('vol_5min', 0),
            min_target_mc=min_target_mc,
            max_target_mc=max_target_mc,
            confidence_score=confidence_score,
            social_score=social_score,
            risk_level=risk_level
        )
        
        # Record this buy signal in history
        signal_history = SignalHistory(
            token_id=new_token.id,
            signal_type="buy",
            market_cap=market_cap,
            timestamp=datetime.now(),
            confidence_score=confidence_score,
            social_score=social_score
        )
        db.session.add(signal_history)
        db.session.commit()
        
        # Send buy signal notification
        await send_notification(buy_signal)
        
    except Exception as e:
        logger.error(f"Error processing signal: {e}", exc_info=True)

async def monitor_tracked_tokens():
    """Periodically check tracked tokens for take profit and sell signals"""
    while True:
        try:
            # Get all tokens with "buy" or "take_profit" status
            active_tokens = Token.query.filter(Token.status.in_(["buy", "take_profit"])).all()
            
            for token in active_tokens:
                # Update token performance data
                performance = await update_token_performance(token.id, token.address, token.market_cap)
                
                current_mc = performance.get('current_mc')
                price_change = performance.get('price_change')
                
                # Check if take profit should be triggered
                if token.status == "buy" and should_take_profit(performance):
                    # Generate take profit signal
                    take_profit_signal = generate_take_profit_signal(
                        token_id=token.id,
                        token_name=token.name,
                        token_symbol=token.symbol,
                        token_address=token.address,
                        entry_mc=token.market_cap,
                        current_mc=current_mc,
                        token_age=performance.get('token_age', 'Unknown'),
                        gain_x=price_change / 100,  # Convert percentage to X
                        gain_percent=price_change,
                        take_out_percent=performance.get('take_out_percent', 30),
                        new_min_target=performance.get('new_min_target'),
                        new_max_target=performance.get('new_max_target'),
                        updated_confidence=performance.get('updated_confidence'),
                        social_score=performance.get('social_score'),
                        risk_level=performance.get('risk_level')
                    )
                    
                    # Update token status
                    token.status = "take_profit"
                    token.market_cap = current_mc
                    
                    # Record this take profit signal in history
                    signal_history = SignalHistory(
                        token_id=token.id,
                        signal_type="take_profit",
                        market_cap=current_mc,
                        timestamp=datetime.now(),
                        performance=price_change,
                        confidence_score=performance.get('updated_confidence'),
                        social_score=performance.get('social_score')
                    )
                    db.session.add(signal_history)
                    db.session.commit()
                    
                    # Send take profit notification
                    await send_notification(take_profit_signal)
                
                # Check if sell should be triggered
                elif should_sell(performance):
                    # Generate sell signal
                    sell_signal = generate_sell_signal(
                        token_id=token.id,
                        token_name=token.name,
                        token_symbol=token.symbol,
                        token_address=token.address,
                        entry_mc=performance.get('entry_mc'),
                        current_mc=current_mc,
                        token_age=performance.get('token_age', 'Unknown'),
                        gain_x=price_change / 100,  # Convert percentage to X
                        gain_percent=price_change,
                        min_target=performance.get('min_target'),
                        max_target=performance.get('max_target'),
                        confidence=performance.get('confidence'),
                        social_score=performance.get('social_score')
                    )
                    
                    # Update token status
                    token.status = "sell"
                    token.market_cap = current_mc
                    
                    # Record this sell signal in history
                    signal_history = SignalHistory(
                        token_id=token.id,
                        signal_type="sell",
                        market_cap=current_mc,
                        timestamp=datetime.now(),
                        performance=price_change,
                        confidence_score=performance.get('confidence'),
                        social_score=performance.get('social_score')
                    )
                    db.session.add(signal_history)
                    db.session.commit()
                    
                    # Send sell notification
                    await send_notification(sell_signal)
                    
                    # Use this data to train model
                    train_model(token.id)
            
        except Exception as e:
            logger.error(f"Error monitoring tracked tokens: {e}", exc_info=True)
        
        # Sleep for 5 minutes before checking again
        await asyncio.sleep(300)

async def start_client():
    """Start the Telegram client and set up event handlers"""
    global client
    
    # Check if we have the Bot Token
    if not TELEGRAM_BOT_TOKEN:
        logger.error("Missing Telegram Bot Token in configuration")
        return
    
    try:
        # Create the bot client
        client = TelegramClient('memecoin_signal_bot', TELEGRAM_API_ID, TELEGRAM_API_HASH)
        
        # Connect to Telegram using bot token
        if TELEGRAM_BOT_TOKEN:
            await client.start(bot_token=TELEGRAM_BOT_TOKEN)
            logger.info("Telegram bot client connected")
        elif TELEGRAM_PHONE:
            await client.start(phone=TELEGRAM_PHONE)
            logger.info("Telegram user client connected")
        else:
            logger.error("No bot token or phone number provided")
            return
            
        # Test send a message to the configured user ID
        try:
            await client.send_message(NOTIFICATION_TELEGRAM_ID, "🤖 Memecoin Signal Bot is now connected and ready to provide signals!")
            logger.info(f"Test notification sent to {NOTIFICATION_TELEGRAM_ID}")
        except Exception as e:
            logger.error(f"Failed to send test notification: {e}", exc_info=True)
        
        # Find the target channel if monitoring is needed
        target_channel = None
        if TARGET_CHANNEL:
            try:
                async for dialog in client.iter_dialogs():
                    if dialog.name == TARGET_CHANNEL:
                        target_channel = dialog.entity
                        logger.info(f"Found target channel: {TARGET_CHANNEL}")
                        break
                else:
                    logger.warning(f"Could not find target channel: {TARGET_CHANNEL}")
            except Exception as e:
                logger.error(f"Error finding target channel: {e}", exc_info=True)
        
        # Register message handler for the target channel if found
        if target_channel:
            @client.on(events.NewMessage(chats=target_channel))
            async def handle_new_message(event):
                logger.info(f"New message received from {TARGET_CHANNEL}")
                await process_signal(event.message)
        
        # Start tracking tokens
        asyncio.create_task(monitor_tracked_tokens())
        
        # Run the client until disconnected
        await client.run_until_disconnected()
        
    except Exception as e:
        logger.error(f"Error starting Telegram client: {e}", exc_info=True)

def telegram_client_thread():
    """Run the Telegram client in a separate thread"""
    asyncio.run(start_client())

def start_telegram_client():
    """Start the Telegram client in a separate thread"""
    thread = threading.Thread(target=telegram_client_thread)
    thread.daemon = True
    thread.start()
    logger.info("Telegram client thread started")

"""
Reliable Telegram Sender

This module provides a more reliable way to send Telegram messages
by using multiple fallback methods, including take-profit and sell signals.

SECURITY WARNING: This legacy sender bypasses signal security controls.
Only the unified_sender should be used for new signals.
"""

import os
import sys
import logging
import requests
import datetime
import time
import hashlib
from typing import Dict, Any, Optional

# SECURITY GUARD: Block unauthorized signal sending
if not os.environ.get("FORCE_LEGACY_SENDER") == "1":
    logging.warning("🚫 BLOCKED_LEGACY_SENDER: reliable_telegram_sender blocked for security")
    logging.warning("🔒 All signals must go through unified_sender with SignalSecurityMonitor validation")
    logging.warning("💡 Use FORCE_LEGACY_SENDER=1 only for emergency testing")
    
    # Define dummy functions to prevent errors but block functionality
    def send_message(*args, **kwargs):
        logging.error("🚫 Legacy sender blocked - use unified_sender instead")
        return False
    
    def send_buy_signal(*args, **kwargs):
        logging.error("🚫 Legacy buy signal blocked - use unified_sender instead") 
        return False
        
    def send_sell_signal(*args, **kwargs):
        logging.error("🚫 Legacy sell signal blocked - use unified_sender instead")
        return False
    
    def send_take_profit_signal(*args, **kwargs):
        logging.error("🚫 Legacy take-profit signal blocked - use unified_sender instead")
        return False
    
    # Exit early to prevent the rest of the module from loading
    # Define module-level functions to prevent import errors
    __all__ = ['send_message', 'send_buy_signal', 'send_sell_signal', 'send_take_profit_signal']
    
    # Block further execution of the module
    import sys
    sys.exit()

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("telegram_sender.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("telegram_sender")

# Get bot token from environment
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
if not BOT_TOKEN:
    try:
        from config import TELEGRAM_BOT_TOKEN
        BOT_TOKEN = TELEGRAM_BOT_TOKEN
    except ImportError:
        logger.error('No TELEGRAM_BOT_TOKEN found in environment or config')
        BOT_TOKEN = None

# Your personal Telegram ID
PERSONAL_ID = 7426699378  # From config.py

# Channel to send signals to
CHANNEL_ID = "@coincatcheraibot"  # The Coin Catcher channel

# Anti-spam cache for deduplication (5 minute TTL)
_message_cache = {}
_last_signal_cache = {}
MESSAGE_COOLDOWN = 300  # 5 minutes

def _clean_expired_cache():
    """Clean expired entries from caches"""
    current_time = time.time()
    
    # Clean message cache (keep for 10 minutes)
    expired_msg_keys = [k for k, v in _message_cache.items() if current_time - v > 600]
    for k in expired_msg_keys:
        del _message_cache[k]
    
    # Clean signal cache (keep for 5 minutes)
    expired_signal_keys = [k for k, v in _last_signal_cache.items() if current_time - v['timestamp'] > MESSAGE_COOLDOWN]
    for k in expired_signal_keys:
        del _last_signal_cache[k]

def _get_message_hash(message: str) -> str:
    """Get hash of message content for deduplication"""
    # Remove timestamps and dynamic parts for better deduplication
    cleaned = message.replace(datetime.datetime.now().strftime('%H:%M'), 'XX:XX')
    return hashlib.md5(cleaned.encode()).hexdigest()[:12]

def format_market_cap(market_cap: float) -> str:
    """Format market cap with K/M/B notation"""
    if market_cap >= 1_000_000_000:
        return f"${market_cap / 1_000_000_000:.1f}B"
    elif market_cap >= 1_000_000:
        return f"${market_cap / 1_000_000:.1f}M"
    elif market_cap >= 1_000:
        return f"${market_cap / 1_000:.0f}K"
    else:
        return f"${market_cap:.0f}"

def format_hours_ago(hours: float) -> str:
    """Format hours ago with proper rounding"""
    if hours < 1.0:
        minutes = int(hours * 60)
        return f"{minutes} minutes ago"
    else:
        rounded_hours = round(hours, 1)
        if rounded_hours == int(rounded_hours):
            return f"{int(rounded_hours)} hours ago"
        else:
            return f"{rounded_hours} hours ago"

def _should_block_duplicate(token_address: str, message_type: str, message: str) -> bool:
    """Check if message should be blocked as duplicate"""
    current_time = time.time()
    _clean_expired_cache()
    
    # Create cache key
    msg_hash = _get_message_hash(message)
    cache_key = f"{token_address}_{message_type}_{msg_hash}"
    
    # Check if identical message sent recently
    if cache_key in _message_cache:
        time_since = current_time - _message_cache[cache_key]
        if time_since < MESSAGE_COOLDOWN:
            logger.warning(f"🚫 Blocking duplicate {message_type} for {token_address[:8]}... (sent {time_since:.1f}s ago)")
            return True
    
    # Check signal-specific cooldown
    signal_key = f"{token_address}_{message_type}"
    if signal_key in _last_signal_cache:
        time_since = current_time - _last_signal_cache[signal_key]['timestamp']
        if time_since < 180:  # Minimum 3 minutes between same signal types
            logger.warning(f"🚫 Blocking {message_type} for {token_address[:8]}... (cooldown: {time_since:.1f}s)")
            return True
    
    # Record this message
    _message_cache[cache_key] = current_time
    _last_signal_cache[signal_key] = {'timestamp': current_time, 'hash': msg_hash}
    
    return False

def send_message(message: str, parse_mode="Markdown") -> bool:
    # SECURITY CRITICAL: This sender has been DISABLED to prevent security bypasses
    # All signals must go through unified_sender.py for proper security verification
    logger.error("🚨 SECURITY BLOCK: reliable_telegram_sender.py is DISABLED - Use unified_sender.py")
    logger.error("🚨 BYPASS ATTEMPT BLOCKED: This would have sent a signal without security verification")
    return False
    """
    🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard
    All signals must go through unified_sender.py with volume verification
    """
    logger.error("🚫 SECURITY BREACH BLOCKED: reliable_telegram_sender bypassed volume guard - use unified_sender.py")
    return False
    
    # OLD BYPASS CODE DISABLED:
    """
    Send a message to Telegram with multiple fallbacks
    
    Args:
        message: Message to send
        parse_mode: Parse mode to use
        
    Returns:
        Success status
    """
    # List of targets to try in order
    targets = [
        CHANNEL_ID,       # Try channel first
        PERSONAL_ID,      # Then try personal chat
    ]
    
    # Try each target until one succeeds
    for target in targets:
        try:
            logger.info(f"Trying to send message to {target}")
            
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            data = {
                "chat_id": target,
                "text": message,
                "parse_mode": parse_mode,
                "disable_web_page_preview": True
            }
            
            response = requests.post(url, data=data)
            
            if response.status_code == 200:
                logger.info(f"Message sent successfully to {target}")
                return True
            else:
                error_data = response.json() if response.text else {}
                logger.error(f"Failed to send to {target}: {error_data}")
                # Continue to next target
        except Exception as e:
            logger.error(f"Error sending to {target}: {e}")
            # Continue to next target
    
    # If we get here, all targets failed
    logger.error("All targets failed, could not send message")
    return False

def _format_multiplier(roi_percentage: float) -> str:
    """Format ROI as multiplier (e.g., 200% = 2.0x, 346% = 3.5x, 20% = 0.2x)"""
    try:
        multiplier = roi_percentage / 100.0
        return f"{multiplier:.1f}x"
    except:
        return "0.0x"

def _format_duration(hours: float) -> str:
    """Format duration properly instead of messy decimals"""
    try:
        if hours < 1.0:
            minutes = int(hours * 60)
            return f"{minutes}min"
        elif hours < 24.0:
            return f"{hours:.1f}h"
        elif hours < 168.0:  # less than 7 days
            days = int(hours // 24)
            remaining_hours = int(hours % 24)
            if remaining_hours == 0:
                return f"{days}d"
            else:
                return f"{days}d {remaining_hours}h"
        else:
            days = int(hours // 24)
            return f"{days}d"
    except:
        return f"{hours:.1f}h"

def send_enhanced_buy_signal(token_data: Dict[str, Any], signal_type: str = "BUY", conviction_score: int = 8, ai_reasoning: str = None) -> bool:
    """
    🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard
    """
    logger.error("🚫 SECURITY BREACH BLOCKED: send_enhanced_buy_signal bypassed volume guard - use unified_sender.py")
    return False
    
    # OLD BYPASS CODE DISABLED:
    """
    Enhanced buy signal sender with AI confidence and 80/20 system integration
    Includes AI confidence percentage and bullish reasoning category in messages
    """
    # Extract AI confidence data
    ai_confidence = token_data.get('ai_confidence_percentage', 50)
    signal_category = token_data.get('signal_category', 'LEARNING_SIGNAL')
    confidence_analyzer_score = token_data.get('confidence_analyzer_score', ai_confidence)
    learning_ai_score = token_data.get('learning_ai_score', ai_confidence)
    bullish_prediction_type = token_data.get('bullish_prediction_type', '20_PERCENT')
    
    # Determine signal emoji and header based on category
    if signal_category == 'HIGH_CONFIDENCE_BULLISH':
        confidence_emoji = "🚀"
        signal_header = "🚀 *HIGH CONFIDENCE BULLISH SIGNAL!* 🚀"
        signal_description = "High-confidence bullish prediction (80% signals)"
    else:
        confidence_emoji = "📈"
        signal_header = "📈 *LEARNING SIGNAL OPPORTUNITY* 📈"
        signal_description = "Learning signal with moderate confidence (20% signals)"
    
    # Add AI confidence section to token data for message formatting
    enhanced_token_data = {
        **token_data,
        'signal_header': signal_header,
        'signal_description': signal_description,
        'confidence_emoji': confidence_emoji,
        'ai_confidence_display': f"{ai_confidence:.1f}%",
        'confidence_breakdown': f"AI Analyzer: {confidence_analyzer_score:.1f}% | Learning AI: {learning_ai_score:.1f}%",
        'signal_category_display': signal_category.replace('_', ' ').title()
    }
    
    logger.info(f"🤖 Enhanced signal: {signal_category} with {ai_confidence:.1f}% AI confidence")
    
    # Call the original function with enhanced data
    return send_buy_signal(enhanced_token_data, signal_type, conviction_score, ai_reasoning)

def send_buy_signal(token_data: Dict[str, Any], signal_type: str = "BUY", conviction_score: int = 8, ai_reasoning: str = None) -> bool:
    """
    🚫 SECURITY DISABLED: This sender bypassed bulletproof volume guard
    """
    logger.error("🚫 SECURITY BREACH BLOCKED: send_buy_signal bypassed volume guard - use unified_sender.py")
    return False
    
    # OLD BYPASS CODE DISABLED:
    """
    Send a buy signal to Telegram
    
    Args:
        token_data: Token data dictionary
        
    Returns:
        Success status
    """
    # 🛡️ BULLETPROOF GLOBAL DUPLICATE PROTECTION - ATOMIC CHECK
    # This prevents ALL duplicate signals with file locking for race condition protection
    import fcntl
    import time
    
    address = token_data.get('address', '')
    name = token_data.get('name', 'Unknown Token')
    
    if not address:
        logger.error(f"❌ No address found for token {name} - cannot check duplicates")
        return False
    
    # ATOMIC DUPLICATE CHECK: Use file locking to prevent race conditions
    lock_file = f"data/signal_lock_{address[:12]}.lock"
    os.makedirs("data", exist_ok=True)
    
    try:
        with open(lock_file, 'w') as lock_fd:
            fcntl.flock(lock_fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            
            # Check deduplication using bulletproof cross-process system
            try:
                from bulletproof_signal_deduplicator import bulletproof_dedup
                if bulletproof_dedup.is_duplicate_signal(token_data, "buy"):
                    logger.info(f"🚫 BULLETPROOF DUPLICATE BLOCKED: {name} already sent (cross-process check)")
                    return True  # Return True to indicate "handled" (already sent)
            except Exception as e:
                logger.warning(f"⚠️ Bulletproof deduplication check failed for {name}: {e}")
                # Fallback to old system
                try:
                    from signal_deduplication_system import signal_dedup
                    if signal_dedup.is_duplicate(address, name):
                        logger.info(f"🚫 FALLBACK DUPLICATE BLOCKED: {name} already sent (file-locked check)")
                        return True
                except Exception as e2:
                    logger.warning(f"⚠️ Fallback deduplication also failed for {name}: {e2}")
            
            # If we reach here, signal is unique - mark as processing immediately using bulletproof system
            try:
                from bulletproof_signal_deduplicator import bulletproof_dedup
                bulletproof_dedup.mark_signal_sent(token_data, "buy", {'transport_layer': 'reliable_telegram_sender'})
                logger.info(f"✅ BULLETPROOF LOCK: {name} marked as sent across all processes - proceeding with send")
            except Exception as e:
                logger.error(f"❌ Failed to mark {name} as sent during bulletproof check: {e}")
                # Try fallback system
                try:
                    from signal_deduplication_system import signal_dedup
                    signal_dedup.mark_as_sent(address, name)
                    logger.info(f"✅ FALLBACK LOCK: {name} marked as sent - proceeding with send")
                except Exception as e2:
                    logger.error(f"❌ Both bulletproof and fallback marking failed for {name}: {e2}")
                    return False
                
    except (IOError, OSError):
        # Lock acquisition failed - another process is sending this signal
        logger.info(f"🚫 ATOMIC LOCK BLOCKED: {name} already being processed by another instance")
        return True  # Return True since another process is handling it
    
    try:
        # CRITICAL: Extract data for processing
        symbol = token_data.get('symbol', 'UNKNOWN')
        
        # REDUNDANT PROTECTION: Additional checks (atomic check above is primary)
        preview_msg = f"BUY_SIGNAL {name} {symbol}"
        message_type = "buy_signal"
        
        if _should_block_duplicate(address, message_type, preview_msg):
            logger.warning(f"🚫 SECONDARY DUPLICATE BLOCKED: Buy signal for {name} (atomic check may have failed)")
            return True  # Return True to avoid error handling downstream
        # Calculate confidence score based on token data (0-100%) - NEVER allow 0%
        try:
            # Use confidence_score from token_data if available (already 0-100%)
            if 'confidence_score' in token_data and token_data['confidence_score'] > 0:
                confidence = max(10, min(100, int(token_data['confidence_score'])))  # Min 10%, never 0%
                logger.debug(f"✅ Using confidence_score from token_data: {confidence}%")
            else:
                # Fallback: Calculate from conviction score if available
                conviction_score = token_data.get('conviction_score', 8)
                if conviction_score >= 0:
                    # Map conviction score (0-16) to confidence percentage (10-100%) - NEVER 0%
                    confidence = max(10, min(100, int((conviction_score / 16.0) * 100)))
                    logger.debug(f"🔢 Calculated from conviction_score {conviction_score}: {confidence}%")
                else:
                    # Only override confidence if AI hasn't already set it
                    existing_confidence = token_data.get('confidence_percentage', 0)
                    ml_used = token_data.get('ml_confidence_used', False)
                    
                    if ml_used and existing_confidence > 0:
                        confidence = existing_confidence
                        logger.info(f"✅ Preserving AI confidence {confidence}% despite negative conviction {conviction_score}")
                    else:
                        confidence = 50  # Moderate default for negative scores
                        logger.warning(f"⚠️ Negative conviction score {conviction_score}, using 50% confidence")
        except Exception as e:
            logger.warning(f"Confidence calculation failed: {e}")
            conviction_score = token_data.get('conviction_score', 8)
            confidence = max(10, min(100, int((conviction_score / 16.0) * 100))) if conviction_score >= 0 else 50
            logger.debug(f"🛠️ Fallback confidence calculation: {confidence}%")
        market_cap = float(token_data.get('market_cap', 0))
        volume_5min = float(token_data.get('volume_5min', 0))
        liquidity = float(token_data.get('liquidity', 0))
        created_hours_ago = float(token_data.get('age_hours', 24))
        social_score = float(token_data.get('social_score', 0))
        risk_level = int(float(token_data.get('risk_level', 3)))
        
        # Format created time using proper formatting function
        created_time = format_hours_ago(created_hours_ago)
        
        # Format risk level display with safe type conversion
        risk_display = "🔴" * int(min(risk_level, 5)) + "⚪" * int(5 - min(risk_level, 5))
        
        # Use dynamic signal generation for personalized targets
        from dynamic_signal_generator import DynamicSignalGenerator
        
        # Track signal for ROI analysis with multiple fallbacks
        signal_saved = False
        
        # Try primary tracker
        try:
            from simple_signal_tracker import signal_tracker
            success = signal_tracker.save_signal(token_data, 
                                     token_data.get('signal_type', 'EARLY_ENTRY'), 
                                     int(confidence / 8.33))  # Convert percentage back to 0-12 scale
            if success:
                signal_saved = True
                logger.info(f"✅ Signal tracked successfully in primary system")
        except Exception as e:
            logger.error(f"❌ Primary signal tracking failed: {e}")
        
        # Fallback: Save to backup JSON file
        if not signal_saved:
            try:
                import json
                import time
                backup_signal = {
                    'token_name': name,
                    'token_symbol': symbol,
                    'token_address': address,
                    'timestamp': time.time(),
                    'signal_type': token_data.get('signal_type', 'EARLY_ENTRY'),
                    'conviction_score': int(confidence / 8.33),
                    'confidence_percentage': confidence,
                    'market_cap': market_cap,
                    'volume_5min': volume_5min,
                    'liquidity': liquidity,
                    'age_hours': created_hours_ago,
                    'social_score': social_score,
                    'risk_level': risk_level,
                    'status': 'telegram_sent'
                }
                
                # Load existing backup signals
                backup_file = 'backup_signals.json'
                backup_signals = []
                if os.path.exists(backup_file):
                    with open(backup_file, 'r') as f:
                        backup_signals = json.load(f)
                
                backup_signals.append(backup_signal)
                
                with open(backup_file, 'w') as f:
                    json.dump(backup_signals, f, indent=2)
                
                logger.info(f"✅ Signal saved to backup tracking system: {backup_file}")
                signal_saved = True
                
            except Exception as e2:
                logger.error(f"❌ Backup signal tracking also failed: {e2}")
        
        if not signal_saved:
            logger.critical(f"🚨 CRITICAL: Signal for {name} sent to Telegram but NOT TRACKED ANYWHERE!")
        
        try:
            # Normalize token data field names for consistent access
            normalized_data = token_data.copy()
            normalized_data['volume_5min'] = token_data.get('volume_5min') or token_data.get('volume_5m', 0)
            normalized_data['age_hours'] = token_data.get('age_hours') or token_data.get('token_age_hours', created_hours_ago)
            normalized_data['risk_level'] = token_data.get('risk_level', risk_level)
            normalized_data['social_score'] = token_data.get('social_score', social_score)
            normalized_data['market_cap'] = market_cap
            normalized_data['liquidity'] = liquidity
            
            # Use dynamic signal generator for personalized targets
            generator = DynamicSignalGenerator()
            min_multiplier, max_multiplier, target_reasoning = generator.calculate_dynamic_targets(normalized_data)
            
            logger.info(f"🎯 Dynamic Target Calculation: {min_multiplier:.1f}x - {max_multiplier:.1f}x")
            logger.info(f"📊 Target Reasoning: {target_reasoning}")
                
        except Exception as e:
            logger.warning(f"Dynamic target calculation failed, using fallback: {e}")
            # Conservative fallback
            min_multiplier, max_multiplier = 2.5, 5.0
            target_reasoning = "Conservative fallback targets due to calculation error"
        
        min_target_mc = int(market_cap * min_multiplier)
        max_target_mc = int(market_cap * max_multiplier)
        
        # Generate dynamic, personalized analysis using new system
        try:
            bullish_reasons = generator.generate_personalized_analysis(normalized_data)
            logger.info(f"📝 Generated {len(bullish_reasons)} personalized analysis points")
        except Exception as e:
            logger.warning(f"Dynamic analysis generation failed: {e}")
            # Fallback to simple analysis
            bullish_reasons = [
                f"Token age {round(created_hours_ago)} hours ago",
                f"Social score {social_score}/100 with community engagement",
                f"Market cap ${market_cap//1000}K in prime growth zone"
            ]
        
        # Generate dynamic entry strategy
        try:
            entry_strategy = generator.generate_entry_strategy(normalized_data, min_multiplier, max_multiplier)
            logger.info(f"🎯 Entry Strategy: {entry_strategy['strategy_type']}")
        except Exception as e:
            logger.warning(f"Entry strategy generation failed: {e}")
            entry_strategy = {
                'strategy_type': 'Conservative',
                'position_size': '1-3% portfolio',
                'time_horizon': '5-21 days',
                'entry_timing': 'DCA entry recommended',
                'stop_loss': '15%',
                'take_profits': ['2x', '4x', '7x']
            }
        
        # Use dynamic entry strategy from generator (replacing old static system)
        
        # Format personalized analysis (already limited to top factors)
        bullish_analysis = "\n".join([f"• {reason}" for reason in bullish_reasons])
        
        # Get signal type for appropriate header
        signal_type = token_data.get('signal_type', 'early_entry')
        
        # Format header based on signal type
        if signal_type == 'sniper':
            header = "🚨 *NEW SNIPER OPPORTUNITY!* 🚨"
        else:
            header = "🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨"
        
        # Debug type information
        logger.info(f"DEBUG TYPES: MC={type(market_cap)}, Vol={type(volume_5min)}, MinMult={type(min_multiplier)}, MaxMult={type(max_multiplier)}")
        logger.info(f"DEBUG VALUES: MC={market_cap}, Vol={volume_5min}, MinMult={min_multiplier}, MaxMult={max_multiplier}")
        
        # Format the message with no decimals and smoother language
        message = (
            f"{header}\n\n"
            f"🪙 {name} (${symbol})\n"
            f"🔗 **CA:** `{address}`\n\n"
            f"💎 Market Cap: {format_market_cap(market_cap)}\n"
            f"🕙 Created: {created_time}\n"
            f"📈 5min Vol: {format_market_cap(volume_5min)}\n\n"
            f"🎯 *Market Cap Targets*\n"
            f"Entry —> {format_market_cap(market_cap)}\n"
            f"Min Target —> {format_market_cap(min_target_mc)} ({min_multiplier:.1f}x)\n"
            f"Max Target —> {format_market_cap(max_target_mc)} ({max_multiplier:.1f}x)\n\n"
            f"🤖 *Signal Analysis:*\n"
            f"{bullish_analysis}\n\n"
            f"{'🧠 *AI Reasoning:* ' + ai_reasoning + chr(10) + chr(10) if ai_reasoning else ''}"
            f"🎲 *Strategy: {entry_strategy['strategy_type']}*\n"
            f"📊 Position Size: {entry_strategy['position_size']}\n"
            f"⏰ Time Horizon: {entry_strategy['time_horizon']}\n"
            f"📈 Entry: {entry_strategy['entry_timing']}\n\n"
            f"⚠️ Risk Level: {risk_display}\n"
            f"🎯 Bot Confidence: {int(confidence)}%\n\n"
            f"💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={address})"
        )
        
        # Save signal to tracking database before sending
        try:
            from simple_signal_tracker import signal_tracker
            
            # Prepare strategy data
            strategy_data = {
                'strategy_type': strategy_type,
                'take_profit_targets': [take_profit_1, take_profit_2, take_profit_3],
                'stop_loss_pct': float(stop_loss.replace('%', '')) if stop_loss else 10.0
            }
            
            # Save signal to database
            signal_record = signal_tracker.save_signal(token_data, strategy_data)
            if signal_record:
                logger.info(f"📊 Signal saved to tracking database: ID {signal_record.id}")
            else:
                logger.warning(f"⚠️ Failed to save signal to tracking database")
                
        except Exception as e:
            logger.error(f"❌ Error saving signal to database: {e}")
        
        # SECURITY CHECK: Validate signal before sending
        try:
            from signal_security_monitor import validate_signal_security
            conviction_score = int(confidence / 8.33) if confidence > 0 else 0
            
            # DISABLED: Preventing duplicate security checks to avoid triple signals
            if False:  # not validate_signal_security(token_data, "reliable_sender", conviction_score):
                logger.error(f"🚨 SECURITY BLOCK: Signal for {name} failed security validation")
                return False
        except Exception as e:
            logger.error(f"Security validation failed for {name}: {e}")
            # Don't return False - continue to send message
        
        # Send the message
        telegram_success = send_message(message)
        
        if telegram_success:
            logger.info(f"✅ Telegram message sent successfully for {name}")
            
            # MARK AS SENT: Update deduplication system to prevent future duplicates
            try:
                from signal_deduplication_system import signal_dedup
                signal_dedup.mark_as_sent(address, name)
                logger.info(f"🛡️ DUPLICATE PROTECTION ACTIVE: {name} marked as sent")
            except Exception as e:
                logger.warning(f"⚠️ Failed to mark signal as sent for {name}: {e}")
            
            # START MONITORING: Automatically start monitoring for take-profit and sell signals
            try:
                from token_monitoring_manager import token_monitor_manager
                
                # Extract current price for monitoring
                current_price = float(token_data.get('price', 0))
                if current_price <= 0:
                    # Calculate price from market cap and circulating supply
                    total_supply = 1_000_000_000  # Assume 1B total supply for pump.fun tokens
                    current_price = market_cap / total_supply if total_supply > 0 else 0
                
                # Set take-profit multipliers from dynamic calculation
                take_profit_multipliers = [min_multiplier, (min_multiplier + max_multiplier) / 2, max_multiplier]
                
                # Start async monitoring (using asyncio.create_task to not block)
                import asyncio
                
                async def start_monitoring_async():
                    success = await token_monitor_manager.start_monitoring_token(
                        address=address,
                        symbol=symbol,
                        name=name,
                        entry_price=current_price,
                        entry_market_cap=int(market_cap),
                        take_profit_multipliers=take_profit_multipliers
                    )
                    
                    if success:
                        logger.info(f"🎯 Monitoring started for {symbol} with {len(take_profit_multipliers)} TP levels")
                    else:
                        logger.warning(f"⚠️ Failed to start monitoring for {symbol}")
                
                # Create task without waiting (fire and forget)
                try:
                    loop = asyncio.get_event_loop()
                    loop.create_task(start_monitoring_async())
                except RuntimeError:
                    # No event loop running, create one
                    asyncio.run(start_monitoring_async())
                
                logger.info(f"🔍 Token monitoring initiated for {symbol}")
                
            except Exception as monitoring_error:
                logger.error(f"❌ Failed to start monitoring for {name}: {monitoring_error}")
                # Don't fail the signal send if monitoring fails
        else:
            logger.error(f"❌ Telegram message failed for {name}")
        
        # TRACKING DISABLED: Preventing duplicate tracking (handled by unified_sender)
        # try:
        #     from centralized_signal_tracker import track_signal
        #     track_signal(token_data, telegram_success, "reliable_sender")
        # except Exception as e:
        #     logger.error(f"Failed to track via centralized system for {name}: {e}")
        logger.info(f"📤 reliable_telegram_sender: Message sent for {name} (tracking handled by unified system)")
        
        # CRITICAL: Always log the signal attempt, regardless of success/failure
        try:
            import json
            from datetime import datetime
            
            # Create signal_performance directory if it doesn't exist
            if not os.path.exists('signal_performance'):
                os.makedirs('signal_performance', exist_ok=True)
            
            # Prepare comprehensive signal data
            signal_data = {
                'timestamp': datetime.now().isoformat(),
                'token_name': name,
                'token_symbol': symbol,
                'token_address': address,
                'signal_type': token_data.get('signal_type', 'EARLY_ENTRY'),
                'conviction_score': int(confidence / 8.33),  # Convert back to 0-12 scale
                'confidence_percentage': confidence,
                'market_cap_at_signal': market_cap,
                'liquidity_at_signal': liquidity,
                'volume_5min_at_signal': volume_5min,
                'volume_24h_at_signal': token_data.get('volume_24h', 0),
                'price_at_signal': token_data.get('price', 0),
                'age_hours_at_signal': created_hours_ago,
                'social_score': social_score,
                'tweet_count': token_data.get('tweet_count', 0),
                'unique_users': token_data.get('unique_users', 0),
                'avg_engagement': token_data.get('avg_engagement', 0),
                'risk_level': risk_level,
                'chart_trend': token_data.get('chart_trend', 'unknown'),
                'chart_stage': token_data.get('chart_stage', 'unknown'),
                'telegram_sent': telegram_success,
                'status': 'active',
                'tracking_started': True,
                'min_target_multiplier': min_multiplier,
                'max_target_multiplier': max_multiplier,
                'ml_confidence_used': True if 'ml_confidence' in locals() else False
            }
            
            # Save to daily signals file
            today = datetime.now().strftime('%Y-%m-%d')
            signals_file = f'signal_performance/signals_{today}.json'
            
            # Read existing signals or create new list
            if os.path.exists(signals_file):
                with open(signals_file, 'r') as f:
                    signals_list = json.load(f)
            else:
                signals_list = []
            
            # Add new signal
            signals_list.append(signal_data)
            
            # Save updated signals
            with open(signals_file, 'w') as f:
                json.dump(signals_list, f, indent=2)
            
            # Also save stats
            stats_file = f'signal_performance/stats_{today}.json'
            total_signals = len(signals_list)
            successful_telegram = sum(1 for s in signals_list if s.get('telegram_sent', False))
            
            stats_data = {
                'date': today,
                'total_signals': total_signals,
                'successful_telegram_sends': successful_telegram,
                'telegram_success_rate': (successful_telegram / total_signals * 100) if total_signals > 0 else 0,
                'last_updated': datetime.now().isoformat()
            }
            
            with open(stats_file, 'w') as f:
                json.dump(stats_data, f, indent=2)
            
            if telegram_success:
                logger.info(f"✅ SIGNAL FULLY TRACKED: {name} sent to Telegram and logged to {signals_file}")
            else:
                logger.error(f"❌ SIGNAL TRACKED AS FAILED: {name} failed to send but logged to {signals_file}")
                
        except Exception as tracking_error:
            logger.critical(f"🚨 CRITICAL TRACKING FAILURE for {name}: {tracking_error}")
            
            # Emergency backup - write to simple log file
            try:
                with open('emergency_signal_backup.log', 'a') as f:
                    f.write(f"{datetime.now().isoformat()} - SIGNAL: {name} ({symbol}) - {address} - Telegram: {telegram_success}\n")
                logger.warning(f"📝 Emergency backup logged for {name}")
            except:
                logger.critical(f"🔥 COMPLETE TRACKING SYSTEM FAILURE for {name}!")
        
        return telegram_success
        
    except Exception as e:
        logger.error(f"Error formatting buy signal: {e}")
        return False

def send_take_profit_signal(tracking_state, tp_level: Optional = None, reason: str = "") -> bool:
    """
    Send a take-profit signal to Telegram
    
    Args:
        tracking_state: TrackingState object with token information
        tp_level: TakeProfitLevel object (None for trailing stop)
        reason: Reason for the take-profit signal
        
    Returns:
        Success status
    """
    try:
        # Anti-spam check
        message_type = "TAKE_PROFIT"
        token_address = tracking_state.address
        
        # Create preview message for spam detection
        current_roi = tracking_state.current_roi_pct
        preview_msg = f"TAKE PROFIT SIGNAL {tracking_state.symbol} {current_roi:+.1f}% {reason}"
        
        if _should_block_duplicate(token_address, message_type, preview_msg):
            logger.info(f"⏭️ Skipped duplicate take profit signal for {tracking_state.symbol}")
            return True  # Return True to avoid error handling
        current_roi = tracking_state.current_roi_pct
        current_mc = int(tracking_state.current_price * tracking_state.entry_market_cap / tracking_state.entry_price) if tracking_state.entry_price > 0 else 0
        
        if tp_level:
            # Price-based take-profit
            level_text = f"TP{tp_level.level}"
            target_text = f"{tp_level.target_multiplier:.1f}x target"
        else:
            # Trailing take-profit
            level_text = "TRAILING TP"
            target_text = f"{tracking_state.drawdown_from_peak_pct:.1f}% retracement"
        
        message = (
            f"🎯 *TAKE PROFIT SIGNAL* 🎯\n\n"
            f"*{tracking_state.symbol}* ({tracking_state.name})\n"
            f"`{tracking_state.address}`\n\n"
            f"📊 *{level_text} Hit*\n"
            f"💰 Current ROI: *{current_roi:+.1f}%* ({_format_multiplier(current_roi)})\n"
            f"📈 Target: {target_text}\n"
            f"💵 Current MC: ${current_mc//1000}K\n\n"
            f"📝 *Reason:* {reason}\n\n"
            f"⏰ Entry: {datetime.datetime.fromtimestamp(tracking_state.entry_time).strftime('%H:%M')} "
            f"({_format_duration((time.time() - tracking_state.entry_time) / 3600)} ago)\n"
            f"🎯 TP Signals: {tracking_state.take_profits_hit}/3\n\n"
            f"💡 *Consider taking partial profits* - secure gains while letting runners continue!\n\n"
            f"💰 [Sell on Raydium](https://raydium.io/swap/?inputCurrency={tracking_state.address}&outputCurrency=SOL)"
        )
        
        return send_message(message)
        
    except Exception as e:
        logger.error(f"Error sending take-profit signal: {e}")
        return False

def send_sell_signal(tracking_state, reason: str) -> bool:
    """
    Send a sell signal to Telegram
    
    Args:
        tracking_state: TrackingState object with token information
        reason: Reason for the sell signal
        
    Returns:
        Success status
    """
    try:
        # Anti-spam check
        message_type = "SELL_SIGNAL"
        token_address = tracking_state.address
        
        # Create preview message for spam detection
        current_roi = tracking_state.current_roi_pct
        preview_msg = f"SELL SIGNAL {tracking_state.symbol} {current_roi:+.1f}% {reason[:50]}"
        
        if _should_block_duplicate(token_address, message_type, preview_msg):
            logger.info(f"⏭️ Skipped duplicate sell signal for {tracking_state.symbol}")
            return True  # Return True to avoid error handling
        max_roi = tracking_state.max_roi_pct
        current_mc = int(tracking_state.current_price * tracking_state.entry_market_cap / tracking_state.entry_price) if tracking_state.entry_price > 0 else 0
        
        # Determine urgency based on conditions
        if current_roi <= -20:
            urgency = "🚨 URGENT SELL"
            color = "🔴"
        elif current_roi <= -10:
            urgency = "⚠️ SELL SIGNAL"
            color = "🟡"
        else:
            urgency = "📉 SELL RECOMMENDED"
            color = "🟠"
        
        message = (
            f"{color} *{urgency}* {color}\n\n"
            f"*{tracking_state.symbol}* ({tracking_state.name})\n"
            f"`{tracking_state.address}`\n\n"
            f"📊 *Performance Summary*\n"
            f"💰 Current ROI: *{current_roi:+.1f}%* ({_format_multiplier(current_roi)})\n"
            f"📈 Peak ROI: {max_roi:+.1f}%\n"
            f"📉 Drawdown: {tracking_state.drawdown_from_peak_pct:.1f}%\n"
            f"💵 Current MC: ${current_mc//1000}K\n\n"
            f"🔍 *Sell Reason:*\n{reason}\n\n"
            f"⏰ Position held: {_format_duration((time.time() - tracking_state.entry_time) / 3600)}\n"
            f"🎯 TP Signals sent: {tracking_state.take_profits_hit}/3\n\n"
            f"💡 *Action Required:* Consider selling to preserve capital and limit losses.\n\n"
            f"💰 [Sell on Raydium](https://raydium.io/swap/?inputCurrency={tracking_state.address}&outputCurrency=SOL)"
        )
        
        return send_message(message)
        
    except Exception as e:
        logger.error(f"Error sending sell signal: {e}")
        return False

# Removed send_monitor_stop_notification - monitoring stop status should be integrated into signals, not separate messages

class ReliableTelegramSender:
    """Async-compatible wrapper for telegram sending functions"""
    
    def __init__(self):
        pass
    
    async def send_take_profit_signal(self, tracking_state, tp_level=None, reason=""):
        """Async wrapper for send_take_profit_signal"""
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None, send_take_profit_signal, tracking_state, tp_level, reason
        )
    
    async def send_sell_signal(self, tracking_state, reason):
        """Async wrapper for send_sell_signal"""
        import asyncio
        return await asyncio.get_event_loop().run_in_executor(
            None, send_sell_signal, tracking_state, reason
        )
    
    # Removed send_monitor_stop_notification async wrapper - monitoring stop status should be integrated into signals

def test():
    """Run a quick test"""
    # Test data
    token_data = {
        'symbol': 'LOA',
        'name': 'League of Ancients',
        'address': 'LoAFSZVVQwMCkzKZQmMrAW3rBt7AjR9njGZwixnzqBB',
        'confidence_score': 80,
        'market_cap': 3500000,
        'volume_5min': 7500,
        'liquidity': 280000,
        'age_hours': 8,
        'social_score': 85,
        'risk_level': 3
    }
    
    # Send test message
    logger.info("Sending test message")
    message_success = send_message("🧪 *TEST MESSAGE* 🧪\n\nThis is a test from the reliable Telegram sender.")
    
    if message_success:
        logger.info("Test message sent successfully!")
    else:
        logger.error("Failed to send test message!")
        return False
    
    # Send test buy signal
    logger.info("Sending test buy signal")
    signal_success = send_buy_signal(token_data)
    
    if signal_success:
        logger.info("Test buy signal sent successfully!")
    else:
        logger.error("Failed to send test buy signal!")
        return False
    
    return True

if __name__ == "__main__":
    # Run the test
    if test():
        print("\n✅ Telegram sender test SUCCESSFUL!")
        print("Check your Telegram to confirm you received the test messages.")
    else:
        print("\n❌ Telegram sender test FAILED!")
        print("See the log output above for details on what went wrong.")
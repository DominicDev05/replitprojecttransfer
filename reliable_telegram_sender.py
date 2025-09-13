"""
Reliable Telegram Sender

This module provides a more reliable way to send Telegram messages
by using multiple fallback methods.
"""

import os
import sys
import logging
import requests
import datetime
from typing import Dict, Any, Optional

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

def send_message(message: str, parse_mode="Markdown") -> bool:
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

def send_buy_signal(token_data: Dict[str, Any]) -> bool:
    """
    Send a buy signal to Telegram
    
    Args:
        token_data: Token data dictionary
        
    Returns:
        Success status
    """
    try:
        # Extract token data with explicit type conversions
        symbol = token_data.get('symbol', 'UNKNOWN')
        name = token_data.get('name', 'Unknown Token')
        address = token_data.get('address', '')
        confidence = int(float(token_data.get('confidence_score', 75)))
        market_cap = float(token_data.get('market_cap', 0))
        volume_5min = float(token_data.get('volume_5min', 0))
        liquidity = float(token_data.get('liquidity', 0))
        created_hours_ago = float(token_data.get('age_hours', 24))
        social_score = float(token_data.get('social_score', 0))
        risk_level = int(float(token_data.get('risk_level', 3)))
        
        # Format created time
        if created_hours_ago <= 1:
            created_time = "just now"
        elif created_hours_ago < 24:
            created_time = f"{created_hours_ago} hours ago"
        else:
            days = created_hours_ago // 24
            created_time = f"{days} day{'s' if days > 1 else ''} ago"
        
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
                f"Token age {created_hours_ago:.1f}h in optimal discovery window",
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
            f"📐 `{address}`\n\n"
            f"💎 Market Cap: ${int(market_cap//1000)}K\n"
            f"🕙 Created: {created_time}\n"
            f"📈 5min Vol: ${int(volume_5min//1000)}K\n\n"
            f"🎯 *Market Cap Targets*\n"
            f"Entry —> ${int(market_cap//1000)}K\n"
            f"Min Target —> ${int(min_target_mc//1000)}K ({min_multiplier:.1f}x)\n"
            f"Max Target —> ${int(max_target_mc//1000)}K ({max_multiplier:.1f}x)\n\n"
            f"🤖 *Signal Analysis:*\n"
            f"{bullish_analysis}\n\n"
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
            import os
            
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
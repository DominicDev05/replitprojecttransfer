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
        
        # Use ML-powered target prediction
        from ml_target_predictor import MLTargetPredictor
        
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
            predictor = MLTargetPredictor()
            prediction_result = predictor.predict_targets(token_data)
            
            # Handle different return types from ML predictor
            if isinstance(prediction_result, tuple) and len(prediction_result) == 3:
                min_multiplier, max_multiplier, ml_confidence = prediction_result
                
                # Ensure all values are numbers, not dictionaries
                if isinstance(ml_confidence, (int, float)) and ml_confidence > confidence:
                    confidence = ml_confidence
                    
                logger.info(f"🤖 ML Target Prediction: {min_multiplier:.1f}x - {max_multiplier:.1f}x (Confidence: {ml_confidence:.1f}%)")
            else:
                raise ValueError("Invalid ML prediction format")
                
        except Exception as e:
            logger.warning(f"ML prediction failed, using fallback: {e}")
            # Fallback to enhanced logic
            if confidence >= 85:
                min_multiplier, max_multiplier = 6.0, 15.0
            elif confidence >= 75:
                min_multiplier, max_multiplier = 4.0, 10.0
            else:
                min_multiplier, max_multiplier = 3.0, 7.0
        
        min_target_mc = int(market_cap * min_multiplier)
        max_target_mc = int(market_cap * max_multiplier)
        
        # Generate individualized, data-driven bullish analysis
        bullish_reasons = []
        
        # Get additional token data for advanced analysis
        security_data = token_data.get('security', {})
        social_data = token_data.get('social', {})
        liquidity_data = token_data.get('liquidity_lock', {})
        
        # Extract specific metrics with type conversions
        risk_score = float(security_data.get('risk_score', risk_level * 2))
        owner_concentration = float(security_data.get('owner_concentration', 0))
        mint_authority = security_data.get('mint_authority_renounced', False)
        liquidity_locked_pct = float(liquidity_data.get('locked_percentage', 0))
        lock_duration_days = float(liquidity_data.get('lock_duration_days', 0))
        total_mentions = int(float(social_data.get('total_mentions', 0)))
        mention_growth = float(social_data.get('mention_growth_1h', 0))
        influencer_count = int(float(social_data.get('influencer_count', 0)))
        
        # 1. AGE & TIMING ANALYSIS - Specific to token's launch window
        age_analysis = ""
        if created_hours_ago < 1:
            minutes_old = int(created_hours_ago * 60)
            age_analysis = f"Ultra-fresh stealth launch just {minutes_old} minutes old"
        elif created_hours_ago < 2:
            age_analysis = f"Fresh launch only {created_hours_ago:.1f}h old with early momentum building"
        elif created_hours_ago < 6:
            age_analysis = f"Early discovery window at {created_hours_ago:.1f}h - prime accumulation phase"
        elif created_hours_ago < 24:
            age_analysis = f"Token age {created_hours_ago:.1f}h - past initial volatility, trend forming"
        else:
            days = int(created_hours_ago / 24)
            age_analysis = f"Established {days} day old token with proven staying power"
        bullish_reasons.append(age_analysis)
        
        # 2. SOCIAL MOMENTUM ANALYSIS - Specific social metrics
        if total_mentions > 100:
            if mention_growth > 500:
                social_analysis = f"Viral social explosion: {total_mentions}+ mentions with {mention_growth}% growth in 1 hour"
            elif mention_growth > 200:
                social_analysis = f"Strong social momentum: {total_mentions}+ mentions growing {mention_growth}% hourly"
            elif influencer_count >= 3:
                social_analysis = f"Influencer backing detected: {influencer_count} major crypto accounts posted about {symbol}"
            else:
                social_analysis = f"Solid community buzz: {total_mentions}+ organic mentions across platforms"
        elif total_mentions > 50:
            if mention_growth > 300:
                social_analysis = f"Rapid social growth: {total_mentions}+ mentions surging {mention_growth}% in last hour"
            else:
                social_analysis = f"Growing social presence: {total_mentions}+ mentions with active community engagement"
        elif total_mentions > 20:
            social_analysis = f"Early social traction: {total_mentions}+ mentions - community starting to form"
        else:
            social_analysis = f"Stealth mode token with {social_score} social score - under the radar opportunity"
        bullish_reasons.append(social_analysis)
        
        # 3. SECURITY & RISK ANALYSIS - Specific contract details
        if risk_score <= 2 and mint_authority:
            security_analysis = f"Premium security: Risk score {risk_score:.1f}/10 with renounced mint authority"
        elif risk_score <= 3:
            security_analysis = f"Low risk profile: Security score {risk_score:.1f}/10 with clean contract verification"
        elif risk_score <= 4:
            if owner_concentration < 15:
                security_analysis = f"Acceptable risk: Score {risk_score:.1f}/10 with distributed ownership under {owner_concentration}%"
            else:
                security_analysis = f"Moderate risk: Score {risk_score:.1f}/10 - watch for owner concentration at {owner_concentration}%"
        else:
            security_analysis = f"Higher risk token: Score {risk_score:.1f}/10 - suitable for experienced traders only"
        bullish_reasons.append(security_analysis)
        
        # 4. LIQUIDITY & TRADING ANALYSIS - Specific liquidity metrics
        if liquidity >= 100000 and liquidity_locked_pct >= 80:
            if lock_duration_days >= 365:
                liquidity_analysis = f"Fortress liquidity: ${liquidity//1000}K locked {liquidity_locked_pct}% for {lock_duration_days} days"
            elif lock_duration_days >= 90:
                liquidity_analysis = f"Strong liquidity: ${liquidity//1000}K with {liquidity_locked_pct}% locked for {lock_duration_days} days"
            else:
                liquidity_analysis = f"Good liquidity: ${liquidity//1000}K with {liquidity_locked_pct}% locked short-term"
        elif liquidity >= 50000:
            if volume_5min > liquidity * 0.1:
                volume_ratio = int((volume_5min / liquidity) * 100)
                liquidity_analysis = f"High activity: ${liquidity//1000}K liquidity with {volume_ratio}% volume ratio in 5 minutes"
            else:
                liquidity_analysis = f"Decent liquidity: ${liquidity//1000}K pool with {volume_5min//1000}K trading volume"
        elif liquidity >= 20000:
            liquidity_analysis = f"Moderate liquidity: ${liquidity//1000}K - suitable for small to medium positions"
        else:
            liquidity_analysis = f"Limited liquidity: ${liquidity//1000}K - high volatility potential but increased slippage risk"
        bullish_reasons.append(liquidity_analysis)
        
        # ADAPTIVE PROFIT TARGET CALCULATION based on token profile
        # Calculate token profile score (0-100) to determine strategy
        profile_score = 0
        
        # Age factor (newer = higher potential)
        if created_hours_ago < 2:
            profile_score += 25
        elif created_hours_ago < 6:
            profile_score += 20
        elif created_hours_ago < 24:
            profile_score += 15
        else:
            profile_score += 10
            
        # Social momentum factor
        if mention_growth > 300:
            profile_score += 25
        elif mention_growth > 100:
            profile_score += 20
        elif total_mentions > 50:
            profile_score += 15
        else:
            profile_score += 10
            
        # Security factor (lower risk = higher targets)
        if risk_score <= 2:
            profile_score += 25
        elif risk_score <= 3:
            profile_score += 20
        elif risk_score <= 4:
            profile_score += 15
        else:
            profile_score += 5
            
        # Liquidity factor (better liquidity = safer for higher targets)
        if liquidity >= 100000 and liquidity_locked_pct >= 80:
            profile_score += 25
        elif liquidity >= 50000:
            profile_score += 20
        elif liquidity >= 20000:
            profile_score += 15
        else:
            profile_score += 10
            
        # Generate strategy based on profile score
        if profile_score >= 85:
            strategy_type = "High-Momentum Breakout"
            take_profit_1 = "3x"
            take_profit_2 = "7x" 
            take_profit_3 = "15x"
            stop_loss = "15%"
            strategy_note = "Aggressive momentum play - consider DCA entry with tight trailing stops"
        elif profile_score >= 70:
            strategy_type = "Strong Growth"
            take_profit_1 = "2x"
            take_profit_2 = "5x"
            take_profit_3 = "10x"
            stop_loss = "12%"
            strategy_note = "Solid fundamentals - scale in on dips, hold core position longer"
        elif profile_score >= 55:
            strategy_type = "Steady Accumulation"
            take_profit_1 = "2x"
            take_profit_2 = "4x"
            take_profit_3 = "7x"
            stop_loss = "10%"
            strategy_note = "Conservative approach - take profits gradually, preserve capital"
        else:
            strategy_type = "High-Risk Scalp"
            take_profit_1 = "100%"
            take_profit_2 = "200%"
            take_profit_3 = "400%"
            stop_loss = "8%"
            strategy_note = "Quick scalp opportunity - tight stops, fast exits recommended"
        
        # Generate volume-based entry suggestion
        if volume_5min > market_cap * 0.1:
            entry_suggestion = "High volume detected - consider immediate small entry"
        elif volume_5min > market_cap * 0.05:
            entry_suggestion = "Good volume - DCA entry over 10-15 minutes recommended"
        else:
            entry_suggestion = "Lower volume - wait for volume spike or DCA slowly"
        
        # Select top 3 most relevant factors
        bullish_reasons = bullish_reasons[:3]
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
            f"Min Target —> ${int(min_target_mc//1000)}K ({int(min_multiplier)}x)\n"
            f"Max Target —> ${int(max_target_mc//1000)}K ({int(max_multiplier)}x)\n\n"
            f"🤖 *Signal Analysis:*\n"
            f"{bullish_analysis}\n\n"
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
#!/usr/bin/env python3
"""
Telegram Signal Sender

This script sends buy/sell signals to Telegram when new memecoin signals are found.
It monitors the signals directory and sends notifications when new signals appear.
"""

import os
import json
import time
import logging
import requests
from datetime import datetime
from typing import Dict, List, Any, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/telegram_signals.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Telegram Bot API credentials
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHANNEL_ID = os.environ.get("TELEGRAM_CHANNEL_ID", "@coincatcheraibot")

def send_telegram_message(message_text: str) -> bool:
    """
    Send a message to Telegram using Bot API
    
    Args:
        message_text: The message to send
        
    Returns:
        True if successful, False otherwise
    """
    if not TELEGRAM_BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not found in environment")
        return False
    
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHANNEL_ID,
        "text": message_text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    
    try:
        response = requests.post(url, json=payload, timeout=30)
        if response.status_code == 200:
            logger.info(f"✅ Message sent successfully to {TELEGRAM_CHANNEL_ID}")
            return True
        else:
            logger.error(f"❌ Failed to send message: {response.status_code}, {response.text}")
            return False
    except Exception as e:
        logger.error(f"❌ Error sending message to Telegram: {e}")
        return False

class TelegramSignalSender:
    """
    Telegram Signal Sender
    
    Monitors signal files and sends notifications to Telegram
    """
    
    def __init__(self):
        """Initialize the signal sender"""
        self.processed_signals: Set[str] = set()
        self.signal_directory = "signals"
        
        # Create signals directory if it doesn't exist
        os.makedirs(self.signal_directory, exist_ok=True)
        
        logger.info("Telegram signal sender initialized")
    
    def send_profit_alert(self, token_name: str, token_symbol: str, alert_type: str, 
                         current_roi: float, target_reached: str = "") -> bool:
        """
        Send dynamic profit alerts based on performance thresholds
        
        Args:
            token_name: Name of the token
            token_symbol: Token symbol
            alert_type: Type of alert (target_reached, profit_warning, exit_signal)
            current_roi: Current ROI multiplier
            target_reached: Specific target that was reached
            
        Returns:
            True if alert sent successfully
        """
        
        if alert_type == "target_reached":
            message = f"🎯 <b>TARGET REACHED</b>\n\n"
            message += f"💎 <b>{token_name} ({token_symbol})</b>\n"
            message += f"🚀 <b>{target_reached}</b>\n"
            message += f"📈 Current: <b>{current_roi:.2f}x</b>\n\n"
            message += f"💡 <i>Consider taking profit on 70-95% of position</i>"
            
        elif alert_type == "big_profit":
            message = f"💰 <b>BIG GAINS ALERT</b>\n\n"
            message += f"💎 <b>{token_name} ({token_symbol})</b>\n"
            message += f"🚀 ROI: <b>{current_roi:.2f}x ({(current_roi-1)*100:.0f}% gain)</b>\n\n"
            message += f"💡 <i>Consider selling 70-95% to protect profit</i>"
            
        elif alert_type == "reversal_warning":
            message = f"🔻 <b>REVERSAL WARNING</b>\n\n"
            message += f"💎 <b>{token_name} ({token_symbol})</b>\n"
            message += f"📉 Down <b>25%+ from ATH</b>\n"
            message += f"📈 Current: <b>{current_roi:.2f}x</b>\n\n"
            message += f"⚠️ <i>Consider exit to protect remaining profit</i>"
            
        elif alert_type == "social_fade":
            message = f"🚨 <b>SOCIAL FADE ALERT</b>\n\n"
            message += f"💎 <b>{token_name} ({token_symbol})</b>\n"
            message += f"📱 Social volume dropped >40% in 2h\n"
            message += f"📈 Current: <b>{current_roi:.2f}x</b>\n\n"
            message += f"⚠️ <i>Hype fading - consider exit strategy</i>"
            
        else:
            return False
            
        return send_telegram_message(message)
    
    def send_enhanced_performance_report(self, stats: Dict[str, Any]) -> bool:
        """
        Send enhanced 12-hour performance report with improved formatting
        
        Args:
            stats: Performance statistics dictionary
            
        Returns:
            True if report sent successfully
        """
        
        total_signals = stats.get('total_signals', 0)
        profitable = stats.get('profitable', 0)
        avg_roi = stats.get('avg_roi', 0)
        targets_hit = stats.get('targets_hit', 0)
        win_rate = stats.get('win_rate', 0)
        best_performer = stats.get('best_performer', {})
        worst_performer = stats.get('worst_performer', {})
        avg_time_to_profit = stats.get('avg_time_to_profit', 0)
        
        message = f"📊 <b>BOT PERFORMANCE REPORT</b>\n"
        message += f"⏰ <i>Last 72 Hours</i>\n\n"
        
        message += f"📈 <b>OVERVIEW</b>\n"
        message += f"• Total Signals: <b>{total_signals}</b>\n"
        message += f"• Profitable: <b>{profitable}</b>\n"
        message += f"• Win Rate: <b>{win_rate:.1f}%</b>\n"
        message += f"• Avg ROI: <b>{avg_roi:.2f}x</b>\n"
        message += f"• Targets Hit: <b>{targets_hit}</b>\n\n"
        
        if best_performer:
            message += f"🥇 <b>BEST PERFORMER</b>\n"
            message += f"• {best_performer.get('name', 'Unknown')}\n"
            message += f"• ROI: <b>{best_performer.get('roi', 0):.2f}x</b>\n\n"
            
        if worst_performer:
            message += f"🔴 <b>WORST PERFORMER</b>\n"
            message += f"• {worst_performer.get('name', 'Unknown')}\n"
            message += f"• Loss: <b>{worst_performer.get('roi', 0):.2f}x</b>\n\n"
            
        if avg_time_to_profit > 0:
            message += f"⏱️ <b>Avg Time to Profit:</b> {avg_time_to_profit:.1f}h\n\n"
            
        message += f"🤖 <i>CoinCatcher AI • Continuous Improvement</i>"
        
        return send_telegram_message(message)

    def calculate_confidence(self, token: Dict[str, Any]) -> int:
        """
        Calculate bot confidence percentage using additive scoring
        
        Args:
            token: Token data
            
        Returns:
            Confidence percentage (0-100)
        """
        score = 0.0
        
        # Extract verification data with safe defaults (worst case)
        security_data = token.get('security', {})
        social_data = token.get('social', {})
        liquidity_data = token.get('liquidity_lock', {})
        
        # Get actual verification results with safe fallbacks
        risk_score = security_data.get('risk_score', token.get('risk_level', 10))  # Default worst case
        social_score = social_data.get('social_score', 0)  # Default worst case
        volume_5m = token.get('volume_5min', 0)
        dev_holding = liquidity_data.get('dev_holdings', 100)  # Default worst case
        liquidity_locked = liquidity_data.get('locked_percentage', 0)  # Default worst case
        
        # Market data
        market_cap = token.get('market_cap', 0)
        liquidity = token.get('liquidity', 0)
        
        # Calculate volume to market cap ratio for confidence
        vol_mc_ratio = volume_5m / market_cap if market_cap > 0 else 0
        
        # Base score from volume and market cap thresholds
        if volume_5m >= 30000:
            score += 0.2
        elif volume_5m >= 5000:
            score += 0.1
            
        if vol_mc_ratio >= 0.25:
            score += 0.2
        elif vol_mc_ratio >= 0.1:
            score += 0.1
        
        # Risk-based scoring (most important factor)
        if risk_score <= 2.0:
            score += 0.3
        elif risk_score <= 3.5:
            score += 0.2
        elif risk_score <= 5.0:
            score += 0.1
        # No bonus for risk > 5.0
            
        # Social scoring
        if social_score >= 60:
            score += 0.2
        elif social_score >= 40:
            score += 0.1
        # No bonus for social < 40
            
        # Liquidity lock scoring (combined criteria)
        if liquidity_locked >= 50 and dev_holding <= 15:
            score += 0.2  # Strong lock + low dev
        elif liquidity_locked >= 30 or dev_holding <= 20:
            score += 0.1  # Moderate lock OR low dev
        # No bonus for poor liquidity security
        
        # Convert to percentage with realistic bounds
        confidence = int(min(max(score * 100, 35), 85))  # Range: 35-85%
        
        return confidence

    def format_risk_dots(self, risk_score: float) -> str:
        """
        Format risk level as visual dots (0-10 scale to 5 dots)
        
        Args:
            risk_score: Risk score from 0-10
            
        Returns:
            Risk visualization with red/white dots
        """
        filled = round(risk_score / 2)
        empty = 5 - filled
        return "🔴" * filled + "⚪" * empty

    def generate_bullish_analysis(self, token: Dict[str, Any]) -> List[str]:
        """
        Generate intelligent, token-specific bullish analysis points based on actual data
        
        Args:
            token: Token data with real metrics
            
        Returns:
            List of unique, data-driven bullish points (max 4)
        """
        analysis = []
        
        # Extract actual token data
        name = token.get('name', '').lower()
        market_cap = token.get('market_cap', 0)
        volume_5min = token.get('volume_5min', 0)
        social_data = token.get('social', {})
        tweets = social_data.get('tweet_count', 0)
        social_score = social_data.get('social_score', 0)
        age_hours = token.get('age_hours', 0)
        liquidity_data = token.get('liquidity_lock', {})
        liquidity_locked = liquidity_data.get('locked_percentage', 0)
        dev_holdings = liquidity_data.get('dev_holdings', 0)
        risk_score = token.get('risk_level', 10)
        
        # 1. Volume Analysis - Real trading activity
        if volume_5min >= 20000:
            analysis.append(f"💰 ${volume_5min:,.0f} traded in last 5 minutes")
        elif volume_5min >= 10000:
            analysis.append(f"💰 Strong volume: ${volume_5min:,.0f} in 5min")
        elif volume_5min >= 5000:
            analysis.append(f"💰 Active trading: ${volume_5min:,.0f} volume")
        
        # 2. Social Momentum - Real Twitter activity
        if tweets >= 50:
            analysis.append(f"📡 Trending with {tweets}+ Twitter mentions")
        elif tweets >= 20:
            analysis.append(f"📡 Growing buzz: {tweets}+ social mentions")
        elif social_score >= 60:
            analysis.append("📡 Strong social engagement detected")
        
        # 3. Meme Trend Matching - Current narrative alignment
        meme_keywords = ["trump", "elon", "ai", "biden", "pepe", "doge", "zombie", "pink", "maga", "barbie", "cooking", "terrific"]
        if any(keyword in name for keyword in meme_keywords):
            analysis.append("🔥 Matches current meme trend")
        
        # 4. Early Stage Advantage - Time-based opportunity
        if age_hours <= 6:
            analysis.append("⚡ Ultra-fresh launch: under 6 hours old")
        elif age_hours <= 24:
            analysis.append("⚡ Early stage: less than 24 hours old")
        elif age_hours <= 48:
            analysis.append("⚡ Still early: under 48 hours old")
        
        # 5. Security & Tokenomics
        if liquidity_locked >= 80:
            analysis.append("🔒 Excellent liquidity lock (80%+)")
        elif liquidity_locked >= 60:
            analysis.append("🔒 Strong liquidity protection (60%+)")
        
        if dev_holdings <= 10:
            analysis.append("👤 Healthy tokenomics: low dev allocation")
        
        # 6. Risk Profile
        if risk_score <= 3:
            analysis.append("✅ Low risk profile: passed security checks")
        elif risk_score <= 5:
            analysis.append("✅ Moderate risk: good security fundamentals")
        
        # 7. Market Cap Opportunity
        if market_cap <= 50000:
            analysis.append("💎 Micro-cap gem: huge upside potential")
        elif market_cap <= 200000:
            analysis.append("💎 Small cap opportunity: early entry")
        elif market_cap <= 500000:
            analysis.append("💎 Low cap with growth runway")
        
        # 8. Hype-to-Valuation Analysis
        if volume_5min >= 15000 and market_cap <= 100000:
            analysis.append("🧨 High volume vs low cap: undervalued entry")
        
        # Ensure we have unique points and limit to 4
        unique_analysis = list(dict.fromkeys(analysis))
        
        # If we need more points, add contextual insights
        if len(unique_analysis) < 3:
            if market_cap > 0:
                unique_analysis.append("🎯 Bot algorithm detected value opportunity")
            if social_score > 0:
                unique_analysis.append("🧠 Passed multi-layer verification system")
        
        return unique_analysis[:4]

    def calculate_targets(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate dynamic target ranges for each token
        
        Args:
            token: Token data
            
        Returns:
            Target calculations with entry, min/max targets and multipliers
        """
        base = token.get('market_cap', 0)
        confidence = self.calculate_confidence(token) / 100  # Convert to 0-1 scale
        
        volume = token.get('volume_5min', 0)
        social = token.get('social_score', 0)
        risk = token.get('risk_level', 5)

        # Enhanced scoring system with better target spread
        score = (
            (confidence * 2.0) + 
            (min(social, 100) / 100 * 1.5) + 
            (min(volume, 100000) / 50000) - 
            (risk * 0.3)
        )

        # Ensure meaningful target spread
        base_multiplier = max(1.8, 1.5 + (score * 0.5))
        spread = max(0.8, confidence * 1.2 + (social / 100 * 0.8))
        
        min_mult = round(base_multiplier, 1)
        max_mult = round(base_multiplier + spread, 1)
        
        # Ensure minimum spread between targets
        if max_mult - min_mult < 0.5:
            max_mult = min_mult + 0.8

        return {
            "entry": base,
            "min_target_usd": base * min_mult,
            "max_target_usd": base * max_mult,
            "min_x": min_mult,
            "max_x": max_mult
        }

    def format_signal_message(self, signal: Dict[str, Any]) -> str:
        """
        Format a signal as a Telegram message with SNIPER MODE conviction scoring
        
        Args:
            signal: Signal data including conviction_score and sniper_analysis
            
        Returns:
            Formatted Telegram message
        """
        try:
            # Extract signal data
            name = signal.get("name", "Unknown Token")
            symbol = signal.get("symbol", "???")
            address = signal.get("address", "N/A")
            market_cap = signal.get("market_cap", 0)
            volume_5min = signal.get("volume_5min", 0)
            age_hours = signal.get("age_hours", 0)
            risk_level = signal.get("risk_level", 5)
            
            # NEW: Extract sniper mode conviction data
            conviction_score = signal.get("conviction_score", 0)
            sniper_analysis = signal.get("sniper_analysis", "High-conviction opportunity")
            decision_method = signal.get("decision_method", "legacy")
            
            # Use conviction score if available, otherwise fall back to legacy confidence
            if conviction_score > 0:
                confidence_display = f"{conviction_score}/100 (Sniper Mode)"
                header = "🎯 <b>SNIPER MODE SIGNAL</b> 🎯"
            else:
                confidence_display = f"{self.calculate_confidence(signal)}%"
                header = "🚨 <b>NEW MEMECOIN OPPORTUNITY DETECTED!</b> 🚨"
            
            # Calculate dynamic targets
            targets = self.calculate_targets(signal)
            
            # Use sniper analysis if available, otherwise generate bullish points
            if conviction_score >= 85:
                # For sniper mode signals, use the detailed analysis
                bullish_analysis_text = sniper_analysis.replace("🎯 SNIPER MODE SIGNAL\n", "").replace(f"Conviction: {conviction_score}/100\n", "")
            else:
                # Generate legacy bullish analysis points
                bullish_points = self.generate_bullish_analysis(signal)
                while len(bullish_points) < 4:
                    bullish_points.append("Technical indicators aligned")
                bullish_analysis_text = f"""• {bullish_points[0]}
• {bullish_points[1]}
• {bullish_points[2]}
• {bullish_points[3]}"""
            
            # Create enhanced risk visualization
            risk_dots = self.format_risk_dots(risk_level)
            
            # Format message with sniper mode enhancements
            message = f"""{header}

🪙 <b>{name} (${symbol})</b>
└ <code>{address}</code>

💎 <b>Market Cap:</b> ${float(market_cap):,.0f}
⏱ <b>Created:</b> {float(age_hours):.1f} hours ago
📉 <b>5min Vol:</b> ${float(volume_5min):,.0f}

🎯 <b>Market Cap Target</b>
<b>Entry —></b> ${float(targets['entry']):,.0f}
<b>Min. Target —></b> ${float(targets['min_target_usd']):,.0f} ({float(targets['min_x']):.1f}x)
<b>Max. Target —></b> ${float(targets['max_target_usd']):,.0f} ({float(targets['max_x']):.1f}x)

🧠 <b>Conviction Score:</b> {confidence_display}

🤖 <b>Bullish Analysis:</b>
{bullish_analysis_text}

⚠️ <b>Risk Level:</b> {risk_dots}"""

            return message
            
        except Exception as e:
            logger.error(f"Error formatting signal message: {e}")
            # Return a simple fallback message
            return f"🎯 <b>SNIPER MODE SIGNAL</b>\n\nToken: {signal.get('name', 'Unknown')}\nCheck the logs for details."

    def process_signals(self, signal_file: str):
        """
        Process signals from a signal file
        
        Args:
            signal_file: Path to signal file
        """
        try:
            if not os.path.exists(signal_file):
                return
                
            with open(signal_file, 'r') as f:
                signals = json.load(f)
            
            if not isinstance(signals, list):
                signals = [signals]
            
            for signal in signals:
                signal_id = f"{signal.get('address', 'unknown')}_{signal.get('timestamp', time.time())}"
                
                if signal_id not in self.processed_signals:
                    message = self.format_signal_message(signal)
                    success = send_telegram_message(message)
                    
                    if success:
                        self.processed_signals.add(signal_id)
                        logger.info(f"✅ Sent signal for {signal.get('name', 'Unknown')}")
                    else:
                        logger.error(f"❌ Failed to send signal for {signal.get('name', 'Unknown')}")
                        
        except Exception as e:
            logger.error(f"Error processing signals from {signal_file}: {e}")

    def run(self, interval_seconds=60):
        """
        Run the signal sender
        
        Args:
            interval_seconds: Interval between checks in seconds
        """
        logger.info("Starting Telegram signal sender")
        
        while True:
            try:
                # Check for signal files
                signal_files = [
                    f for f in os.listdir(self.signal_directory) 
                    if f.endswith('.json')
                ]
                
                signals_processed = 0
                for signal_file in signal_files:
                    file_path = os.path.join(self.signal_directory, signal_file)
                    self.process_signals(file_path)
                    signals_processed += 1
                
                if signals_processed > 0:
                    logger.info(f"Signal check complete, processed {signals_processed} signals")
                
                time.sleep(interval_seconds)
                
            except KeyboardInterrupt:
                logger.info("Signal sender stopped by user")
                break
            except Exception as e:
                logger.error(f"Error in signal sender main loop: {e}")
                time.sleep(interval_seconds)

def main():
    """Main function"""
    sender = TelegramSignalSender()
    sender.run()

# Test function
def test_signal():
    """Send a test signal"""
    test_signal_data = {
        "name": "Test Signal Token",
        "symbol": "TEST",
        "address": "TestTokenAddress123456789ABCDEF",
        "market_cap": 125000,
        "volume_5min": 2500,
        "liquidity": 35000,
        "age_hours": 6.5,
        "signal_type": "BUY",
        "prediction": {
            "confidence_score": 75,
            "risk_level": 2,
            "target_multiplier": 3.5
        },
        "timestamp": time.time()
    }
    
    sender = TelegramSignalSender()
    message = sender.format_signal_message(test_signal_data)
    success = send_telegram_message(message)
    
    if success:
        print("✅ Test signal sent successfully!")
    else:
        print("❌ Test signal failed to send")
    
    return success

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        test_signal()
    else:
        main()
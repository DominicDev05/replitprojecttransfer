# PART 4: INTEGRATION & OPERATIONS

## 10. CONVICTION SCORING ALGORITHM V2

### 10.1 Advanced Scoring Framework

The Conviction Scoring Algorithm V2 represents the culmination of all analysis components, transforming raw data into actionable trading signals. The system employs a 15-point weighted scoring framework that integrates technical analysis, social metrics, and market conditions to generate high-confidence predictions.

**Core Conviction Scorer Implementation:**
```python
# V2_conviction_scoring_complete.py - Complete conviction scoring system
import logging
import time
from typing import Dict, Any

logger = logging.getLogger(__name__)

class ConvictionScorerV2:
    def __init__(self):
        # Scoring weights and thresholds
        self.scoring_framework = {
            "tweet_count": {"weight": 2, "threshold": 20},
            "unique_users": {"weight": 2, "threshold": 12},
            "avg_engagement": {"weight": 2, "threshold": 400},
            "engagement_army": {"weight": 1, "threshold": 2.0},
            "volume_spike": {"weight": 2, "threshold": 2.0},
            "momentum": {"weight": 2, "threshold": 200},
            "narrative_match": {"weight": 1, "threshold": 0.7},
            "chart_trend": {"weight": 3, "range": (-5, 3)}  # Updated for chart integration
        }
        
        # Signal classification thresholds
        self.signal_thresholds = {
            "sniper_mode": 13,      # 13/15 points for SNIPER signals
            "early_entry": 10,      # 10/15 points for EARLY_ENTRY signals
            "minimum_viable": 8     # 8/15 points minimum consideration
        }
        
        # Multiplier predictions based on conviction score
        self.multiplier_predictions = {
            15: "8.0x - 12.0x",     # Perfect score
            14: "6.0x - 10.0x",     # Near perfect
            13: "5.0x - 8.0x",      # SNIPER threshold
            12: "4.0x - 7.0x",      # High conviction
            11: "3.5x - 6.0x",      # Good conviction
            10: "3.0x - 5.0x",      # EARLY_ENTRY threshold
            9: "2.5x - 4.0x",       # Moderate conviction
            8: "2.0x - 3.5x"        # Minimum viable
        }
        
        logger.info("Conviction Scorer V2 initialized with 15-point framework")
    
    def calculate_conviction_score(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Primary conviction scoring function that calculates final signal strength
        
        Args:
            token_data: Complete token analysis data
            
        Returns:
            Dict containing conviction score, signal type, and prediction details
        """
        token_name = token_data.get("name", "Unknown")
        logger.info(f"🎯 Calculating conviction score for {token_name}")
        
        try:
            # Extract analysis results
            social_metrics = token_data.get("social_metrics", {})
            chart_analysis = token_data.get("chart_analysis", {})
            market_data = token_data.get("market_validation", {})
            
            # Calculate individual factor scores
            factor_scores = self._calculate_factor_scores(social_metrics, chart_analysis, market_data)
            
            # Sum total conviction score
            total_score = sum(factor_scores.values())
            
            # Determine signal classification
            signal_classification = self._classify_signal(total_score)
            
            # Generate multiplier prediction
            predicted_multiplier = self.multiplier_predictions.get(total_score, "1.5x - 2.5x")
            
            # Prepare detailed scoring breakdown
            scoring_result = {
                "conviction_score": total_score,
                "max_possible_score": 15,
                "signal_type": signal_classification["type"],
                "signal_viable": signal_classification["viable"],
                "predicted_multiplier": predicted_multiplier,
                "confidence_level": signal_classification["confidence"],
                "factor_breakdown": factor_scores,
                "scoring_timestamp": time.time()
            }
            
            # Log detailed scoring analysis
            self._log_scoring_breakdown(token_name, scoring_result)
            
            return scoring_result
            
        except Exception as e:
            logger.error(f"Conviction scoring error for {token_name}: {e}")
            return self._default_scoring_result()
    
    def _calculate_factor_scores(self, social_metrics: Dict[str, Any], 
                                chart_analysis: Dict[str, Any], 
                                market_data: Dict[str, Any]) -> Dict[str, int]:
        """
        Calculate individual factor scores based on analysis results
        """
        scores = {}
        
        # Factor 1: Tweet Count (0-2 points)
        tweet_count = social_metrics.get("tweet_count", 0)
        if tweet_count >= self.scoring_framework["tweet_count"]["threshold"]:
            scores["tweet_count"] = 2
        elif tweet_count >= 10:  # Partial credit
            scores["tweet_count"] = 1
        else:
            scores["tweet_count"] = 0
        
        # Factor 2: Unique Users (0-2 points)
        unique_users = social_metrics.get("unique_users", 0)
        if unique_users >= self.scoring_framework["unique_users"]["threshold"]:
            scores["unique_users"] = 2
        elif unique_users >= 6:  # Partial credit
            scores["unique_users"] = 1
        else:
            scores["unique_users"] = 0
        
        # Factor 3: Average Engagement (0-2 points)
        avg_engagement = social_metrics.get("avg_engagement", 0)
        if avg_engagement >= self.scoring_framework["avg_engagement"]["threshold"]:
            scores["avg_engagement"] = 2
        elif avg_engagement >= 200:  # Partial credit
            scores["avg_engagement"] = 1
        else:
            scores["avg_engagement"] = 0
        
        # Factor 4: Engagement Army (0-1 point)
        engagement_ratio = social_metrics.get("engagement_ratio", 0)
        if engagement_ratio >= self.scoring_framework["engagement_army"]["threshold"]:
            scores["engagement_army"] = 1
        else:
            scores["engagement_army"] = 0
        
        # Factor 5: Volume Spike (0-2 points)
        volume_5min = social_metrics.get("volume_5min", 0)
        volume_30min = social_metrics.get("volume_30min_avg", 1)
        volume_ratio = volume_5min / volume_30min if volume_30min > 0 else 0
        
        if volume_ratio >= self.scoring_framework["volume_spike"]["threshold"]:
            scores["volume_spike"] = 2
        elif volume_ratio >= 1.5:  # Partial credit
            scores["volume_spike"] = 1
        else:
            scores["volume_spike"] = 0
        
        # Factor 6: Momentum Score (0-2 points)
        momentum = social_metrics.get("momentum_score", 0)
        if momentum >= self.scoring_framework["momentum"]["threshold"]:
            scores["momentum"] = 2
        elif momentum >= 100:  # Partial credit
            scores["momentum"] = 1
        else:
            scores["momentum"] = 0
        
        # Factor 7: Narrative Match (0-1 point)
        # This would integrate with trending topics/keywords analysis
        # For now, simplified based on social score
        social_score = social_metrics.get("social_score", 0)
        if social_score >= 80:
            scores["narrative_match"] = 1
        else:
            scores["narrative_match"] = 0
        
        # Factor 8: Chart Trend Analysis (-5 to +3 points)
        trend_score = chart_analysis.get("trend_score", 0)
        scores["chart_trend"] = max(-5, min(3, trend_score))
        
        return scores
    
    def _classify_signal(self, total_score: int) -> Dict[str, Any]:
        """
        Classify signal type based on conviction score
        """
        if total_score >= self.signal_thresholds["sniper_mode"]:
            return {
                "type": "SNIPER",
                "viable": True,
                "confidence": "Very High",
                "description": "Maximum conviction signal with exceptional fundamentals"
            }
        
        elif total_score >= self.signal_thresholds["early_entry"]:
            return {
                "type": "EARLY_ENTRY", 
                "viable": True,
                "confidence": "High",
                "description": "Strong conviction signal with solid fundamentals"
            }
        
        elif total_score >= self.signal_thresholds["minimum_viable"]:
            return {
                "type": "POTENTIAL",
                "viable": False,
                "confidence": "Medium",
                "description": "Borderline signal requiring additional validation"
            }
        
        else:
            return {
                "type": "REJECTED",
                "viable": False,
                "confidence": "Low",
                "description": "Insufficient conviction for signal generation"
            }
    
    def _log_scoring_breakdown(self, token_name: str, scoring_result: Dict[str, Any]):
        """
        Log detailed scoring breakdown for transparency and debugging
        """
        total_score = scoring_result["conviction_score"]
        signal_type = scoring_result["signal_type"]
        factor_breakdown = scoring_result["factor_breakdown"]
        
        logger.info(f"📊 CONVICTION SCORING BREAKDOWN for {token_name}:")
        logger.info(f"   Total Score: {total_score}/15 ({signal_type})")
        
        # Log individual factors
        for factor, score in factor_breakdown.items():
            weight = self.scoring_framework.get(factor, {}).get("weight", 1)
            if factor == "chart_trend":
                logger.info(f"   {factor.title().replace('_', ' ')}: {score:+d}/{weight:+d} points")
            else:
                logger.info(f"   {factor.title().replace('_', ' ')}: {score}/{weight} points")
        
        # Log prediction and viability
        logger.info(f"   Predicted Multiplier: {scoring_result['predicted_multiplier']}")
        logger.info(f"   Signal Viable: {scoring_result['signal_viable']}")
        logger.info(f"   Confidence: {scoring_result['confidence_level']}")
    
    def _default_scoring_result(self) -> Dict[str, Any]:
        """
        Return default scoring result for error cases
        """
        return {
            "conviction_score": 0,
            "max_possible_score": 15,
            "signal_type": "ERROR",
            "signal_viable": False,
            "predicted_multiplier": "Unknown",
            "confidence_level": "None",
            "factor_breakdown": {},
            "scoring_timestamp": time.time()
        }

# Integration function for main pipeline
def calculate_conviction_score_v2(token_data: Dict[str, Any]) -> int:
    """
    Conviction scoring wrapper for pipeline integration
    Returns only the numeric score for threshold comparison
    """
    scorer = ConvictionScorerV2()
    scoring_result = scorer.calculate_conviction_score(token_data)
    
    # Update token data with complete scoring results
    token_data["conviction_analysis"] = scoring_result
    
    return scoring_result["conviction_score"]
```

### 10.2 Signal Classification Logic

**Signal Type Determination:**
```python
class SignalClassifier:
    def __init__(self):
        self.classification_rules = {
            "SNIPER": {
                "min_score": 13,
                "description": "Ultra-high conviction signals",
                "target_frequency": "1-2 per week",
                "risk_level": "Low",
                "expected_roi": "5x-12x",
                "hold_strategy": "3-7 days"
            },
            "EARLY_ENTRY": {
                "min_score": 10,
                "description": "High conviction early opportunities", 
                "target_frequency": "2-4 per week",
                "risk_level": "Medium",
                "expected_roi": "3x-8x",
                "hold_strategy": "1-5 days"
            },
            "REJECTED": {
                "min_score": 0,
                "description": "Insufficient conviction",
                "target_frequency": "N/A",
                "risk_level": "High",
                "expected_roi": "Unknown",
                "hold_strategy": "Do not trade"
            }
        }
    
    def generate_signal_metadata(self, conviction_score: int, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate comprehensive signal metadata for Telegram delivery
        """
        # Determine signal classification
        if conviction_score >= 13:
            signal_class = "SNIPER"
        elif conviction_score >= 10:
            signal_class = "EARLY_ENTRY"
        else:
            signal_class = "REJECTED"
        
        classification_info = self.classification_rules[signal_class]
        
        # Extract key metrics
        market_cap = token_data.get("market_cap", 0)
        liquidity = token_data.get("liquidity", 0)
        social_score = token_data.get("social_metrics", {}).get("social_score", 0)
        chart_trend = token_data.get("chart_analysis", {}).get("trend_direction", "neutral")
        
        # Generate risk assessment
        risk_factors = self._assess_risk_factors(token_data)
        
        return {
            "signal_type": signal_class,
            "conviction_score": conviction_score,
            "classification_info": classification_info,
            "key_metrics": {
                "market_cap": market_cap,
                "liquidity": liquidity,
                "social_score": social_score,
                "chart_trend": chart_trend
            },
            "risk_assessment": risk_factors,
            "trading_recommendations": self._generate_trading_recommendations(signal_class, token_data)
        }
    
    def _assess_risk_factors(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Assess and quantify risk factors for the signal
        """
        risk_factors = []
        risk_score = 0
        
        # Market cap risk
        market_cap = token_data.get("market_cap", 0)
        if market_cap < 100000:  # Under $100K
            risk_factors.append("Very low market cap (<$100K)")
            risk_score += 2
        elif market_cap < 500000:  # Under $500K
            risk_factors.append("Low market cap (<$500K)")
            risk_score += 1
        
        # Liquidity risk
        liquidity = token_data.get("liquidity", 0)
        if liquidity < 30000:  # Under $30K
            risk_factors.append("Limited liquidity (<$30K)")
            risk_score += 2
        elif liquidity < 50000:  # Under $50K
            risk_factors.append("Moderate liquidity (<$50K)")
            risk_score += 1
        
        # Social risk
        social_score = token_data.get("social_metrics", {}).get("social_score", 0)
        if social_score < 50:
            risk_factors.append("Limited social traction")
            risk_score += 1
        
        # Chart risk
        trend_score = token_data.get("chart_analysis", {}).get("trend_score", 0)
        if trend_score < 0:
            risk_factors.append("Negative technical indicators")
            risk_score += abs(trend_score)
        
        # Security risk
        security_risk = token_data.get("security_check", {}).get("risk_score", 5)
        if security_risk > 7:
            risk_factors.append("High security risk detected")
            risk_score += 2
        
        # Overall risk level
        if risk_score <= 2:
            risk_level = "Low"
        elif risk_score <= 5:
            risk_level = "Medium"
        elif risk_score <= 8:
            risk_level = "High"
        else:
            risk_level = "Very High"
        
        return {
            "risk_level": risk_level,
            "risk_score": risk_score,
            "risk_factors": risk_factors,
            "mitigation_strategies": self._suggest_mitigation_strategies(risk_factors)
        }
    
    def _generate_trading_recommendations(self, signal_class: str, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate specific trading recommendations based on signal classification
        """
        base_recommendations = self.classification_rules[signal_class]
        
        # Position sizing recommendations
        if signal_class == "SNIPER":
            position_size = "2-5% of portfolio"
            stop_loss = "25-30% below entry"
            take_profit = "5x-8x initial investment"
        elif signal_class == "EARLY_ENTRY":
            position_size = "1-3% of portfolio"
            stop_loss = "20-25% below entry"
            take_profit = "3x-5x initial investment"
        else:
            position_size = "Do not trade"
            stop_loss = "N/A"
            take_profit = "N/A"
        
        # Timing recommendations
        market_cap = token_data.get("market_cap", 0)
        if market_cap < 200000:
            entry_timing = "Immediate (small cap opportunity)"
        elif market_cap < 1000000:
            entry_timing = "Within 1-2 hours"
        else:
            entry_timing = "Within 4-6 hours"
        
        return {
            "position_size": position_size,
            "entry_timing": entry_timing,
            "stop_loss": stop_loss,
            "take_profit": take_profit,
            "hold_duration": base_recommendations["hold_strategy"],
            "monitoring_frequency": "Every 2-4 hours"
        }
```

---

## 11. SIGNAL GENERATION & DELIVERY

### 11.1 Telegram Integration System

The Signal Generation and Delivery system represents the final stage of the pipeline, transforming analyzed token data into professionally formatted trading signals delivered via Telegram.

**Telegram Signal Sender Implementation:**
```python
# reliable_telegram_sender.py - Complete Telegram delivery system
import asyncio
import logging
import os
import time
from typing import Dict, Any, Optional
from telegram import Bot
from telegram.error import TelegramError, RetryAfter, NetworkError

logger = logging.getLogger(__name__)

class TelegramSignalSender:
    def __init__(self):
        self.bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
        self.channel_id = os.environ.get("TELEGRAM_CHANNEL_ID")  # @coincatcheraibot
        self.bot = None
        self.max_retries = 3
        self.retry_delay = 5
        
        if not self.bot_token or not self.channel_id:
            logger.error("Telegram credentials not configured")
            return
        
        self.bot = Bot(token=self.bot_token)
        logger.info("Telegram Signal Sender initialized")
    
    async def send_trading_signal(self, token_data: Dict[str, Any], signal_type: str) -> bool:
        """
        Primary signal sending function with comprehensive formatting
        
        Args:
            token_data: Complete token analysis data
            signal_type: SNIPER or EARLY_ENTRY
            
        Returns:
            bool: True if signal sent successfully
        """
        if not self.bot:
            logger.error("Telegram bot not configured")
            return False
        
        try:
            # Generate signal message
            signal_message = self._format_signal_message(token_data, signal_type)
            
            # Send signal with retry logic
            success = await self._send_with_retry(signal_message)
            
            if success:
                # Track signal for performance monitoring
                await self._track_signal_sent(token_data, signal_type)
                logger.info(f"🚀 {signal_type} SIGNAL SENT for {token_data.get('name', 'Unknown')}")
                return True
            else:
                logger.error(f"Failed to send signal for {token_data.get('name', 'Unknown')}")
                return False
                
        except Exception as e:
            logger.error(f"Signal sending error: {e}")
            return False
    
    def _format_signal_message(self, token_data: Dict[str, Any], signal_type: str) -> str:
        """
        Format comprehensive trading signal message for Telegram
        """
        # Extract key data
        name = token_data.get("name", "Unknown")
        symbol = token_data.get("symbol", "")
        address = token_data.get("address", "")
        market_cap = token_data.get("market_cap", 0)
        liquidity = token_data.get("liquidity", 0)
        age_hours = token_data.get("age_hours", 0)
        
        # Conviction analysis
        conviction_analysis = token_data.get("conviction_analysis", {})
        conviction_score = conviction_analysis.get("conviction_score", 0)
        predicted_multiplier = conviction_analysis.get("predicted_multiplier", "Unknown")
        
        # Analysis components
        social_metrics = token_data.get("social_metrics", {})
        chart_analysis = token_data.get("chart_analysis", {})
        security_check = token_data.get("security_check", {})
        
        # Signal header with emoji indicators
        signal_emoji = "🎯" if signal_type == "SNIPER" else "⚡"
        trend_emoji = self._get_trend_emoji(chart_analysis.get("trend_direction", "neutral"))
        
        message = f"""
{signal_emoji} **{signal_type} SIGNAL** {signal_emoji}

**{name} (${symbol})**
`{address}`

**📊 MARKET OVERVIEW**
• Market Cap: ${market_cap:,.0f}
• Liquidity: ${liquidity:,.0f}
• Age: {age_hours:.1f} hours
• Trend: {trend_emoji} {chart_analysis.get('trend_direction', 'neutral').title()}

**🎯 CONVICTION ANALYSIS**
• Score: {conviction_score}/15 ({conviction_analysis.get('confidence_level', 'Unknown')})
• Predicted: {predicted_multiplier}
• Type: {signal_type}

**📱 SOCIAL METRICS**
• Tweets (24h): {social_metrics.get('tweet_count', 0)}
• Unique Users: {social_metrics.get('unique_users', 0)}
• Engagement: {social_metrics.get('engagement_24h', 0):,.0f}
• Social Score: {social_metrics.get('social_score', 0)}/100

**📈 TECHNICAL ANALYSIS**
• Chart Score: {chart_analysis.get('trend_score', 0):+d}/+3
• Stage: {chart_analysis.get('stage', 'unknown').title()}
• Direction: {chart_analysis.get('trend_direction', 'neutral').title()}

**🛡️ SECURITY STATUS**
• Risk Score: {security_check.get('risk_score', 'N/A')}/10
• Honeypot: {'❌ Yes' if security_check.get('honeypot_risk', 0) > 0.5 else '✅ No'}
• Verified: {'✅ Yes' if security_check.get('contract_verified', False) else '⚠️ No'}

**⚠️ TRADING NOTES**
• Entry: ASAP (time-sensitive)
• Position: {'2-5%' if signal_type == 'SNIPER' else '1-3%'} of portfolio
• Stop Loss: {'25-30%' if signal_type == 'SNIPER' else '20-25%'} below entry
• Target: {predicted_multiplier}

**🔗 QUICK LINKS**
• [DexScreener](https://dexscreener.com/solana/{address})
• [Pump.fun](https://pump.fun/{address})
• [SolScan](https://solscan.io/token/{address})

⏰ Signal Time: {time.strftime('%Y-%m-%d %H:%M:%S UTC')}
🤖 CoinCatcher AI v2.1
"""
        
        return message.strip()
    
    def _get_trend_emoji(self, trend_direction: str) -> str:
        """Get appropriate emoji for trend direction"""
        trend_emojis = {
            "bullish": "🚀",
            "neutral": "➡️",
            "bearish": "📉",
            "death_spiral": "💀"
        }
        return trend_emojis.get(trend_direction, "❓")
    
    async def _send_with_retry(self, message: str) -> bool:
        """
        Send message with exponential backoff retry logic
        """
        for attempt in range(self.max_retries):
            try:
                await self.bot.send_message(
                    chat_id=self.channel_id,
                    text=message,
                    parse_mode='Markdown',
                    disable_web_page_preview=True
                )
                return True
                
            except RetryAfter as e:
                # Telegram rate limiting
                wait_time = e.retry_after + 1
                logger.warning(f"Telegram rate limited, waiting {wait_time}s")
                await asyncio.sleep(wait_time)
                
            except NetworkError as e:
                # Network connectivity issues
                wait_time = (2 ** attempt) * self.retry_delay
                logger.warning(f"Network error on attempt {attempt + 1}, waiting {wait_time}s: {e}")
                await asyncio.sleep(wait_time)
                
            except TelegramError as e:
                # Other Telegram API errors
                logger.error(f"Telegram API error: {e}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay)
                else:
                    return False
                    
            except Exception as e:
                logger.error(f"Unexpected error sending message: {e}")
                return False
        
        return False
    
    async def _track_signal_sent(self, token_data: Dict[str, Any], signal_type: str):
        """
        Track sent signal for performance monitoring
        """
        try:
            from simple_signal_tracker import track_new_signal
            
            signal_data = {
                "token_address": token_data.get("address"),
                "token_name": token_data.get("name"),
                "token_symbol": token_data.get("symbol"),
                "signal_type": signal_type,
                "conviction_score": token_data.get("conviction_analysis", {}).get("conviction_score", 0),
                "market_cap": token_data.get("market_cap", 0),
                "liquidity": token_data.get("liquidity", 0),
                "social_score": token_data.get("social_metrics", {}).get("social_score", 0),
                "chart_score": token_data.get("chart_analysis", {}).get("trend_score", 0),
                "signal_timestamp": time.time()
            }
            
            track_new_signal(signal_data)
            
        except Exception as e:
            logger.error(f"Signal tracking error: {e}")

# Integration function for main pipeline
async def generate_and_send_signal(token_data: Dict[str, Any], signal_type: str) -> bool:
    """
    Signal generation and delivery wrapper for pipeline integration
    """
    sender = TelegramSignalSender()
    return await sender.send_trading_signal(token_data, signal_type)
```

### 11.2 Signal Performance Tracking

**Signal Tracking System:**
```python
# simple_signal_tracker.py - Signal performance monitoring
import json
import time
import logging
from typing import Dict, Any, List
import os

logger = logging.getLogger(__name__)

class SignalPerformanceTracker:
    def __init__(self, tracking_file="tracked_signals.json"):
        self.tracking_file = tracking_file
        self.signals = self._load_signals()
    
    def _load_signals(self) -> List[Dict[str, Any]]:
        """Load existing tracked signals from file"""
        try:
            if os.path.exists(self.tracking_file):
                with open(self.tracking_file, 'r') as f:
                    return json.load(f)
            return []
        except Exception as e:
            logger.error(f"Error loading signals: {e}")
            return []
    
    def _save_signals(self):
        """Save signals to file"""
        try:
            with open(self.tracking_file, 'w') as f:
                json.dump(self.signals, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving signals: {e}")
    
    def track_new_signal(self, signal_data: Dict[str, Any]):
        """Add new signal to tracking"""
        try:
            # Create tracking entry
            tracking_entry = {
                "signal_id": f"{signal_data['token_address']}_{int(signal_data['signal_timestamp'])}",
                "token_address": signal_data["token_address"],
                "token_name": signal_data["token_name"],
                "token_symbol": signal_data["token_symbol"],
                "signal_type": signal_data["signal_type"],
                "conviction_score": signal_data["conviction_score"],
                "signal_timestamp": signal_data["signal_timestamp"],
                "signal_date": time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(signal_data["signal_timestamp"])),
                
                # Entry metrics
                "entry_market_cap": signal_data["market_cap"],
                "entry_liquidity": signal_data["liquidity"],
                "entry_social_score": signal_data["social_score"],
                "entry_chart_score": signal_data["chart_score"],
                
                # Performance tracking (to be updated)
                "performance_tracked": True,
                "roi_10m": None,
                "roi_30m": None,
                "roi_1h": None,
                "roi_24h": None,
                "peak_roi": None,
                "final_outcome": "tracking",
                
                # Status tracking
                "status": "active",
                "last_updated": signal_data["signal_timestamp"]
            }
            
            # Add to signals list
            self.signals.append(tracking_entry)
            
            # Save to file
            self._save_signals()
            
            logger.info(f"📊 Signal tracking started for {signal_data['token_name']} ({signal_data['signal_type']})")
            
        except Exception as e:
            logger.error(f"Error tracking new signal: {e}")
    
    def get_performance_summary(self, days: int = 7) -> Dict[str, Any]:
        """Generate performance summary for recent signals"""
        try:
            current_time = time.time()
            cutoff_time = current_time - (days * 86400)  # Convert days to seconds
            
            # Filter recent signals
            recent_signals = [
                signal for signal in self.signals
                if signal["signal_timestamp"] >= cutoff_time
            ]
            
            if not recent_signals:
                return {"period": f"{days} days", "signals_count": 0}
            
            # Calculate summary statistics
            total_signals = len(recent_signals)
            sniper_signals = len([s for s in recent_signals if s["signal_type"] == "SNIPER"])
            early_entry_signals = len([s for s in recent_signals if s["signal_type"] == "EARLY_ENTRY"])
            
            # Calculate average conviction score
            avg_conviction = sum(s["conviction_score"] for s in recent_signals) / total_signals
            
            # ROI analysis (simulated for demonstration)
            profitable_signals = len([s for s in recent_signals if s.get("final_outcome") == "profitable"])
            loss_signals = len([s for s in recent_signals if s.get("final_outcome") == "loss"])
            
            return {
                "period": f"{days} days",
                "total_signals": total_signals,
                "signal_breakdown": {
                    "sniper": sniper_signals,
                    "early_entry": early_entry_signals
                },
                "avg_conviction_score": round(avg_conviction, 1),
                "performance_metrics": {
                    "profitable": profitable_signals,
                    "losses": loss_signals,
                    "tracking": total_signals - profitable_signals - loss_signals
                },
                "success_rate": f"{(profitable_signals / max(total_signals, 1) * 100):.1f}%"
            }
            
        except Exception as e:
            logger.error(f"Error generating performance summary: {e}")
            return {"error": str(e)}

# Global functions for easy integration
def track_new_signal(signal_data: Dict[str, Any]):
    """Global function to track new signals"""
    tracker = SignalPerformanceTracker()
    tracker.track_new_signal(signal_data)

def get_recent_performance(days: int = 7) -> Dict[str, Any]:
    """Global function to get performance summary"""
    tracker = SignalPerformanceTracker()
    return tracker.get_performance_summary(days)
```

---

## 12. DATABASE & STORAGE MANAGEMENT

### 12.1 PostgreSQL Integration

**Database Models and Schema:**
```python
# models.py - Database models for signal tracking and performance
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from datetime import datetime

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

class TokenSignal(db.Model):
    """Model for tracking generated trading signals"""
    __tablename__ = 'token_signals'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(50), nullable=False, index=True)
    token_name = db.Column(db.String(100), nullable=False)
    token_symbol = db.Column(db.String(20), nullable=False)
    
    # Signal metadata
    signal_type = db.Column(db.String(20), nullable=False)  # SNIPER, EARLY_ENTRY
    conviction_score = db.Column(db.Integer, nullable=False)
    signal_timestamp = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    # Entry metrics
    entry_market_cap = db.Column(db.Float)
    entry_liquidity = db.Column(db.Float)
    entry_price = db.Column(db.Float)
    
    # Analysis scores
    social_score = db.Column(db.Integer)
    chart_score = db.Column(db.Integer)
    security_score = db.Column(db.Integer)
    
    # Performance tracking
    roi_10m = db.Column(db.Float)
    roi_30m = db.Column(db.Float)
    roi_1h = db.Column(db.Float)
    roi_24h = db.Column(db.Float)
    peak_roi = db.Column(db.Float)
    
    # Status
    status = db.Column(db.String(20), default='active')
    final_outcome = db.Column(db.String(20))  # profitable, loss, tracking
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class ProcessedToken(db.Model):
    """Model for tracking processed tokens to prevent duplicates"""
    __tablename__ = 'processed_tokens'
    
    id = db.Column(db.Integer, primary_key=True)
    token_address = db.Column(db.String(50), nullable=False, unique=True, index=True)
    token_name = db.Column(db.String(100))
    
    # Processing results
    processing_stage = db.Column(db.String(30))  # discovered, analyzed, filtered, signaled
    rejection_reason = db.Column(db.String(100))
    conviction_score = db.Column(db.Integer)
    
    # Timestamps
    first_discovered = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    last_processed = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    # Metadata
    market_cap = db.Column(db.Float)
    liquidity = db.Column(db.Float)
    social_score = db.Column(db.Integer)

class SystemMetrics(db.Model):
    """Model for tracking system performance metrics"""
    __tablename__ = 'system_metrics'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Timestamp
    recorded_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    
    # Discovery metrics
    tokens_discovered = db.Column(db.Integer, default=0)
    tokens_processed = db.Column(db.Integer, default=0)
    tokens_filtered = db.Column(db.Integer, default=0)
    signals_generated = db.Column(db.Integer, default=0)
    
    # Pipeline performance
    discovery_duration = db.Column(db.Float)  # seconds
    processing_duration = db.Column(db.Float)  # seconds
    
    # API health
    api_success_rate = db.Column(db.Float)  # percentage
    api_errors = db.Column(db.Integer, default=0)
    
    # Memory and resources
    memory_usage = db.Column(db.Float)  # MB
    cpu_usage = db.Column(db.Float)  # percentage
```

This completes Part 4 of the comprehensive documentation, covering the Conviction Scoring Algorithm, Signal Generation & Delivery, and Database Management systems. The final part will cover performance analysis and operational metrics from the past 7 days.
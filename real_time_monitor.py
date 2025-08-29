#!/usr/bin/env python3
"""
Real-Time Position Monitor

Continuously monitors active positions and provides:
1. Real-time risk assessment
2. Sell notifications 
3. Performance tracking
4. ML-driven exit signals
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List
from ml_risk_manager import ml_risk_manager
from reliable_telegram_sender import send_message

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("real_time_monitor")

class RealTimeMonitor:
    """
    Real-time monitoring system for active positions
    """
    
    def __init__(self):
        """Initialize the real-time monitor"""
        self.monitoring_active = False
        self.check_interval = 300  # 5 minutes
        self.active_positions = {}
        self.notifications_sent = set()
        
    def load_active_positions(self) -> Dict[str, Any]:
        """Load active positions from signal performance data"""
        active_positions = {}
        
        try:
            # Load recent signals (last 7 days) as active positions
            for i in range(7):
                date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
                signals_file = f"signal_performance/signals_{date}.json"
                
                if os.path.exists(signals_file):
                    with open(signals_file, 'r') as f:
                        daily_signals = json.load(f)
                        
                    for signal in daily_signals:
                        if signal.get('status') == 'active':
                            token_address = signal.get('token_address', '')
                            if token_address:
                                active_positions[token_address] = signal
            
            logger.info(f"Loaded {len(active_positions)} active positions for monitoring")
            return active_positions
            
        except Exception as e:
            logger.error(f"Error loading active positions: {e}")
            return {}
    
    async def monitor_positions(self):
        """Main monitoring loop"""
        logger.info("🔍 Starting real-time position monitoring...")
        
        self.monitoring_active = True
        
        while self.monitoring_active:
            try:
                # Load current active positions
                self.active_positions = self.load_active_positions()
                
                if not self.active_positions:
                    logger.info("No active positions to monitor")
                    await asyncio.sleep(self.check_interval)
                    continue
                
                # Check each position
                for token_address, signal_data in self.active_positions.items():
                    await self.check_position_risk(token_address, signal_data)
                
                logger.info(f"✅ Monitored {len(self.active_positions)} positions")
                
                # Wait before next check
                await asyncio.sleep(self.check_interval)
                
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                await asyncio.sleep(60)  # Shorter wait on error
    
    async def check_position_risk(self, token_address: str, signal_data: Dict[str, Any]):
        """Check risk for individual position"""
        try:
            token_name = signal_data.get('token_name', 'Unknown')
            logger.info(f"🔍 Checking risk for {token_name}")
            
            # Get ML risk assessment
            risk_assessment = ml_risk_manager.assess_real_time_risk(token_address, signal_data)
            
            if risk_assessment.get('status') == 'error':
                logger.warning(f"Risk assessment failed for {token_name}")
                return
            
            # Determine notification level
            action = risk_assessment.get('action', 'MONITOR')
            urgency = risk_assessment.get('urgency', 'LOW')
            current_roi = risk_assessment.get('current_roi', 0)
            
            # Create notification key to avoid spam
            notification_key = f"{token_address}_{action}_{datetime.now().strftime('%Y%m%d%H')}"
            
            if notification_key in self.notifications_sent:
                return  # Already notified this hour
            
            # Send notifications based on urgency
            if urgency in ['CRITICAL', 'HIGH']:
                await self.send_risk_notification(
                    token_name, signal_data, risk_assessment
                )
                self.notifications_sent.add(notification_key)
            
            # Log position status
            logger.info(f"📊 {token_name}: {action} | ROI: {current_roi:.1f}% | Urgency: {urgency}")
            
        except Exception as e:
            logger.error(f"Error checking position risk for {token_address}: {e}")
    
    async def send_risk_notification(self, token_name: str, signal_data: Dict[str, Any], 
                                   risk_assessment: Dict[str, Any]):
        """Send risk notification via Telegram"""
        try:
            action = risk_assessment.get('action', 'MONITOR')
            urgency = risk_assessment.get('urgency', 'LOW')
            reason = risk_assessment.get('reason', 'Risk detected')
            current_roi = risk_assessment.get('current_roi', 0)
            
            # Technical analysis details
            technical_confidence = risk_assessment.get('technical_confidence', 0.5)
            technical_reasons = risk_assessment.get('technical_reasons', [])
            support_resistance = risk_assessment.get('support_resistance', {})
            chart_patterns = risk_assessment.get('chart_patterns', {})
            
            # Support/Resistance levels
            nearest_support = risk_assessment.get('position_analysis', {}).get('nearest_support')
            nearest_resistance = risk_assessment.get('position_analysis', {}).get('nearest_resistance')
            
            # Create notification message
            if action == 'IMMEDIATE_SELL':
                emoji = "🚨"
                title = "IMMEDIATE SELL ALERT"
            elif action == 'SELL_WARNING':
                emoji = "⚠️"
                title = "SELL WARNING"
            elif action == 'CONSIDER_PROFIT_TAKING':
                emoji = "💰"
                title = "PROFIT TAKING OPPORTUNITY"
            else:
                emoji = "📊"
                title = "POSITION UPDATE"
            
            message = f"""
{emoji} **{title}**

**Token:** {token_name}
**Symbol:** {signal_data.get('token_symbol', 'Unknown')}
**Current ROI:** {current_roi:.1f}%

**Risk Analysis:**
• Action: {action}
• Urgency: {urgency}
• Reason: {reason}

**Technical Analysis:**
• Confidence: {technical_confidence:.1%}
• Patterns: {len(chart_patterns.get('patterns', []))} detected
• Trend: {chart_patterns.get('trend', 'neutral')}

**Support/Resistance:**
• Support: ${nearest_support:.6f} if nearest_support else 'None identified'
• Resistance: ${nearest_resistance:.6f} if nearest_resistance else 'None identified'

**Original Signal:**
• Type: {signal_data.get('signal_type', 'Unknown')}
• Conviction: {signal_data.get('conviction_score', 0)}/12
• Signal Time: {signal_data.get('timestamp', '')[:16]}

**Recommendation:** {'Take action immediately' if urgency == 'CRITICAL' else 'Monitor closely'}
            """
            
            # Send notification
            success = send_message(message.strip())
            
            if success:
                logger.info(f"✅ Risk notification sent for {token_name}")
            else:
                logger.error(f"❌ Failed to send notification for {token_name}")
                
        except Exception as e:
            logger.error(f"Error sending risk notification: {e}")
    
    def stop_monitoring(self):
        """Stop the monitoring system"""
        self.monitoring_active = False
        logger.info("🛑 Stopping real-time monitoring")

async def main():
    """Main function to run the monitor"""
    monitor = RealTimeMonitor()
    
    try:
        # Train ML models first
        logger.info("🤖 Training ML models...")
        ml_risk_manager.train_models()
        
        # Start monitoring
        await monitor.monitor_positions()
        
    except KeyboardInterrupt:
        logger.info("🛑 Monitoring stopped by user")
    except Exception as e:
        logger.error(f"🔥 Fatal error in monitor: {e}")
    finally:
        monitor.stop_monitoring()

if __name__ == "__main__":
    asyncio.run(main())
"""
Machine Learning Risk Manager

Real-time risk assessment and learning system that:
1. Learns from signal performance
2. Provides sell notifications
3. Adapts conviction scoring
4. Tracks bearish exit patterns
"""

import json
import logging
import os
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple, Optional
from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
import joblib
import requests

logger = logging.getLogger(__name__)

class MLRiskManager:
    """
    Machine Learning Risk Management System
    """
    
    def __init__(self):
        """Initialize the ML Risk Manager"""
        self.models_dir = "ml_models"
        self.risk_data_dir = "risk_assessment"
        self.ensure_directories()
        
        # ML Models
        self.performance_predictor = None
        self.risk_classifier = None
        self.exit_timing_model = None
        self.scaler = StandardScaler()
        
        # Risk thresholds
        self.risk_thresholds = {
            'immediate_sell': -15.0,  # -15% price drop
            'warning_level': -8.0,    # -8% price drop
            'profit_taking': 25.0,    # +25% profit target
            'bearish_exit': -20.0     # Bearish pattern exit
        }
        
        self.load_models()
        
    def ensure_directories(self):
        """Ensure required directories exist"""
        for directory in [self.models_dir, self.risk_data_dir]:
            if not os.path.exists(directory):
                os.makedirs(directory)
                
    def collect_training_data(self) -> List[Dict[str, Any]]:
        """Collect training data from signal performance"""
        training_data = []
        
        try:
            # Load signal performance data
            for root, dirs, files in os.walk("signal_performance"):
                for file in files:
                    if file.startswith("signals_") and file.endswith(".json"):
                        file_path = os.path.join(root, file)
                        with open(file_path, 'r') as f:
                            signals = json.load(f)
                            training_data.extend(signals)
            
            # Load historical data from main tracker
            if os.path.exists('tracked_signals.json'):
                with open('tracked_signals.json', 'r') as f:
                    historical_signals = json.load(f)
                    
                # Filter for recent signals with performance data
                for signal in historical_signals:
                    if signal.get('roi_24h') is not None:
                        training_data.append(signal)
            
            logger.info(f"Collected {len(training_data)} signals for training")
            return training_data
            
        except Exception as e:
            logger.error(f"Error collecting training data: {e}")
            return []
    
    def extract_features(self, signal_data: Dict[str, Any]) -> List[float]:
        """Extract features for ML models"""
        try:
            features = [
                float(signal_data.get('conviction_score', 0)),
                float(signal_data.get('market_cap_at_signal', 0)),
                float(signal_data.get('liquidity_at_signal', 0)),
                float(signal_data.get('volume_5min_at_signal', 0)),
                float(signal_data.get('social_score', 0)),
                float(signal_data.get('tweet_count', 0)),
                float(signal_data.get('unique_users', 0)),
                float(signal_data.get('avg_engagement', 0)),
                float(signal_data.get('age_hours_at_signal', 0)),
                float(signal_data.get('risk_level', 3)),
                # Market ratios
                float(signal_data.get('liquidity_at_signal', 0)) / max(float(signal_data.get('market_cap_at_signal', 1)), 1),
                float(signal_data.get('volume_5min_at_signal', 0)) / max(float(signal_data.get('market_cap_at_signal', 1)), 1),
            ]
            return features
        except Exception as e:
            logger.error(f"Error extracting features: {e}")
            return [0.0] * 12
    
    def train_models(self) -> bool:
        """Train ML models on historical performance data"""
        try:
            training_data = self.collect_training_data()
            
            if len(training_data) < 10:
                logger.warning("Insufficient training data for ML models")
                return False
            
            # Prepare feature matrix and targets
            X = []
            y_performance = []  # ROI predictions
            y_risk = []        # Risk classification
            
            for signal in training_data:
                features = self.extract_features(signal)
                X.append(features)
                
                # Performance target (24h ROI)
                roi_24h = signal.get('roi_24h', 0)
                if roi_24h is None:
                    roi_24h = 0
                y_performance.append(float(roi_24h))
                
                # Risk classification (0=safe, 1=risky, 2=very_risky)
                if roi_24h < -20:
                    y_risk.append(2)  # Very risky
                elif roi_24h < -5:
                    y_risk.append(1)  # Risky
                else:
                    y_risk.append(0)  # Safe
            
            X = np.array(X)
            y_performance = np.array(y_performance)
            y_risk = np.array(y_risk)
            
            # Scale features
            X_scaled = self.scaler.fit_transform(X)
            
            # Train performance predictor
            self.performance_predictor = GradientBoostingRegressor(
                n_estimators=100,
                max_depth=6,
                learning_rate=0.1,
                random_state=42
            )
            self.performance_predictor.fit(X_scaled, y_performance)
            
            # Train risk classifier
            self.risk_classifier = RandomForestClassifier(
                n_estimators=100,
                max_depth=8,
                random_state=42
            )
            self.risk_classifier.fit(X_scaled, y_risk)
            
            # Save models
            self.save_models()
            
            logger.info(f"ML models trained on {len(training_data)} samples")
            return True
            
        except Exception as e:
            logger.error(f"Error training ML models: {e}")
            return False
    
    def save_models(self):
        """Save trained models"""
        try:
            if self.performance_predictor:
                joblib.dump(self.performance_predictor, 
                          os.path.join(self.models_dir, 'performance_predictor.pkl'))
            
            if self.risk_classifier:
                joblib.dump(self.risk_classifier, 
                          os.path.join(self.models_dir, 'risk_classifier.pkl'))
                
            joblib.dump(self.scaler, 
                       os.path.join(self.models_dir, 'feature_scaler.pkl'))
            
            logger.info("ML models saved successfully")
            
        except Exception as e:
            logger.error(f"Error saving models: {e}")
    
    def load_models(self):
        """Load trained models"""
        try:
            perf_path = os.path.join(self.models_dir, 'performance_predictor.pkl')
            risk_path = os.path.join(self.models_dir, 'risk_classifier.pkl')
            scaler_path = os.path.join(self.models_dir, 'feature_scaler.pkl')
            
            if os.path.exists(perf_path):
                self.performance_predictor = joblib.load(perf_path)
                
            if os.path.exists(risk_path):
                self.risk_classifier = joblib.load(risk_path)
                
            if os.path.exists(scaler_path):
                self.scaler = joblib.load(scaler_path)
                
            logger.info("ML models loaded successfully")
            
        except Exception as e:
            logger.warning(f"Could not load ML models: {e}")
    
    def predict_signal_performance(self, signal_data: Dict[str, Any]) -> Dict[str, Any]:
        """Predict expected performance for a new signal"""
        try:
            if not self.performance_predictor or not self.risk_classifier:
                return {
                    'predicted_roi_24h': 0,
                    'risk_level': 1,
                    'confidence': 0.5,
                    'recommendation': 'INSUFFICIENT_DATA'
                }
            
            features = self.extract_features(signal_data)
            features_scaled = self.scaler.transform([features])
            
            # Predict ROI
            predicted_roi = self.performance_predictor.predict(features_scaled)[0]
            
            # Predict risk
            risk_proba = self.risk_classifier.predict_proba(features_scaled)[0]
            risk_level = np.argmax(risk_proba)
            risk_confidence = np.max(risk_proba)
            
            # Generate recommendation
            recommendation = self._generate_recommendation(predicted_roi, risk_level, risk_confidence)
            
            return {
                'predicted_roi_24h': predicted_roi,
                'risk_level': risk_level,
                'risk_confidence': risk_confidence,
                'recommendation': recommendation,
                'ml_confidence': min(risk_confidence, 0.95)
            }
            
        except Exception as e:
            logger.error(f"Error predicting performance: {e}")
            return {
                'predicted_roi_24h': 0,
                'risk_level': 2,
                'confidence': 0.3,
                'recommendation': 'HIGH_RISK'
            }
    
    def _generate_recommendation(self, predicted_roi: float, risk_level: int, confidence: float) -> str:
        """Generate trading recommendation"""
        if confidence < 0.6:
            return 'INSUFFICIENT_CONFIDENCE'
        
        if predicted_roi < -15 or risk_level == 2:
            return 'AVOID_SIGNAL'
        elif predicted_roi < -5 or risk_level == 1:
            return 'HIGH_RISK_ONLY'
        elif predicted_roi > 15 and risk_level == 0:
            return 'STRONG_BUY'
        else:
            return 'MODERATE_BUY'
    
    def assess_real_time_risk(self, token_address: str, signal_data: Dict[str, Any]) -> Dict[str, Any]:
        """Assess real-time risk using comprehensive technical analysis"""
        try:
            # Get current market data
            current_data = self._fetch_current_market_data(token_address)
            
            if not current_data:
                return {'status': 'error', 'message': 'Could not fetch market data'}
            
            # Calculate current performance
            signal_price = signal_data.get('price_at_signal', 0)
            current_price = current_data.get('price', 0)
            
            if signal_price > 0 and current_price > 0:
                current_roi = ((current_price - signal_price) / signal_price) * 100
            else:
                current_roi = 0
            
            # Get comprehensive technical analysis
            from technical_pattern_analyzer import technical_pattern_analyzer
            technical_analysis = technical_pattern_analyzer.analyze_technical_patterns(token_address, signal_data)
            
            # Use technical signals for risk assessment
            trading_signals = technical_analysis.get('trading_signals', {})
            
            # Combine technical analysis with basic risk evaluation
            basic_risk = self._evaluate_risk_thresholds(current_roi, current_data)
            
            # Technical analysis overrides
            technical_action = trading_signals.get('action', 'HOLD')
            technical_urgency = trading_signals.get('urgency', 'LOW')
            technical_reasons = trading_signals.get('reasons', [])
            technical_confidence = trading_signals.get('confidence', 0.5)
            
            # Prioritize technical analysis if confidence is high
            if technical_confidence > 0.7:
                risk_assessment = {
                    'action': technical_action,
                    'urgency': technical_urgency,
                    'reason': '; '.join(technical_reasons),
                    'current_roi': current_roi,
                    'technical_confidence': technical_confidence,
                    'analysis_type': 'technical_patterns'
                }
            else:
                # Use basic risk assessment with technical enhancement
                risk_assessment = basic_risk
                risk_assessment['technical_confidence'] = technical_confidence
                risk_assessment['technical_reasons'] = technical_reasons
                risk_assessment['analysis_type'] = 'hybrid'
            
            # Add detailed technical data
            risk_assessment.update({
                'support_resistance': technical_analysis.get('support_resistance', {}),
                'chart_patterns': technical_analysis.get('chart_patterns', {}),
                'volume_analysis': technical_analysis.get('volume_analysis', {}),
                'momentum_signals': technical_analysis.get('momentum_signals', {}),
                'position_analysis': technical_analysis.get('position_analysis', {}),
                'market_data': current_data
            })
            
            return risk_assessment
            
        except Exception as e:
            logger.error(f"Error assessing real-time risk: {e}")
            return {'status': 'error', 'message': str(e)}
    
    def _fetch_current_market_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """Fetch current market data for token"""
        try:
            # DexScreener API
            url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                pairs = data.get('pairs', [])
                
                if pairs:
                    best_pair = max(pairs, key=lambda x: float(x.get('liquidity', {}).get('usd', 0)))
                    
                    return {
                        'price': float(best_pair.get('priceUsd', 0)),
                        'market_cap': float(best_pair.get('fdv', 0)),
                        'liquidity': float(best_pair.get('liquidity', {}).get('usd', 0)),
                        'volume_24h': float(best_pair.get('volume', {}).get('h24', 0)),
                        'price_change_24h': float(best_pair.get('priceChange', {}).get('h24', 0)),
                        'price_change_5m': float(best_pair.get('priceChange', {}).get('m5', 0)),
                        'price_change_1h': float(best_pair.get('priceChange', {}).get('h1', 0))
                    }
            
            return None
            
        except Exception as e:
            logger.error(f"Error fetching market data: {e}")
            return None
    
    def _evaluate_risk_thresholds(self, current_roi: float, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate risk using technical analysis instead of fixed percentages"""
        try:
            # Get technical analysis for the token
            from technical_pattern_analyzer import technical_pattern_analyzer
            
            # For now, we'll use a basic analysis since we need token_address
            # This will be enhanced when called from the main assessment function
            
            price_change_5m = market_data.get('price_change_5m', 0)
            price_change_1h = market_data.get('price_change_1h', 0)
            price_change_24h = market_data.get('price_change_24h', 0)
            
            # Critical conditions based on rapid price movement patterns
            if (price_change_5m <= -15 or  # 15% drop in 5 minutes = panic selling
                price_change_1h <= -30 or  # 30% drop in 1 hour = death spiral
                (price_change_5m <= -8 and price_change_1h <= -15)):  # Accelerating decline
                return {
                    'action': 'IMMEDIATE_SELL',
                    'urgency': 'CRITICAL',
                    'reason': f'Panic selling detected: {price_change_5m:.1f}% (5m), {price_change_1h:.1f}% (1h)',
                    'current_roi': current_roi,
                    'technical_signal': 'death_spiral'
                }
            
            # Warning conditions based on trend analysis
            elif (price_change_5m <= -8 or  # 8% drop in 5 minutes
                  price_change_1h <= -20 or  # 20% drop in 1 hour
                  (current_roi < -10 and price_change_5m < -3)):  # Declining with momentum
                return {
                    'action': 'SELL_WARNING',
                    'urgency': 'HIGH',
                    'reason': f'Bearish momentum: {price_change_5m:.1f}% (5m), ROI: {current_roi:.1f}%',
                    'current_roi': current_roi,
                    'technical_signal': 'bearish_momentum'
                }
            
            # Profit taking based on momentum exhaustion
            elif (current_roi > 50 and price_change_5m < 2 or  # High gains with slowing momentum
                  current_roi > 100 or  # Extreme gains
                  (current_roi > 25 and price_change_1h < 5)):  # Good gains with weak recent performance
                return {
                    'action': 'CONSIDER_PROFIT_TAKING',
                    'urgency': 'MEDIUM',
                    'reason': f'Momentum exhaustion: {current_roi:.1f}% ROI, {price_change_5m:.1f}% (5m)',
                    'current_roi': current_roi,
                    'technical_signal': 'momentum_exhaustion'
                }
            
            # Normal monitoring with trend awareness
            else:
                trend_signal = 'neutral'
                if price_change_1h > 10 and price_change_5m > 2:
                    trend_signal = 'strong_bullish'
                elif price_change_1h < -5 and price_change_5m < -2:
                    trend_signal = 'weak_bearish'
                
                return {
                    'action': 'MONITOR',
                    'urgency': 'LOW',
                    'reason': f'Normal trend: {current_roi:.1f}% ROI, {trend_signal}',
                    'current_roi': current_roi,
                    'technical_signal': trend_signal
                }
                
        except Exception as e:
            logger.error(f"Error in technical risk evaluation: {e}")
            # Fallback to basic ROI assessment
            if current_roi <= -20:
                return {'action': 'IMMEDIATE_SELL', 'urgency': 'CRITICAL', 'current_roi': current_roi}
            elif current_roi <= -10:
                return {'action': 'SELL_WARNING', 'urgency': 'HIGH', 'current_roi': current_roi}
            elif current_roi >= 50:
                return {'action': 'CONSIDER_PROFIT_TAKING', 'urgency': 'MEDIUM', 'current_roi': current_roi}
            else:
                return {'action': 'MONITOR', 'urgency': 'LOW', 'current_roi': current_roi}
    
    async def _analyze_chart_risk(self, token_address: str) -> Dict[str, Any]:
        """Analyze chart patterns for bearish signals"""
        try:
            from chart_analyzer import ChartAnalyzer
            
            chart_analyzer = ChartAnalyzer()
            try:
                analysis = await chart_analyzer.analyze_token_chart(token_address)
            finally:
                # CRITICAL: Always close the session to prevent resource leaks
                await chart_analyzer.close()
            
            trend_direction = analysis.get('trend_direction', 'neutral')
            trend_score = analysis.get('trend_score', 0)
            
            if trend_direction == 'death_spiral' or trend_score <= -4:
                return {
                    'chart_signal': 'BEARISH_EXIT',
                    'chart_urgency': 'CRITICAL',
                    'chart_reason': f'Death spiral detected (score: {trend_score})'
                }
            elif trend_direction == 'bearish' or trend_score <= -2:
                return {
                    'chart_signal': 'BEARISH_WARNING',
                    'chart_urgency': 'HIGH', 
                    'chart_reason': f'Bearish trend (score: {trend_score})'
                }
            else:
                return {
                    'chart_signal': 'NEUTRAL',
                    'chart_urgency': 'LOW',
                    'chart_reason': f'Chart stable (score: {trend_score})'
                }
                
        except Exception as e:
            logger.error(f"Error analyzing chart risk: {e}")
            return {
                'chart_signal': 'UNKNOWN',
                'chart_urgency': 'MEDIUM',
                'chart_reason': 'Chart analysis unavailable'
            }

# Global instance
ml_risk_manager = MLRiskManager()
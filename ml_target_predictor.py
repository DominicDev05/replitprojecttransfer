"""
ML-Powered Target Predictor

This module uses machine learning to predict realistic market cap targets
based on historical token patterns, social momentum, and market conditions.
"""

import os
import json
import logging
import numpy as np
import pandas as pd
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime, timedelta
import joblib
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_absolute_error, r2_score

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ml_target_predictor")

class MLTargetPredictor:
    """
    ML-powered target prediction system that analyzes historical patterns
    to predict realistic market cap targets for new tokens.
    """
    
    def __init__(self):
        """Initialize the ML target predictor"""
        self.model_min = None
        self.model_max = None
        self.scaler = StandardScaler()
        self.is_trained = False
        
        # File paths
        self.model_dir = "ml_models"
        self.data_file = "historical_token_data.json"
        self.model_min_file = os.path.join(self.model_dir, "target_predictor_min.pkl")
        self.model_max_file = os.path.join(self.model_dir, "target_predictor_max.pkl")
        self.scaler_file = os.path.join(self.model_dir, "target_scaler.pkl")
        
        # Create model directory
        os.makedirs(self.model_dir, exist_ok=True)
        
        # Load existing models if available
        self._load_models()
        
        logger.info("ML Target Predictor initialized")
    
    def _load_models(self):
        """Load existing ML models if available"""
        try:
            if (os.path.exists(self.model_min_file) and 
                os.path.exists(self.model_max_file) and 
                os.path.exists(self.scaler_file)):
                
                self.model_min = joblib.load(self.model_min_file)
                self.model_max = joblib.load(self.model_max_file)
                self.scaler = joblib.load(self.scaler_file)
                self.is_trained = True
                
                logger.info("🤖 Pre-trained ML target models loaded successfully")
            else:
                logger.info("🤖 No pre-trained models found, will train when data is available")
        except Exception as e:
            logger.error(f"Error loading ML models: {e}")
            self.is_trained = False
    
    def collect_token_data(self, token_data: Dict[str, Any], final_performance: Optional[Dict[str, Any]] = None):
        """
        Collect token data for ML training
        
        Args:
            token_data: Initial token data when signal was generated
            final_performance: Final performance data (max market cap reached, etc.)
        """
        try:
            # Prepare data entry
            entry = {
                "timestamp": datetime.now().isoformat(),
                "name": token_data.get("name", ""),
                "symbol": token_data.get("symbol", ""),
                "address": token_data.get("address", ""),
                
                # Initial metrics
                "initial_market_cap": token_data.get("market_cap", 0),
                "age_hours": token_data.get("age_hours", 0),
                "volume_5min": token_data.get("volume_5min", 0),
                "liquidity": token_data.get("liquidity", 0),
                
                # Social metrics
                "social_score": token_data.get("social", {}).get("social_score", 0),
                "mention_count": token_data.get("social", {}).get("mention_count_24h", 0),
                "engagement_24h": token_data.get("social", {}).get("engagement_24h", 0),
                "unique_users": token_data.get("social", {}).get("unique_users", 0),
                "sentiment_score": token_data.get("social", {}).get("sentiment_score", 50),
                
                # Security metrics
                "risk_score": token_data.get("security", {}).get("risk_score", 10),
                
                # Decision metrics
                "confidence_score": token_data.get("confidence_score", 0),
                "decision_score": token_data.get("decision_score", 0),
                
                # Performance data (if available)
                "max_market_cap": final_performance.get("max_market_cap", 0) if final_performance else None,
                "max_multiplier": final_performance.get("max_multiplier", 0) if final_performance else None,
                "time_to_peak": final_performance.get("time_to_peak_hours", 0) if final_performance else None,
                "final_multiplier": final_performance.get("final_multiplier", 0) if final_performance else None,
            }
            
            # Load existing data
            historical_data = []
            if os.path.exists(self.data_file):
                with open(self.data_file, 'r') as f:
                    historical_data = json.load(f)
            
            # Add new entry
            historical_data.append(entry)
            
            # Save updated data
            with open(self.data_file, 'w') as f:
                json.dump(historical_data, f, indent=2)
            
            logger.info(f"📊 Collected data for token: {token_data.get('name', 'Unknown')}")
            
        except Exception as e:
            logger.error(f"Error collecting token data: {e}")
    
    def train_models(self, min_samples: int = 20):
        """
        Train ML models using historical token data
        
        Args:
            min_samples: Minimum number of samples required for training
        """
        try:
            # Load historical data
            if not os.path.exists(self.data_file):
                logger.warning("No historical data available for training")
                return False
            
            with open(self.data_file, 'r') as f:
                historical_data = json.load(f)
            
            # Filter completed data (has performance metrics)
            completed_data = [
                entry for entry in historical_data 
                if entry.get("max_multiplier") is not None and entry.get("max_multiplier") > 0
            ]
            
            if len(completed_data) < min_samples:
                logger.warning(f"Insufficient training data: {len(completed_data)} < {min_samples}")
                return False
            
            # Prepare DataFrame
            df = pd.DataFrame(completed_data)
            
            # Feature engineering
            df['volume_mc_ratio'] = df['volume_5min'] / df['initial_market_cap'].replace(0, 1)
            df['liquidity_mc_ratio'] = df['liquidity'] / df['initial_market_cap'].replace(0, 1)
            df['engagement_per_user'] = df['engagement_24h'] / df['unique_users'].replace(0, 1)
            df['social_momentum'] = df['social_score'] * df['mention_count'] / 100
            
            # Define features
            feature_columns = [
                'initial_market_cap', 'age_hours', 'volume_5min', 'liquidity',
                'social_score', 'mention_count', 'engagement_24h', 'unique_users',
                'sentiment_score', 'risk_score', 'confidence_score', 'decision_score',
                'volume_mc_ratio', 'liquidity_mc_ratio', 'engagement_per_user', 'social_momentum'
            ]
            
            # Prepare features and targets
            X = df[feature_columns].fillna(0)
            y_min = df['max_multiplier'] * 0.6  # Conservative min target
            y_max = df['max_multiplier']  # Actual max reached
            
            # Split data
            X_train, X_test, y_min_train, y_min_test, y_max_train, y_max_test = train_test_split(
                X, y_min, y_max, test_size=0.2, random_state=42
            )
            
            # Scale features
            X_train_scaled = self.scaler.fit_transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)
            
            # Train models
            self.model_min = GradientBoostingRegressor(
                n_estimators=100, max_depth=6, random_state=42
            )
            self.model_max = GradientBoostingRegressor(
                n_estimators=100, max_depth=6, random_state=42
            )
            
            self.model_min.fit(X_train_scaled, y_min_train)
            self.model_max.fit(X_train_scaled, y_max_train)
            
            # Evaluate models
            y_min_pred = self.model_min.predict(X_test_scaled)
            y_max_pred = self.model_max.predict(X_test_scaled)
            
            min_mae = mean_absolute_error(y_min_test, y_min_pred)
            max_mae = mean_absolute_error(y_max_test, y_max_pred)
            min_r2 = r2_score(y_min_test, y_min_pred)
            max_r2 = r2_score(y_max_test, y_max_pred)
            
            logger.info(f"🤖 ML models trained successfully!")
            logger.info(f"📊 Training samples: {len(df)}")
            logger.info(f"🎯 Min target - MAE: {min_mae:.2f}, R²: {min_r2:.3f}")
            logger.info(f"🎯 Max target - MAE: {max_mae:.2f}, R²: {max_r2:.3f}")
            
            # Save models
            joblib.dump(self.model_min, self.model_min_file)
            joblib.dump(self.model_max, self.model_max_file)
            joblib.dump(self.scaler, self.scaler_file)
            
            self.is_trained = True
            return True
            
        except Exception as e:
            logger.error(f"Error training ML models: {e}")
            return False
    
    def predict_targets(self, token_data: Dict[str, Any]) -> Tuple[float, float, float]:
        """
        Predict market cap targets using ML models
        
        Args:
            token_data: Token data dictionary
            
        Returns:
            Tuple of (min_multiplier, max_multiplier, confidence)
        """
        try:
            if not self.is_trained:
                # Fallback to simple logic if models not trained
                return self._fallback_targets(token_data)
            
            # Prepare features
            features = self._extract_features(token_data)
            features_scaled = self.scaler.transform([features])
            
            # Make predictions
            min_pred = max(1.5, self.model_min.predict(features_scaled)[0])
            max_pred = max(min_pred * 1.5, self.model_max.predict(features_scaled)[0])
            
            # Calculate confidence based on model agreement and data quality
            confidence = self._calculate_prediction_confidence(token_data, min_pred, max_pred)
            
            # Apply market context adjustments
            min_pred, max_pred = self._apply_market_context(min_pred, max_pred, token_data)
            
            logger.info(f"🤖 ML Prediction for {token_data.get('name', 'Unknown')}:")
            logger.info(f"  Min Target: {min_pred:.1f}x")
            logger.info(f"  Max Target: {max_pred:.1f}x")
            logger.info(f"  Confidence: {confidence:.1f}%")
            
            return min_pred, max_pred, confidence
            
        except Exception as e:
            logger.error(f"Error predicting targets: {e}")
            return self._fallback_targets(token_data)
    
    def _extract_features(self, token_data: Dict[str, Any]) -> List[float]:
        """Extract features for ML prediction"""
        social_data = token_data.get("social", {})
        security_data = token_data.get("security", {})
        
        market_cap = token_data.get("market_cap", 0)
        volume_5min = token_data.get("volume_5min", 0)
        liquidity = token_data.get("liquidity", 0)
        unique_users = social_data.get("unique_users", 1)
        engagement = social_data.get("engagement_24h", 0)
        
        features = [
            market_cap,
            token_data.get("age_hours", 0),
            volume_5min,
            liquidity,
            social_data.get("social_score", 0),
            social_data.get("mention_count_24h", 0),
            engagement,
            unique_users,
            social_data.get("sentiment_score", 50),
            security_data.get("risk_score", 10),
            token_data.get("confidence_score", 0),
            token_data.get("decision_score", 0),
            volume_5min / max(market_cap, 1),  # volume_mc_ratio
            liquidity / max(market_cap, 1),    # liquidity_mc_ratio
            engagement / max(unique_users, 1), # engagement_per_user
            social_data.get("social_score", 0) * social_data.get("mention_count_24h", 0) / 100  # social_momentum
        ]
        
        return features
    
    def _calculate_prediction_confidence(self, token_data: Dict[str, Any], min_pred: float, max_pred: float) -> float:
        """Calculate prediction confidence based on data quality and model agreement"""
        confidence = 70.0  # Base confidence
        
        # Adjust based on social score
        social_score = token_data.get("social", {}).get("social_score", 0)
        if social_score >= 80:
            confidence += 15
        elif social_score >= 65:
            confidence += 10
        elif social_score < 50:
            confidence -= 20
        
        # Adjust based on security score
        risk_score = token_data.get("security", {}).get("risk_score", 10)
        if risk_score <= 3:
            confidence += 10
        elif risk_score >= 7:
            confidence -= 15
        
        # Adjust based on prediction reasonableness
        if max_pred / min_pred > 10:  # Very wide range
            confidence -= 10
        elif max_pred / min_pred < 3:  # Very narrow range
            confidence += 5
        
        return max(50, min(95, confidence))
    
    def _apply_market_context(self, min_pred: float, max_pred: float, token_data: Dict[str, Any]) -> Tuple[float, float]:
        """Apply market context adjustments to predictions"""
        market_cap = token_data.get("market_cap", 0)
        
        # Adjust based on market cap range
        if market_cap < 50000:  # Very small cap - higher potential
            min_pred *= 1.2
            max_pred *= 1.3
        elif market_cap > 1000000:  # Large cap - lower potential
            min_pred *= 0.8
            max_pred *= 0.9
        
        # Cap extreme predictions
        min_pred = max(1.5, min(min_pred, 15))
        max_pred = max(min_pred * 1.5, min(max_pred, 50))
        
        return min_pred, max_pred
    
    def _fallback_targets(self, token_data: Dict[str, Any]) -> Tuple[float, float, float]:
        """Fallback target calculation when ML models are not available"""
        confidence = token_data.get("confidence_score", 70)
        social_score = token_data.get("social", {}).get("social_score", 0)
        
        # Enhanced fallback logic considering social momentum
        if confidence >= 85 and social_score >= 80:
            return 8.0, 20.0, 85.0
        elif confidence >= 80 and social_score >= 70:
            return 6.0, 15.0, 80.0
        elif confidence >= 75 and social_score >= 60:
            return 4.5, 11.0, 75.0
        elif confidence >= 70:
            return 3.5, 8.0, 70.0
        else:
            return 2.5, 5.0, 65.0


# Test function
async def test_ml_predictor():
    """Test the ML target predictor"""
    predictor = MLTargetPredictor()
    
    # Test token data
    test_token = {
        "name": "Test Token",
        "symbol": "TEST",
        "market_cap": 150000,
        "age_hours": 2.5,
        "volume_5min": 25000,
        "liquidity": 80000,
        "confidence_score": 78,
        "social": {
            "social_score": 75,
            "mention_count_24h": 18,
            "engagement_24h": 12000,
            "unique_users": 12,
            "sentiment_score": 65
        },
        "security": {
            "risk_score": 3.0
        }
    }
    
    # Get predictions
    min_target, max_target, confidence = predictor.predict_targets(test_token)
    
    print(f"\n🤖 ML Target Prediction Test:")
    print(f"📊 Token: {test_token['name']} (${test_token['market_cap']:,})")
    print(f"🎯 Min Target: {min_target:.1f}x")
    print(f"🎯 Max Target: {max_target:.1f}x")
    print(f"🔮 Confidence: {confidence:.1f}%")
    
    return predictor


if __name__ == "__main__":
    import asyncio
    asyncio.run(test_ml_predictor())
import logging
import pickle
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from datetime import datetime
import os

from config import MODEL_SAVE_PATH
from app import db, Token, SignalHistory

logger = logging.getLogger(__name__)

# Define model variables
target_model = None
confidence_model = None
risk_model = None
scaler = None

def load_models():
    """Load ML models if they exist"""
    global target_model, confidence_model, risk_model, scaler
    
    try:
        if os.path.exists(MODEL_SAVE_PATH):
            with open(MODEL_SAVE_PATH, 'rb') as f:
                models = pickle.load(f)
                target_model = models.get('target_model')
                confidence_model = models.get('confidence_model')
                risk_model = models.get('risk_model')
                scaler = models.get('scaler')
                logger.info("ML models loaded successfully")
        else:
            logger.info("No ML models found, will train on new data")
    except Exception as e:
        logger.error(f"Error loading ML models: {e}", exc_info=True)

def save_models():
    """Save ML models to disk"""
    try:
        models = {
            'target_model': target_model,
            'confidence_model': confidence_model,
            'risk_model': risk_model,
            'scaler': scaler
        }
        with open(MODEL_SAVE_PATH, 'wb') as f:
            pickle.dump(models, f)
        logger.info("ML models saved successfully")
    except Exception as e:
        logger.error(f"Error saving ML models: {e}", exc_info=True)

def prepare_training_data():
    """Prepare training data from database"""
    try:
        # Get all tokens with complete lifecycle (bought and sold)
        sold_tokens = Token.query.filter_by(status="sell").all()
        
        if not sold_tokens:
            logger.warning("No sold tokens found for training")
            return None
        
        # Prepare feature and target arrays
        features = []
        target_mc_ratio = []  # Target market cap ratio (achieved MC / initial MC)
        target_confidence = []  # Confidence score correctness (1 if hit min target, 0 otherwise)
        target_risk = []  # Risk level (1-5)
        
        for token in sold_tokens:
            # Get buy signal
            buy_signal = SignalHistory.query.filter_by(token_id=token.id, signal_type="buy").first()
            
            # Get sell signal
            sell_signal = SignalHistory.query.filter_by(token_id=token.id, signal_type="sell").first()
            
            if not buy_signal or not sell_signal:
                continue
            
            # Calculate performance
            initial_mc = buy_signal.market_cap
            final_mc = sell_signal.market_cap
            performance = sell_signal.performance or 0
            
            # Feature vector
            feature_vector = [
                initial_mc,  # Initial market cap
                token.is_pump_fun,  # Is pump.fun token
                token.is_dex_screener_paid,  # Is DexScreener paid
                token.vol_5min or 0,  # 5min volume
                buy_signal.social_score or 0,  # Initial social score
                buy_signal.confidence_score or 0,  # Initial confidence score
                (datetime.now() - token.created_at).total_seconds() / 3600 if token.created_at else 0  # Token age in hours
            ]
            
            features.append(feature_vector)
            
            # Target market cap ratio (achieved MC / initial MC)
            mc_ratio = final_mc / initial_mc if initial_mc > 0 else 1.0
            target_mc_ratio.append(mc_ratio)
            
            # Confidence score correctness (1 if hit min target, 0 otherwise)
            # Min target is 5x
            hit_target = mc_ratio >= 5.0
            target_confidence.append(1 if hit_target else 0)
            
            # Risk level (1-5)
            # Higher risk if low MC, high volatility, low social score
            risk_level = 1
            if initial_mc < 50000:  # Low MC
                risk_level += 1
            if performance < 0:  # Negative performance
                risk_level += 1
            if buy_signal.social_score < 30:  # Low social score
                risk_level += 1
            if not token.is_pump_fun:  # Not a pump.fun token
                risk_level += 1
            
            target_risk.append(min(5, risk_level))
        
        if not features:
            logger.warning("No valid feature vectors found for training")
            return None
        
        # Convert to numpy arrays
        X = np.array(features)
        y_mc_ratio = np.array(target_mc_ratio)
        y_confidence = np.array(target_confidence)
        y_risk = np.array(target_risk)
        
        return {
            'X': X,
            'y_mc_ratio': y_mc_ratio,
            'y_confidence': y_confidence,
            'y_risk': y_risk
        }
    
    except Exception as e:
        logger.error(f"Error preparing training data: {e}", exc_info=True)
        return None

def train_model(token_id=None):
    """
    Train ML models on historical data with enhanced techniques
    
    Parameters:
    - token_id: Optional specific token ID to include in training
    """
    global target_model, confidence_model, risk_model, scaler
    
    try:
        # Load existing models if available
        load_models()
        
        # Prepare training data
        data = prepare_training_data()
        if not data:
            logger.warning("No training data available, using simulated data")
            # Generate simulated data based on performance metrics from analysis
            from token_analyzer import TokenAnalyzer
            analyzer = TokenAnalyzer()
            synthetic_data = analyzer.generate_simulated_data(num_tokens=200)
            if synthetic_data:
                data = synthetic_data
            else:
                logger.warning("Failed to generate simulated data")
                return
        
        X = data['X']
        y_mc_ratio = data['y_mc_ratio']
        y_confidence = data['y_confidence']
        y_risk = data['y_risk']
        
        # Create scaler if not exists
        if scaler is None:
            scaler = StandardScaler()
            X_scaled = scaler.fit_transform(X)
        else:
            X_scaled = scaler.transform(X)
        
        # Create enhanced models with optimized hyperparameters
        if target_model is None:
            target_model = RandomForestRegressor(
                n_estimators=200,  # More trees
                max_depth=15,      # Allow deeper trees
                min_samples_split=5,
                random_state=42
            )
        
        if confidence_model is None:
            confidence_model = RandomForestClassifier(
                n_estimators=200,
                max_depth=10,
                class_weight='balanced',  # Handle imbalanced classes
                random_state=42
            )
        
        if risk_model is None:
            risk_model = RandomForestClassifier(
                n_estimators=200,
                max_depth=8,
                class_weight='balanced',
                random_state=42
            )
        
        # Train models with cross-validation
        from sklearn.model_selection import cross_val_score
        
        if len(X) >= 10:  # Sufficient data for training
            # Train target model
            target_model.fit(X_scaled, y_mc_ratio)
            if len(X) >= 20:  # Only do CV with enough data
                target_scores = cross_val_score(target_model, X_scaled, y_mc_ratio, cv=5)
                logger.info(f"Target model CV score: {target_scores.mean():.4f}")
            
            # Train confidence model
            confidence_model.fit(X_scaled, y_confidence)
            if len(X) >= 20:
                conf_scores = cross_val_score(confidence_model, X_scaled, y_confidence, cv=5)
                logger.info(f"Confidence model CV score: {conf_scores.mean():.4f}")
            
            # Train risk model
            risk_model.fit(X_scaled, y_risk)
            if len(X) >= 20:
                risk_scores = cross_val_score(risk_model, X_scaled, y_risk, cv=5)
                logger.info(f"Risk model CV score: {risk_scores.mean():.4f}")
            
            # Calculate feature importances
            feature_names = [
                'initial_mc', 'is_pump_fun', 'is_dex_screener_paid', 
                'vol_5min', 'social_score', 'confidence_score', 'token_age'
            ]
            
            importances = target_model.feature_importances_
            indices = np.argsort(importances)[::-1]
            
            logger.info("Feature ranking for target prediction:")
            for i in range(len(feature_names)):
                if i < len(indices):
                    f_idx = indices[i]
                    if f_idx < len(feature_names):
                        logger.info(f"{i+1}. {feature_names[f_idx]} ({importances[f_idx]:.4f})")
            
            # Save trained models
            save_models()
            logger.info("Enhanced ML models trained successfully")
        else:
            logger.warning(f"Not enough training data: {len(X)} samples. Need at least 10.")
        
    except Exception as e:
        logger.error(f"Error training enhanced ML models: {e}", exc_info=True)

def predict_performance(token_info, safety_check, social_check):
    """
    Predict token performance using ML models with insights from our analysis
    
    Parameters:
    - token_info: Token information dictionary
    - safety_check: Safety check results
    - social_check: Social check results
    
    Returns:
    - dict: Prediction results
    """
    global target_model, confidence_model, risk_model, scaler
    
    try:
        # Load models if not loaded
        if target_model is None or confidence_model is None or risk_model is None:
            load_models()
        
        # Prepare feature vector
        market_cap = token_info.get('market_cap', 0)
        is_pump_fun = token_info.get('is_pump_fun', False)
        is_dex_screener_paid = token_info.get('is_dex_screener_paid', False)
        vol_5min = token_info.get('vol_5min', 0)
        social_score = social_check.get('social_score', 0)
        
        # Calculate volume ratio (was a strong predictor in our analysis)
        vol_ratio = vol_5min / market_cap if market_cap > 0 else 0
        
        # If we have created_at, calculate token age in hours
        created_at = token_info.get('created_at')
        if created_at:
            token_age_hours = (datetime.now() - created_at).total_seconds() / 3600
        else:
            token_age_hours = 0
        
        # Feature vector - ordered by importance from our analysis
        X = np.array([[
            social_score,  # Most important feature
            0,  # Placeholder for risk level (will calculate below)
            vol_ratio,  # Volume to market cap ratio
            market_cap,
            1 if is_dex_screener_paid else 0,
            1 if is_pump_fun else 0,
            token_age_hours
        ]])
        
        # Calculate risk level based on our analysis findings
        # Note: Lower risk level = higher success rate
        base_risk = 3  # Start with medium risk
        
        # Social score heavily impacts risk (our #1 feature)
        if social_score >= 80:
            base_risk -= 2  # Very low risk
        elif social_score >= 60:
            base_risk -= 1  # Low risk
        elif social_score < 30:
            base_risk += 1  # Higher risk
            
        # Volume ratio impacts risk (#3 feature)
        if vol_ratio >= 0.1:  # >10% of MC
            base_risk -= 1  # Lower risk
        elif vol_ratio < 0.03:  # <3% of MC
            base_risk += 1  # Higher risk
            
        # Market cap impacts risk
        if market_cap >= 1000000:  # >$1M
            base_risk -= 1  # Lower risk
        elif market_cap < 50000:  # <$50K
            base_risk += 1  # Higher risk
            
        # Verification factors
        if is_pump_fun and is_dex_screener_paid:
            base_risk -= 1  # Lower risk if both verified
        elif not is_pump_fun and not is_dex_screener_paid:
            base_risk += 1  # Higher risk if neither verified
            
        # Ensure risk is between 1-5
        risk_level = max(1, min(5, base_risk))
        
        # Update risk level in feature vector
        X[0, 1] = risk_level
        
        # Default predictions
        # Based on our analysis, we expect better performance
        min_target_mc = market_cap * 5  # Default 5x
        max_target_mc = market_cap * 12  # Default 12x
        confidence_score = 70  # Default 70%
        
        # Make predictions if models are available
        if all([target_model, confidence_model, risk_model, scaler]):
            # Scale features
            X_scaled = scaler.transform(X)
            
            # Predict market cap ratio
            mc_ratio = target_model.predict(X_scaled)[0]
            mc_ratio = max(1.0, min(20.0, mc_ratio))  # Limit to 1x-20x
            
            # Calculate target market caps
            min_target_mc = market_cap * max(5.0, mc_ratio * 0.8)  # At least 5x, or 80% of predicted
            max_target_mc = market_cap * max(12.0, mc_ratio * 1.2)  # At least 12x, or 120% of predicted
            
            # Predict confidence score
            confidence_proba = confidence_model.predict_proba(X_scaled)[0]
            confidence_score = confidence_proba[1] * 100  # Probability of hitting target
        else:
            # Enhanced heuristic predictions based on our analysis
            
            # Adjust for key success factors found in analysis
            
            # Base confidence on social score (most important feature)
            if social_score >= 80:
                confidence_score = 85  # High confidence
            elif social_score >= 60:
                confidence_score = 75  # Above average
            elif social_score < 40:
                confidence_score = 50  # Lower confidence
            
            # Adjust for market cap (higher MC = better success rate in our analysis)
            if market_cap >= 1000000:
                confidence_score += 10
                min_target_mc = market_cap * 3  # Lower targets for bigger caps
                max_target_mc = market_cap * 8
            elif market_cap < 50000:
                confidence_score -= 10
                min_target_mc = market_cap * 7  # Higher targets for small caps
                max_target_mc = market_cap * 15
                
            # Adjust for volume ratio (high ratio = better success rate)
            if vol_ratio >= 0.1:  # >10% of MC
                confidence_score += 10
            elif vol_ratio < 0.05:  # <5% of MC
                confidence_score -= 10
                
            # Adjust for verification
            if is_pump_fun and is_dex_screener_paid:
                confidence_score += 10
            elif not is_pump_fun and not is_dex_screener_paid:
                confidence_score -= 15
                
            # Limit confidence to 0-100
            confidence_score = max(0, min(100, confidence_score))
        
        # Adjust predictions based on risk level
        # Lower risk = higher targets and confidence
        if risk_level <= 2:
            confidence_score = min(100, confidence_score * 1.2)  # 20% more confidence
            max_target_mc = max_target_mc * 1.3  # 30% higher max target
        elif risk_level >= 4:
            confidence_score = confidence_score * 0.8  # 20% less confidence
            max_target_mc = max_target_mc * 0.7  # 30% lower max target
        
        return {
            'min_target_mc': min_target_mc,
            'max_target_mc': max_target_mc,
            'confidence': confidence_score,
            'risk_level': risk_level,
            'social_impact': social_score / 100.0,  # Normalized social impact
            'vol_impact': min(1.0, vol_ratio * 10)  # Normalized volume impact (0-1)
        }
        
    except Exception as e:
        logger.error(f"Error predicting performance: {e}", exc_info=True)
        
        # Return default predictions on error
        return {
            'min_target_mc': token_info.get('market_cap', 0) * 5,
            'max_target_mc': token_info.get('market_cap', 0) * 12,
            'confidence': 50,
            'risk_level': 3
        }

#!/usr/bin/env python3
"""
Intelligent Decision Making System for CoinCatcher

This module combines weighted scoring with machine learning pattern recognition
to make smart buy/skip decisions on tokens that have passed security and social verification.

Features:
- Weighted scoring formula optimized for meme token discovery
- Machine learning pattern recognition for improved accuracy
- Self-improving system that learns from signal outcomes
- Dual validation: scoring + ML must agree for strongest signals
"""

import os
import json
import time
import math
import logging
import pandas as pd
import numpy as np
from typing import Dict, List, Any, Tuple, Optional
from datetime import datetime
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, classification_report
import joblib

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("decision_maker")

class IntelligentDecisionMaker:
    """
    Intelligent decision making system that combines weighted scoring
    with machine learning pattern recognition.
    """
    
    def __init__(self):
        """Initialize the intelligent decision maker"""
        
        # Import meta trend matcher for narrative analysis
        try:
            from meta_matcher import meta_matcher
            self.meta_matcher = meta_matcher
        except ImportError:
            self.meta_matcher = None
            logger.warning("Meta trend matcher not available")
        
        # SOCIAL-FOCUSED CONVICTION SCORING (June 2, 2025 - Social Traction Priority)
        self.conviction_weights = {
            "market_fit": 0.25,        # Volume/Market Cap ratio
            "security_trust": 0.10,    # Risk score and safety (reduced)
            "social_buzz": 0.40,       # Quality social engagement (increased)
            "narrative_meta": 0.05,    # Trending narrative alignment (reduced)
            "liquidity_locks": 0.20    # Liquidity and dev lock security
        }
        
        # Dual mode thresholds - Optimized for actual token performance
        self.sniper_conviction_score = 60  # Sniper mode: ≥60% conviction (reduced from 70)
        self.early_entry_conviction_score = 45  # Early entry mode: ≥45% conviction (reduced from 55)
        self.min_token_age_minutes = 20  # 20 minutes minimum runtime
        self.early_entry_volume_threshold = 30000  # $30K 5min volume for early entry exception
        self.early_entry_risk_threshold = 5.0  # Max risk score for early entry
        
        # REMOVED: Daily signal limits - now purely conviction-based
        
        # Legacy weights for backward compatibility
        self.weights = {
            "social_score": 0.30,
            "security_score": 0.25,
            "sentiment_score": 0.15,
            "liquidity_score": 0.10,
            "age_score": 0.10,
            "market_score": 0.05,
            "volume_score": 0.05
        }
        
        # Decision thresholds - DYNAMIC based on signal volume
        self.base_buy_threshold = 70.0      # Base threshold
        self.low_volume_threshold = 65.0    # Relaxed threshold when signal volume is low
        self.strong_buy_threshold = 85.0    # Strong buy threshold
        self.buy_threshold = self.base_buy_threshold  # Will be adjusted dynamically
        
        # Machine learning components
        self.ml_model = None
        self.scaler = StandardScaler()
        
    def calculate_composite_conviction(self, token_data: Dict[str, Any]) -> Tuple[int, str]:
        """
        Calculate composite conviction score (0-100) for sniper mode.
        
        Returns:
            Tuple of (conviction_score, bullish_analysis)
        """
        scores = {}
        
        # 1. Market Fit Score (25%) - Volume/Market Cap ratio
        market_cap = token_data.get('market_cap', 0)
        volume_24h = token_data.get('volume_24h', 0)
        if market_cap > 0:
            vol_mc_ratio = volume_24h / market_cap
            if vol_mc_ratio >= 0.3:
                scores['market_fit'] = 20
            elif vol_mc_ratio >= 0.2:
                scores['market_fit'] = 15
            elif vol_mc_ratio >= 0.1:
                scores['market_fit'] = 10
            else:
                scores['market_fit'] = 5
        else:
            scores['market_fit'] = 0
            
        # 2. Security Trust Score (10%) - Risk assessment (reduced weight)
        risk_score = token_data.get('risk_score', 10)
        if risk_score <= 2.0:
            scores['security_trust'] = 10
        elif risk_score <= 3.0:
            scores['security_trust'] = 8
        elif risk_score <= 4.0:
            scores['security_trust'] = 5
        else:
            scores['security_trust'] = 2
            
        # 3. Social Buzz Quality Score (40%) - Enhanced social traction focus
        social_data = token_data.get('social', {})
        
        # Ensure we have a dictionary structure
        if not isinstance(social_data, dict):
            social_data = {}
        
        # Extract social metrics from the standardized structure
        # First try the main level, then try details
        details = social_data.get('details', {})
        
        tweets = social_data.get('tweet_count', 0)
        if tweets == 0:
            tweets = details.get('mention_count_24h', 0)
            
        users = social_data.get('unique_users', 0)
        if users == 0:
            users = details.get('unique_users', 0)
            
        # For engagement, calculate from total engagement and tweets
        engagement = social_data.get('avg_engagement', 0)
        if engagement == 0 and isinstance(details, dict):
            total_engagement = details.get('engagement_24h', 0)
            if total_engagement > 0 and tweets > 0:
                engagement = total_engagement / tweets
        
        # Enhanced social scoring breakdown (40 max points)
        # Use the actual social verification score as primary input
        verification_score = token_data.get('social_verification_score', 0)
        
        # Debug logging for social score calculation
        logger.info(f"DEBUG: Social verification score from token_data: {verification_score}")
        logger.info(f"DEBUG: Available keys in token_data: {list(token_data.keys())}")
        
        if verification_score >= 85:
            social_score = 40  # Maximum points for excellent social
        elif verification_score >= 75:
            social_score = 35
        elif verification_score >= 65:
            social_score = 30
        elif verification_score >= 55:
            social_score = 25
        elif verification_score >= 45:
            social_score = 20
        else:
            # Fallback to manual calculation if no verification score
            social_score = 0
            
            # Tweet Count (15 pts max)
            if tweets >= 50:
                social_score += 15
            elif tweets >= 25:
                social_score += 10
            elif tweets >= 10:
                social_score += 5
            
            # Unique Users (10 pts max)
            if users >= 20:
                social_score += 10
            elif users >= 10:
                social_score += 7
            elif users >= 5:
                social_score += 4
            
            # Avg Engagement (15 pts max)
            if engagement >= 2000:
                social_score += 15
            elif engagement >= 800:
                social_score += 10
            elif engagement >= 300:
                social_score += 5
        
        scores['social_buzz'] = social_score
            
        # 4. Narrative Meta Fit Score (5%) - Reduced weight, using Meta Trend Matcher
        meta_score = 0
        if self.meta_matcher:
            # Use meta trend matcher for narrative analysis
            narrative_analysis = self.meta_matcher.analyze_narrative_fit(token_data)
            # Scale down the boost to match new 5-point max
            raw_boost = narrative_analysis.get('narrative_boost', 0)
            meta_score = min(5, raw_boost // 4)  # Scale 20 -> 5 max
        else:
            # Fallback: Basic keyword matching (reduced to 5 max)
            token_name = token_data.get('name', '').lower()
            token_symbol = token_data.get('symbol', '').lower()
            trending_keywords = ['trump', 'ai', 'pepe', 'maga', 'elon', 'biden', 'cat', 'dog']
            for keyword in trending_keywords:
                if keyword in token_name or keyword in token_symbol:
                    meta_score = 5  # Reduced from 15 to 5
                    break
        scores['narrative_meta'] = meta_score
        
        # 5. Liquidity/Dev Locks Score (20%)
        liquidity_data = token_data.get('liquidity_lock', {})
        if not isinstance(liquidity_data, dict):
            liquidity_data = {}
        locked_percent = liquidity_data.get('locked_percentage', 0)
        dev_holdings = liquidity_data.get('dev_holdings', 100)
        
        if locked_percent >= 60 and dev_holdings <= 12:
            scores['liquidity_locks'] = 20
        elif locked_percent >= 40 and dev_holdings <= 15:
            scores['liquidity_locks'] = 15
        elif locked_percent >= 20:
            scores['liquidity_locks'] = 10
        else:
            scores['liquidity_locks'] = 5
            
        # Calculate final conviction score
        conviction_score = sum(scores.values())
        
        # Generate bullish analysis based on conviction
        if conviction_score >= 90:
            analysis = "🔒 Extremely tight liquidity, trending on Twitter, and fits current narrative perfectly."
        elif conviction_score >= 85:
            analysis = "📈 Great early volume and security. Looks like a high-confidence play."
        elif conviction_score >= 80:
            analysis = "⚡ Solid fundamentals with good social momentum building."
        else:
            analysis = "❌ Below conviction threshold for sniper mode."
            
        return conviction_score, analysis
        
    def check_sniper_mode_requirements(self, token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check if token meets sniper mode requirements with early breakout exception.
        
        Returns:
            Tuple of (passes_requirements, reason)
        """
        # Get token metrics
        token_age_hours = token_data.get('age_hours', 0)
        token_age_minutes = token_age_hours * 60
        volume_5m = token_data.get('volume_5m', 0)
        risk_score = token_data.get('risk_score', 10)
        
        # EARLY BREAKOUT EXCEPTION: Allow early entry for high-volume, low-risk tokens
        if token_age_minutes < self.min_token_age_minutes:
            if volume_5m >= self.early_entry_volume_threshold and risk_score <= self.early_entry_risk_threshold:
                return True, f"Early breakout exception: ${volume_5m:,.0f} 5min volume, {risk_score:.1f} risk"
            else:
                return False, f"Token too young ({token_age_minutes:.0f}min) without breakout conditions"
        
        # REMOVED: Daily signal limits - now purely conviction-based
        
        # Basic social momentum check (flexible with 2-out-of-3 system)
        social_data = token_data.get('social', {})
        
        # Allow tokens that passed social verification
        if social_data.get('verification_status') == 'PASS':
            return True, "Social verification passed"
        
        # Fallback: Check basic social momentum
        # Try multiple data locations for tweet count
        tweets = social_data.get('mention_count_24h', 0)
        if tweets == 0:
            tweets = social_data.get('tweet_count', 0)
        if tweets == 0:
            details = social_data.get('details', {})
            tweets = details.get('mention_count_24h', 0)
            
        if tweets < 15:  # Relaxed from 20
            return False, f"Insufficient social momentum for sniper mode (tweets: {tweets})"
            
        return True, "Sniper mode requirements met"
        
    def make_dual_mode_decision(self, token_data: Dict[str, Any]) -> Tuple[str, str, float, str]:
        """
        Make dual-mode decision: sniper or early entry based on conviction and filters
        
        Returns:
            Tuple of (decision, signal_type, conviction_score, detailed_analysis)
        """
        # Calculate composite conviction score
        conviction_score, bullish_analysis = self.calculate_composite_conviction(token_data)
        
        # Check basic sniper mode requirements first
        passes_sniper, sniper_reason = self.check_sniper_mode_requirements(token_data)
        
        if not passes_sniper:
            return "SKIP", "none", conviction_score, f"Failed basic requirements: {sniper_reason}"
        
        # Route to appropriate signal type based on conviction and filters
        if conviction_score >= self.sniper_conviction_score:
            # SNIPER MODE: Ultra-high conviction
            detailed_analysis = f"🎯 SNIPER MODE SIGNAL\n"
            detailed_analysis += f"Conviction: {conviction_score}/100\n"
            detailed_analysis += f"{bullish_analysis}"
            return "BUY", "sniper", conviction_score, detailed_analysis
            
        elif conviction_score >= self.early_entry_conviction_score:
            # Check EARLY ENTRY MODE filters
            passes_early_entry, early_reason = self.check_early_entry_requirements(token_data)
            
            if passes_early_entry:
                detailed_analysis = f"⚡ EARLY ENTRY SIGNAL\n"
                detailed_analysis += f"Conviction: {conviction_score}/100\n"
                detailed_analysis += f"Safety: {early_reason}\n"
                detailed_analysis += f"{bullish_analysis}"
                return "BUY", "early_entry", conviction_score, detailed_analysis
            else:
                return "SKIP", "none", conviction_score, f"Early entry filters failed: {early_reason}"
        else:
            # Below both thresholds
            return "SKIP", "none", conviction_score, f"Conviction too low: {conviction_score}/100 (need ≥55 for early entry, ≥70 for sniper)"

    def check_early_entry_requirements(self, token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check if token meets early entry mode requirements
        
        Args:
            token_data: Token data dictionary
            
        Returns:
            Tuple of (passes, reason)
        """
        try:
            # Extract data
            market_cap = token_data.get('market_cap', 0)
            # Use security verification risk score, not composite
            security_data = token_data.get('security', {})
            risk_score = security_data.get('risk_score', 10)
            volume_5min = token_data.get('volume_5min', 0)
            
            # Liquidity lock data
            liquidity_data = token_data.get('liquidity_lock', {})
            lock_percent = liquidity_data.get('locked_percentage', 0)
            
            # Social data
            social_data = token_data.get('social', {})
            engagement = social_data.get('details', {}).get('engagement_24h', 0)
            
            # Early entry safety filters
            checks = []
            
            # 1. Liquidity lock requirement (≥50%)
            if lock_percent >= 50:
                checks.append("✅ Lock ≥50%")
            else:
                return False, f"Insufficient lock: {lock_percent}% (need ≥50%)"
            
            # 2. Risk score requirement (≤5.0)
            if risk_score <= 5.0:
                checks.append("✅ Low risk")
            else:
                return False, f"Risk too high: {risk_score}/10 (need ≤5.0)"
            
            # 3. Market cap requirement (≤75K)
            if market_cap <= 75000:
                checks.append("✅ Small cap")
            else:
                return False, f"Market cap too high: ${market_cap:,} (need ≤$75K)"
            
            # 4. Volume OR engagement requirement
            volume_ok = volume_5min >= 30000
            engagement_ok = engagement >= 2000
            
            if volume_ok or engagement_ok:
                if volume_ok:
                    checks.append("✅ Strong volume")
                if engagement_ok:
                    checks.append("✅ Strong engagement")
            else:
                return False, f"Insufficient activity: vol ${volume_5min:,}, eng {engagement:,}"
            
            reason = " | ".join(checks)
            return True, reason
            
        except Exception as e:
            logger.error(f"Error checking early entry requirements: {e}")
            return False, f"Error in early entry check: {e}"

    def make_sniper_decision(self, token_data: Dict[str, Any]) -> Tuple[str, float, str]:
        """
        Legacy method for backward compatibility - routes to dual mode
        
        Returns:
            Tuple of (decision, conviction_score, detailed_analysis)
        """
        decision, signal_type, conviction_score, analysis = self.make_dual_mode_decision(token_data)
        return decision, conviction_score, analysis
        self.model_file = "data/decision_model.pkl"
        self.scaler_file = "data/decision_scaler.pkl"
        
        # Ensure data directory exists
        os.makedirs("data", exist_ok=True)
        
        # Load existing ML model if available
        self._load_ml_model()
        
        logger.info("🧠 Intelligent Decision Maker initialized")
        logger.info(f"📊 Scoring weights: {self.weights}")
        logger.info(f"🎯 Buy threshold: {self.buy_threshold}")
        logger.info(f"🤖 ML enabled: {self.ml_enabled}")
    
    def normalize(self, value: float, min_val: float = 0, max_val: float = 100, 
                  log_scale: bool = False) -> float:
        """
        Normalize a value to 0-100 scale.
        
        Args:
            value: Value to normalize
            min_val: Minimum expected value
            max_val: Maximum expected value
            log_scale: Whether to use logarithmic scaling
            
        Returns:
            Normalized value (0-100)
        """
        if value is None or value < 0:
            return 0
        
        if log_scale and value > 0:
            # Logarithmic scaling for skewed data (volume, market cap)
            value = math.log10(value + 1)
            max_val = math.log10(max_val + 1)
            min_val = math.log10(min_val + 1) if min_val > 0 else 0
        
        # Min-max normalization
        if max_val <= min_val:
            return 50  # Default middle value
        
        normalized = ((value - min_val) / (max_val - min_val)) * 100
        return max(0, min(100, normalized))
    
    def _extract_scores(self, token_data: Dict[str, Any]) -> Dict[str, float]:
        """
        Extract and normalize all scoring components from token data.
        
        Args:
            token_data: Complete token information
            
        Returns:
            Dictionary of normalized scores (0-100)
        """
        scores = {}
        
        # Social score (already 0-100 from social verification)
        social_data = token_data.get("social", {})
        scores["social_score"] = social_data.get("social_score", 0)
        
        # Sentiment score (from social verification sentiment analysis)
        scores["sentiment_score"] = social_data.get("sentiment_score", 50)  # Default neutral
        
        # Security score (convert risk 0-10 to security 0-100, inverted)
        security_data = token_data.get("security", {})
        risk_score = security_data.get("risk_score", 10)  # Default highest risk
        scores["security_score"] = max(0, 100 - (risk_score * 10))
        
        # Age score (newer tokens get higher scores)
        age_hours = token_data.get("age_hours", 999)
        if age_hours <= 1:
            scores["age_score"] = 100  # Brand new
        elif age_hours <= 6:
            scores["age_score"] = 90   # Very fresh
        elif age_hours <= 12:
            scores["age_score"] = 80   # Fresh
        elif age_hours <= 24:
            scores["age_score"] = 70   # Recent
        elif age_hours <= 48:
            scores["age_score"] = 50   # Acceptable
        else:
            scores["age_score"] = 20   # Too old
        
        # Holders score (more holders = better distribution)
        holders = token_data.get("holders_count", 0)
        scores["holders_score"] = self.normalize(holders, 0, 10000, log_scale=True)
        
        # Volume score (24h trading volume)
        volume_24h = token_data.get("volume_24h", 0)
        scores["volume_score"] = self.normalize(volume_24h, 0, 1000000, log_scale=True)
        
        # Liquidity score (market liquidity)
        liquidity = token_data.get("liquidity_usd", 0)
        scores["liquidity_score"] = self.normalize(liquidity, 15000, 500000, log_scale=True)
        
        # Market score (market cap appropriateness - favor smaller caps)
        market_cap = token_data.get("market_cap", 0)
        if market_cap <= 25000:
            scores["market_score"] = 100  # Ultra small cap - highest potential
        elif market_cap <= 50000:
            scores["market_score"] = 80   # Small cap - good potential
        elif market_cap <= 75000:
            scores["market_score"] = 60   # Still acceptable
        else:
            scores["market_score"] = 20   # Too large for our strategy
        
        return scores
    
    def calculate_composite_risk_score(self, token_data: Dict[str, Any]) -> float:
        """
        Calculate composite risk score using 4-pillar model
        
        Returns:
            Composite risk score (0-10, lower is safer)
        """
        # Technical Risk (25% weight)
        security_data = token_data.get("security", {})
        technical_risk = security_data.get("risk_score", 8.0)  # Default high risk
        
        # Market Risk (30% weight) 
        market_cap = token_data.get("market_cap", 0)
        liquidity = token_data.get("liquidity_usd", 0)
        
        # Market risk based on liquidity sustainability
        if liquidity >= 50000:
            market_risk = 2.0  # Low risk
        elif liquidity >= 25000:
            market_risk = 4.0  # Medium risk
        elif liquidity >= 15000:
            market_risk = 6.0  # Higher risk
        else:
            market_risk = 9.0  # Very high risk
        
        # Narrative Risk (25% weight)
        token_name = token_data.get("name", "").lower()
        token_symbol = token_data.get("symbol", "").lower()
        
        # Check for high-risk patterns
        risky_patterns = ["gun", "weapon", "kill", "death", "rape", "hate", "nazi", "hacker"]
        controversial_patterns = ["trump", "biden", "politics", "war"]
        generic_patterns = ["coin", "token", "meme", "money", "crypto"]
        
        if any(pattern in token_name or pattern in token_symbol for pattern in risky_patterns):
            narrative_risk = 9.0  # Very high risk - controversial content
        elif any(pattern in token_name or pattern in token_symbol for pattern in controversial_patterns):
            narrative_risk = 6.0  # Medium-high risk - political content
        elif any(pattern in token_name or pattern in token_symbol for pattern in generic_patterns):
            narrative_risk = 5.0  # Medium risk - too generic
        else:
            narrative_risk = 2.0  # Low risk - unique narrative
        
        # Operational Risk (20% weight)
        liquidity_lock_data = token_data.get("liquidity_lock", {})
        dev_holdings = liquidity_lock_data.get("dev_holdings", 100)
        locked_percentage = liquidity_lock_data.get("locked_percentage", 0)
        
        if dev_holdings <= 5 and locked_percentage >= 80:
            operational_risk = 1.0  # Very low risk
        elif dev_holdings <= 15 and locked_percentage >= 60:
            operational_risk = 3.0  # Low risk
        elif dev_holdings <= 25 and locked_percentage >= 40:
            operational_risk = 5.0  # Medium risk
        elif dev_holdings <= 40:
            operational_risk = 7.0  # High risk
        else:
            operational_risk = 9.0  # Very high risk
        
        # Calculate weighted composite risk
        composite_risk = (
            technical_risk * 0.25 +
            market_risk * 0.30 +
            narrative_risk * 0.25 +
            operational_risk * 0.20
        )
        
        return min(10.0, max(0.0, composite_risk))
    
    def calculate_enhanced_confidence_score(self, token_data: Dict[str, Any]) -> float:
        """
        Calculate enhanced confidence score using actual verification data
        
        Returns:
            Confidence score (0-100), rounded to nearest 5%
        """
        confidence_factors = []
        
        # Social score contribution (40% weight)
        social_data = token_data.get("social", {})
        social_score = social_data.get("social_score", 0)
        confidence_factors.append(social_score * 0.40)
        
        # Volume/Market cap ratio (20% weight)
        volume_5min = token_data.get("volume_5min", 0)
        market_cap = token_data.get("market_cap", 1)
        volume_ratio = (volume_5min / market_cap * 100) if market_cap > 0 else 0
        volume_confidence = min(100, volume_ratio * 10)  # Scale appropriately
        confidence_factors.append(volume_confidence * 0.20)
        
        # Liquidity locked percentage (20% weight)
        liquidity_lock_data = token_data.get("liquidity_lock", {})
        locked_percentage = liquidity_lock_data.get("locked_percentage", 0)
        confidence_factors.append(locked_percentage * 0.20)
        
        # Developer holdings (10% weight) - inverted (lower dev holdings = higher confidence)
        dev_holdings = liquidity_lock_data.get("dev_holdings", 100)
        dev_confidence = max(0, 100 - dev_holdings)
        confidence_factors.append(dev_confidence * 0.10)
        
        # Security score (10% weight) - inverted risk score
        security_data = token_data.get("security", {})
        risk_score = security_data.get("risk_score", 10)
        security_confidence = max(0, 100 - (risk_score * 10))
        confidence_factors.append(security_confidence * 0.10)
        
        # Calculate total confidence
        total_confidence = sum(confidence_factors)
        
        # Cap at 100% and round to nearest 5%
        capped_confidence = min(100, max(0, total_confidence))
        rounded_confidence = round(capped_confidence / 5) * 5
        
        return float(rounded_confidence)
    
    def calculate_weighted_score(self, scores: Dict[str, float]) -> float:
        """
        Calculate weighted total score using the scoring formula.
        
        Args:
            scores: Dictionary of normalized scores
            
        Returns:
            Total weighted score (0-100)
        """
        total_score = 0.0
        
        for component, weight in self.weights.items():
            component_score = scores.get(component, 0)
            weighted_contribution = component_score * weight
            total_score += weighted_contribution
            
            logger.debug(f"  {component}: {component_score:.1f} × {weight} = {weighted_contribution:.1f}")
        
        return min(100, max(0, total_score))
    
    def evaluate_token(self, token_data: Dict[str, Any]) -> Tuple[str, float, Dict[str, Any]]:
        """
        Make final decision on token using weighted scoring + optional ML.
        
        Args:
            token_data: Complete token information
            
        Returns:
            Tuple of (decision, score, analysis_details)
        """
        try:
            token_name = token_data.get("name", "Unknown")
            logger.info(f"🧠 Evaluating token: {token_name}")
            
            # Extract and normalize all scores
            scores = self._extract_scores(token_data)
            
            # Calculate weighted score
            weighted_score = self.calculate_weighted_score(scores)
            
            # Adjust buy threshold based on recent signal volume
            self._adjust_buy_threshold()
            
            # Make score-based decision
            if weighted_score >= self.strong_buy_threshold:
                score_decision = "strong_buy"
                signal_type = "STRONG_BUY"
                priority = "HIGH"
            elif weighted_score >= self.buy_threshold:
                score_decision = "buy"
                signal_type = "BUY"
                priority = "MEDIUM"
            else:
                score_decision = "skip"
                signal_type = "SKIP"
                priority = "LOW"
            
            # ML prediction (if available)
            ml_decision = None
            ml_confidence = 0.0
            if self.ml_enabled and self.ml_model:
                try:
                    ml_decision, ml_confidence = self._predict_with_ml(scores)
                except Exception as e:
                    logger.warning(f"ML prediction failed: {e}")
                    ml_decision = None
            
            # Final decision logic
            final_decision = score_decision
            confidence_boost = 0
            
            if ml_decision and ml_decision == score_decision:
                # Both scoring and ML agree - boost confidence
                confidence_boost = 10
                logger.info(f"✅ ML and scoring agree: {score_decision}")
            elif ml_decision and ml_decision != score_decision:
                # Disagreement - be more conservative
                if score_decision == "strong_buy":
                    final_decision = "buy"  # Downgrade
                elif score_decision == "buy" and ml_decision == "skip":
                    final_decision = "skip"  # Be conservative
                logger.info(f"⚠️ ML ({ml_decision}) disagrees with scoring ({score_decision})")
            
            # Adjust final score with confidence boost
            final_score = min(100, weighted_score + confidence_boost)
            
            # Create analysis details
            analysis = {
                "token_name": token_name,
                "weighted_score": weighted_score,
                "final_score": final_score,
                "score_decision": score_decision,
                "ml_decision": ml_decision,
                "ml_confidence": ml_confidence,
                "final_decision": final_decision,
                "signal_type": signal_type,
                "priority": priority,
                "component_scores": scores,
                "timestamp": time.time(),
                "reasoning": self._generate_reasoning(final_decision, final_score, scores)
            }
            
            # Log the decision to CSV for future ML training
            self._log_decision(token_data, analysis)
            
            logger.info(f"📊 {token_name}: {final_decision.upper()} (Score: {final_score:.1f}/100)")
            
            return final_decision, final_score, analysis
            
        except Exception as e:
            logger.error(f"Error evaluating token {token_data.get('name', 'Unknown')}: {e}")
            return "skip", 0.0, {"error": str(e)}
    
    def _predict_with_ml(self, scores: Dict[str, float]) -> Tuple[str, float]:
        """
        Make prediction using ML model.
        
        Args:
            scores: Normalized component scores
            
        Returns:
            Tuple of (prediction, confidence)
        """
        if not self.ml_model or not self.ml_enabled:
            return None, 0.0
        
        # Prepare feature vector
        features = [scores.get(col, 0) for col in self.feature_columns]
        features_scaled = self.scaler.transform([features])
        
        # Make prediction
        prediction_proba = self.ml_model.predict_proba(features_scaled)[0]
        prediction = self.ml_model.predict(features_scaled)[0]
        
        # Convert prediction to decision
        if prediction == 1:
            decision = "buy"
            confidence = prediction_proba[1]
        else:
            decision = "skip" 
            confidence = prediction_proba[0]
        
        return decision, confidence
    
    def _generate_reasoning(self, decision: str, score: float, scores: Dict[str, float]) -> str:
        """
        Generate human-readable reasoning for the decision.
        
        Args:
            decision: Final decision
            score: Final score
            scores: Component scores
            
        Returns:
            Reasoning string
        """
        if decision == "strong_buy":
            return f"Exceptional token with outstanding fundamentals (Score: {score:.1f}). Strong social momentum and solid security profile."
        elif decision == "buy":
            return f"Promising token meeting all criteria (Score: {score:.1f}). Good balance of social activity and security."
        else:
            # Identify weak areas
            weak_areas = []
            if scores.get("social_score", 0) < 50:
                weak_areas.append("limited social activity")
            if scores.get("security_score", 0) < 60:
                weak_areas.append("security concerns")
            if scores.get("sentiment_score", 0) < 40:
                weak_areas.append("negative sentiment")
            
            if weak_areas:
                return f"Token below threshold (Score: {score:.1f}). Issues: {', '.join(weak_areas)}"
            else:
                return f"Token below minimum threshold (Score: {score:.1f})"
    
    def _log_decision(self, token_data: Dict[str, Any], analysis: Dict[str, Any]):
        """
        Log decision to CSV for future ML training.
        
        Args:
            token_data: Original token data
            analysis: Decision analysis results
        """
        try:
            # Prepare log entry
            log_entry = {
                "timestamp": datetime.now().isoformat(),
                "token_name": token_data.get("name", ""),
                "token_symbol": token_data.get("symbol", ""),
                "token_address": token_data.get("address", ""),
                "decision": analysis["final_decision"],
                "score": analysis["final_score"],
                "weighted_score": analysis["weighted_score"],
                **analysis["component_scores"]  # Add all component scores
            }
            
            # Convert to DataFrame and append to CSV
            df = pd.DataFrame([log_entry])
            
            if os.path.exists(self.decisions_log_file):
                df.to_csv(self.decisions_log_file, mode='a', header=False, index=False)
            else:
                df.to_csv(self.decisions_log_file, mode='w', header=True, index=False)
                
        except Exception as e:
            logger.error(f"Error logging decision: {e}")
    
    def train_ml_model(self, min_samples: int = 50) -> bool:
        """
        Train ML model on logged decisions.
        
        Args:
            min_samples: Minimum number of samples needed for training
            
        Returns:
            Success status
        """
        try:
            if not os.path.exists(self.decisions_log_file):
                logger.warning("No decisions log file found for ML training")
                return False
            
            # Load training data
            df = pd.read_csv(self.decisions_log_file)
            
            if len(df) < min_samples:
                logger.warning(f"Not enough samples for ML training: {len(df)} < {min_samples}")
                return False
            
            # Prepare features and targets
            X = df[self.feature_columns].fillna(0)
            y = (df['decision'] == 'buy').astype(int)  # Convert to binary: buy=1, skip=0
            
            # Split data
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=0.2, random_state=42, stratify=y
            )
            
            # Scale features
            X_train_scaled = self.scaler.fit_transform(X_train)
            X_test_scaled = self.scaler.transform(X_test)
            
            # Train model
            self.ml_model = RandomForestClassifier(
                n_estimators=100,
                max_depth=10,
                random_state=42,
                class_weight='balanced'
            )
            
            self.ml_model.fit(X_train_scaled, y_train)
            
            # Evaluate model
            y_pred = self.ml_model.predict(X_test_scaled)
            accuracy = accuracy_score(y_test, y_pred)
            
            logger.info(f"🤖 ML model trained successfully!")
            logger.info(f"📊 Training samples: {len(df)}")
            logger.info(f"🎯 Test accuracy: {accuracy:.3f}")
            
            # Save model and scaler
            joblib.dump(self.ml_model, self.model_file)
            joblib.dump(self.scaler, self.scaler_file)
            
            self.ml_enabled = True
            
            return True
            
        except Exception as e:
            logger.error(f"Error training ML model: {e}")
            return False
    
    def _load_ml_model(self):
        """Load existing ML model if available"""
        try:
            if os.path.exists(self.model_file) and os.path.exists(self.scaler_file):
                self.ml_model = joblib.load(self.model_file)
                self.scaler = joblib.load(self.scaler_file)
                self.ml_enabled = True
                logger.info("🤖 Pre-trained ML model loaded successfully")
            else:
                logger.info("🤖 No pre-trained ML model found")
        except Exception as e:
            logger.warning(f"Error loading ML model: {e}")
            self.ml_enabled = False
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get decision making statistics.
        
        Returns:
            Statistics dictionary
        """
        stats = {
            "ml_enabled": self.ml_enabled,
            "buy_threshold": self.buy_threshold,
            "strong_buy_threshold": self.strong_buy_threshold,
            "weights": self.weights,
            "total_decisions": 0,
            "buy_decisions": 0,
            "skip_decisions": 0
        }
        
        try:
            if os.path.exists(self.decisions_log_file):
                df = pd.read_csv(self.decisions_log_file)
                stats["total_decisions"] = len(df)
                stats["buy_decisions"] = len(df[df['decision'] == 'buy'])
                stats["skip_decisions"] = len(df[df['decision'] == 'skip'])
        except Exception as e:
            logger.error(f"Error getting statistics: {e}")
        
        return stats


# Test function
def test_decision_maker():
    """Test the intelligent decision maker"""
    decision_maker = IntelligentDecisionMaker()
    
    # Test token data
    test_token = {
        "name": "Test Meme Token",
        "symbol": "TEST",
        "address": "TestAddress123456789",
        "market_cap": 500000,
        "liquidity": 15000,
        "age_hours": 6,
        "holders_count": 250,
        "volume_24h": 50000,
        "security": {"risk_score": 2.0},  # Good security
        "social": {
            "social_score": 75,  # Good social score
            "sentiment_score": 80,  # Positive sentiment
            "engagement_score": 70
        }
    }
    
    # Make decision
    decision, score, analysis = decision_maker.evaluate_token(test_token)
    
    print(f"\n🧠 Decision Maker Test Results:")
    print(f"📊 Decision: {decision.upper()}")
    print(f"📈 Score: {score:.1f}/100")
    print(f"💡 Reasoning: {analysis['reasoning']}")
    print(f"🔧 Component Scores: {analysis['component_scores']}")
    
    return decision_maker


if __name__ == "__main__":
    test_decision_maker()
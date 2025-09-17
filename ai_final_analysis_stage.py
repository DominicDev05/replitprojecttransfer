#!/usr/bin/env python3
"""
AI Final Analysis Stage

This is the final filtering stage that analyzes tokens using:
1. Technical chart analysis with support/resistance detection
2. Pattern matching against historical signal performance
3. AI-powered decision making based on similarity to past tokens
4. Final go/no-go decision before sending buy signals

This stage sits after conviction scoring and before Telegram delivery.
"""

import json
import logging
import requests
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any, Optional
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AIFinalAnalysisStage:
    """
    AI-powered final analysis stage for token filtering
    """
    
    def __init__(self):
        self.performance_dir = Path("signal_performance")
        self.historical_data = self._load_historical_performance()
        self.min_historical_samples = 5  # Minimum samples for pattern matching
        
    def _load_historical_performance(self) -> List[Dict]:
        """Load all historical signal performance data"""
        historical_signals = []
        
        try:
            # Load all signal files from performance directory
            for signal_file in self.performance_dir.glob("signals_*.json"):
                with open(signal_file, 'r') as f:
                    signals = json.load(f)
                    if isinstance(signals, list):
                        historical_signals.extend(signals)
            
            logger.info(f"✅ Loaded {len(historical_signals)} historical signals for pattern matching")
            return historical_signals
            
        except Exception as e:
            logger.error(f"❌ Error loading historical data: {e}")
            return []
    
    def _get_current_price_data(self, token_address: str) -> Dict:
        """Get detailed price and chart data from DexScreener"""
        try:
            url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            response = requests.get(url, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('pairs') and len(data['pairs']) > 0:
                    pair = data['pairs'][0]
                    
                    return {
                        'current_mc': float(pair.get('fdv', 0)),
                        'current_price': float(pair.get('priceUsd', 0)),
                        'liquidity': float(pair.get('liquidity', {}).get('usd', 0)),
                        'volume_24h': float(pair.get('volume', {}).get('h24', 0)),
                        'price_change_5m': float(pair.get('priceChange', {}).get('m5', 0)),
                        'price_change_1h': float(pair.get('priceChange', {}).get('h1', 0)),
                        'price_change_6h': float(pair.get('priceChange', {}).get('h6', 0)),
                        'price_change_24h': float(pair.get('priceChange', {}).get('h24', 0)),
                        'transactions_5m': pair.get('txns', {}).get('m5', {}).get('buys', 0) + pair.get('txns', {}).get('m5', {}).get('sells', 0),
                        'transactions_1h': pair.get('txns', {}).get('h1', {}).get('buys', 0) + pair.get('txns', {}).get('h1', {}).get('sells', 0),
                        'pair_created_at': pair.get('pairCreatedAt', 0)
                    }
            
            return {}
            
        except Exception as e:
            logger.error(f"❌ Error fetching price data: {e}")
            return {}
    
    def _analyze_chart_patterns(self, token_data: Dict) -> Dict:
        """
        Analyze chart patterns and technical indicators
        """
        address = token_data.get('address', '')
        current_data = self._get_current_price_data(address)
        
        if not current_data:
            return {'pattern_score': 0, 'analysis': 'No chart data available'}
        
        analysis = {
            'pattern_score': 0,
            'support_resistance': self._detect_support_resistance(current_data),
            'momentum_analysis': self._analyze_momentum(current_data),
            'volume_analysis': self._analyze_volume_patterns(current_data),
            'price_stability': self._analyze_price_stability(current_data)
        }
        
        # Calculate overall pattern score (0-10)
        pattern_score = 0
        
        # Momentum scoring (0-3 points)
        if current_data.get('price_change_5m', 0) > 0:
            pattern_score += 1
        if current_data.get('price_change_1h', 0) > 0:
            pattern_score += 1
        if current_data.get('price_change_6h', 0) > 5:  # Strong 6h momentum
            pattern_score += 1
        
        # Volume scoring (0-2 points)
        volume_24h = current_data.get('volume_24h', 0)
        market_cap = current_data.get('current_mc', 1)
        volume_mc_ratio = volume_24h / market_cap if market_cap > 0 else 0
        
        if 0.5 <= volume_mc_ratio <= 5.0:  # Healthy volume ratio
            pattern_score += 2
        elif volume_mc_ratio > 0.1:  # Some volume activity
            pattern_score += 1
        
        # Transaction activity (0-2 points)
        tx_5m = current_data.get('transactions_5m', 0)
        tx_1h = current_data.get('transactions_1h', 0)
        
        if tx_5m >= 10 and tx_1h >= 50:  # High activity
            pattern_score += 2
        elif tx_5m >= 5 and tx_1h >= 20:  # Moderate activity
            pattern_score += 1
        
        # Price stability (0-3 points)
        price_changes = [
            abs(current_data.get('price_change_5m', 0)),
            abs(current_data.get('price_change_1h', 0)),
            abs(current_data.get('price_change_6h', 0))
        ]
        
        if all(change < 50 for change in price_changes):  # Not too volatile
            pattern_score += 2
        if current_data.get('price_change_24h', 0) > -20:  # Not crashing
            pattern_score += 1
        
        analysis['pattern_score'] = min(pattern_score, 10)
        analysis['raw_data'] = current_data
        
        return analysis
    
    def _detect_support_resistance(self, price_data: Dict) -> Dict:
        """Detect support and resistance levels"""
        # Simplified support/resistance detection
        current_price = price_data.get('current_price', 0)
        
        return {
            'support_level': current_price * 0.85,  # 15% below current
            'resistance_level': current_price * 1.25,  # 25% above current
            'near_support': False,  # Would need historical price data
            'near_resistance': False
        }
    
    def _analyze_momentum(self, price_data: Dict) -> Dict:
        """Analyze price momentum"""
        return {
            'short_term_momentum': price_data.get('price_change_5m', 0) > 0,
            'medium_term_momentum': price_data.get('price_change_1h', 0) > 0,
            'momentum_strength': abs(price_data.get('price_change_1h', 0))
        }
    
    def _analyze_volume_patterns(self, price_data: Dict) -> Dict:
        """Analyze volume patterns"""
        volume_24h = price_data.get('volume_24h', 0)
        market_cap = price_data.get('current_mc', 1)
        
        return {
            'volume_mc_ratio': volume_24h / market_cap if market_cap > 0 else 0,
            'healthy_volume': 0.1 <= (volume_24h / market_cap) <= 10.0 if market_cap > 0 else False
        }
    
    def _analyze_price_stability(self, price_data: Dict) -> Dict:
        """Analyze price stability"""
        changes = [
            price_data.get('price_change_5m', 0),
            price_data.get('price_change_1h', 0),
            price_data.get('price_change_6h', 0)
        ]
        
        return {
            'volatility_score': sum(abs(change) for change in changes) / len(changes),
            'stable': all(abs(change) < 30 for change in changes),
            'trending_up': all(change > -10 for change in changes)
        }
    
    def _find_similar_tokens(self, token_data: Dict, chart_analysis: Dict) -> List[Dict]:
        """
        Find historically similar tokens based on key characteristics
        """
        if len(self.historical_data) < self.min_historical_samples:
            logger.warning("❌ Insufficient historical data for pattern matching")
            return []
        
        current_features = self._extract_features(token_data, chart_analysis)
        similar_tokens = []
        
        for historical_token in self.historical_data:
            historical_features = self._extract_features(historical_token, {})
            similarity_score = self._calculate_similarity(current_features, historical_features)
            
            if similarity_score > 0.7:  # 70% similarity threshold
                # Get ROI for this historical token
                roi = self._calculate_historical_roi(historical_token)
                similar_tokens.append({
                    'token': historical_token,
                    'similarity': similarity_score,
                    'roi': roi,
                    'outcome': 'profit' if roi > 0 else 'loss'
                })
        
        # Sort by similarity score
        similar_tokens.sort(key=lambda x: x['similarity'], reverse=True)
        return similar_tokens[:5]  # Return top 5 most similar
    
    def _extract_features(self, token_data: Dict, chart_analysis: Dict) -> np.ndarray:
        """Extract numerical features for similarity comparison"""
        features = [
            token_data.get('market_cap', 0) / 1000000,  # Normalize to millions
            token_data.get('liquidity', 0) / 100000,    # Normalize to 100K units
            token_data.get('volume_24h', 0) / 1000000,  # Normalize to millions
            token_data.get('age_hours', 0) / 24,        # Normalize to days
            token_data.get('social_score', 0) / 100,    # Normalize to 0-1
            token_data.get('conviction_score', 0) / 12, # Normalize to 0-1
            chart_analysis.get('pattern_score', 0) / 10, # Already 0-1
            token_data.get('risk_level', 3) / 5         # Normalize to 0-1
        ]
        
        return np.array(features, dtype=float)
    
    def _calculate_similarity(self, features1: np.ndarray, features2: np.ndarray) -> float:
        """Calculate cosine similarity between feature vectors"""
        try:
            # Handle zero vectors
            norm1 = np.linalg.norm(features1)
            norm2 = np.linalg.norm(features2)
            
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            similarity = np.dot(features1, features2) / (norm1 * norm2)
            return max(0.0, similarity)  # Ensure non-negative
            
        except Exception:
            return 0.0
    
    def _calculate_historical_roi(self, historical_token: Dict) -> float:
        """Calculate ROI for a historical token (simplified)"""
        # This would need to be implemented with actual historical price tracking
        # For now, we'll use a placeholder that assumes we have ROI data
        return historical_token.get('final_roi', 0.0)
    
    def make_final_decision(self, token_data: Dict) -> Dict[str, Any]:
        """
        Make the final decision on whether to send the buy signal
        
        Args:
            token_data: Complete token data with conviction score
            
        Returns:
            Decision dictionary with recommendation and reasoning
        """
        logger.info(f"🔍 AI Final Analysis: {token_data.get('name', 'Unknown')}")
        
        # Step 1: Chart analysis
        chart_analysis = self._analyze_chart_patterns(token_data)
        logger.info(f"📊 Chart Pattern Score: {chart_analysis['pattern_score']}/10")
        
        # Step 2: Find similar historical tokens
        similar_tokens = self._find_similar_tokens(token_data, chart_analysis)
        logger.info(f"🔍 Found {len(similar_tokens)} similar historical tokens")
        
        # Step 3: Analyze historical outcomes
        historical_analysis = self._analyze_historical_outcomes(similar_tokens)
        
        # Step 4: Make final decision
        decision_score = self._calculate_final_score(
            token_data, chart_analysis, historical_analysis
        )
        
        # Decision thresholds - UPGRADED TO 60% FOR STRICTER FILTERING
        ACCEPT_THRESHOLD = 6.0  # Out of 10 (60% confidence - increased from 5.5 for better selectivity)
        
        recommendation = "ACCEPT" if decision_score >= ACCEPT_THRESHOLD else "REJECT"
        
        decision = {
            'recommendation': recommendation,
            'decision_score': decision_score,
            'chart_analysis': chart_analysis,
            'historical_analysis': historical_analysis,
            'similar_tokens_count': len(similar_tokens),
            'reasoning': self._generate_reasoning(
                recommendation, decision_score, chart_analysis, historical_analysis
            ),
            'timestamp': datetime.now().isoformat()
        }
        
        logger.info(f"🎯 Final Decision: {recommendation} (Score: {decision_score:.1f}/10)")
        
        return decision
    
    def _analyze_historical_outcomes(self, similar_tokens: List[Dict]) -> Dict:
        """Analyze outcomes of similar historical tokens"""
        if not similar_tokens:
            return {
                'profit_rate': 0.5,  # Neutral assumption
                'average_roi': 0.0,
                'confidence': 0.0,
                'pattern': 'insufficient_data'
            }
        
        profits = [t for t in similar_tokens if t['outcome'] == 'profit']
        profit_rate = len(profits) / len(similar_tokens)
        average_roi = sum(t['roi'] for t in similar_tokens) / len(similar_tokens)
        
        return {
            'profit_rate': profit_rate,
            'average_roi': average_roi,
            'confidence': min(len(similar_tokens) / 10, 1.0),  # Higher confidence with more samples
            'pattern': 'bullish' if profit_rate > 0.6 else 'bearish' if profit_rate < 0.4 else 'neutral'
        }
    
    def _calculate_final_score(self, token_data: Dict, chart_analysis: Dict, 
                              historical_analysis: Dict) -> float:
        """Calculate final decision score (0-10)"""
        
        # Base conviction score (0-4 points)
        conviction_score = token_data.get('conviction_score', 0)
        base_score = min(conviction_score / 3, 4.0)  # Max 4 points from conviction
        
        # Chart pattern score (0-3 points)
        chart_score = (chart_analysis.get('pattern_score', 0) / 10) * 3
        
        # Historical pattern score (0-3 points)
        historical_score = 0
        if historical_analysis['confidence'] > 0.3:  # Only if we have enough data
            profit_rate = historical_analysis['profit_rate']
            avg_roi = historical_analysis['average_roi']
            
            # Positive historical outcomes boost score
            if profit_rate > 0.6 and avg_roi > 50:  # >60% profit rate, >50% ROI
                historical_score = 3.0
            elif profit_rate > 0.5 and avg_roi > 20:  # >50% profit rate, >20% ROI
                historical_score = 2.0
            elif profit_rate > 0.4:  # >40% profit rate
                historical_score = 1.0
            else:  # Poor historical performance
                historical_score = 0.0
        else:
            historical_score = 2.0  # More generous score during data collection phase (was 1.5)
        
        total_score = base_score + chart_score + historical_score
        return min(total_score, 10.0)
    
    def _generate_reasoning(self, recommendation: str, score: float, 
                           chart_analysis: Dict, historical_analysis: Dict) -> str:
        """Generate contextual, specific reasoning for the decision"""
        
        reasons = []
        
        # Get detailed metrics for contextual analysis
        raw_data = chart_analysis.get('raw_data', {})
        pattern_score = chart_analysis.get('pattern_score', 0)
        similar_tokens_count = historical_analysis.get('confidence', 0) * 10  # Estimate of similar tokens
        
        # CONTEXTUAL CHART ANALYSIS
        volume_mc_ratio = 0
        if raw_data.get('current_mc', 0) > 0:
            volume_mc_ratio = raw_data.get('volume_24h', 0) / raw_data.get('current_mc', 1)
        
        # Specific chart pattern reasoning
        if pattern_score >= 7:
            momentum_details = []
            if raw_data.get('price_change_5m', 0) > 0:
                momentum_details.append(f"+{raw_data.get('price_change_5m', 0):.1f}% (5m)")
            if raw_data.get('price_change_1h', 0) > 0:
                momentum_details.append(f"+{raw_data.get('price_change_1h', 0):.1f}% (1h)")
            
            momentum_text = ", ".join(momentum_details) if momentum_details else "positive momentum"
            reasons.append(f"Strong bullish patterns: {momentum_text}")
            
            # Add volume context
            if volume_mc_ratio > 2.0:
                reasons.append(f"High trading volume ({volume_mc_ratio:.1f}x market cap)")
            elif volume_mc_ratio > 0.5:
                reasons.append(f"Healthy volume ({volume_mc_ratio:.1f}x market cap)")
                
        elif pattern_score >= 5:
            reasons.append(f"Moderate chart strength (score {pattern_score}/10)")
            if raw_data.get('transactions_5m', 0) >= 10:
                reasons.append(f"{raw_data.get('transactions_5m', 0)} transactions in 5min")
        else:
            # Be specific about weaknesses
            issues = []
            if raw_data.get('price_change_1h', 0) < -10:
                issues.append(f"declining {raw_data.get('price_change_1h', 0):.1f}% (1h)")
            if volume_mc_ratio < 0.1:
                issues.append("low volume activity")
            if raw_data.get('transactions_5m', 0) < 5:
                issues.append("minimal trading activity")
            
            if issues:
                reasons.append(f"Chart concerns: {', '.join(issues)}")
            else:
                reasons.append("Neutral chart patterns")
        
        # CONTEXTUAL HISTORICAL ANALYSIS
        if historical_analysis['confidence'] > 0.3:
            profit_rate = historical_analysis['profit_rate']
            avg_roi = historical_analysis['average_roi']
            
            if profit_rate > 0.6 and avg_roi > 50:
                reasons.append(f"Found {int(similar_tokens_count)} similar tokens: {profit_rate:.0%} profitable (+{avg_roi:.0%} avg ROI)")
            elif profit_rate > 0.5:
                reasons.append(f"Historical data shows {profit_rate:.0%} success rate across {int(similar_tokens_count)} similar cases")
            elif profit_rate < 0.4:
                reasons.append(f"Warning: Similar tokens only {profit_rate:.0%} profitable (avg {avg_roi:.0%} ROI)")
            else:
                reasons.append(f"Mixed historical results: {profit_rate:.0%} success rate")
        else:
            reasons.append("Limited historical pattern matches - proceeding with technical analysis")
        
        # CONTEXTUAL FINAL DECISION
        if recommendation == "ACCEPT":
            if score >= 8.0:
                reasons.append(f"High confidence signal (score {score:.1f}/10)")
            elif score >= 7.0:
                reasons.append(f"Strong signal confidence (score {score:.1f}/10)")
            else:
                reasons.append(f"Signal meets 60% threshold (score {score:.1f}/10)")
        else:
            if score >= 5.0:
                reasons.append(f"Below 60% confidence threshold (score {score:.1f}/10)")
            else:
                reasons.append(f"Insufficient signal strength (score {score:.1f}/10)")
        
        return " • ".join(reasons)


# Example usage function
def test_ai_analysis():
    """Test the AI analysis system"""
    ai_analyzer = AIFinalAnalysisStage()
    
    # Sample token data (would come from previous pipeline stages)
    sample_token = {
        'name': 'Test Token',
        'symbol': 'TEST',
        'address': 'SampleAddressHere',
        'market_cap': 250000,
        'liquidity': 50000,
        'volume_24h': 500000,
        'age_hours': 2.5,
        'social_score': 75,
        'conviction_score': 8,
        'risk_level': 2
    }
    
    decision = ai_analyzer.make_final_decision(sample_token)
    
    print(f"Decision: {decision['recommendation']}")
    print(f"Score: {decision['decision_score']:.1f}/10")
    print(f"Reasoning: {decision['reasoning']}")
    
    return decision

if __name__ == "__main__":
    logger.info("🤖 Testing AI Final Analysis Stage")
    test_ai_analysis()
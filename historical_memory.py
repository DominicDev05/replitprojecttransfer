#!/usr/bin/env python3
"""
Historical Memory System for Token Pattern Matching
Stores and analyzes similar token patterns for predictive decision making
"""

import json
import os
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
import sqlite3
from pathlib import Path

# Configure logging
logger = logging.getLogger("historical_memory")

class HistoricalMemory:
    """
    Historical memory system for token pattern analysis and outcome prediction
    """
    
    def __init__(self, db_path: str = "historical_memory.db"):
        """Initialize historical memory system"""
        self.db_path = db_path
        self.db_connection = None
        self._initialize_database()
        logger.info("🧠 Historical Memory System initialized")
    
    def _initialize_database(self):
        """Initialize SQLite database for token profiles"""
        try:
            # Create database directory if it doesn't exist
            db_dir = os.path.dirname(self.db_path)
            if db_dir and not os.path.exists(db_dir):
                os.makedirs(db_dir)
            
            # Connect and create tables
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Token profiles table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS token_profiles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    token_address TEXT UNIQUE NOT NULL,
                    token_name TEXT NOT NULL,
                    token_symbol TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    market_cap REAL,
                    age_hours REAL,
                    social_score INTEGER,
                    liquidity_ratio REAL,
                    volume_24h REAL,
                    vol_mc_ratio REAL,
                    chart_pattern TEXT,
                    volume_trend TEXT,
                    trend_direction TEXT,
                    conviction_score INTEGER,
                    signal_type TEXT,
                    support_level REAL,
                    resistance_level REAL,
                    price_momentum REAL,
                    volatility REAL,
                    outcome_24h REAL DEFAULT NULL,
                    outcome_category TEXT DEFAULT NULL,
                    outcome_updated TEXT DEFAULT NULL,
                    risk_factors TEXT DEFAULT NULL
                )
            ''')
            
            # Similar tokens cache table (for performance)
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS similarity_cache (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    query_hash TEXT UNIQUE NOT NULL,
                    similar_tokens TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            ''')
            
            conn.commit()
            conn.close()
            logger.info("✅ Historical database initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize historical database: {e}")
    
    def get_connection(self):
        """Get database connection with proper error handling"""
        try:
            return sqlite3.connect(self.db_path)
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            return None
    
    def store_token_profile(self, token_data: Dict[str, Any], signal_type: str, conviction_score: int) -> bool:
        """
        Store complete token profile for future pattern matching
        
        Args:
            token_data: Complete token data including chart analysis
            signal_type: Signal type (SNIPER/EARLY_ENTRY)
            conviction_score: Conviction score used
            
        Returns:
            Success boolean
        """
        try:
            conn = self.get_connection()
            if not conn:
                return False
            
            cursor = conn.cursor()
            
            # Extract all relevant data
            profile_data = {
                'token_address': token_data.get('address', ''),
                'token_name': token_data.get('name', ''),
                'token_symbol': token_data.get('symbol', ''),
                'timestamp': datetime.now().isoformat(),
                'market_cap': float(token_data.get('market_cap', 0)),
                'age_hours': float(token_data.get('age_hours', 0)),
                'social_score': int(token_data.get('social_score', 0)),
                'liquidity_ratio': float(token_data.get('liquidity', 0)) / float(token_data.get('market_cap', 1)),
                'volume_24h': float(token_data.get('volume_24h', 0)),
                'vol_mc_ratio': float(token_data.get('volume_24h', 0)) / float(token_data.get('market_cap', 1)),
                'chart_pattern': token_data.get('chart_pattern', 'unknown'),
                'volume_trend': token_data.get('volume_trend', 'unknown'),
                'trend_direction': token_data.get('trend_direction', 'unknown'),
                'conviction_score': conviction_score,
                'signal_type': signal_type,
                'support_level': float(token_data.get('support_level', 0)),
                'resistance_level': float(token_data.get('resistance_level', 0)),
                'price_momentum': float(token_data.get('price_momentum', 0)),
                'volatility': float(token_data.get('volatility', 0)),
                'risk_factors': json.dumps(token_data.get('risk_factors', {}))
            }
            
            # Insert or update token profile
            cursor.execute('''
                INSERT OR REPLACE INTO token_profiles (
                    token_address, token_name, token_symbol, timestamp,
                    market_cap, age_hours, social_score, liquidity_ratio,
                    volume_24h, vol_mc_ratio, chart_pattern, volume_trend,
                    trend_direction, conviction_score, signal_type,
                    support_level, resistance_level, price_momentum, volatility, risk_factors
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                profile_data['token_address'], profile_data['token_name'], 
                profile_data['token_symbol'], profile_data['timestamp'],
                profile_data['market_cap'], profile_data['age_hours'],
                profile_data['social_score'], profile_data['liquidity_ratio'],
                profile_data['volume_24h'], profile_data['vol_mc_ratio'],
                profile_data['chart_pattern'], profile_data['volume_trend'],
                profile_data['trend_direction'], profile_data['conviction_score'],
                profile_data['signal_type'], profile_data['support_level'],
                profile_data['resistance_level'], profile_data['price_momentum'],
                profile_data['volatility'], profile_data['risk_factors']
            ))
            
            conn.commit()
            conn.close()
            
            logger.info(f"💾 Stored token profile: {profile_data['token_name']} ({profile_data['market_cap']:.0f} MC, {profile_data['chart_pattern']})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to store token profile: {e}")
            return False
    
    def find_similar_tokens(self, current_token: Dict[str, Any], min_matches: int = 5) -> List[Dict[str, Any]]:
        """
        Find historically similar tokens based on multiple characteristics
        
        Args:
            current_token: Current token data for comparison
            min_matches: Minimum number of similar tokens to return
            
        Returns:
            List of similar token profiles with similarity scores
        """
        try:
            conn = self.get_connection()
            if not conn:
                return []
            
            cursor = conn.cursor()
            
            # Get all historical tokens (exclude very recent ones)
            cutoff_time = (datetime.now() - timedelta(hours=1)).isoformat()
            cursor.execute('''
                SELECT * FROM token_profiles 
                WHERE timestamp < ? AND outcome_24h IS NOT NULL
                ORDER BY timestamp DESC
                LIMIT 200
            ''', (cutoff_time,))
            
            historical_tokens = cursor.fetchall()
            conn.close()
            
            if len(historical_tokens) < min_matches:
                logger.warning(f"Only {len(historical_tokens)} historical tokens available (need {min_matches})")
                return []
            
            # Calculate similarity scores
            similarities = []
            current_mc = float(current_token.get('market_cap', 0))
            current_age = float(current_token.get('age_hours', 0))
            current_social = int(current_token.get('social_score', 0))
            current_pattern = current_token.get('chart_pattern', 'unknown')
            current_trend = current_token.get('trend_direction', 'unknown')
            
            for token in historical_tokens:
                similarity_score = self._calculate_similarity_score(
                    current_mc, current_age, current_social, current_pattern, current_trend,
                    token
                )
                
                if similarity_score > 30:  # Minimum similarity threshold
                    similarities.append({
                        'token': token,
                        'similarity_score': similarity_score
                    })
            
            # Sort by similarity and return top matches
            similarities.sort(key=lambda x: x['similarity_score'], reverse=True)
            result = similarities[:min(len(similarities), 20)]  # Top 20 matches
            
            if len(result) >= min_matches:
                logger.info(f"🔍 Found {len(result)} similar tokens (best match: {result[0]['similarity_score']:.1f}%)")
                return result
            else:
                logger.warning(f"Only found {len(result)} similar tokens (need {min_matches})")
                return result
                
        except Exception as e:
            logger.error(f"Error finding similar tokens: {e}")
            return []
    
    def _calculate_similarity_score(self, current_mc: float, current_age: float, 
                                  current_social: int, current_pattern: str, 
                                  current_trend: str, historical_token: tuple) -> float:
        """
        Calculate similarity score between current and historical token
        
        Returns similarity percentage (0-100)
        """
        try:
            # Extract historical token data (based on table structure)
            # Column indices: id(0), token_address(1), token_name(2), token_symbol(3), timestamp(4),
            #                 market_cap(5), age_hours(6), social_score(7), liquidity_ratio(8),
            #                 volume_24h(9), vol_mc_ratio(10), chart_pattern(11), volume_trend(12),
            #                 trend_direction(13), ...
            hist_mc = float(historical_token[5])  # market_cap (was 4, now 5 due to id column)
            hist_age = float(historical_token[6])  # age_hours (was 5, now 6)
            hist_social = int(historical_token[7])  # social_score (was 6, now 7)
            hist_pattern = historical_token[11]  # chart_pattern (was 10, now 11)
            hist_trend = historical_token[13]  # trend_direction (was 12, now 13)
            
            score = 0.0
            
            # Market cap similarity (20% weight)
            if current_mc > 0 and hist_mc > 0:
                mc_ratio = min(current_mc, hist_mc) / max(current_mc, hist_mc)
                score += mc_ratio * 20
            
            # Age similarity (15% weight)
            if current_age > 0 and hist_age > 0:
                age_diff = abs(current_age - hist_age) / max(current_age, hist_age)
                age_score = max(0, 1 - age_diff) * 15
                score += age_score
            
            # Social score similarity (15% weight)
            if current_social > 0 and hist_social > 0:
                social_diff = abs(current_social - hist_social) / 100
                social_score = max(0, 1 - social_diff) * 15
                score += social_score
            
            # Chart pattern match (25% weight) - most important
            if current_pattern == hist_pattern and current_pattern != 'unknown':
                score += 25
            elif self._patterns_compatible(current_pattern, hist_pattern):
                score += 15
            
            # Trend direction match (15% weight)
            if current_trend == hist_trend and current_trend != 'unknown':
                score += 15
            elif self._trends_compatible(current_trend, hist_trend):
                score += 8
            
            # Volume/liquidity patterns (10% weight)
            # This would require additional data comparison
            score += 5  # Base score for having data
            
            return min(100, score)
            
        except Exception as e:
            logger.error(f"Error calculating similarity score: {e}")
            return 0.0
    
    def _patterns_compatible(self, pattern1: str, pattern2: str) -> bool:
        """Check if chart patterns are compatible"""
        bullish_patterns = ['resistance_breakout', 'support_bounce', 'uptrend']
        bearish_patterns = ['support_breakdown', 'downtrend']
        neutral_patterns = ['consolidation', 'tight_consolidation', 'sideways']
        
        if pattern1 in bullish_patterns and pattern2 in bullish_patterns:
            return True
        if pattern1 in bearish_patterns and pattern2 in bearish_patterns:
            return True
        if pattern1 in neutral_patterns and pattern2 in neutral_patterns:
            return True
        
        return False
    
    def _trends_compatible(self, trend1: str, trend2: str) -> bool:
        """Check if trends are compatible"""
        return (trend1 == trend2) or (trend1 in ['neutral', 'unknown'] or trend2 in ['neutral', 'unknown'])
    
    def analyze_historical_outcomes(self, similar_tokens: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze outcomes of similar historical tokens
        
        Args:
            similar_tokens: List of similar tokens from find_similar_tokens()
            
        Returns:
            Analysis results including success rate and predictions
        """
        try:
            if not similar_tokens:
                return {
                    'success_rate': 0.0,
                    'average_gain': 0.0,
                    'average_loss': 0.0,
                    'confidence': 0.0,
                    'total_matches': 0,
                    'winners': 0,
                    'losers': 0,
                    'prediction': 'insufficient_data'
                }
            
            outcomes = []
            winners = 0
            losers = 0
            total_gain = 0.0
            total_loss = 0.0
            
            for match in similar_tokens:
                token_data = match['token']
                similarity = match['similarity_score']
                outcome = float(token_data[19])  # outcome_24h
                
                # Weight outcome by similarity score
                weighted_outcome = outcome * (similarity / 100)
                outcomes.append(weighted_outcome)
                
                if outcome >= 30:  # Success threshold
                    winners += 1
                    total_gain += outcome
                elif outcome <= -20:  # Loss threshold
                    losers += 1
                    total_loss += abs(outcome)
            
            total_matches = len(similar_tokens)
            success_rate = (winners / total_matches) * 100 if total_matches > 0 else 0
            
            avg_gain = total_gain / winners if winners > 0 else 0
            avg_loss = total_loss / losers if losers > 0 else 0
            
            # Calculate confidence based on similarity scores and sample size
            avg_similarity = sum(m['similarity_score'] for m in similar_tokens) / len(similar_tokens)
            sample_confidence = min(100, (total_matches / 10) * 100)  # 10+ samples = 100% confidence
            confidence = (avg_similarity + sample_confidence) / 2
            
            # Make prediction
            if success_rate >= 60 and confidence >= 70:
                prediction = 'strong_buy'
            elif success_rate >= 45 and confidence >= 50:
                prediction = 'moderate_buy'
            elif success_rate >= 30:
                prediction = 'weak_buy'
            else:
                prediction = 'avoid'
            
            analysis = {
                'success_rate': round(success_rate, 1),
                'average_gain': round(avg_gain, 1),
                'average_loss': round(avg_loss, 1),
                'confidence': round(confidence, 1),
                'total_matches': total_matches,
                'winners': winners,
                'losers': losers,
                'prediction': prediction,
                'weighted_expected_return': round(sum(outcomes) / len(outcomes), 1) if outcomes else 0
            }
            
            logger.info(f"📊 Historical Analysis: {success_rate:.1f}% success, {confidence:.1f}% confidence, {total_matches} matches → {prediction}")
            return analysis
            
        except Exception as e:
            logger.error(f"Error analyzing historical outcomes: {e}")
            return {'success_rate': 0, 'confidence': 0, 'prediction': 'error'}
    
    def update_token_outcome(self, token_address: str, outcome_24h: float) -> bool:
        """
        Update token outcome after 24 hours for learning
        
        Args:
            token_address: Token address
            outcome_24h: ROI after 24 hours
            
        Returns:
            Success boolean
        """
        try:
            conn = self.get_connection()
            if not conn:
                return False
            
            cursor = conn.cursor()
            
            # Determine outcome category
            if outcome_24h >= 30:
                category = 'winner'
            elif outcome_24h <= -50:
                category = 'major_loss'
            elif outcome_24h <= -20:
                category = 'loss'
            else:
                category = 'neutral'
            
            cursor.execute('''
                UPDATE token_profiles 
                SET outcome_24h = ?, outcome_category = ?, outcome_updated = ?
                WHERE token_address = ?
            ''', (outcome_24h, category, datetime.now().isoformat(), token_address))
            
            conn.commit()
            conn.close()
            
            logger.info(f"📈 Updated outcome for {token_address}: {outcome_24h:+.1f}% ({category})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update token outcome: {e}")
            return False
    
    def get_system_performance_stats(self) -> Dict[str, Any]:
        """Get overall system performance statistics"""
        try:
            conn = self.get_connection()
            if not conn:
                return {}
            
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT 
                    COUNT(*) as total_signals,
                    AVG(outcome_24h) as avg_roi,
                    COUNT(CASE WHEN outcome_24h >= 30 THEN 1 END) as winners,
                    COUNT(CASE WHEN outcome_24h <= -50 THEN 1 END) as major_losses
                FROM token_profiles 
                WHERE outcome_24h IS NOT NULL
            ''')
            
            stats = cursor.fetchone()
            conn.close()
            
            if stats:
                total = stats[0]
                return {
                    'total_signals': total,
                    'average_roi': round(stats[1], 2) if stats[1] else 0,
                    'success_rate': round((stats[2] / total) * 100, 1) if total > 0 else 0,
                    'major_loss_rate': round((stats[3] / total) * 100, 1) if total > 0 else 0,
                    'winners': stats[2],
                    'major_losses': stats[3]
                }
            
            return {}
            
        except Exception as e:
            logger.error(f"Error getting performance stats: {e}")
            return {}

# Global instance
historical_memory = HistoricalMemory()

def cleanup_historical_memory():
    """Cleanup function for graceful shutdown"""
    try:
        if historical_memory.db_connection:
            historical_memory.db_connection.close()
    except:
        pass
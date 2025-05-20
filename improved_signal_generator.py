#!/usr/bin/env python3
"""
Improved Signal Generator for the Solana Token Discovery Pipeline

This module generates more accurate trading signals with realistic market cap
targets, confidence scores, and bullish analysis based on token data.
"""

import os
import json
import time
import logging
import asyncio
from datetime import datetime
from typing import Dict, Any, List, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ImprovedSignalGenerator:
    """
    Improved signal generator that creates more realistic and
    data-driven signals for discovered tokens.
    """
    
    def __init__(self):
        """Initialize the signal generator"""
        self.signals_dir = "signals"
        self.processed_tokens = set()
        
        # Ensure signals directory exists
        os.makedirs(self.signals_dir, exist_ok=True)
        
        # Load processed tokens
        self._load_processed_tokens()
        
        # Historical performance ranges based on token categories
        # These would ideally come from machine learning models
        self.performance_ranges = {
            "meme": {
                "min_target_multiplier": lambda mc: 5.0 if mc < 500000 else (3.0 if mc < 2000000 else 2.0),
                "max_target_multiplier": lambda mc: 20.0 if mc < 500000 else (10.0 if mc < 2000000 else 5.0),
                "confidence_base": 75,
            },
            "utility": {
                "min_target_multiplier": lambda mc: 3.0 if mc < 1000000 else (2.0 if mc < 5000000 else 1.5),
                "max_target_multiplier": lambda mc: 8.0 if mc < 1000000 else (5.0 if mc < 5000000 else 3.0),
                "confidence_base": 70,
            },
            "defi": {
                "min_target_multiplier": lambda mc: 4.0 if mc < 750000 else (2.5 if mc < 3000000 else 1.8),
                "max_target_multiplier": lambda mc: 12.0 if mc < 750000 else (7.0 if mc < 3000000 else 4.0),
                "confidence_base": 65,
            }
        }
        
        logger.info("Initialized ImprovedSignalGenerator")
    
    def _load_processed_tokens(self):
        """Load set of already processed token addresses"""
        try:
            processed_file = os.path.join(self.signals_dir, "processed_signals.json")
            if os.path.exists(processed_file):
                with open(processed_file, "r") as f:
                    self.processed_tokens = set(json.load(f))
                logger.info(f"Loaded {len(self.processed_tokens)} processed tokens")
        except Exception as e:
            logger.error(f"Error loading processed tokens: {e}")
    
    def _save_processed_tokens(self):
        """Save set of processed token addresses"""
        try:
            processed_file = os.path.join(self.signals_dir, "processed_signals.json")
            with open(processed_file, "w") as f:
                json.dump(list(self.processed_tokens), f)
            logger.info(f"Saved {len(self.processed_tokens)} processed tokens")
        except Exception as e:
            logger.error(f"Error saving processed tokens: {e}")
    
    def _determine_token_category(self, token: Dict[str, Any]) -> str:
        """
        Determine the token category based on its characteristics
        
        Args:
            token: Token data
            
        Returns:
            Token category (meme, utility, defi)
        """
        # This would ideally use NLP on the token name, symbol, and social data
        # For now, we'll use a simplified approach based on name/symbol
        
        name = token.get("name", "").lower()
        symbol = token.get("symbol", "").lower()
        
        # Check for meme indicators
        meme_keywords = ["dog", "cat", "pepe", "elon", "moon", "shib", "doge", "inu", "chad", "wojak", "meme"]
        for keyword in meme_keywords:
            if keyword in name or keyword in symbol:
                return "meme"
        
        # Check for DeFi indicators
        defi_keywords = ["swap", "yield", "lend", "borrow", "stake", "farm", "dao", "defi"]
        for keyword in defi_keywords:
            if keyword in name or keyword in symbol:
                return "defi"
        
        # Default to utility
        return "utility"
    
    def _calculate_market_cap_targets(self, token: Dict[str, Any]) -> Dict[str, float]:
        """
        Calculate realistic market cap targets based on token data
        
        Args:
            token: Token data
            
        Returns:
            Dictionary with current, min target, and max target market caps
        """
        market_cap = token.get("market_cap", 0)
        if market_cap <= 0:
            market_cap = 100000  # Default fallback
        
        # Determine token category
        category = self._determine_token_category(token)
        
        # Get the performance range for this category
        performance = self.performance_ranges.get(category, self.performance_ranges["meme"])
        
        # Calculate targets
        min_target_multiplier = performance["min_target_multiplier"](market_cap)
        max_target_multiplier = performance["max_target_multiplier"](market_cap)
        
        # Adjust based on token-specific factors
        
        # Age factor - newer tokens have higher potential
        age_hours = (time.time() - token.get("created_at", time.time())) / 3600
        age_factor = max(0.7, min(1.5, 48 / max(age_hours, 1)))
        
        # Volume factor - higher volume relative to market cap indicates more potential
        volume_5m = token.get("volume_5m", 0)
        volume_factor = max(0.8, min(1.7, (volume_5m / market_cap * 100) * 2)) if market_cap > 0 else 1.0
        
        # Social factor - higher social engagement indicates more potential
        social_score = token.get("social", {}).get("social_score", 50)
        social_factor = max(0.8, min(1.5, social_score / 50))
        
        # Apply factors
        min_target_multiplier *= (age_factor * volume_factor * social_factor)
        max_target_multiplier *= (age_factor * volume_factor * social_factor * 1.2)  # Extra boost for max
        
        # Calculate final targets
        min_target = market_cap * min_target_multiplier
        max_target = market_cap * max_target_multiplier
        
        return {
            "current": market_cap,
            "min_target": min_target,
            "min_multiplier": min_target_multiplier,
            "max_target": max_target,
            "max_multiplier": max_target_multiplier
        }
    
    def _calculate_confidence(self, token: Dict[str, Any], targets: Dict[str, float]) -> int:
        """
        Calculate confidence score that targets will be reached
        
        Args:
            token: Token data
            targets: Market cap targets
            
        Returns:
            Confidence score (0-100)
        """
        # Base confidence from token category
        category = self._determine_token_category(token)
        base_confidence = self.performance_ranges.get(category, self.performance_ranges["meme"])["confidence_base"]
        
        # Adjust based on token-specific factors
        
        # Security factor - higher security score increases confidence
        security_score = token.get("security", {}).get("security_score", 50)
        security_factor = (security_score / 100) * 20  # Up to 20 points from security
        
        # Social factor - higher social engagement increases confidence
        social_score = token.get("social", {}).get("social_score", 50)
        social_factor = (social_score / 100) * 25  # Up to 25 points from social
        
        # Market factors
        market_cap = token.get("market_cap", 0)
        volume_5m = token.get("volume_5m", 0)
        
        # Volume/MC ratio - higher ratio increases confidence
        volume_mc_ratio = (volume_5m / market_cap * 100) if market_cap > 0 else 0
        volume_factor = min(15, volume_mc_ratio * 2)  # Up to 15 points from volume
        
        # Age factor - newer tokens have more uncertainty
        age_hours = (time.time() - token.get("created_at", time.time())) / 3600
        age_factor = max(-20, min(10, (24 - age_hours) / 4))  # Between -20 and +10 points
        
        # Min target factor - higher multipliers have lower confidence
        min_multiplier = targets.get("min_multiplier", 5.0)
        min_target_factor = max(-15, 30 - min_multiplier * 5)  # Lower confidence for higher targets
        
        # Calculate final confidence
        confidence = base_confidence + security_factor + social_factor + volume_factor + age_factor + min_target_factor
        
        # Ensure within bounds
        return max(1, min(99, int(confidence)))
    
    def _generate_bullish_reasons(self, token: Dict[str, Any], confidence: int) -> List[str]:
        """
        Generate bullish reasons based on token data
        
        Args:
            token: Token data
            confidence: Confidence score
            
        Returns:
            List of bullish reasons
        """
        reasons = []
        
        # Check for strong security
        security_score = token.get("security", {}).get("security_score", 0)
        if security_score >= 80:
            reasons.append(f"Strong security profile (score: {security_score})")
        elif security_score >= 65:
            reasons.append(f"Above average security metrics (score: {security_score})")
        
        # Check for social momentum
        social_data = token.get("social", {})
        mentions = social_data.get("total_mentions", 0)
        unique_authors = social_data.get("unique_authors", 0)
        
        if mentions >= 20 and unique_authors >= 10:
            reasons.append(f"Strong social momentum with {mentions} mentions from {unique_authors} unique accounts")
        elif mentions >= 10:
            reasons.append(f"Emerging social presence with {mentions} recent mentions")
        
        # Check for trading volume
        market_cap = token.get("market_cap", 0)
        volume_5m = token.get("volume_5m", 0)
        
        if market_cap > 0 and (volume_5m / market_cap) > 0.01:
            reasons.append(f"High trading volume relative to market cap (5min vol: ${volume_5m:,.0f})")
        
        # Check for early stage opportunity
        age_hours = (time.time() - token.get("created_at", time.time())) / 3600
        if age_hours < 12:
            reasons.append(f"Very early-stage opportunity (only {age_hours:.1f} hours old)")
        elif age_hours < 36:
            reasons.append(f"Early-stage opportunity (token age: {age_hours:.1f} hours)")
        
        # Check for bullish market structure
        if confidence >= 85:
            reasons.append("Strongly bullish market structure and price action")
        elif confidence >= 70:
            reasons.append("Bullish market structure forming")
        
        # If we don't have enough reasons, add a generic one
        if len(reasons) < 2:
            reasons.append(f"Potential upside based on current token metrics")
        
        return reasons[:3]  # Limit to top 3 reasons
    
    def _calculate_risk_level(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Calculate risk level based on token data
        
        Args:
            token: Token data
            
        Returns:
            Dictionary with risk level and display
        """
        # Start with security score as base
        security_score = token.get("security", {}).get("security_score", 50)
        
        # Higher score means less risk
        if security_score >= 85:
            risk_level = 1  # Very low risk
        elif security_score >= 70:
            risk_level = 2  # Low risk
        elif security_score >= 50:
            risk_level = 3  # Medium risk
        elif security_score >= 30:
            risk_level = 4  # High risk
        else:
            risk_level = 5  # Very high risk
        
        # Adjust based on other factors
        
        # Age factor - newer tokens are riskier
        age_hours = (time.time() - token.get("created_at", time.time())) / 3600
        if age_hours < 6:
            risk_level = min(5, risk_level + 1)  # Increase risk for very new tokens
        
        # Market cap factor - lower market cap is riskier
        market_cap = token.get("market_cap", 0)
        if market_cap < 100000:
            risk_level = min(5, risk_level + 1)  # Increase risk for very small market cap
        
        # Format risk display
        risk_display = "🔴" * risk_level + "⚪" * (5 - risk_level) + f" ({risk_level}/5)"
        
        return {
            "level": risk_level,
            "display": risk_display
        }
    
    async def generate_signal(self, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Generate an improved signal for a token
        
        Args:
            token: Token data
            
        Returns:
            Generated signal or None if skipped
        """
        try:
            # Skip if already processed
            token_address = token.get("address")
            if token_address in self.processed_tokens:
                logger.info(f"Token {token.get('symbol')} already processed, skipping")
                return None
            
            # Extract base token data
            symbol = token.get("symbol", "")
            name = token.get("name", "Unknown")
            
            # Calculate market cap targets
            targets = self._calculate_market_cap_targets(token)
            
            # Calculate confidence score
            confidence_score = self._calculate_confidence(token, targets)
            
            # Generate bullish reasons
            bullish_reasons = self._generate_bullish_reasons(token, confidence_score)
            
            # Calculate risk level
            risk = self._calculate_risk_level(token)
            
            # Format age
            age_hours = (time.time() - token.get("created_at", time.time())) / 3600
            if age_hours < 1:
                created_time = f"{age_hours * 60:.0f} minutes ago"
            elif age_hours < 24:
                created_time = f"{age_hours:.1f} hours ago"
            else:
                days = int(age_hours / 24)
                hours = age_hours % 24
                created_time = f"{days} day{'s' if days > 1 else ''} {hours:.1f} hours ago"
            
            # Create signal data
            signal = {
                "token": {
                    "address": token_address,
                    "symbol": symbol,
                    "name": name,
                    "price": token.get("price", 0),
                    "market_cap": targets["current"],
                    "volume_5m": token.get("volume_5m", 0),
                    "liquidity_usd": token.get("liquidity_usd", 0),
                    "created_at": token.get("created_at", 0),
                    "age_hours": age_hours,
                    "dex": token.get("dex", "Unknown"),
                    "created_time": created_time
                },
                "security": token.get("security", {}),
                "social": token.get("social", {}),
                "decision": token.get("decision", {}),
                "targets": {
                    "min_target": targets["min_target"],
                    "min_multiplier": targets["min_multiplier"],
                    "max_target": targets["max_target"],
                    "max_multiplier": targets["max_multiplier"]
                },
                "confidence_score": confidence_score,
                "bullish_reasons": bullish_reasons,
                "risk": risk,
                "signal_type": "buy",
                "generated_at": time.time(),
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Save signal
            signal_file = os.path.join(self.signals_dir, f"{symbol}_{token_address[-8:]}.json")
            with open(signal_file, "w") as f:
                json.dump(signal, f, indent=2)
            
            # Mark as processed
            self.processed_tokens.add(token_address)
            self._save_processed_tokens()
            
            logger.info(f"Generated improved BUY signal for {symbol} with confidence {confidence_score}%")
            
            return signal
        
        except Exception as e:
            logger.error(f"Error generating signal for {token.get('symbol', '')}: {e}")
            return None
    
    async def generate_signals(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate improved signals for a list of tokens
        
        Args:
            tokens: List of token data
            
        Returns:
            List of generated signals
        """
        if not tokens:
            logger.info("No tokens to generate signals for")
            return []
        
        logger.info(f"Generating improved signals for {len(tokens)} tokens")
        
        signals = []
        
        for token in tokens:
            signal = await self.generate_signal(token)
            if signal:
                signals.append(signal)
        
        logger.info(f"Generated {len(signals)} improved signals")
        return signals

# Test function to generate a sample signal
async def test_generator():
    """Test the improved signal generator"""
    # Create sample token
    token = {
        "address": "LoAFSZVVQwMCkzKZQmMrAW3rBt7AjR9njGZwixnzqBB",
        "symbol": "LOA",
        "name": "League of Ancients",
        "price": 0.087,
        "market_cap": 3500000,
        "volume_5m": 7500,
        "liquidity_usd": 280000,
        "created_at": time.time() - 3600 * 8,  # 8 hours old
        "dex": "raydium",
        "security": {
            "security_score": 78,
            "risk_level": "medium",
            "contract_verified": True,
            "mint_authority_renounced": True
        },
        "social": {
            "social_score": 85,
            "total_mentions": 28,
            "unique_authors": 12,
            "engagement": 245
        },
        "decision": {
            "decision_score": 80
        }
    }
    
    # Generate signal
    generator = ImprovedSignalGenerator()
    signal = await generator.generate_signal(token)
    
    if signal:
        print("\n=== Generated Signal ===")
        print(f"Token: {signal['token']['name']} (${signal['token']['symbol']})")
        print(f"Market Cap: ${signal['token']['market_cap']:,.0f}")
        print(f"Created: {signal['token']['created_time']}")
        print(f"5min Vol: ${signal['token']['volume_5m']:,.0f}")
        print("\nMarket Cap Targets:")
        print(f"Entry —> ${signal['token']['market_cap']:,.0f}")
        print(f"Min. Target —> ${signal['targets']['min_target']:,.0f} ({signal['targets']['min_multiplier']:.1f}x)")
        print(f"Max. Target —> ${signal['targets']['max_target']:,.0f} ({signal['targets']['max_multiplier']:.1f}x)")
        print(f"\nBot Confidence: {signal['confidence_score']}%")
        print("\nBullish Reasons:")
        for reason in signal['bullish_reasons']:
            print(f"• {reason}")
        print(f"\nRisk Level: {signal['risk']['display']}")
        print("\n=== End Signal ===")

if __name__ == "__main__":
    asyncio.run(test_generator())
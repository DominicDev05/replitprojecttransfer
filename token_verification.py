"""
Token Verification Module

This module takes tokens discovered by the token discovery pipeline and performs
verification checks to determine if they are suitable for trading signals.
"""

import os
import logging
import asyncio
import argparse
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

from app import app, db
from models import Token

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('verification.log')
    ]
)
logger = logging.getLogger('token_verification')

class TokenVerifier:
    """Class for verifying tokens and updating their security and social metrics"""
    
    def __init__(self):
        """Initialize the token verifier"""
        # BirdEye API key for security checks
        self.birdeye_api_key = os.environ.get('BIRDEYE_API_KEY')
        
        # Flag to determine if APIs are available
        self.birdeye_available = bool(self.birdeye_api_key)
        
    async def verify_token(self, token: Token) -> bool:
        """
        Perform verification checks on a token
        
        Args:
            token: Token object to verify
            
        Returns:
            True if verification was successful, False otherwise
        """
        logger.info(f"Verifying token: {token.symbol} ({token.address})")
        
        try:
            # Perform security checks
            security_result = await self._check_token_security(token)
            
            # Perform social checks
            social_result = await self._check_social_metrics(token)
            
            # Calculate overall security score
            security_score = self._calculate_security_score(security_result)
            token.security_score = security_score
            
            # Calculate overall social score
            social_score = self._calculate_social_score(social_result)
            token.social_score = social_score
            
            # Store the detailed data
            token.security_data = security_result
            token.social_data = social_result
            
            # Calculate risk level (1-5, lower is better)
            risk_level = self._calculate_risk_level(token)
            token.risk_level = risk_level
            
            # Mark as verified if it passes minimum requirements
            token.verified = security_score >= 60 and social_score >= 40 and risk_level <= 3
            
            # Update signal status
            if token.verified:
                token.signal_status = "verified"
            
            # Save changes
            db.session.commit()
            
            logger.info(f"Verification complete for {token.symbol}: "
                       f"Security: {security_score}, Social: {social_score}, "
                       f"Risk: {risk_level}, Verified: {token.verified}")
            
            return token.verified
        except Exception as e:
            logger.error(f"Error verifying token {token.address}: {e}")
            db.session.rollback()
            return False
    
    async def _check_token_security(self, token: Token) -> Dict[str, Any]:
        """
        Check token security using on-chain data
        
        Args:
            token: Token to check
            
        Returns:
            Dictionary of security check results
        """
        # Initialize with default data
        security_data = {
            'liquidity_locked': False,
            'mint_disabled': False,
            'holders_count': 0,
            'top_holder_percentage': 100,
            'is_honeypot': False,
            'contract_verified': False,
            'creation_time': token.created_at,
            'has_website': False,
            'has_social_links': False,
            'is_fork': False,
        }
        
        try:
            # If BirdEye API is available, use it to check security
            if self.birdeye_available:
                from birdeye_api import check_token_safety
                try:
                    safety_data = await check_token_safety(token.address)
                    # Update security data with real values
                    if safety_data:
                        security_data.update(safety_data)
                except Exception as e:
                    logger.warning(f"Error checking token safety: {e}")
                    # Continue with default data
            else:
                # BirdEye not available, estimate based on other metrics
                # More established tokens (higher market cap, higher volume) are likely safer
                if token.market_cap and token.market_cap > 500000:
                    security_data['liquidity_locked'] = True
                    security_data['mint_disabled'] = True
                
                if token.volume_24h and token.volume_24h > 100000:
                    security_data['contract_verified'] = True
                    security_data['holders_count'] = 500
                    security_data['top_holder_percentage'] = 35
        except Exception as e:
            logger.error(f"Error during security check: {e}")
            # Continue with default data
        
        return security_data
    
    async def _check_social_metrics(self, token: Token) -> Dict[str, Any]:
        """
        Check token social metrics using available APIs
        
        Args:
            token: Token to check
            
        Returns:
            Dictionary of social metrics
        """
        # Initialize with default data
        social_data = {
            'twitter_followers': 0,
            'twitter_activity': 0,
            'telegram_members': 0,
            'telegram_activity': 0,
            'website_score': 0,
            'mentions_24h': 0,
            'sentiment_score': 0,
        }
        
        # Use TweetScout API if available
        try:
            from tweetscout_api import check_social_score
            
            if token.name and token.symbol:
                try:
                    social_metrics = await check_social_score(token.name, token.symbol)
                    if social_metrics:
                        social_data.update(social_metrics)
                except Exception as e:
                    logger.warning(f"Error checking social metrics: {e}")
        except ImportError:
            logger.warning("TweetScout API not available")
            
            # If no real data, use informed estimates based on market cap and volume
            if token.market_cap and token.volume_24h:
                # Higher market cap and volume typically correlate with social presence
                estimated_score = min(100, int((token.market_cap / 1000000) * 20) + 
                                     int((token.volume_24h / 100000) * 15))
                
                # Distribute the score across metrics
                social_data['twitter_followers'] = estimated_score * 100
                social_data['telegram_members'] = estimated_score * 50
                social_data['mentions_24h'] = estimated_score // 2
                social_data['sentiment_score'] = 50 + (estimated_score // 4)
        
        return social_data
    
    def _calculate_security_score(self, security_data: Dict[str, Any]) -> int:
        """
        Calculate overall security score from security data
        
        Args:
            security_data: Dictionary of security check results
            
        Returns:
            Security score (0-100)
        """
        score = 0
        
        # Liquidity locked is critical
        if security_data.get('liquidity_locked', False):
            score += 30
        
        # Mint function disabled is important
        if security_data.get('mint_disabled', False):
            score += 25
        
        # Token distribution
        holders_count = security_data.get('holders_count', 0)
        if holders_count > 1000:
            score += 15
        elif holders_count > 500:
            score += 10
        elif holders_count > 100:
            score += 5
        
        # Centralization risk
        top_holder = security_data.get('top_holder_percentage', 100)
        if top_holder < 20:
            score += 15
        elif top_holder < 35:
            score += 10
        elif top_holder < 50:
            score += 5
        
        # Contract verification
        if security_data.get('contract_verified', False):
            score += 10
        
        # Presence check
        if security_data.get('has_website', False):
            score += 3
        
        if security_data.get('has_social_links', False):
            score += 2
        
        # Honeypot check (deduct if true)
        if security_data.get('is_honeypot', False):
            score = 0  # Critical issue, set score to 0
        
        return score
    
    def _calculate_social_score(self, social_data: Dict[str, Any]) -> int:
        """
        Calculate overall social score from social metrics
        
        Args:
            social_data: Dictionary of social metrics
            
        Returns:
            Social score (0-100)
        """
        score = 0
        
        # Twitter metrics
        twitter_followers = social_data.get('twitter_followers', 0)
        if twitter_followers > 10000:
            score += 25
        elif twitter_followers > 5000:
            score += 20
        elif twitter_followers > 1000:
            score += 15
        elif twitter_followers > 500:
            score += 10
        elif twitter_followers > 100:
            score += 5
        
        # Twitter activity
        twitter_activity = social_data.get('twitter_activity', 0)
        if twitter_activity > 50:
            score += 15
        elif twitter_activity > 20:
            score += 10
        elif twitter_activity > 5:
            score += 5
        
        # Telegram metrics
        telegram_members = social_data.get('telegram_members', 0)
        if telegram_members > 5000:
            score += 20
        elif telegram_members > 2000:
            score += 15
        elif telegram_members > 1000:
            score += 10
        elif telegram_members > 500:
            score += 5
        
        # Telegram activity
        telegram_activity = social_data.get('telegram_activity', 0)
        if telegram_activity > 50:
            score += 10
        elif telegram_activity > 20:
            score += 5
        
        # Recent mentions
        mentions_24h = social_data.get('mentions_24h', 0)
        if mentions_24h > 1000:
            score += 20
        elif mentions_24h > 500:
            score += 15
        elif mentions_24h > 100:
            score += 10
        elif mentions_24h > 50:
            score += 5
        
        # Sentiment
        sentiment_score = social_data.get('sentiment_score', 0)
        if sentiment_score > 80:
            score += 10
        elif sentiment_score > 60:
            score += 5
        
        # Cap at 100
        return min(100, score)
    
    def _calculate_risk_level(self, token: Token) -> int:
        """
        Calculate risk level from token data
        
        Args:
            token: Token to calculate risk for
            
        Returns:
            Risk level (1-5, where 1 is lowest risk)
        """
        security_score = token.security_score or 0
        social_score = token.social_score or 0
        
        # Combine scores with weighted average (security is more important)
        combined_score = (security_score * 0.6) + (social_score * 0.4)
        
        # Map to risk levels
        if combined_score >= 85:
            return 1  # Very Low Risk
        elif combined_score >= 70:
            return 2  # Low Risk
        elif combined_score >= 50:
            return 3  # Medium Risk
        elif combined_score >= 30:
            return 4  # High Risk
        else:
            return 5  # Very High Risk

async def verify_pending_tokens(limit: int = 10):
    """
    Verify tokens that are pending verification
    
    Args:
        limit: Maximum number of tokens to verify
    """
    logger.info(f"Starting verification for up to {limit} tokens")
    
    with app.app_context():
        # Get unverified tokens
        tokens = Token.query.filter_by(
            verified=False, 
            signal_status="discovered"
        ).order_by(Token.discovery_time.desc()).limit(limit).all()
        
        if not tokens:
            logger.info("No tokens pending verification")
            return
        
        logger.info(f"Found {len(tokens)} tokens to verify")
        
        # Create verifier
        verifier = TokenVerifier()
        
        # Verify each token
        verified_count = 0
        for token in tokens:
            try:
                if await verifier.verify_token(token):
                    verified_count += 1
            except Exception as e:
                logger.error(f"Error verifying token {token.address}: {e}")
        
        logger.info(f"Verification complete. Verified {verified_count}/{len(tokens)} tokens")

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Verify discovered tokens')
    parser.add_argument('--limit', type=int, default=10,
                        help='Maximum number of tokens to verify')
    
    args = parser.parse_args()
    
    # Run the verification process
    asyncio.run(verify_pending_tokens(args.limit))

if __name__ == '__main__':
    main()
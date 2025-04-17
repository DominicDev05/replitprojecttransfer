"""
Final Verification Module

Performs final verification and scoring of tokens that passed all previous checks.
"""

import time
from datetime import datetime
from typing import List, Dict, Any, Optional, Set, Tuple

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.models.schemas import Token, TokenStatus, PipelineStage, AuditLog, TokenSnapshot, RejectionReason
from solana_token_discovery.database.mongodb.client import mongodb_client
from solana_token_discovery.api.birdeye.client import BirdEyeAPIClient

logger = Logger("final")

class FinalVerification:
    """
    Final verification and scoring of tokens that passed all previous checks.
    """
    
    def __init__(self):
        """Initialize the final verification component"""
        self.birdeye_client = BirdEyeAPIClient(pipeline="discovery")
        self.db = mongodb_client
        
        # Cache for tokens that were already checked
        self.checked_tokens: Set[str] = set()
        
        logger.info("Initialized final verification component")
    
    async def verify_tokens(self) -> Tuple[List[str], List[str]]:
        """
        Verify tokens that passed all previous verifications.
        
        Returns:
            Tuple of (accepted_tokens, rejected_tokens)
        """
        logger.info("Starting final verification")
        
        # Get social-verified tokens that haven't been fully verified yet
        tokens = self.db.get_tokens_by_status(TokenStatus.SOCIAL_VERIFIED, limit=20)
        tokens = [t for t in tokens if t['pipeline_stage'] == PipelineStage.FINAL_VERIFICATION]
        
        # Filter out tokens we already checked
        tokens_to_check = [
            token for token in tokens 
            if token['address'] not in self.checked_tokens
        ]
        
        if not tokens_to_check:
            logger.info("No new tokens to verify")
            return [], []
        
        accepted_tokens = []
        rejected_tokens = []
        
        for token_data in tokens_to_check:
            token_address = token_data['address']
            token_symbol = token_data['symbol']
            self.checked_tokens.add(token_address)
            
            # Get final verification metrics
            final_metrics = await self._get_final_metrics(token_address)
            
            # Skip if we couldn't get metrics
            if not final_metrics:
                continue
            
            # Update token with metrics
            self.db.update_token(token_address, final_metrics)
            
            # Calculate final score
            final_score, confidence_score = self._calculate_final_score(token_data, final_metrics)
            final_metrics['final_score'] = final_score
            final_metrics['confidence_score'] = confidence_score
            
            # Update token with final scores
            self.db.update_token(token_address, final_metrics)
            
            # Check if token passes final verification
            accepted, reason = self._check_final_criteria(token_address, final_score, confidence_score)
            
            if accepted:
                # Token passed final verification
                self.db.update_token_status(token_address, TokenStatus.FULLY_VERIFIED)
                self.db.update_token_pipeline_stage(token_address, PipelineStage.SIGNAL_GENERATION)
                accepted_tokens.append(token_address)
                
                # Create audit log
                audit_log = AuditLog(
                    action="final_verification_passed",
                    pipeline_stage=PipelineStage.FINAL_VERIFICATION,
                    token_address=token_address,
                    token_symbol=token_symbol,
                    details={
                        "final_score": final_score,
                        "confidence_score": confidence_score,
                        "volume_5min": final_metrics.get('volume_5min'),
                        "volume_change_24h": final_metrics.get('volume_change_24h')
                    }
                )
                self.db.insert_audit_log(audit_log)
                
                # Create token snapshot
                snapshot = TokenSnapshot(
                    token_address=token_address,
                    token_symbol=token_symbol,
                    pipeline_stage=PipelineStage.FINAL_VERIFICATION,
                    price_usd=final_metrics.get('price_usd'),
                    market_cap=final_metrics.get('market_cap'),
                    volume_5min=final_metrics.get('volume_5min'),
                    raw_data=final_metrics
                )
                self.db.insert_token_snapshot(snapshot)
                
                logger.info(
                    f"Token passed final verification",
                    token_address=token_address,
                    symbol=token_symbol,
                    final_score=final_score,
                    confidence_score=confidence_score
                )
            else:
                # Token failed final verification
                self.db.update_token_status(token_address, TokenStatus.REJECTED, reason)
                rejected_tokens.append(token_address)
                
                # Create audit log
                audit_log = AuditLog(
                    action="final_verification_rejected",
                    pipeline_stage=PipelineStage.FINAL_VERIFICATION,
                    token_address=token_address,
                    token_symbol=token_symbol,
                    details={
                        "rejection_reason": reason,
                        "final_score": final_score,
                        "confidence_score": confidence_score
                    }
                )
                self.db.insert_audit_log(audit_log)
                
                logger.info(
                    f"Token rejected in final verification",
                    token_address=token_address,
                    symbol=token_symbol,
                    reason=reason
                )
        
        logger.info(
            f"Final verification completed",
            total_checked=len(tokens_to_check),
            accepted=len(accepted_tokens),
            rejected=len(rejected_tokens)
        )
        
        return accepted_tokens, rejected_tokens
    
    async def _get_final_metrics(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get final verification metrics.
        
        Args:
            token_address: Token address
            
        Returns:
            Final metrics or None if error
        """
        try:
            # Get token metrics from BirdEye
            token_metrics = self.birdeye_client.calculate_token_metrics(token_address)
            
            # Get price history to calculate volume change
            price_history = self.birdeye_client.get_token_price_history(token_address, interval='5m', limit=12)
            
            # Calculate 5-minute volume
            volume_5min = 0
            if price_history and len(price_history) > 0:
                # Volume is in the first (most recent) data point
                volume_5min = float(price_history[0].get('v', 0))
            
            # Calculate 24h volume change
            volume_change_24h = 0
            if token_metrics.get('volume_24h') and token_metrics.get('volume_7d'):
                volume_24h = token_metrics.get('volume_24h')
                volume_7d = token_metrics.get('volume_7d')
                
                # Calculate average daily volume for previous 6 days
                if volume_7d > volume_24h:
                    avg_prior_daily_volume = (volume_7d - volume_24h) / 6
                    
                    # Calculate change relative to previous daily average
                    if avg_prior_daily_volume > 0:
                        volume_change_24h = ((volume_24h / avg_prior_daily_volume) - 1) * 100
            
            # Extract relevant metrics
            metrics = {
                'price_usd': token_metrics.get('price_usd', 0),
                'market_cap': token_metrics.get('market_cap', 0),
                'liquidity_usd': token_metrics.get('liquidity', 0),
                'volume_5min': volume_5min,
                'volume_24h': token_metrics.get('volume_24h', 0),
                'volume_change_24h': volume_change_24h,
                'holders_count': token_metrics.get('holders_count', 0),
                'top_holder_percentage': token_metrics.get('top_holder_percentage', 0)
            }
            
            return metrics
        except Exception as e:
            logger.error(
                f"Error getting final metrics",
                token_address=token_address,
                error=str(e)
            )
            return None
    
    def _calculate_final_score(self, token_data: Dict[str, Any], final_metrics: Dict[str, Any]) -> Tuple[float, float]:
        """
        Calculate final and confidence scores.
        
        Args:
            token_data: Token data from database
            final_metrics: Final metrics
            
        Returns:
            (final_score, confidence_score)
        """
        # Calculate final score components
        
        # 1. Market metrics (40%)
        market_cap = final_metrics.get('market_cap', 0)
        liquidity = final_metrics.get('liquidity_usd', 0)
        volume_24h = final_metrics.get('volume_24h', 0)
        volume_5min = final_metrics.get('volume_5min', 0)
        volume_change = final_metrics.get('volume_change_24h', 0)
        
        # Market cap score (0-10)
        if market_cap >= 1000000:  # >= $1M
            market_cap_score = 10
        elif market_cap >= 500000:  # >= $500K
            market_cap_score = 8
        elif market_cap >= 100000:  # >= $100K
            market_cap_score = 6
        elif market_cap >= 50000:  # >= $50K
            market_cap_score = 4
        elif market_cap > 0:
            market_cap_score = 2
        else:
            market_cap_score = 0
        
        # Liquidity score (0-10)
        if liquidity >= 150000:  # >= $150K
            liquidity_score = 10
        elif liquidity >= 100000:  # >= $100K
            liquidity_score = 8
        elif liquidity >= 50000:  # >= $50K
            liquidity_score = 6
        elif liquidity >= 25000:  # >= $25K
            liquidity_score = 4
        elif liquidity > 0:
            liquidity_score = 2
        else:
            liquidity_score = 0
        
        # Volume 24h score (0-10)
        if volume_24h >= 1000000:  # >= $1M
            volume_24h_score = 10
        elif volume_24h >= 500000:  # >= $500K
            volume_24h_score = 8
        elif volume_24h >= 100000:  # >= $100K
            volume_24h_score = 6
        elif volume_24h >= 50000:  # >= $50K
            volume_24h_score = 4
        elif volume_24h > 0:
            volume_24h_score = 2
        else:
            volume_24h_score = 0
        
        # Volume 5min score (0-5)
        if volume_5min >= 10000:  # >= $10K
            volume_5min_score = 5
        elif volume_5min >= 5000:  # >= $5K
            volume_5min_score = 4
        elif volume_5min >= 1000:  # >= $1K
            volume_5min_score = 3
        elif volume_5min >= 100:  # >= $100
            volume_5min_score = 2
        elif volume_5min > 0:
            volume_5min_score = 1
        else:
            volume_5min_score = 0
        
        # Volume change score (0-5)
        if volume_change >= 500:  # >= 500%
            volume_change_score = 5
        elif volume_change >= 200:  # >= 200%
            volume_change_score = 4
        elif volume_change >= 100:  # >= 100%
            volume_change_score = 3
        elif volume_change >= 50:  # >= 50%
            volume_change_score = 2
        elif volume_change > 0:
            volume_change_score = 1
        else:
            volume_change_score = 0
        
        # Calculate market metrics score (0-40)
        market_score = (
            market_cap_score * 0.25 + 
            liquidity_score * 0.25 + 
            volume_24h_score * 0.25 + 
            volume_5min_score * 0.15 + 
            volume_change_score * 0.1
        ) * 40 / 10
        
        # 2. Security metrics (30%)
        risk_level = token_data.get('risk_level', 5)
        security_score = token_data.get('security_score', 0)
        
        # Convert risk level to score (1-5 to 0-10, lower is better)
        risk_score = (6 - risk_level) * 2
        
        # Convert security score to 0-10 scale
        security_normalized = security_score / 10
        
        # Calculate security metrics score (0-30)
        security_metrics_score = (risk_score * 0.5 + security_normalized * 0.5) * 30 / 10
        
        # 3. Social metrics (30%)
        social_score = token_data.get('social_score', 0)
        sentiment_score = token_data.get('sentiment_score', 0)
        mention_count = token_data.get('mention_count_24h', 0)
        viral_score = token_data.get('viral_score', 0)
        
        # Normalize social score to 0-10
        social_normalized = social_score / 10
        
        # Mention count score (0-10)
        if mention_count >= 1000:
            mention_score = 10
        elif mention_count >= 500:
            mention_score = 8
        elif mention_count >= 100:
            mention_score = 6
        elif mention_count >= 50:
            mention_score = 4
        elif mention_count >= 10:
            mention_score = 2
        elif mention_count > 0:
            mention_score = 1
        else:
            mention_score = 0
        
        # Sentiment score normalized to 0-10
        sentiment_normalized = sentiment_score / 10
        
        # Viral score normalized to 0-10
        viral_normalized = viral_score / 10
        
        # Calculate social metrics score (0-30)
        social_metrics_score = (
            social_normalized * 0.4 + 
            mention_score * 0.3 + 
            sentiment_normalized * 0.15 + 
            viral_normalized * 0.15
        ) * 30 / 10
        
        # Calculate total final score (0-100)
        final_score = market_score + security_metrics_score + social_metrics_score
        
        # Calculate confidence score (0-100)
        # Base confidence on recent activity and market dynamics
        confidence_score = 0
        
        # Market cap in target range (25K-5M) gives confidence
        if 70000 <= market_cap <= 11000000:
            confidence_score += 20
        
        # Good liquidity range (25K-300K) gives confidence
        if 25000 <= liquidity <= 300000:
            confidence_score += 15
        
        # Recent 5-minute volume is critical for confidence
        if volume_5min >= 10000:
            confidence_score += 25
        elif volume_5min >= 5000:
            confidence_score += 20
        elif volume_5min >= 1000:
            confidence_score += 15
        elif volume_5min >= 100:
            confidence_score += 5
        
        # 24-hour volume change shows momentum
        if volume_change >= 200:
            confidence_score += 15
        elif volume_change >= 100:
            confidence_score += 10
        elif volume_change >= 50:
            confidence_score += 5
        
        # Low risk level (1-2) gives confidence
        if risk_level <= 2:
            confidence_score += 15
        
        # Social mentions show interest
        if mention_count >= 50:
            confidence_score += 10
        elif mention_count >= 10:
            confidence_score += 5
        
        # Make sure confidence doesn't exceed 100
        confidence_score = min(confidence_score, 100)
        
        return final_score, confidence_score
    
    def _check_final_criteria(self, token_address: str, final_score: float, confidence_score: float) -> Tuple[bool, Optional[str]]:
        """
        Check if token passes final criteria.
        
        Args:
            token_address: Token address
            final_score: Final score (0-100)
            confidence_score: Confidence score (0-100)
            
        Returns:
            (accepted, rejection_reason)
        """
        # Required confidence score
        if confidence_score < 70:
            return False, RejectionReason.FAILED_VERIFICATION
        
        # Token passed all checks
        return True, None

# Create a global final verification instance
final_verification = FinalVerification()
"""
Social Verification Module

Verifies social metrics of tokens to assess community interest and momentum.
"""

import time
from datetime import datetime
from typing import List, Dict, Any, Optional, Set, Tuple

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.models.schemas import Token, TokenStatus, PipelineStage, AuditLog, TokenSnapshot, RejectionReason
from solana_token_discovery.database.mongodb.client import mongodb_client
from solana_token_discovery.api.tweetscout.client import TweetScoutAPIClient

logger = Logger("social")

class SocialVerification:
    """
    Social verification of tokens to assess community interest and momentum.
    """

    def __init__(self):
        """Initialize the social verification component"""
        self.tweetscout_client = TweetScoutAPIClient()
        self.db = mongodb_client

        # Initialize verification criteria from settings
        self.min_social_score = settings.pipeline.min_social_score

        # Cache for tokens that were already checked
        self.checked_tokens: Set[str] = set()

        logger.info("Initialized social verification component", 
                   min_social_score=self.min_social_score)

    async def verify_tokens(self) -> Tuple[List[str], List[str]]:
        """
        Verify tokens that passed security verification.

        Returns:
            Tuple of (accepted_tokens, rejected_tokens)
        """
        logger.info("Starting social verification")

        # Get security-verified tokens that haven't been social verified yet
        tokens = self.db.get_tokens_by_status(TokenStatus.SECURITY_VERIFIED, limit=20)
        tokens = [t for t in tokens if t['pipeline_stage'] == PipelineStage.SOCIAL_VERIFICATION]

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

            # Get social metrics
            social_metrics = await self._get_social_metrics(token_address, token_symbol)

            # Skip if we couldn't get metrics
            if not social_metrics:
                continue

            # Update token with metrics
            self.db.update_token(token_address, social_metrics)

            # Check if token passes social verification
            accepted, reason = self._check_social_criteria(token_address, social_metrics)

            if accepted:
                # Token passed social verification
                self.db.update_token_status(token_address, TokenStatus.SOCIAL_VERIFIED)
                self.db.update_token_pipeline_stage(token_address, PipelineStage.FINAL_VERIFICATION)
                accepted_tokens.append(token_address)

                # Create audit log
                audit_log = AuditLog(
                    action="social_verification_passed",
                    pipeline_stage=PipelineStage.SOCIAL_VERIFICATION,
                    token_address=token_address,
                    token_symbol=token_symbol,
                    details={
                        "social_score": social_metrics.get('social_score'),
                        "mention_count_24h": social_metrics.get('mention_count_24h'),
                        "engagement_24h": social_metrics.get('engagement_24h'),
                        "sentiment_score": social_metrics.get('sentiment_score')
                    }
                )
                self.db.insert_audit_log(audit_log)

                # Create token snapshot
                snapshot = TokenSnapshot(
                    token_address=token_address,
                    token_symbol=token_symbol,
                    pipeline_stage=PipelineStage.SOCIAL_VERIFICATION,
                    social_score=social_metrics.get('social_score'),
                    mention_count_24h=social_metrics.get('mention_count_24h'),
                    raw_data=social_metrics
                )
                self.db.insert_token_snapshot(snapshot)

                logger.info(
                    f"Token passed social verification",
                    token_address=token_address,
                    symbol=token_symbol,
                    social_score=social_metrics.get('social_score')
                )
            else:
                # Token failed social verification
                self.db.update_token_status(token_address, TokenStatus.REJECTED, reason)
                rejected_tokens.append(token_address)

                # Create audit log
                audit_log = AuditLog(
                    action="social_verification_rejected",
                    pipeline_stage=PipelineStage.SOCIAL_VERIFICATION,
                    token_address=token_address,
                    token_symbol=token_symbol,
                    details={
                        "rejection_reason": reason,
                        "social_score": social_metrics.get('social_score'),
                        "mention_count_24h": social_metrics.get('mention_count_24h')
                    }
                )
                self.db.insert_audit_log(audit_log)

                logger.info(
                    f"Token rejected in social verification",
                    token_address=token_address,
                    symbol=token_symbol,
                    reason=reason
                )

        logger.info(
            f"Social verification completed",
            total_checked=len(tokens_to_check),
            accepted=len(accepted_tokens),
            rejected=len(rejected_tokens)
        )

        return accepted_tokens, rejected_tokens

    async def _get_social_metrics(self, token_address: str, token_symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get token social metrics.

        Args:
            token_address: Token address
            token_symbol: Token symbol

        Returns:
            Social metrics or None if error
        """
        try:
            # Get social metrics for token symbol
            try:
                social_data = await self.tweetscout_client.calculate_social_score(token_symbol)

                if not social_data:
                    logger.warning(f"No social data returned for {token_symbol}")
                    return self._fallback_social_scoring(token_symbol)

                # Extract relevant social metrics
                metrics = {
                    'social_score': social_data.get('total_social_score', 0),
                    'mention_count_24h': social_data.get('mention_count_24h', 0),
                    'engagement_24h': social_data.get('engagement_24h', 0),
                    'sentiment_score': social_data.get('sentiment_score', 0),
                    'momentum_score': social_data.get('momentum_score', 0),
                    'viral_score': social_data.get('viral_score', 0)
                }

                # Add debug logging
                logger.info(f"Social metrics for {token_symbol}: {metrics}")

                return metrics
            except Exception as e:
                logger.warning(
                    f"Error getting social metrics from TweetScout, using default values",
                    token_address=token_address,
                    token_symbol=token_symbol,
                    error=str(e)
                )

                # If API failed, use default metrics
                default_metrics = {
                    'social_score': 0,
                    'mention_count_24h': 0,
                    'engagement_24h': 0,
                    'sentiment_score': 0,
                    'momentum_score': 0,
                    'viral_score': 0
                }

                return default_metrics
        except Exception as e:
            logger.error(
                f"Error getting social metrics",
                token_address=token_address,
                token_symbol=token_symbol,
                error=str(e)
            )
            return None

    def _check_social_criteria(self, token_address: str, metrics: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Check if token passes social criteria.

        Args:
            token_address: Token address
            metrics: Social metrics

        Returns:
            (accepted, rejection_reason)
        """
        # Check social score
        social_score = metrics.get('social_score', 0)

        # For new tokens, we'll be more lenient with social scores
        # Many new tokens might not have social data yet
        if social_score < self.min_social_score:
            # If token has zero mentions, reject it
            mention_count = metrics.get('mention_count_24h', 0)
            if mention_count == 0:
                return False, RejectionReason.LOW_SOCIAL_SCORE

            # If token has some mentions but low score, still accept it
            # We'll do a final verification later
            logger.warning(
                f"Token has low social score but has some mentions, accepting for now",
                token_address=token_address,
                social_score=social_score,
                mention_count=mention_count
            )

        # Token passed all checks
        return True, None

    def _fallback_social_scoring(self, token_symbol: str) -> Dict[str, Any]:
        """
        Return default social metrics when TweetScout API fails.

        Args:
            token_symbol: Token symbol

        Returns:
            Default social metrics
        """
        logger.warning(f"Using fallback social scoring for {token_symbol}")
        return {
            'social_score': 0,
            'mention_count_24h': 0,
            'engagement_24h': 0,
            'sentiment_score': 0,
            'momentum_score': 0,
            'viral_score': 0
        }

# Create a global social verification instance
social_verification = SocialVerification()
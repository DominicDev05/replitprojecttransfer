"""
Security Verification Module

Performs security verification of tokens to identify potential risks.
"""

import time
from datetime import datetime
from typing import List, Dict, Any, Optional, Set, Tuple

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.models.schemas import Token, TokenStatus, PipelineStage, AuditLog, TokenSnapshot, RejectionReason
from solana_token_discovery.database.mongodb.client import mongodb_client
from solana_token_discovery.api.solscan.client import SolScanAPIClient

logger = Logger("security")

class SecurityVerification:
    """
    Security verification of tokens to identify potential risks.
    """
    
    def __init__(self):
        """Initialize the security verification component"""
        self.solscan_client = SolScanAPIClient(pipeline="discovery")
        self.db = mongodb_client
        
        # Initialize verification criteria from settings
        self.max_top_holder_percentage = settings.pipeline.max_top_holder_percentage
        self.max_risk_level = settings.pipeline.max_risk_level
        
        # Cache for tokens that were already checked
        self.checked_tokens: Set[str] = set()
        
        logger.info("Initialized security verification component", 
                   max_top_holder_percentage=self.max_top_holder_percentage,
                   max_risk_level=self.max_risk_level)
    
    async def verify_tokens(self) -> Tuple[List[str], List[str]]:
        """
        Verify tokens that passed initial filtering.
        
        Returns:
            Tuple of (accepted_tokens, rejected_tokens)
        """
        logger.info("Starting security verification")
        
        # Get tentative tokens that haven't been security verified yet
        tokens = self.db.get_tokens_by_status(TokenStatus.TENTATIVE, limit=20)
        tokens = [t for t in tokens if t['pipeline_stage'] == PipelineStage.SECURITY_VERIFICATION]
        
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
            self.checked_tokens.add(token_address)
            
            # Get security metrics
            security_metrics = await self._get_security_metrics(token_address)
            
            # Skip if we couldn't get metrics
            if not security_metrics:
                continue
            
            # Update token with metrics
            self.db.update_token(token_address, security_metrics)
            
            # Check if token passes security verification
            accepted, reason = self._check_security_criteria(token_address, security_metrics)
            
            if accepted:
                # Token passed security verification
                self.db.update_token_status(token_address, TokenStatus.SECURITY_VERIFIED)
                self.db.update_token_pipeline_stage(token_address, PipelineStage.SOCIAL_VERIFICATION)
                accepted_tokens.append(token_address)
                
                # Create audit log
                audit_log = AuditLog(
                    action="security_verification_passed",
                    pipeline_stage=PipelineStage.SECURITY_VERIFICATION,
                    token_address=token_address,
                    token_symbol=token_data['symbol'],
                    details={
                        "security_score": security_metrics.get('security_score'),
                        "risk_level": security_metrics.get('risk_level'),
                        "top_holder_percentage": security_metrics.get('top_holder_percentage'),
                        "mint_disabled": security_metrics.get('mint_disabled'),
                        "freeze_disabled": security_metrics.get('freeze_disabled')
                    }
                )
                self.db.insert_audit_log(audit_log)
                
                # Create token snapshot
                snapshot = TokenSnapshot(
                    token_address=token_address,
                    token_symbol=token_data['symbol'],
                    pipeline_stage=PipelineStage.SECURITY_VERIFICATION,
                    security_score=security_metrics.get('security_score'),
                    risk_level=security_metrics.get('risk_level'),
                    top_holder_percentage=security_metrics.get('top_holder_percentage'),
                    raw_data=security_metrics
                )
                self.db.insert_token_snapshot(snapshot)
                
                logger.info(
                    f"Token passed security verification",
                    token_address=token_address,
                    symbol=token_data['symbol'],
                    security_score=security_metrics.get('security_score'),
                    risk_level=security_metrics.get('risk_level')
                )
            else:
                # Token failed security verification
                self.db.update_token_status(token_address, TokenStatus.REJECTED, reason)
                rejected_tokens.append(token_address)
                
                # Create audit log
                audit_log = AuditLog(
                    action="security_verification_rejected",
                    pipeline_stage=PipelineStage.SECURITY_VERIFICATION,
                    token_address=token_address,
                    token_symbol=token_data['symbol'],
                    details={
                        "rejection_reason": reason,
                        "security_score": security_metrics.get('security_score'),
                        "risk_level": security_metrics.get('risk_level'),
                        "top_holder_percentage": security_metrics.get('top_holder_percentage'),
                        "mint_disabled": security_metrics.get('mint_disabled'),
                        "freeze_disabled": security_metrics.get('freeze_disabled')
                    }
                )
                self.db.insert_audit_log(audit_log)
                
                logger.info(
                    f"Token rejected in security verification",
                    token_address=token_address,
                    symbol=token_data['symbol'],
                    reason=reason
                )
        
        logger.info(
            f"Security verification completed",
            total_checked=len(tokens_to_check),
            accepted=len(accepted_tokens),
            rejected=len(rejected_tokens)
        )
        
        return accepted_tokens, rejected_tokens
    
    async def _get_security_metrics(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token security metrics with enhanced error handling and validation.
        
        Args:
            token_address: Token address
            
        Returns:
            Security metrics or None if error
        """
        try:
            # Implement retry mechanism
            max_retries = 3
            retry_delay = 2
            
            for attempt in range(max_retries):
                try:
                    # Get token security metrics from SolScan
                    security_metrics = await self.solscan_client.calculate_token_security_metrics(token_address)
                    
                    # Validate required fields
                    required_fields = ['security_score', 'risk_level', 'mint_disabled', 'freeze_disabled']
                    if not all(field in security_metrics for field in required_fields):
                        raise ValueError(f"Missing required fields in security metrics")
                        
                    # Normalize and validate scores
                    security_metrics['security_score'] = max(0, min(100, security_metrics.get('security_score', 0)))
                    security_metrics['risk_level'] = max(0, min(10, security_metrics.get('risk_level', 5)))
                    
                    return security_metrics
                    
                except Exception as e:
                    if attempt < max_retries - 1:
                        logger.warning(f"Retry {attempt + 1} for token {token_address}: {str(e)}")
                        await asyncio.sleep(retry_delay)
                    else:
                        raise
            
            # Extract relevant security metrics
            metrics = {
                'security_score': security_metrics.get('security_score', {}).get('total_score', 0),
                'risk_level': security_metrics.get('risk_level', 5),
                'mint_disabled': security_metrics.get('mint_disabled', False),
                'freeze_disabled': security_metrics.get('freeze_disabled', False),
                'token_age_hours': security_metrics.get('token_age_hours', 0),
                'top_holder_percentage': security_metrics.get('top_holder_percentage', 0),
                'holders_count': security_metrics.get('holders_count', 0),
                'creator_address': security_metrics.get('creator_address', '')
            }
            
            return metrics
        except Exception as e:
            logger.error(
                f"Error getting security metrics",
                token_address=token_address,
                error=str(e)
            )
            return None
    
    def _check_security_criteria(self, token_address: str, metrics: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Check if token passes security criteria.
        
        Args:
            token_address: Token address
            metrics: Security metrics
            
        Returns:
            (accepted, rejection_reason)
        """
        # 1. Check top holder percentage
        top_holder_percentage = metrics.get('top_holder_percentage', 100)
        if top_holder_percentage > self.max_top_holder_percentage:
            return False, RejectionReason.HIGH_HOLDER_CONCENTRATION
        
        # 2. Check if mint is disabled
        mint_disabled = metrics.get('mint_disabled', False)
        if not mint_disabled:
            return False, RejectionReason.MINT_ENABLED
        
        # 3. Check if freeze is disabled
        freeze_disabled = metrics.get('freeze_disabled', False)
        if not freeze_disabled:
            return False, RejectionReason.FREEZE_ENABLED
        
        # 4. Check risk level
        risk_level = metrics.get('risk_level', 5)
        if risk_level > self.max_risk_level:
            return False, RejectionReason.HIGH_RISK_LEVEL
        
        # Token passed all checks
        return True, None

# Create a global security verification instance
security_verification = SecurityVerification()
"""
Signal Security Monitor

Monitors and logs all signal attempts to prevent bypass pathways.
All signals must pass conviction scoring requirements.
"""

import logging
import time
import json
import os
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class SignalSecurityMonitor:
    """
    Monitors all signal sending attempts to prevent bypasses
    """
    
    def __init__(self):
        self.security_log = "signal_security.log"
        self.min_conviction_score = 7  # Minimum required conviction points
        
    def validate_signal_attempt(self, 
                               token_data: Dict[str, Any], 
                               sender_type: str,
                               conviction_score: Optional[int] = None) -> bool:
        """
        Validate that signal meets security requirements
        
        Args:
            token_data: Token data dictionary
            sender_type: Type of sender attempting signal
            conviction_score: Conviction score (required for legitimate signals)
            
        Returns:
            True if signal is authorized, False if blocked
        """
        try:
            token_name = token_data.get('name', 'Unknown')
            token_symbol = token_data.get('symbol', 'UNK')
            timestamp = datetime.now().isoformat()
            
            # Block all bypass attempts
            if sender_type in ['BYPASS_direct_test', 'direct_telegram_test', 'manual_bypass']:
                self._log_security_event(
                    "BLOCKED_BYPASS_ATTEMPT",
                    f"Blocked bypass signal for {token_name} ({token_symbol}) via {sender_type}",
                    token_data,
                    sender_type
                )
                logger.error(f"🚨 SECURITY BLOCK: Bypass attempt for {token_name} via {sender_type}")
                return False
            
            # Require conviction scoring for all legitimate signals
            if conviction_score is None:
                self._log_security_event(
                    "BLOCKED_NO_CONVICTION",
                    f"Blocked signal for {token_name} - no conviction score provided",
                    token_data,
                    sender_type
                )
                logger.error(f"🚨 SECURITY BLOCK: No conviction score for {token_name}")
                return False
            
            # Enforce minimum conviction threshold
            if conviction_score < self.min_conviction_score:
                self._log_security_event(
                    "BLOCKED_LOW_CONVICTION",
                    f"Blocked signal for {token_name} - conviction {conviction_score} < {self.min_conviction_score}",
                    token_data,
                    sender_type
                )
                logger.error(f"🚨 SECURITY BLOCK: Low conviction {conviction_score} for {token_name}")
                return False
            
            # Log approved signal
            self._log_security_event(
                "APPROVED_SIGNAL",
                f"Approved signal for {token_name} - conviction {conviction_score} via {sender_type}",
                token_data,
                sender_type
            )
            logger.info(f"✅ SECURITY APPROVED: {token_name} with conviction {conviction_score}")
            return True
            
        except Exception as e:
            logger.error(f"Security validation error: {e}")
            return False
    
    def _log_security_event(self, 
                           event_type: str, 
                           message: str, 
                           token_data: Dict[str, Any],
                           sender_type: str) -> None:
        """Log security event to file"""
        try:
            event = {
                'timestamp': datetime.now().isoformat(),
                'event_type': event_type,
                'message': message,
                'token_name': token_data.get('name', 'Unknown'),
                'token_symbol': token_data.get('symbol', 'UNK'),
                'token_address': token_data.get('address', ''),
                'sender_type': sender_type,
                'conviction_score': token_data.get('conviction_score', 0),
                'market_cap': token_data.get('market_cap', 0)
            }
            
            with open(self.security_log, 'a') as f:
                f.write(json.dumps(event) + '\n')
                
        except Exception as e:
            logger.error(f"Failed to log security event: {e}")

# Global security monitor instance
security_monitor = SignalSecurityMonitor()

def validate_signal_security(token_data: Dict[str, Any], 
                           sender_type: str,
                           conviction_score: Optional[int] = None) -> bool:
    """
    Global function to validate signal security
    
    Args:
        token_data: Token data dictionary
        sender_type: Type of sender
        conviction_score: Conviction score (required)
        
    Returns:
        True if signal is authorized, False if blocked
    """
    return security_monitor.validate_signal_attempt(token_data, sender_type, conviction_score)
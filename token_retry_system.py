#!/usr/bin/env python3
"""
Token Retry System with Smart Cooldowns

Allows tokens that failed MC/volume checks to retry after cooldown periods:
- Attempt 1: Immediate processing
- Attempt 2: After 15 minutes  
- Attempt 3: After 20 minutes from attempt 2
- Attempt 4: After 1 hour from attempt 3
- After 3 attempts: Permanent rejection

This prevents missing early tokens that grow into the sweet spot.
"""

import json
import time
import os
import logging
from typing import Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)

RETRY_FILE = "token_retry_memory.json"

class TokenRetrySystem:
    """Manages token retry attempts with smart cooldown periods"""
    
    def __init__(self):
        # EXPERT OPTIMIZED: Progressive cooldown periods for token maturation
        self.cooldowns = {
            1: 15 * 60,    # 15 minutes after first rejection (token needs time to mature)
            2: 60 * 60,    # 1 hour after second rejection (allow significant development)
            3: 3 * 60 * 60 # 3 hours after third rejection (final chance for late bloomers)
        }
        self.max_attempts = 4  # Initial + 3 retries: 15min, 1hr, 3hr for maximum opportunity capture
        
        # Permanent block reasons (tokens that should NEVER be retried)
        self.permanent_block_reasons = [
            "VOLUME_MANIPULATION",
            "SECURITY_CRITICAL",
            "RUG_PULL_DETECTED"
        ]
        
    def load_retry_memory(self) -> Dict[str, Dict]:
        """Load retry memory from file"""
        try:
            if os.path.exists(RETRY_FILE):
                with open(RETRY_FILE, 'r') as f:
                    memory = json.load(f)
                
                # Clean expired entries (older than 48 hours)
                current_time = time.time()
                cutoff_time = current_time - (48 * 60 * 60)  # 48 hours ago
                
                cleaned_memory = {}
                for token_address, retry_data in memory.items():
                    # ALWAYS keep permanent blocks (volume manipulation, security critical)
                    if retry_data.get('permanent_block', False):
                        cleaned_memory[token_address] = retry_data
                    # Keep if last attempt was within 48 hours or still has attempts left
                    elif retry_data.get('last_attempt_time', 0) > cutoff_time and retry_data.get('attempts', 0) < self.max_attempts:
                        cleaned_memory[token_address] = retry_data
                
                return cleaned_memory
            else:
                return {}
        except Exception as e:
            logger.error(f"Error loading retry memory: {e}")
            return {}
    
    def save_retry_memory(self, memory: Dict[str, Dict]):
        """Save retry memory to file"""
        try:
            with open(RETRY_FILE, 'w') as f:
                json.dump(memory, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving retry memory: {e}")
    
    def should_process_token(self, token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Check if token should be processed based on retry logic
        
        Returns:
            (should_process: bool, reason: str)
        """
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        if not token_address:
            return False, "No token address provided"
        
        memory = self.load_retry_memory()
        
        # If token not in retry memory, allow processing (first attempt)
        if token_address not in memory:
            logger.info(f"🆕 [RetrySystem] First attempt for {token_name} - allowing processing")
            return True, "First attempt"
        
        retry_data = memory[token_address]
        attempts = retry_data.get('attempts', 0)
        last_attempt_time = retry_data.get('last_attempt_time', 0)
        is_permanent_block = retry_data.get('permanent_block', False)
        permanent_block_reason = retry_data.get('permanent_block_reason', '')
        current_time = time.time()
        
        # Check if permanently blocked (volume manipulation, security critical, etc.)
        if is_permanent_block:
            logger.warning(f"⛔ [RetrySystem] {token_name} PERMANENTLY BLOCKED - {permanent_block_reason}")
            return False, f"Permanently blocked: {permanent_block_reason}"
        
        # If exceeded max attempts, permanently block
        if attempts >= self.max_attempts:
            logger.info(f"🚫 [RetrySystem] {token_name} exceeded {self.max_attempts} attempts - permanently blocked")
            return False, f"Exceeded {self.max_attempts} attempts"
        
        # Check if cooldown period has passed
        required_cooldown = self.cooldowns.get(attempts, 0)
        time_since_last = current_time - last_attempt_time
        
        if time_since_last >= required_cooldown:
            logger.info(f"⏰ [RetrySystem] Cooldown passed for {token_name} (attempt {attempts + 1}) - allowing retry")
            return True, f"Retry attempt {attempts + 1}"
        else:
            remaining_cooldown = required_cooldown - time_since_last
            remaining_minutes = remaining_cooldown / 60
            logger.debug(f"⏳ [RetrySystem] {token_name} still in cooldown - {remaining_minutes:.1f}m remaining")
            return False, f"Cooldown active - {remaining_minutes:.1f}m remaining"
    
    def record_rejection(self, token_data: Dict[str, Any], rejection_reason: str):
        """Record a token rejection and update retry tracking"""
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        if not token_address:
            return
        
        memory = self.load_retry_memory()
        current_time = time.time()
        
        if token_address in memory:
            # Update existing retry data
            memory[token_address]['attempts'] += 1
            memory[token_address]['last_attempt_time'] = current_time
            memory[token_address]['last_rejection_reason'] = rejection_reason
            memory[token_address]['rejection_history'].append({
                'time': current_time,
                'reason': rejection_reason
            })
        else:
            # Create new retry data
            memory[token_address] = {
                'token_name': token_name,
                'attempts': 1,
                'last_attempt_time': current_time,
                'first_attempt_time': current_time,
                'last_rejection_reason': rejection_reason,
                'rejection_history': [{
                    'time': current_time,
                    'reason': rejection_reason
                }]
            }
        
        attempts = memory[token_address]['attempts']
        
        if attempts < self.max_attempts:
            next_cooldown = self.cooldowns.get(attempts, 0)
            next_retry_time = current_time + next_cooldown
            logger.info(f"📝 [RetrySystem] Recorded rejection #{attempts} for {token_name}: {rejection_reason}")
            logger.info(f"⏰ [RetrySystem] Next retry in {next_cooldown/60:.0f}m at {time.strftime('%H:%M:%S', time.localtime(next_retry_time))}")
        else:
            logger.info(f"🚫 [RetrySystem] {token_name} permanently blocked after {attempts} attempts")
        
        self.save_retry_memory(memory)
    
    def record_permanent_block(self, token_data: Dict[str, Any], block_reason: str):
        """
        Permanently block a token from retry system (e.g., volume manipulation, security critical)
        
        Args:
            token_data: Token information
            block_reason: Reason for permanent block
        """
        token_address = token_data.get('address', '')
        token_name = token_data.get('name', 'Unknown')
        
        if not token_address:
            return
        
        memory = self.load_retry_memory()
        current_time = time.time()
        
        # Mark as permanently blocked with max attempts exceeded
        memory[token_address] = {
            'token_name': token_name,
            'attempts': self.max_attempts,  # Max attempts = permanent block
            'last_attempt_time': current_time,
            'first_attempt_time': current_time,
            'last_rejection_reason': block_reason,
            'permanent_block': True,
            'permanent_block_reason': block_reason,
            'rejection_history': [{
                'time': current_time,
                'reason': block_reason,
                'permanent': True
            }]
        }
        
        logger.warning(f"🚫 [RetrySystem] PERMANENTLY BLOCKED: {token_name} - {block_reason}")
        logger.info(f"⛔ [RetrySystem] {token_name} will NEVER be retried")
        
        self.save_retry_memory(memory)
    
    def get_retry_stats(self) -> Dict[str, Any]:
        """Get statistics about retry system usage"""
        memory = self.load_retry_memory()
        
        if not memory:
            return {
                'total_tokens': 0,
                'active_retries': 0,
                'permanently_blocked': 0,
                'awaiting_retry': 0
            }
        
        current_time = time.time()
        active_retries = 0
        permanently_blocked = 0
        awaiting_retry = 0
        
        for token_address, retry_data in memory.items():
            attempts = retry_data.get('attempts', 0)
            last_attempt_time = retry_data.get('last_attempt_time', 0)
            is_permanent = retry_data.get('permanent_block', False)
            
            if attempts >= self.max_attempts or is_permanent:
                permanently_blocked += 1
            else:
                required_cooldown = self.cooldowns.get(attempts, 0)
                time_since_last = current_time - last_attempt_time
                
                if time_since_last >= required_cooldown:
                    active_retries += 1  # Ready for retry
                else:
                    awaiting_retry += 1  # Still in cooldown
        
        return {
            'total_tokens': len(memory),
            'active_retries': active_retries,
            'permanently_blocked': permanently_blocked,
            'awaiting_retry': awaiting_retry
        }

# Global singleton instance
retry_system = TokenRetrySystem()
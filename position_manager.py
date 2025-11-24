#!/usr/bin/env python3
"""
Unified Position Manager - AI Consensus System
===============================================

This module coordinates Entry AI and Exit AI to prevent conflicting signals.
Before sending a BUY signal, both AIs must agree the token is worth holding.

OPTION A (CHOSEN): Simple Consensus - No Conviction Tiers
- Entry AI evaluates token and assigns confidence (0-100%)
- Exit AI pre-checks token as if it just bought: "Would I hold this?"
- Both must be reasonably aligned (gap < 25 points)
- Prevents immediate 1-2 minute sells from AI conflict

BENEFITS:
- Stops buying tokens that Exit AI would immediately sell
- Preserves partial exits and rug protection
- Simple, explainable logic
- No unproven "conviction tier" concept
"""

import logging
import json
from typing import Dict, Any, Optional, Tuple
from datetime import datetime
from models import db, app

logger = logging.getLogger(__name__)

class PositionManager:
    """
    Manages position lifecycle with AI consensus gating.
    
    Workflow:
    1. Entry AI analyzes token → confidence + reasoning
    2. PositionManager calls Exit AI pre-check → confidence + reasoning
    3. Compare: if gap > 25 points, REJECT (conflicting AIs)
    4. If aligned, APPROVE → send signal
    5. Save PositionContext to database for monitoring
    """
    
    def __init__(self):
        self.consensus_gap_threshold = 35.0  # Maximum acceptable difference in confidence
        logger.info("🤝 Position Manager initialized - AI Consensus active")
    
    def build_context(self, 
                     token_data: Dict[str, Any],
                     entry_ai_result: Dict[str, Any],
                     conviction_score: int) -> Dict[str, Any]:
        """
        Build PositionContext from Entry AI analysis.
        
        Args:
            token_data: Raw token data (market cap, liquidity, etc.)
            entry_ai_result: Result from SuperAIEngine.analyze_token()
                           Contains: signal_type, confidence, ai_reasoning
            conviction_score: Decision maker conviction score (0-12)
        
        Returns:
            PositionContext dictionary
        """
        context = {
            'token_address': token_data.get('address', ''),
            'token_name': token_data.get('name', ''),
            'token_symbol': token_data.get('symbol', ''),
            
            # Entry AI analysis
            'entry_signal_type': entry_ai_result.get('signal_type', 'UNKNOWN'),
            'entry_confidence': entry_ai_result.get('confidence', 0),
            'entry_reasoning': entry_ai_result.get('ai_reasoning', ''),
            'conviction_score': conviction_score,
            
            # Token metrics at entry
            'entry_market_cap': token_data.get('market_cap', 0),
            'entry_liquidity': token_data.get('liquidity', 0),
            'entry_price': token_data.get('current_price', 0),
            'entry_volume_24h': token_data.get('volume_24h', 0),
            
            # Consensus state (to be filled by evaluate_consensus)
            'consensus_state': 'pending',
            'consensus_gap': None,
            'exit_precheck_confidence': None,
            'exit_precheck_reasoning': None,
            
            # Metadata
            'created_at': datetime.utcnow().isoformat(),
            'is_active': True
        }
        
        return context
    
    def evaluate_consensus(self,
                          position_context: Dict[str, Any],
                          token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Evaluate if Entry AI and Exit AI agree on this token.
        
        Args:
            position_context: Context built from Entry AI
            token_data: Current token data for Exit AI evaluation
        
        Returns:
            (approved: bool, updated_context: dict)
        """
        try:
            entry_confidence = position_context['entry_confidence']
            entry_reasoning = position_context['entry_reasoning']
            token_name = position_context.get('token_name', 'Unknown')
            
            logger.info(f"🤝 [CONSENSUS CHECK] Evaluating {token_name}")
            logger.info(f"   Entry AI Confidence: {entry_confidence:.1f}%")
            logger.info(f"   Entry Reasoning: {entry_reasoning[:100]}...")
            
            # Call Exit AI to pre-check this token
            exit_result = self._call_exit_ai_precheck(token_data, position_context)
            
            exit_confidence = exit_result['confidence']
            exit_reasoning = exit_result['reasoning']
            would_hold = exit_result['would_hold']
            
            logger.info(f"   Exit AI Confidence: {exit_confidence:.1f}%")
            logger.info(f"   Exit AI Would Hold: {would_hold}")
            logger.info(f"   Exit Reasoning: {exit_reasoning[:100]}...")
            
            # Calculate consensus gap
            consensus_gap = abs(entry_confidence - exit_confidence)
            
            logger.info(f"   Consensus Gap: {consensus_gap:.1f} points")
            
            # Update context with Exit AI results
            position_context['exit_precheck_confidence'] = exit_confidence
            position_context['exit_precheck_reasoning'] = exit_reasoning
            position_context['consensus_gap'] = consensus_gap
            
            # Decision logic: OPTION A - Simple Consensus
            # Rule 1: Exit AI must be willing to hold (most important)
            if not would_hold:
                position_context['consensus_state'] = 'rejected'
                
                logger.warning(f"❌ [CONSENSUS REJECTED] {token_name}")
                logger.warning(f"   Exit AI would NOT HOLD this token")
                logger.warning(f"   Entry AI: {entry_confidence:.1f}% → {entry_reasoning[:80]}")
                logger.warning(f"   Exit AI: {exit_confidence:.1f}% (would_hold=False) → {exit_reasoning[:80]}")
                
                # Structured logging for production monitoring
                self._log_consensus_decision(
                    approved=False,
                    position_context=position_context,
                    reason=f"Exit AI would_hold=False (Exit confidence: {exit_confidence:.1f}%)"
                )
                
                return False, position_context
            
            # Rule 2: Confidence gap must be reasonable
            if consensus_gap > self.consensus_gap_threshold:
                # AIs disagree too much on confidence level
                position_context['consensus_state'] = 'rejected'
                
                logger.warning(f"❌ [CONSENSUS REJECTED] {token_name}")
                logger.warning(f"   Gap {consensus_gap:.1f} > threshold {self.consensus_gap_threshold}")
                logger.warning(f"   Entry AI: {entry_confidence:.1f}% → {entry_reasoning[:80]}")
                logger.warning(f"   Exit AI: {exit_confidence:.1f}% → {exit_reasoning[:80]}")
                
                # Structured logging for production monitoring
                self._log_consensus_decision(
                    approved=False,
                    position_context=position_context,
                    reason=f"Gap {consensus_gap:.1f} > {self.consensus_gap_threshold}"
                )
                
                return False, position_context
            
            # Both rules passed: Exit AI would hold AND confidence gap is acceptable
            position_context['consensus_state'] = 'approved'
            
            logger.info(f"✅ [CONSENSUS APPROVED] {token_name}")
            logger.info(f"   Exit AI: would_hold=True, confidence {exit_confidence:.1f}%")
            logger.info(f"   Entry AI: confidence {entry_confidence:.1f}%")
            logger.info(f"   Gap {consensus_gap:.1f} ≤ threshold {self.consensus_gap_threshold}")
            logger.info(f"   Both AIs agree this token is worth holding")
            
            # Structured logging for production monitoring
            self._log_consensus_decision(
                approved=True,
                position_context=position_context,
                reason=f"Exit AI would_hold=True, gap {consensus_gap:.1f} within threshold"
            )
            
            return True, position_context
            
        except Exception as e:
            logger.error(f"❌ [CONSENSUS ERROR] Failed to evaluate consensus: {e}", exc_info=True)
            
            # On error, default to REJECT to be safe
            position_context['consensus_state'] = 'error'
            position_context['consensus_gap'] = None
            
            return False, position_context
    
    def _call_exit_ai_precheck(self, 
                               token_data: Dict[str, Any],
                               position_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Call Exit AI to evaluate token at entry (pre-check).
        
        This simulates "I just bought this token, would I hold it?"
        
        Args:
            token_data: Current token data
            position_context: Entry AI context
        
        Returns:
            {
                'confidence': float (0-100),
                'reasoning': str,
                'would_hold': bool
            }
        """
        try:
            # Import here to avoid circular dependency
            from ai_exit_decision_engine import exit_decision_engine
            
            # Call Exit AI's new pre-check function
            result = exit_decision_engine.evaluate_entry_candidate(
                token_data=token_data,
                entry_context=position_context
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Error calling Exit AI pre-check: {e}", exc_info=True)
            
            # Default to cautious response on error
            return {
                'confidence': 40.0,
                'reasoning': f"Exit AI error: {str(e)}",
                'would_hold': False
            }
    
    def save_position_context(self, position_context: Dict[str, Any]) -> bool:
        """
        Save PositionContext to database.
        
        Args:
            position_context: Context dictionary
        
        Returns:
            Success status
        """
        try:
            from models import PositionContext
            
            # Create database record
            pc = PositionContext(
                token_address=position_context['token_address'],
                token_name=position_context.get('token_name', ''),
                token_symbol=position_context.get('token_symbol', ''),
                entry_signal_type=position_context['entry_signal_type'],
                entry_confidence=position_context['entry_confidence'],
                entry_reasoning=position_context['entry_reasoning'],
                conviction_score=position_context['conviction_score'],
                entry_market_cap=position_context.get('entry_market_cap', 0),
                entry_liquidity=position_context.get('entry_liquidity', 0),
                entry_price=position_context.get('entry_price', 0),
                consensus_state=position_context['consensus_state'],
                consensus_gap=position_context.get('consensus_gap'),
                exit_precheck_confidence=position_context.get('exit_precheck_confidence'),
                exit_precheck_reasoning=position_context.get('exit_precheck_reasoning'),
                is_active=position_context.get('is_active', True),
                
                # 🌙 Moonshot Detection - Initialize with defaults (will be updated during monitoring)
                moonshot_confidence=position_context.get('moonshot_confidence', 0.0),
                moonshot_classification=position_context.get('moonshot_classification', 'PENDING'),
                moonshot_reasoning=position_context.get('moonshot_reasoning', 'Not yet analyzed'),
                buyback_depth_score=position_context.get('buyback_depth_score', 0.0),
                volume_acceleration_score=position_context.get('volume_acceleration_score', 0.0),
                holder_accumulation_score=position_context.get('holder_accumulation_score', 0.0),
                social_velocity_score=position_context.get('social_velocity_score', 0.0),
                momentum_persistence_score=position_context.get('momentum_persistence_score', 0.0),
                
                # 📊 Volatility & Real-Time Tracking
                volatility_regime=position_context.get('volatility_regime', 'NORMAL'),
                current_roi=position_context.get('current_roi', 0.0),
                max_roi_pct=position_context.get('max_roi_pct', 0.0),
                dump_from_ath_pct=position_context.get('dump_from_ath_pct', 0.0),
                time_in_trade_minutes=position_context.get('time_in_trade_minutes', 0.0)
            )
            
            with app.app_context():
                db.session.add(pc)
                db.session.flush()  # Write to PostgreSQL buffer
                db.session.commit()  # 🔥 CRITICAL FIX: Commit transaction to persist data!
            
            logger.info(f"✅ Saved PositionContext for {position_context['token_name']}")
            logger.info(f"   Moonshot: {position_context.get('moonshot_classification', 'PENDING')} ({position_context.get('moonshot_confidence', 0.0):.0%})")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to save PositionContext: {e}", exc_info=True)
            try:
                db.session.rollback()
            except:
                pass
            return False
    
    def _log_consensus_decision(self, 
                               approved: bool, 
                               position_context: Dict[str, Any],
                               reason: str):
        """
        Log consensus decision in structured format for production monitoring.
        
        User can grep production logs for:
        - "CONSENSUS_APPROVED" to see approved tokens
        - "CONSENSUS_REJECTED" to see rejected tokens
        """
        decision_type = "CONSENSUS_APPROVED" if approved else "CONSENSUS_REJECTED"
        
        log_data = {
            'decision': decision_type,
            'token_address': position_context.get('token_address', ''),
            'token_name': position_context.get('token_name', ''),
            'token_symbol': position_context.get('token_symbol', ''),
            'entry_confidence': position_context.get('entry_confidence', 0),
            'exit_precheck_confidence': position_context.get('exit_precheck_confidence', 0),
            'consensus_gap': position_context.get('consensus_gap', 0),
            'conviction_score': position_context.get('conviction_score', 0),
            'reason': reason,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # Structured JSON log for easy parsing in production
        log_json = json.dumps(log_data, indent=None)
        
        if approved:
            logger.info(f"🟢 {decision_type}: {log_json}")
        else:
            logger.warning(f"🔴 {decision_type}: {log_json}")
        
        # Also log to production logger if available
        try:
            from production_logger import production_logger as prod_log
            if approved:
                prod_log.info(f"{decision_type}: {log_json}")
            else:
                prod_log.warning(f"{decision_type}: {log_json}")
        except:
            pass  # Production logger not required

# Global instance
position_manager = PositionManager()

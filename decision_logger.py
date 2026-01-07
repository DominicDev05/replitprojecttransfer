"""
🔥 UNIFIED DECISION LOGGER (Jan 7, 2026)
=========================================
Non-negotiable requirement: Every token decision must be traceable in 10 seconds.

Format: [TOKEN | STAGE | DECISION | REASON]

Stages:
- DISCOVERY: Token found and initial filtering
- SECURITY: Holder analysis, cluster detection, LP verification
- ENTRY_GATE: RSI, structure, continuation, pump speed checks
- MONITORING: Position opened, tracking started
- EXIT: TP, stop-loss, or other exit decision

Decisions:
- ✅ PASS: Token passed this stage
- ❌ BLOCK: Token blocked at this stage
- ⚠️ CONDITIONAL: Token passed with risk flag
- 🔴 EXIT: Position closed
- 🟢 HOLD: Position held (with reason)
"""

import logging
from datetime import datetime
from typing import Optional, Dict, Any

logger = logging.getLogger(__name__)


class DecisionLogger:
    """
    Unified decision logging for the trading system.
    Provides consistent, queryable decision trails for every token.
    """
    
    # Stage constants
    DISCOVERY = "DISCOVERY"
    SECURITY = "SECURITY"
    CLUSTER = "CLUSTER"
    ENTRY_GATE = "ENTRY_GATE"
    MONITORING = "MONITORING"
    EXIT = "EXIT"
    
    # Sub-stages for granular tracking
    HOLDER_GATE = "HOLDER_GATE"
    CLUSTER_DETECTION = "CLUSTER_DETECTION"
    RSI_GATE = "RSI_GATE"
    STRUCTURE_GATE = "STRUCTURE_GATE"
    WYCKOFF_GATE = "WYCKOFF_GATE"
    CONTINUATION_GATE = "CONTINUATION_GATE"
    PUMP_SPEED_GATE = "PUMP_SPEED_GATE"
    LP_VERIFICATION = "LP_VERIFICATION"
    
    # Exit sub-stages
    LAYER_0 = "LAYER_0"
    LAYER_1 = "LAYER_1"
    LAYER_2 = "LAYER_2"
    LAYER_3 = "LAYER_3"
    FAILSAFE = "FAILSAFE"
    
    # Decision constants
    PASS = "✅ PASS"
    BLOCK = "❌ BLOCK"
    CONDITIONAL = "⚠️ CONDITIONAL"
    EXIT_TP = "🔴 TP"
    EXIT_SL = "🔴 STOP-LOSS"
    EXIT_FORCE = "🔴 FORCE EXIT"
    HOLD = "🟢 HOLD"
    
    @staticmethod
    def format_token_id(token_address: str, token_name: Optional[str] = None) -> str:
        """Format token identifier for logging (name or truncated address)"""
        if token_name and token_name != "Unknown":
            return token_name
        return token_address[:8] if token_address else "UNKNOWN"
    
    @classmethod
    def log_decision(
        cls,
        token_id: str,
        stage: str,
        decision: str,
        reason: str,
        details: Optional[Dict[str, Any]] = None,
        level: str = "info"
    ):
        """
        Log a unified decision for a token.
        
        Args:
            token_id: Token name or address (will be truncated if address)
            stage: Pipeline stage (DISCOVERY, SECURITY, ENTRY_GATE, etc.)
            decision: Decision made (PASS, BLOCK, EXIT_TP, etc.)
            reason: Human-readable reason for the decision
            details: Optional dict with additional context
            level: Log level (info, warning, error)
        """
        # Format the main decision line
        log_line = f"[{token_id} | {stage} | {decision}] {reason}"
        
        # Choose log level
        if level == "error" or "BLOCK" in decision or "STOP-LOSS" in decision or "FORCE EXIT" in decision:
            logger.error(log_line)
        elif level == "warning" or "CONDITIONAL" in decision:
            logger.warning(log_line)
        else:
            logger.info(log_line)
        
        # Log details if provided
        if details:
            detail_str = " | ".join([f"{k}={v}" for k, v in details.items()])
            logger.debug(f"    └─ Details: {detail_str}")
    
    @classmethod
    def discovery_pass(cls, token_id: str, reason: str, details: Optional[Dict] = None):
        """Token passed discovery stage"""
        cls.log_decision(token_id, cls.DISCOVERY, cls.PASS, reason, details)
    
    @classmethod
    def discovery_block(cls, token_id: str, reason: str, details: Optional[Dict] = None):
        """Token blocked at discovery stage"""
        cls.log_decision(token_id, cls.DISCOVERY, cls.BLOCK, reason, details, level="warning")
    
    @classmethod
    def security_pass(cls, token_id: str, sub_stage: str, reason: str, details: Optional[Dict] = None):
        """Token passed a security check"""
        cls.log_decision(token_id, f"SECURITY | {sub_stage}", cls.PASS, reason, details)
    
    @classmethod
    def security_block(cls, token_id: str, sub_stage: str, reason: str, details: Optional[Dict] = None):
        """Token blocked at a security check"""
        cls.log_decision(token_id, f"SECURITY | {sub_stage}", cls.BLOCK, reason, details, level="error")
    
    @classmethod
    def security_conditional(cls, token_id: str, sub_stage: str, reason: str, details: Optional[Dict] = None):
        """Token passed security with risk flag"""
        cls.log_decision(token_id, f"SECURITY | {sub_stage}", cls.CONDITIONAL, reason, details, level="warning")
    
    @classmethod
    def cluster_block(cls, token_id: str, cluster_type: str, wallet_count: int, 
                      percentage: float, source: str = "", details: Optional[Dict] = None):
        """
        Log cluster detection block with standardized format.
        
        Format: [TOKEN | SECURITY | CLUSTER | ❌ BLOCK] TYPE_X: N wallets control XX.X%
        """
        reason = f"{cluster_type}: {wallet_count} wallets control {percentage:.1%}"
        if source:
            reason += f" (source: {source[:8]}...)"
        
        all_details = {
            "cluster_type": cluster_type,
            "wallet_count": wallet_count,
            "percentage": f"{percentage:.1%}",
        }
        if source:
            all_details["source"] = source[:16]
        if details:
            all_details.update(details)
        
        cls.log_decision(token_id, f"SECURITY | {cls.CLUSTER}", cls.BLOCK, reason, all_details, level="error")
    
    @classmethod
    def entry_gate_pass(cls, token_id: str, gate_name: str, reason: str, details: Optional[Dict] = None):
        """Token passed an entry gate"""
        cls.log_decision(token_id, f"ENTRY | {gate_name}", cls.PASS, reason, details)
    
    @classmethod
    def entry_gate_block(cls, token_id: str, gate_name: str, reason: str, details: Optional[Dict] = None):
        """Token blocked at an entry gate"""
        cls.log_decision(token_id, f"ENTRY | {gate_name}", cls.BLOCK, reason, details, level="error")
    
    @classmethod
    def monitoring_started(cls, token_id: str, entry_price: float, details: Optional[Dict] = None):
        """Position opened, monitoring started"""
        reason = f"Entry at ${entry_price:.8f}"
        cls.log_decision(token_id, cls.MONITORING, "🟢 STARTED", reason, details)
    
    @classmethod
    def exit_tp(cls, token_id: str, layer: str, roi: float, reason: str, details: Optional[Dict] = None):
        """Take profit executed"""
        full_reason = f"ROI {roi:.1f}% - {reason}"
        cls.log_decision(token_id, f"EXIT | {layer}", cls.EXIT_TP, full_reason, details)
    
    @classmethod
    def exit_stop_loss(cls, token_id: str, layer: str, roi: float, threshold: float, 
                       details: Optional[Dict] = None):
        """Stop-loss executed"""
        reason = f"ROI {roi:.1f}% <= {threshold:.0f}% threshold"
        cls.log_decision(token_id, f"EXIT | {layer}", cls.EXIT_SL, reason, details, level="error")
    
    @classmethod
    def exit_force(cls, token_id: str, roi: float, token_age_minutes: int = 0, 
                   details: Optional[Dict] = None):
        """Failsafe force exit executed"""
        # Handle dict passed as roi (backwards compatibility)
        if isinstance(roi, dict):
            details = roi
            roi = float(details.get('roi', 0))
            token_age_minutes = int(details.get('age_min', 0))
        # Ensure proper types
        try:
            roi = float(roi)
            token_age_minutes = int(token_age_minutes)
        except (ValueError, TypeError):
            roi = 0.0
            token_age_minutes = 0
        reason = f"ROI {roi:.1f}% at {token_age_minutes}min age - FAILSAFE TRIGGERED"
        cls.log_decision(token_id, f"EXIT | {cls.FAILSAFE}", cls.EXIT_FORCE, reason, details, level="error")
    
    @classmethod
    def hold_decision(cls, token_id: str, layer: str, roi: float, reason: str, 
                      details: Optional[Dict] = None):
        """Hold decision made"""
        full_reason = f"ROI {roi:.1f}% - {reason}"
        cls.log_decision(token_id, f"EXIT | {layer}", cls.HOLD, full_reason, details)
    
    @classmethod
    def summary(cls, token_id: str, final_decision: str, journey: str):
        """
        Log a final summary for a token's journey through the system.
        
        Args:
            token_id: Token name or address
            final_decision: Final outcome (BUY, BLOCK, TP, STOP-LOSS, etc.)
            journey: Brief summary of the path taken
        """
        logger.info(f"[{token_id} | SUMMARY | {final_decision}] {journey}")


# Convenience instance for quick access
decision_log = DecisionLogger()

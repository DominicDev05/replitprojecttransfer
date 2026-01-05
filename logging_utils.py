"""
Unified Logging Utilities for Solana Memecoin Trading Bot
==========================================================

Standard log format: [TOKEN | STAGE | SYSTEM | RESULT]

STAGES:
- DISCOVERY: Initial token detection
- SECURITY: Security filtering  
- ENTRY: Entry gate evaluation
- SUPER_AI: AI confidence decision
- MONITORING: Active position tracking
- EXIT: TP/SELL decisions
- PASSIVE: Post-exit learning

RESULTS:
- ✅ PASS / BUY / TP1/TP2/TP3
- ❌ BLOCK / FAIL / SELL
- ⏳ HOLD / WAIT
- 📚 LEARNING
- ⚠️ WARNING
"""

import logging
from typing import Optional, Dict, Any, List
from enum import Enum

logger = logging.getLogger(__name__)


class PipelineStage(Enum):
    DISCOVERY = "DISCOVERY"
    SECURITY = "SECURITY"
    ENTRY = "ENTRY"
    SUPER_AI = "SUPER_AI"
    MONITORING = "MONITORING"
    EXIT = "EXIT"
    PASSIVE = "PASSIVE"


class DecisionResult(Enum):
    PASS = "✅ PASS"
    BUY = "✅ BUY"
    LEARNING = "📚 LEARNING"
    BLOCK = "❌ BLOCK"
    FAIL = "❌ FAIL"
    HOLD = "⏳ HOLD"
    TP1 = "💰 TP1"
    TP2 = "💰 TP2"
    TP3 = "💰 TP3"
    SELL = "🔴 SELL"
    WARNING = "⚠️ WARNING"


class CheckResult(Enum):
    """Result of a security check"""
    PASS = "pass"
    BLOCK = "block"
    UNKNOWN = "unknown"


def format_decision_log(
    token_name: str,
    stage: PipelineStage,
    system: str,
    result: DecisionResult,
    details: Optional[Dict[str, Any]] = None,
    reasons: Optional[List[str]] = None
) -> str:
    """
    Format a standardized decision log line.
    
    Example output:
    [MPGA | ENTRY | SUMMARY | ❌ BLOCK]
    Failed gates: CONTINUATION_GATE, STRUCTURE_GATE
    Pump: +182% / Reset signals: 0/2
    """
    header = f"[{token_name} | {stage.value} | {system} | {result.value}]"
    
    lines = [header]
    
    if details:
        for key, value in details.items():
            if isinstance(value, float):
                if abs(value) >= 1000:
                    lines.append(f"   {key}: ${value:,.0f}")
                elif abs(value) >= 1:
                    lines.append(f"   {key}: {value:.1f}")
                else:
                    lines.append(f"   {key}: {value:.6f}")
            else:
                lines.append(f"   {key}: {value}")
    
    if reasons:
        lines.append(f"   Reasons: {', '.join(reasons)}")
    
    return '\n'.join(lines)


def log_security_summary(
    token_ticker: str,
    result: 'CheckResult',
    system: str,
    reason: str,
    details: Optional[Dict[str, Any]] = None
) -> None:
    """Log security check summary."""
    res_enum = DecisionResult.PASS if result == CheckResult.PASS else DecisionResult.BLOCK
    header = f"[{token_ticker} | SECURITY | {system} | {res_enum.value}]"
    
    lines = [header]
    lines.append(f"   Reason: {reason}")
    if details:
        for k, v in details.items():
            lines.append(f"   {k}: {v}")
            
    log_message = '\n'.join(lines)
    if res_enum == DecisionResult.BLOCK:
        logger.warning(log_message)
    else:
        logger.info(log_message)

def log_discovery_event(
    token_ticker: str,
    system: str,
    result: str,
    details: Optional[Dict[str, Any]] = None
) -> None:
    """Log discovery stage events."""
    header = f"[{token_ticker} | DISCOVERY | {system} | {result}]"
    lines = [header]
    if details:
        for k, v in details.items():
            lines.append(f"   {k}: {v}")
    logger.info('\n'.join(lines))

def log_entry_summary(
    token_ticker: str,
    result: str,
    passed_gates: List[str],
    failed_gates: List[str],
    hard_blocks: List[str],
    details: Optional[Dict[str, Any]] = None
) -> None:
    """Log entry gate summary - single canonical decision log."""
    
    if hard_blocks:
        decision = DecisionResult.BLOCK
    elif failed_gates:
        decision = DecisionResult.LEARNING
    else:
        decision = DecisionResult.PASS
    
    header = f"[{token_ticker} | ENTRY | SUMMARY | {decision.value}]"
    
    lines = [header]
    
    if passed_gates:
        lines.append(f"   ✅ Passed: {', '.join(passed_gates)}")
    if failed_gates:
        lines.append(f"   ⚠️ Soft fails: {', '.join(failed_gates)}")
    if hard_blocks:
        lines.append(f"   🛑 Hard blocks: {', '.join(hard_blocks)}")
    
    if details:
        detail_parts = []
        for k, v in details.items():
            if isinstance(v, float):
                detail_parts.append(f"{k}={v:.1f}")
            else:
                detail_parts.append(f"{k}={v}")
        if detail_parts:
            lines.append(f"   📊 {' | '.join(detail_parts)}")
    
    log_message = '\n'.join(lines)
    
    if hard_blocks:
        logger.warning(log_message)
    elif failed_gates:
        logger.info(log_message)
    else:
        logger.info(log_message)


def log_super_ai_decision(
    token_ticker: str,
    decision: str,
    ai_confidence: float,
    conviction_score: float,
    pattern_matches: int,
    pattern_win_rate: float,
    reasons: List[str]
) -> None:
    """Log SuperAI decision summary."""
    
    if decision == "BUY":
        result = DecisionResult.BUY
    elif decision == "LEARNING":
        result = DecisionResult.LEARNING
    else:
        result = DecisionResult.BLOCK
    
    header = f"[{token_ticker} | SUPER_AI | DECISION | {result.value}]"
    
    lines = [header]
    lines.append(f"   AI Confidence: {ai_confidence:.0f}%")
    lines.append(f"   Conviction Score: {conviction_score:.0f}")
    lines.append(f"   Pattern Matches: {pattern_matches} ({pattern_win_rate:.0f}% win rate)")
    
    if reasons:
        lines.append(f"   Factors: {', '.join(reasons[:3])}")
    
    log_message = '\n'.join(lines)
    
    if decision == "BUY":
        logger.info(log_message)
    elif decision == "LEARNING":
        logger.info(log_message)
    else:
        logger.warning(log_message)


def log_monitoring_heartbeat(
    token_ticker: str,
    current_roi: float,
    peak_roi: float,
    current_price: float,
    support_level: Optional[float],
    resistance_level: Optional[float],
    ai_state: str,
    hold_reason: Optional[str] = None
) -> None:
    """Log monitoring status heartbeat - shows current state and AI thinking."""
    
    header = f"[{token_ticker} | MONITORING | STATUS | ⏳ HOLD]"
    
    lines = [header]
    lines.append(f"   📈 ROI: {current_roi:+.1f}% (Peak: {peak_roi:+.1f}%)")
    lines.append(f"   💵 Price: ${current_price:.8f}")
    
    if support_level:
        lines.append(f"   🛡️ Support: ${support_level:.8f}")
    if resistance_level:
        lines.append(f"   🎯 Resistance: ${resistance_level:.8f}")
    
    lines.append(f"   🤖 AI State: {ai_state}")
    
    if hold_reason:
        lines.append(f"   💭 Hold Reason: {hold_reason}")
    
    logger.info('\n'.join(lines))


def log_exit_decision(
    token_ticker: str,
    action: str,
    exit_type: str,
    current_roi: float,
    triggered_signals: List[str],
    confluence_score: float,
    details: Optional[Dict[str, Any]] = None
) -> None:
    """Log TP/SELL decision with full signal breakdown."""
    
    if "TP1" in action or "TP 25%" in action:
        result = DecisionResult.TP1
    elif "TP2" in action or "TP 50%" in action:
        result = DecisionResult.TP2
    elif "TP3" in action or "TP 75%" in action:
        result = DecisionResult.TP3
    elif "SELL" in action.upper() or "EXIT" in action.upper():
        result = DecisionResult.SELL
    else:
        result = DecisionResult.HOLD
    
    header = f"[{token_ticker} | EXIT | {exit_type} | {result.value}]"
    
    lines = [header]
    lines.append(f"   📈 ROI at exit: {current_roi:+.1f}%")
    lines.append(f"   📊 Confluence Score: {confluence_score:.0f}/110")
    
    if triggered_signals:
        lines.append(f"   🎯 Triggered Signals: {', '.join(triggered_signals)}")
    
    if details:
        for k, v in details.items():
            if isinstance(v, float):
                lines.append(f"   {k}: {v:.2f}")
            else:
                lines.append(f"   {k}: {v}")
    
    log_message = '\n'.join(lines)
    
    if result in [DecisionResult.SELL]:
        logger.warning(log_message)
    else:
        logger.info(log_message)


def log_hold_decision(
    token_ticker: str,
    current_roi: float,
    hold_reason: str,
    confluence_score: float,
    missing_signals: List[str],
    active_protections: List[str]
) -> None:
    """Log HOLD decision with detailed reasoning why NOT exiting."""
    
    header = f"[{token_ticker} | EXIT | HOLD_DECISION | ⏳ HOLD]"
    
    lines = [header]
    lines.append(f"   📈 Current ROI: {current_roi:+.1f}%")
    lines.append(f"   📊 Confluence Score: {confluence_score:.0f}/110 (needs 60+ for TP)")
    lines.append(f"   💭 Hold Reason: {hold_reason}")
    
    if missing_signals:
        lines.append(f"   ❌ Missing Signals: {', '.join(missing_signals)}")
    
    if active_protections:
        lines.append(f"   🛡️ Active Protections: {', '.join(active_protections)}")
    
    logger.info('\n'.join(lines))


def log_exhaustion_check(
    token_ticker: str,
    exhaustion_score: int,
    threshold: int,
    signals: List[str],
    triggered: bool,
    current_roi: float
) -> None:
    """Log exhaustion layer analysis."""
    
    result = "💰 TP50" if triggered else "⏳ HOLD"
    header = f"[{token_ticker} | EXIT | EXHAUSTION | {result}]"
    
    lines = [header]
    lines.append(f"   📈 ROI: {current_roi:+.1f}%")
    lines.append(f"   📊 Score: {exhaustion_score}/100 (threshold: {threshold})")
    
    if signals:
        lines.append(f"   🎯 Signals: {', '.join(signals)}")
    else:
        lines.append(f"   ❌ No exhaustion signals detected")
    
    if triggered:
        logger.warning('\n'.join(lines))
    else:
        logger.debug('\n'.join(lines))


def log_peak_protection(
    token_ticker: str,
    peak_roi: float,
    current_roi: float,
    drawdown_pct: float,
    threshold_pct: float,
    triggered: bool
) -> None:
    """Log peak protection analysis."""
    
    result = "💰 TP" if triggered else "⏳ MONITOR"
    header = f"[{token_ticker} | EXIT | PEAK_PROTECTION | {result}]"
    
    lines = [header]
    lines.append(f"   📈 Peak ROI: {peak_roi:+.1f}% → Current: {current_roi:+.1f}%")
    lines.append(f"   📉 Drawdown: {drawdown_pct:.1f}% (threshold: {threshold_pct:.0f}%)")
    
    if triggered:
        gains_lost = peak_roi - current_roi
        lines.append(f"   💔 Gains lost: {gains_lost:.1f}%")
        logger.warning('\n'.join(lines))
    else:
        logger.debug('\n'.join(lines))


def log_support_break(
    token_ticker: str,
    current_price: float,
    support_level: float,
    break_pct: float,
    action_taken: str
) -> None:
    """Log support break detection."""
    
    header = f"[{token_ticker} | EXIT | SUPPORT_BREAK | 🔴 {action_taken}]"
    
    lines = [header]
    lines.append(f"   💵 Price: ${current_price:.8f}")
    lines.append(f"   🛡️ Support: ${support_level:.8f}")
    lines.append(f"   📉 Break: {break_pct:.1f}% below support")
    
    logger.error('\n'.join(lines))


def log_rejection_to_db(
    token_address: str,
    token_ticker: str,
    rejection_stage: str,
    rejection_reason: str,
    market_cap: float = 0.0
) -> bool:
    """
    Log a token rejection to the database for analysis.
    
    Stages: ENTRY_GATES, AI_ANALYSIS, CONVICTION
    
    Returns True if logged successfully, False on error.
    """
    logger.info(f"[DB_REJECTION] Starting insert: {token_ticker} | {rejection_stage}")
    try:
        from app import db
        from models import TokenRejection
        from datetime import datetime
        
        rejection = TokenRejection(
            token_address=token_address,
            token_name=token_ticker,
            token_symbol=token_ticker,
            rejection_stage=rejection_stage,
            rejection_reason=rejection_reason[:500],
            rejection_timestamp=datetime.utcnow(),
            market_cap=float(market_cap) if market_cap else 0.0
        )
        
        db.session.add(rejection)
        db.session.commit()
        
        logger.info(f"[DB_REJECTION] ✅ Committed: {token_ticker} | {rejection_stage}")
        return True
        
    except Exception as e:
        logger.error(f"[DB_REJECTION] ❌ FAILED: {token_ticker} | Error: {e}")
        try:
            db.session.rollback()
        except:
            pass
        return False

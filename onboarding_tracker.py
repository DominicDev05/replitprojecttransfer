"""
🎯 Onboarding Mode Tracker (Dec 3, 2025)

Tracks progress toward clean training data goals.
Architect recommendation: Collect 40 signals with complete AI fields + 10 exits with ROI labels.
"""

import json
import os
import logging
from datetime import datetime
from typing import Dict, Any

try:
    import config
except ImportError:
    config = None

logger = logging.getLogger(__name__)

PROGRESS_FILE = getattr(config, 'ONBOARDING_PROGRESS_FILE', 'onboarding_progress.json')
TARGET_SIGNALS = getattr(config, 'ONBOARDING_TARGET_SIGNALS', 40)
TARGET_EXITS = getattr(config, 'ONBOARDING_TARGET_EXITS', 10)


def get_onboarding_progress() -> Dict[str, Any]:
    """Load current onboarding progress from file."""
    try:
        if os.path.exists(PROGRESS_FILE):
            with open(PROGRESS_FILE, 'r') as f:
                return json.load(f)
    except Exception as e:
        logger.warning(f"Could not load onboarding progress: {e}")
    
    return {
        'clean_signals_count': 0,
        'clean_exits_count': 0,
        'started_at': datetime.utcnow().isoformat(),
        'last_updated': datetime.utcnow().isoformat(),
        'signals': [],
        'completed': False
    }


def save_onboarding_progress(progress: Dict[str, Any]) -> bool:
    """Save onboarding progress to file."""
    try:
        progress['last_updated'] = datetime.utcnow().isoformat()
        with open(PROGRESS_FILE, 'w') as f:
            json.dump(progress, f, indent=2)
        return True
    except Exception as e:
        logger.error(f"Failed to save onboarding progress: {e}")
        return False


def record_clean_signal(token_address: str, token_name: str, has_ai_fields: bool) -> Dict[str, Any]:
    """
    Record a new signal that has complete AI learning fields.
    Only counts if has_ai_fields is True.
    """
    progress = get_onboarding_progress()
    
    if has_ai_fields:
        progress['clean_signals_count'] += 1
        progress['signals'].append({
            'token_address': token_address,
            'token_name': token_name,
            'recorded_at': datetime.utcnow().isoformat()
        })
        
        logger.info(f"📊 ONBOARDING: Clean signal recorded - {token_name} ({progress['clean_signals_count']}/{TARGET_SIGNALS})")
    
    check_onboarding_completion(progress)
    save_onboarding_progress(progress)
    
    return progress


def record_clean_exit(token_address: str, roi_pct: float) -> Dict[str, Any]:
    """
    Record an exit with ROI label for training.
    """
    progress = get_onboarding_progress()
    progress['clean_exits_count'] += 1
    
    logger.info(f"📊 ONBOARDING: Clean exit recorded - ROI {roi_pct:.1f}% ({progress['clean_exits_count']}/{TARGET_EXITS})")
    
    check_onboarding_completion(progress)
    save_onboarding_progress(progress)
    
    return progress


def check_onboarding_completion(progress: Dict[str, Any]) -> bool:
    """
    Check if onboarding targets are met.
    Returns True if we have enough clean data.
    """
    signals_complete = progress['clean_signals_count'] >= TARGET_SIGNALS
    exits_complete = progress['clean_exits_count'] >= TARGET_EXITS
    
    if signals_complete and exits_complete:
        progress['completed'] = True
        progress['completed_at'] = datetime.utcnow().isoformat()
        logger.info("🎉 ONBOARDING COMPLETE! Collected enough clean training data.")
        logger.info(f"   Signals: {progress['clean_signals_count']}/{TARGET_SIGNALS}")
        logger.info(f"   Exits: {progress['clean_exits_count']}/{TARGET_EXITS}")
        logger.info("   Recommendation: Set ONBOARDING_MODE_ENABLED = False in config.py")
        return True
    
    return False


def is_onboarding_mode_active() -> bool:
    """
    Check if onboarding mode should be active.
    Returns True if:
    - ONBOARDING_MODE_ENABLED is True in config
    - AND targets haven't been met yet
    """
    if config is None:
        return False
    
    enabled = getattr(config, 'ONBOARDING_MODE_ENABLED', False)
    if not enabled:
        return False
    
    progress = get_onboarding_progress()
    if progress.get('completed', False):
        return False
    
    return True


def get_active_thresholds() -> Dict[str, Any]:
    """
    Get the currently active confidence/conviction thresholds.
    Returns relaxed thresholds if in onboarding mode, otherwise normal.
    """
    if is_onboarding_mode_active():
        return {
            'min_confidence': getattr(config, 'ONBOARDING_MIN_CONFIDENCE', 50),
            'min_conviction': getattr(config, 'ONBOARDING_MIN_CONVICTION', 5),
            'mode': 'ONBOARDING',
            'reason': 'Collecting clean training data'
        }
    else:
        return {
            'min_confidence': getattr(config, 'NORMAL_MIN_CONFIDENCE', 65),
            'min_conviction': getattr(config, 'NORMAL_MIN_CONVICTION', 9),
            'mode': 'NORMAL',
            'reason': 'Standard dual-gate filtering'
        }


def get_onboarding_status() -> str:
    """Get human-readable status of onboarding mode."""
    if not is_onboarding_mode_active():
        return "🔒 ONBOARDING DISABLED - Using strict thresholds"
    
    progress = get_onboarding_progress()
    thresholds = get_active_thresholds()
    
    return (
        f"📊 ONBOARDING ACTIVE\n"
        f"   Progress: {progress['clean_signals_count']}/{TARGET_SIGNALS} signals, "
        f"{progress['clean_exits_count']}/{TARGET_EXITS} exits\n"
        f"   Thresholds: {thresholds['min_confidence']}% confidence, "
        f"{thresholds['min_conviction']} conviction"
    )

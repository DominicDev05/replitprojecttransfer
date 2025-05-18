#!/usr/bin/env python3
"""
Script to check the pipeline statistics and report tokens that have
passed through various stages.
"""

import os
import json
from datetime import datetime, timedelta
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("check_pipeline_stats")

def load_stats():
    """Load pipeline statistics from file"""
    stats_file = "data/pipeline_stats.json"
    if not os.path.exists(stats_file):
        logger.error(f"Statistics file {stats_file} not found")
        return None
    
    try:
        with open(stats_file, "r") as f:
            stats = json.load(f)
            return stats
    except Exception as e:
        logger.error(f"Error loading statistics: {e}")
        return None

def load_token_registry():
    """Load token registry from file"""
    registry_file = "data/token_registry.json"
    if not os.path.exists(registry_file):
        logger.error(f"Token registry file {registry_file} not found")
        return None
    
    try:
        with open(registry_file, "r") as f:
            registry = json.load(f)
            return registry
    except Exception as e:
        logger.error(f"Error loading token registry: {e}")
        return None

def load_decision_history():
    """Load decision history from file"""
    history_file = "data/decision_history.json"
    if not os.path.exists(history_file):
        logger.error(f"Decision history file {history_file} not found")
        return None
    
    try:
        with open(history_file, "r") as f:
            history = json.load(f)
            return history
    except Exception as e:
        logger.error(f"Error loading decision history: {e}")
        return None

def get_recent_activity(minutes=10):
    """Get pipeline activity from the last X minutes"""
    pipeline_stats = load_stats()
    if not pipeline_stats:
        logger.error("Could not load pipeline statistics")
        return
    
    token_registry = load_token_registry()
    if not token_registry:
        logger.error("Could not load token registry")
        return
    
    decision_history = load_decision_history()
    if not decision_history:
        logger.error("Could not load decision history")
        decision_history = {}
    
    # Get current time and time 10 minutes ago
    now = datetime.now()
    min_time = now - timedelta(minutes=minutes)
    
    # Check processed tokens
    recent_security_verifications = 0
    recent_social_verifications = 0
    recent_decisions = 0
    recent_signals = 0
    
    tokens_passed_security = []
    tokens_passed_social = []
    tokens_passed_decision = []
    tokens_with_signals = []
    
    for token_address, token_data in token_registry.items():
        if "security" in token_data and token_data.get("security", {}).get("verified_at"):
            verified_at = datetime.fromisoformat(token_data["security"]["verified_at"])
            if verified_at > min_time:
                recent_security_verifications += 1
                if token_data.get("security", {}).get("passed", False):
                    tokens_passed_security.append({
                        "address": token_address,
                        "symbol": token_data.get("symbol", "Unknown"),
                        "name": token_data.get("name", "Unknown"),
                        "security_score": token_data.get("security", {}).get("score", 0)
                    })
        
        if "social" in token_data and token_data.get("social", {}).get("verified_at"):
            verified_at = datetime.datetime.fromisoformat(token_data["social"]["verified_at"])
            if verified_at > min_time:
                recent_social_verifications += 1
                if token_data.get("social", {}).get("passed", False):
                    tokens_passed_social.append({
                        "address": token_address,
                        "symbol": token_data.get("symbol", "Unknown"),
                        "name": token_data.get("name", "Unknown"),
                        "social_score": token_data.get("social", {}).get("score", 0)
                    })
    
    # Check decision history
    for token_address, decision_data in decision_history.items():
        if "timestamp" in decision_data:
            decision_at = datetime.datetime.fromisoformat(decision_data["timestamp"])
            if decision_at > min_time:
                recent_decisions += 1
                if decision_data.get("should_signal", False):
                    token_data = token_registry.get(token_address, {})
                    tokens_passed_decision.append({
                        "address": token_address,
                        "symbol": token_data.get("symbol", "Unknown"),
                        "name": token_data.get("name", "Unknown"),
                        "decision_score": decision_data.get("decision_score", 0)
                    })
    
    # Check signal history (just placeholder since we don't have a dedicated signal history file)
    for token_address, token_data in token_registry.items():
        if "signal" in token_data and token_data.get("signal", {}).get("generated_at"):
            signal_at = datetime.datetime.fromisoformat(token_data["signal"]["generated_at"])
            if signal_at > min_time:
                recent_signals += 1
                tokens_with_signals.append({
                    "address": token_address,
                    "symbol": token_data.get("symbol", "Unknown"),
                    "name": token_data.get("name", "Unknown")
                })
    
    print(f"\n===== PIPELINE ACTIVITY (LAST {minutes} MINUTES) =====")
    print(f"Security verifications: {recent_security_verifications}")
    print(f"Social verifications: {recent_social_verifications}")
    print(f"Decision evaluations: {recent_decisions}")
    print(f"Signals generated: {recent_signals}")
    
    print("\n--- Tokens that passed security verification: ---")
    if tokens_passed_security:
        for token in tokens_passed_security:
            print(f"{token['symbol']} ({token['name']}): Security score {token['security_score']}")
    else:
        print("None")
    
    print("\n--- Tokens that passed social verification: ---")
    if tokens_passed_social:
        for token in tokens_passed_social:
            print(f"{token['symbol']} ({token['name']}): Social score {token['social_score']}")
    else:
        print("None")
    
    print("\n--- Tokens that passed decision stage: ---")
    if tokens_passed_decision:
        for token in tokens_passed_decision:
            print(f"{token['symbol']} ({token['name']}): Decision score {token['decision_score']}")
    else:
        print("None")
    
    print("\n--- Tokens with signals generated: ---")
    if tokens_with_signals:
        for token in tokens_with_signals:
            print(f"{token['symbol']} ({token['name']})")
    else:
        print("None")

if __name__ == "__main__":
    get_recent_activity(10)
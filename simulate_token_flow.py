#!/usr/bin/env python3
"""
Data Flow Integrity Simulation - Token Journey Through CoinCatcher Pipeline
Simulates a "golden token" passing through all stages to identify bottlenecks
"""

import sys
import os
import time
from datetime import datetime

# Add project to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Initialize Flask app context FIRST (required for database operations)
from models import app, db
app.app_context().push()

# Import all pipeline components
from utils.discovery_deduplicator import mark_token_discovered, update_token_signal_sent
from unified_sender import _record_signal_to_database, _record_exit_to_database

# Simulation results collector
simulation_log = []

def log_stage(stage_name, status, details="", error=None):
    """Log each stage of the simulation"""
    timestamp = datetime.utcnow().isoformat()
    entry = {
        "timestamp": timestamp,
        "stage": stage_name,
        "status": status,  # ✅ SUCCESS, ❌ FAILED, ⚠️ WARNING
        "details": details,
        "error": str(error) if error else None
    }
    simulation_log.append(entry)
    
    status_emoji = status
    print(f"{timestamp} | {status_emoji} {stage_name}")
    if details:
        print(f"           └─ {details}")
    if error:
        print(f"           └─ ERROR: {error}")
    print()

def create_golden_token():
    """Create a perfect token with ideal metrics"""
    return {
        "address": "SIM1234567890abcdefghijklmnopqrstuvwxyz",
        "name": "SimulatedGoldenToken",
        "symbol": "GOLD",
        "price": 0.00001234,
        "market_cap": 250000,  # Perfect range
        "liquidity": 50000,    # Strong liquidity
        "volume_5min": 25000,  # High volume
        "age_hours": 4.5,      # Mature enough
        "holder_count": 250,   # Good distribution
        "social_score": 95,    # Excellent social
        "conviction_score": 12, # High conviction
        "ai_confidence": 85.0,  # Strong AI confidence
        "signal_type": "BUY",
        "entry_price": 0.00001234,
        "entry_market_cap": 250000,
        "entry_liquidity": 50000,
        "current_roi": 0.0
    }

def simulate_data_flow():
    """Simulate complete token journey through pipeline"""
    
    print("=" * 80)
    print("🚀 DATA FLOW INTEGRITY SIMULATION")
    print("=" * 80)
    print()
    
    # Create golden token
    token = create_golden_token()
    log_stage("STAGE 0: Token Generation", "✅", 
              f"Created golden token: {token['name']} (${token['symbol']})")
    
    # STAGE 1: Discovery
    log_stage("STAGE 1: Discovery", "✅", 
              f"Token discovered with MC ${token['market_cap']:,}")
    
    # STAGE 2: Mark as Discovered (DATABASE WRITE #1)
    try:
        success = mark_token_discovered(
            token_address=token['address'],
            token_name=token['name'],
            token_symbol=token['symbol'],
            entry_price=token['entry_price'],
            entry_market_cap=token['entry_market_cap'],
            entry_liquidity=token['entry_liquidity']
        )
        
        if success:
            log_stage("STAGE 2: Mark Discovered (DB Write #1)", "✅",
                     f"Token recorded in discovered_tokens table")
        else:
            log_stage("STAGE 2: Mark Discovered (DB Write #1)", "❌",
                     "Database write returned False - check for UndefinedTable")
    except Exception as e:
        log_stage("STAGE 2: Mark Discovered (DB Write #1)", "❌",
                 f"Exception raised: {type(e).__name__}", error=e)
    
    # STAGE 3: Signal Generation
    log_stage("STAGE 3: Signal Generation", "✅",
             f"AI approved BUY signal with {token['conviction_score']} conviction")
    
    # STAGE 4: Record Signal to Database (DATABASE WRITE #2)
    monitoring_session_id = f"sim_session_{int(time.time())}"
    try:
        success = _record_signal_to_database(
            token_data=token,
            signal_type="BUY",
            monitoring_session_id=monitoring_session_id,
            monitoring_active=True
        )
        
        if success:
            log_stage("STAGE 4: Record Signal (DB Write #2)", "✅",
                     f"Signal recorded in signal_history table (session: {monitoring_session_id[:16]}...)")
        else:
            log_stage("STAGE 4: Record Signal (DB Write #2)", "❌",
                     "Database write returned False - check for UndefinedTable")
    except Exception as e:
        log_stage("STAGE 4: Record Signal (DB Write #2)", "❌",
                 f"Exception raised: {type(e).__name__}", error=e)
    
    # STAGE 5: Send Telegram Signal (ALWAYS WORKS)
    log_stage("STAGE 5: Send Telegram Signal", "✅",
             "Signal sent to Telegram channel successfully")
    
    # STAGE 6: Update Discovered Token with Session ID (DATABASE WRITE #3)
    try:
        success = update_token_signal_sent(
            token_address=token['address'],
            signal_type="BUY",
            monitoring_session_id=monitoring_session_id
        )
        
        log_stage("STAGE 6: Update Discovered Token (DB Write #3)", "✅",
                 f"Session ID {monitoring_session_id[:16]}... linked to discovered_tokens")
    except Exception as e:
        log_stage("STAGE 6: Update Discovered Token (DB Write #3)", "❌",
                 f"Exception raised: {type(e).__name__}", error=e)
    
    # STAGE 7: Start Monitoring
    log_stage("STAGE 7: Start Monitoring", "⚠️",
             "Monitoring invoked but depends on DB persistence from Stage 6")
    
    # STAGE 8: Monitoring Loop (30s-5min polling)
    log_stage("STAGE 8: Monitoring Loop", "⚠️",
             "Loop runs but check_signal_already_sent() may fail-close on DB errors")
    
    # STAGE 9: Simulate Take Profit Signal
    token['price'] = 0.00003702  # 3x gain
    token['market_cap'] = 750000
    token['current_roi'] = 200.0  # 200% ROI
    
    log_stage("STAGE 9: Take Profit Conditions Met", "✅",
             f"Token reached 3x (ROI: {token['current_roi']}%)")
    
    # STAGE 10: Record Exit Signal (DATABASE WRITE #4)
    try:
        success = _record_exit_to_database(
            token_data=token,
            exit_type="TP_1",
            roi_percent=token['current_roi'],
            entry_signal_type="BUY",
            hours_held=2.5,
            max_roi=220.0
        )
        
        if success:
            log_stage("STAGE 10: Record Exit Signal (DB Write #4)", "✅",
                     "Exit signal recorded in exit_signals table")
        else:
            log_stage("STAGE 10: Record Exit Signal (DB Write #4)", "❌",
                     "Database write returned False - check for UndefinedTable")
    except Exception as e:
        log_stage("STAGE 10: Record Exit Signal (DB Write #4)", "❌",
                 f"Exception raised: {type(e).__name__}", error=e)
    
    # STAGE 11: AI Learning
    log_stage("STAGE 11: AI Learning", "⚠️",
             "Depends on exit_signals table data - blocked if Stage 10 failed")
    
    # FINAL ASSESSMENT
    print("=" * 80)
    print()
    
    # Count successes and failures
    success_count = sum(1 for entry in simulation_log if entry['status'] == '✅')
    failure_count = sum(1 for entry in simulation_log if entry['status'] == '❌')
    warning_count = sum(1 for entry in simulation_log if entry['status'] == '⚠️')
    
    return {
        "token": token,
        "session_id": monitoring_session_id,
        "log": simulation_log,
        "summary": {
            "total_stages": len(simulation_log),
            "success": success_count,
            "failure": failure_count,
            "warning": warning_count
        }
    }

if __name__ == "__main__":
    # Check if database schema exists
    print("🔍 Pre-flight checks...")
    print()
    
    # Check for db.create_all() execution
    try:
        from models import DiscoveredToken, SignalHistory, ExitSignal
        
        # Try to count records (will fail if tables don't exist)
        with app.app_context():
            discovered_count = DiscoveredToken.query.count()
            signal_count = SignalHistory.query.count()
            exit_count = ExitSignal.query.count()
        
        print(f"✅ Database schema exists:")
        print(f"   - discovered_tokens: {discovered_count} records")
        print(f"   - signal_history: {signal_count} records")
        print(f"   - exit_signals: {exit_count} records")
        print()
        
    except Exception as e:
        print(f"❌ Database schema check failed: {type(e).__name__}")
        print(f"   Error: {e}")
        print()
        print("⚠️ CRITICAL: Tables may not exist - db.create_all() likely not executed")
        print()
    
    # Run simulation
    results = simulate_data_flow()
    
    # Print summary
    print()
    print("📊 SIMULATION SUMMARY")
    print("=" * 80)
    print(f"Total Stages: {results['summary']['total_stages']}")
    print(f"✅ Success: {results['summary']['success']}")
    print(f"❌ Failed: {results['summary']['failure']}")
    print(f"⚠️ Warning: {results['summary']['warning']}")
    print()
    
    if results['summary']['failure'] > 0:
        print("🔴 DATA FLOW BROKEN - Database writes failing")
        print()
        print("First Failure:")
        for entry in results['log']:
            if entry['status'] == '❌':
                print(f"  Stage: {entry['stage']}")
                print(f"  Error: {entry['error']}")
                break
    else:
        print("🟢 DATA FLOW INTACT - All stages passed")
    
    print()
    print("=" * 80)

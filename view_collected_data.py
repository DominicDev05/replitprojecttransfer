#!/usr/bin/env python3
"""
View Collected Data

This script provides a summary of the data collected by the continuous pipeline.
"""

import os
import sys
import json
import time
import datetime
from typing import Dict, List, Any

# Path constants
DATA_DIR = "data"
TOKENS_FILE = os.path.join(DATA_DIR, "discovered_tokens.json")
SIGNALS_FILE = os.path.join(DATA_DIR, "generated_signals.json")
REPORTS_DIR = os.path.join(DATA_DIR, "reports")
POSITIONS_FILE = os.path.join(DATA_DIR, "positions.json")
LOG_FILE = "continuous_pipeline.log"

def load_json_file(filepath):
    """Load a JSON file if it exists"""
    if os.path.exists(filepath):
        try:
            with open(filepath, 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading {filepath}: {e}")
    return []

def format_timestamp(timestamp):
    """Format a timestamp as a human-readable date"""
    if not timestamp:
        return "Unknown"
    try:
        dt = datetime.datetime.fromtimestamp(timestamp)
        return dt.strftime("%Y-%m-%d %H:%M:%S")
    except:
        return str(timestamp)

def format_duration(seconds):
    """Format seconds as a human-readable duration"""
    if seconds < 60:
        return f"{seconds:.1f} seconds"
    elif seconds < 3600:
        return f"{seconds/60:.1f} minutes"
    elif seconds < 86400:
        return f"{seconds/3600:.1f} hours"
    else:
        return f"{seconds/86400:.1f} days"

def get_pipeline_status():
    """Get the current status of the pipeline"""
    pid_file = "continuous_pipeline.pid"
    if os.path.exists(pid_file):
        try:
            with open(pid_file, 'r') as f:
                pid = f.read().strip()
            # Check if process is running
            if os.system(f"ps -p {pid} > /dev/null") == 0:
                return f"Running (PID: {pid})"
            else:
                return "Not Running (stale PID file)"
        except:
            return "Unknown (error reading PID file)"
    else:
        return "Not Running"

def get_log_tail(log_file, lines=10):
    """Get the last lines from a log file"""
    if not os.path.exists(log_file):
        return ["Log file not found"]
    
    try:
        with open(log_file, 'r') as f:
            all_lines = f.readlines()
        return all_lines[-lines:]
    except Exception as e:
        return [f"Error reading log file: {e}"]

def show_tokens_summary(tokens):
    """Show a summary of discovered tokens"""
    if not tokens:
        print("No tokens discovered yet")
        return
    
    print(f"\n=== Discovered Tokens Summary ({len(tokens)} tokens) ===")
    
    # Sort by discovery time (newest first)
    sorted_tokens = sorted(tokens, key=lambda x: x.get("discovery_time", 0), reverse=True)
    
    # Show the 10 most recently discovered tokens
    print("\nMost Recent Tokens:")
    for i, token in enumerate(sorted_tokens[:10]):
        name = token.get("name", "Unknown")
        symbol = token.get("symbol", "Unknown")
        address = token.get("address", "")[:10] + "..."
        discovery_time = format_timestamp(token.get("discovery_time"))
        price = token.get("price", "Unknown")
        
        print(f"{i+1}. {name} ({symbol})")
        print(f"   Address: {address}")
        print(f"   Price: ${price}")
        print(f"   Discovered: {discovery_time}")

def show_signals_summary(signals):
    """Show a summary of generated signals"""
    if not signals:
        print("No signals generated yet")
        return
    
    print(f"\n=== Signals Summary ({len(signals)} signals) ===")
    
    # Count signals by type
    signal_types = {}
    for signal in signals:
        action = signal.get("action", "UNKNOWN")
        signal_types[action] = signal_types.get(action, 0) + 1
    
    print("\nSignal Types:")
    for action, count in signal_types.items():
        print(f"  - {action}: {count}")
    
    # Sort by generation time (newest first)
    sorted_signals = sorted(signals, key=lambda x: x.get("generation_time", 0), reverse=True)
    
    # Show the 10 most recent signals
    print("\nMost Recent Signals:")
    for i, signal in enumerate(sorted_signals[:10]):
        symbol = signal.get("token_symbol", "Unknown")
        action = signal.get("action", "UNKNOWN")
        price = signal.get("price", "Unknown")
        confidence = signal.get("confidence", 0)
        generation_time = format_timestamp(signal.get("generation_time"))
        
        print(f"{i+1}. {action} {symbol} at ${price}")
        print(f"   Confidence: {confidence}%")
        print(f"   Generated: {generation_time}")

def show_positions_summary(positions):
    """Show a summary of trading positions"""
    if not positions:
        print("No positions tracked yet")
        return
    
    print(f"\n=== Positions Summary ({len(positions)} positions) ===")
    
    # Count by status
    open_positions = [p for p in positions if p.get("status") == "OPEN"]
    closed_positions = [p for p in positions if p.get("status") == "CLOSED"]
    
    print(f"\nStatus:")
    print(f"  - Open: {len(open_positions)}")
    print(f"  - Closed: {len(closed_positions)}")
    
    # For closed positions, calculate profit statistics
    if closed_positions:
        profits = [p.get("profit_percentage", 0) for p in closed_positions]
        avg_profit = sum(profits) / len(profits)
        max_profit = max(profits)
        min_profit = min(profits)
        profitable = len([p for p in profits if p > 0])
        win_rate = profitable / len(profits) * 100
        
        print(f"\nProfit Statistics:")
        print(f"  - Average Profit: {avg_profit:.2f}%")
        print(f"  - Maximum Profit: {max_profit:.2f}%")
        print(f"  - Minimum Profit: {min_profit:.2f}%")
        print(f"  - Win Rate: {win_rate:.2f}%")
    
    # Show open positions
    if open_positions:
        print("\nOpen Positions:")
        sorted_open = sorted(open_positions, key=lambda x: x.get("entry_time", 0))
        
        for i, position in enumerate(sorted_open):
            symbol = position.get("token_symbol", "Unknown")
            entry_price = position.get("entry_price", 0)
            entry_time = format_timestamp(position.get("entry_time", 0))
            take_profit = position.get("take_profit_price", 0)
            stop_loss = position.get("stop_loss_price", 0)
            
            # Calculate how long the position has been open
            if position.get("entry_time"):
                duration = time.time() - position.get("entry_time")
                duration_str = format_duration(duration)
            else:
                duration_str = "Unknown"
            
            print(f"{i+1}. {symbol} at ${entry_price}")
            print(f"   Opened: {entry_time} ({duration_str} ago)")
            print(f"   Take Profit: ${take_profit}")
            print(f"   Stop Loss: ${stop_loss}")
    
    # Show most recent closed positions
    if closed_positions:
        print("\nMost Recent Closed Positions:")
        sorted_closed = sorted(closed_positions, key=lambda x: x.get("exit_time", 0), reverse=True)
        
        for i, position in enumerate(sorted_closed[:5]):
            symbol = position.get("token_symbol", "Unknown")
            entry_price = position.get("entry_price", 0)
            exit_price = position.get("exit_price", 0)
            profit = position.get("profit_percentage", 0)
            reason = position.get("close_reason", "Unknown")
            exit_time = format_timestamp(position.get("exit_time", 0))
            
            # Calculate how long the position was open
            if position.get("entry_time") and position.get("exit_time"):
                duration = position.get("exit_time") - position.get("entry_time")
                duration_str = format_duration(duration)
            else:
                duration_str = "Unknown"
            
            print(f"{i+1}. {symbol}: {profit:.2f}% ({reason})")
            print(f"   Entry: ${entry_price}, Exit: ${exit_price}")
            print(f"   Closed: {exit_time}")
            print(f"   Duration: {duration_str}")

def show_pipeline_status():
    """Show the current status of the pipeline"""
    print("\n=== Pipeline Status ===")
    
    status = get_pipeline_status()
    print(f"Status: {status}")
    
    # Check if log file exists
    if os.path.exists(LOG_FILE):
        # Get file size
        log_size = os.path.getsize(LOG_FILE) / 1024  # KB
        print(f"Log File: {LOG_FILE} ({log_size:.1f} KB)")
        
        # Get log tail
        print("\nRecent Log Entries:")
        log_tail = get_log_tail(LOG_FILE, lines=10)
        for line in log_tail:
            print(f"  {line.strip()}")
    else:
        print(f"Log File: {LOG_FILE} (Not Found)")

def main():
    """Main function"""
    print("\n=============================================")
    print("=== Continuous Pipeline Data Summary ===")
    print("=============================================")
    
    # Show pipeline status
    show_pipeline_status()
    
    # Load data
    tokens = load_json_file(TOKENS_FILE)
    signals = load_json_file(SIGNALS_FILE)
    positions = load_json_file(POSITIONS_FILE)
    
    # Show summaries
    show_tokens_summary(tokens)
    show_signals_summary(signals)
    show_positions_summary(positions)
    
    # Check for reports
    if os.path.exists(REPORTS_DIR):
        reports = [f for f in os.listdir(REPORTS_DIR) if f.endswith(".json")]
        print(f"\n=== Pipeline Reports ===")
        print(f"Total Reports: {len(reports)}")
        
        if reports:
            # List the 5 most recent reports
            reports.sort(reverse=True)
            print("\nMost Recent Reports:")
            for i, report in enumerate(reports[:5]):
                print(f"  {i+1}. {report}")
    
    print("\n=============================================")

if __name__ == "__main__":
    main()
"""
API Health Dashboard

This script shows a simple dashboard of the current API health status,
displaying the results of the most recent diagnostics.
"""

import json
import os
import time
from datetime import datetime
from typing import Dict, Any, List

# Constants
DATA_DIR = "data"
DIAGNOSTICS_DIR = os.path.join(DATA_DIR, "diagnostics")
API_STATS_FILE = os.path.join(DIAGNOSTICS_DIR, "api_stats.json")
SERVICE_STATE_FILE = os.path.join(DIAGNOSTICS_DIR, "service_state.json")
HEALING_HISTORY_FILE = os.path.join(DIAGNOSTICS_DIR, "healing_history.json")
DISCOVERY_STATS_FILE = os.path.join(DIAGNOSTICS_DIR, "discovery_stats.json")

def load_json_file(file_path: str) -> Dict[str, Any]:
    """Load a JSON file, returning an empty dict if it doesn't exist"""
    try:
        if os.path.exists(file_path):
            with open(file_path, "r") as f:
                return json.load(f)
        return {}
    except Exception as e:
        print(f"Error loading {file_path}: {e}")
        return {}

def format_timestamp(timestamp: float) -> str:
    """Format a timestamp as a readable string"""
    return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")

def format_time_ago(timestamp: float) -> str:
    """Format how long ago a timestamp was"""
    seconds_ago = time.time() - timestamp
    
    if seconds_ago < 60:
        return f"{int(seconds_ago)} seconds ago"
    elif seconds_ago < 3600:
        return f"{int(seconds_ago / 60)} minutes ago"
    elif seconds_ago < 86400:
        return f"{int(seconds_ago / 3600)} hours ago"
    else:
        return f"{int(seconds_ago / 86400)} days ago"

def status_to_color(status: str) -> str:
    """Convert a status to a color code"""
    if status == "healthy":
        return "\033[92m"  # Green
    elif status == "degraded":
        return "\033[93m"  # Yellow
    elif status == "critical":
        return "\033[91m"  # Red
    else:
        return "\033[0m"   # Default

def print_api_health() -> None:
    """Print the API health status"""
    print("\n" + "=" * 80)
    print(f"{'API HEALTH DASHBOARD':^80}")
    print("=" * 80)
    
    # Load data
    api_stats = load_json_file(API_STATS_FILE)
    service_state = load_json_file(SERVICE_STATE_FILE)
    healing_history = load_json_file(HEALING_HISTORY_FILE)
    discovery_stats = load_json_file(DISCOVERY_STATS_FILE)
    
    # Print last run time
    last_run = api_stats.get("last_run", 0)
    if last_run > 0:
        print(f"\nLast Diagnostics Run: {format_timestamp(last_run)} ({format_time_ago(last_run)})")
    else:
        print("\nNo diagnostics have been run yet")
        
    # Print service status
    print("\nService Status:")
    print("-" * 80)
    print(f"{'Service':<15} {'Status':<12} {'Last Check':<25} {'Healing Attempts':<20}")
    print("-" * 80)
    
    service_statuses = api_stats.get("service_status", {})
    for service_name, status in service_statuses.items():
        service_info = service_state.get(service_name, {})
        last_diagnosis = service_info.get("last_diagnosis", 0)
        last_healing = service_info.get("last_healing", 0)
        
        # Count healing attempts
        healing_attempts = 0
        service_history = healing_history.get("services", {}).get(service_name, [])
        for entry in service_history:
            if time.time() - entry.get("timestamp", 0) < 86400:  # Last 24 hours
                healing_attempts += 1
                
        # Print status with color
        color_code = status_to_color(status)
        reset_code = "\033[0m"
        
        print(f"{service_name:<15} {color_code}{status:<12}{reset_code} ", end="")
        
        if last_diagnosis > 0:
            print(f"{format_time_ago(last_diagnosis):<25} ", end="")
        else:
            print(f"{'Never':<25} ", end="")
            
        print(f"{healing_attempts} (last 24h)")
        
    # Print discovery stats
    print("\nDiscovery Status:")
    print("-" * 80)
    
    discovery_rates = discovery_stats.get("discovery_rates", {})
    last_status = discovery_stats.get("last_status", "unknown")
    last_run = discovery_stats.get("last_run", 0)
    
    color_code = status_to_color(last_status)
    reset_code = "\033[0m"
    
    print(f"Overall Status: {color_code}{last_status}{reset_code}")
    print(f"Last Run: {format_timestamp(last_run) if last_run > 0 else 'Never'} ({format_time_ago(last_run) if last_run > 0 else 'Never'})")
    print("\nSuccess Rates:")
    
    for service, rate in discovery_rates.items():
        print(f"  {service}: {rate * 100:.1f}%")
        
    # Print recent healing actions
    print("\nRecent Healing Actions:")
    print("-" * 80)
    
    all_actions = []
    for service, entries in healing_history.get("services", {}).items():
        for entry in entries:
            timestamp = entry.get("timestamp", 0)
            result = entry.get("result", "unknown")
            
            # Only include entries from the last 24 hours
            if time.time() - timestamp < 86400:
                all_actions.append({
                    "timestamp": timestamp,
                    "service": service,
                    "result": result,
                    "actions": entry.get("actions", [])
                })
                
    # Sort by timestamp, most recent first
    all_actions.sort(key=lambda x: x["timestamp"], reverse=True)
    
    if all_actions:
        print(f"{'Time':<25} {'Service':<15} {'Result':<10} {'Action':<30}")
        print("-" * 80)
        
        for action in all_actions[:10]:  # Show at most 10 actions
            time_str = format_timestamp(action["timestamp"])
            service = action["service"]
            result = action["result"]
            
            # Get the first action description
            action_desc = "No actions"
            if action["actions"]:
                first_action = action["actions"][0]
                action_desc = first_action.get("message", "Unknown action")
                if len(action_desc) > 30:
                    action_desc = action_desc[:27] + "..."
                    
            # Color the result
            color_code = "\033[92m" if result == "success" else "\033[93m" if result == "partial" else "\033[91m"
            reset_code = "\033[0m"
            
            print(f"{time_str:<25} {service:<15} {color_code}{result:<10}{reset_code} {action_desc:<30}")
            
            # If there are multiple actions, show them indented
            if len(action["actions"]) > 1:
                for sub_action in action["actions"][1:3]:  # Show at most 3 more actions
                    sub_desc = sub_action.get("message", "Unknown action")
                    if len(sub_desc) > 30:
                        sub_desc = sub_desc[:27] + "..."
                    print(f"{'':<25} {'':<15} {'':<10} {sub_desc:<30}")
                    
                if len(action["actions"]) > 4:
                    print(f"{'':<25} {'':<15} {'':<10} {'... and ' + str(len(action['actions']) - 3) + ' more':<30}")
    else:
        print("No healing actions in the last 24 hours")
        
    print("\n" + "=" * 80)
    print("Dashboard refreshed at:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    print("=" * 80)

if __name__ == "__main__":
    # Ensure directories exist
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(DIAGNOSTICS_DIR, exist_ok=True)
    
    # Print the dashboard
    print_api_health()
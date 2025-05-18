#!/usr/bin/env python3
"""
API Status Checker

This script checks the status of all API services and displays a report.
"""

import os
import json
import sys
import time
from typing import Dict, Any

def get_service_status(service: str) -> Dict[str, Any]:
    """
    Get status of a service from health file.
    
    Args:
        service: Service name
        
    Returns:
        Service health status
    """
    health_file = os.path.join("data", f"{service}_health.json")
    
    if not os.path.exists(health_file):
        return {
            "status": "unknown",
            "last_updated": 0,
            "working_endpoints": [],
            "degraded_endpoints": [],
            "failed_endpoints": []
        }
    
    try:
        with open(health_file, "r") as f:
            status = json.load(f)
            return status
    except Exception as e:
        print(f"Error reading status for {service}: {e}")
        return {
            "status": "unknown",
            "last_updated": 0,
            "working_endpoints": [],
            "degraded_endpoints": [],
            "failed_endpoints": []
        }

def get_all_services_status() -> Dict[str, Dict[str, Any]]:
    """
    Get status of all API services.
    
    Returns:
        Dictionary mapping services to health status
    """
    api_services = [
        "birdeye",
        "dexscreener", 
        "jupiter",
        "solscan",
        "helius",
        "goplus"
    ]
    
    status = {}
    
    for service in api_services:
        status[service] = get_service_status(service)
    
    return status

def format_time(timestamp: float) -> str:
    """
    Format timestamp as human-readable time.
    
    Args:
        timestamp: Unix timestamp
        
    Returns:
        Formatted time string
    """
    if timestamp == 0:
        return "Never"
    
    # Calculate how long ago
    now = time.time()
    diff = now - timestamp
    
    if diff < 60:
        return "Just now"
    elif diff < 3600:
        minutes = int(diff / 60)
        return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
    elif diff < 86400:
        hours = int(diff / 3600)
        return f"{hours} hour{'s' if hours != 1 else ''} ago"
    else:
        days = int(diff / 86400)
        return f"{days} day{'s' if days != 1 else ''} ago"

def display_status(status: Dict[str, Dict[str, Any]]) -> None:
    """
    Display status of all API services.
    
    Args:
        status: Dictionary mapping services to health status
    """
    print("\n=== API Services Status ===\n")
    
    # Count services by status
    status_counts = {"healthy": 0, "degraded": 0, "critical": 0, "unknown": 0}
    
    for service, service_status in status.items():
        service_state = service_status.get("status", "unknown")
        status_counts[service_state] += 1
    
    print(f"Summary: {status_counts['healthy']} healthy, {status_counts['degraded']} degraded, {status_counts['critical']} critical, {status_counts['unknown']} unknown\n")
    
    for service, service_status in sorted(status.items()):
        service_state = service_status.get("status", "unknown")
        last_updated = service_status.get("last_updated", 0)
        working_endpoints = service_status.get("working_endpoints", [])
        
        # Choose status symbol
        if service_state == "healthy":
            status_symbol = "✅"
        elif service_state == "degraded":
            status_symbol = "⚠️"
        elif service_state == "critical":
            status_symbol = "❌"
        else:
            status_symbol = "❓"
        
        print(f"{status_symbol} {service.upper()}")
        print(f"   Status: {service_state}")
        print(f"   Last checked: {format_time(last_updated)}")
        
        if working_endpoints:
            print(f"   Working endpoints: {len(working_endpoints)}")
            for i, endpoint in enumerate(working_endpoints[:3]):
                print(f"     {i+1}. {endpoint}")
            if len(working_endpoints) > 3:
                print(f"     ... and {len(working_endpoints) - 3} more")
        else:
            print("   No working endpoints found")
        
        print("")

def main():
    """Main entry point"""
    status = get_all_services_status()
    display_status(status)

if __name__ == "__main__":
    main()
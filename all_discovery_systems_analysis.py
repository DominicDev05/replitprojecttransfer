#!/usr/bin/env python3
"""
Complete Discovery Systems Analysis
==================================

This script analyzes all discovery systems in the project to identify:
1. Which APIs they use
2. What parameters they accept
3. How volume filtering works (or doesn't work)
4. Current status and functionality
"""

import os
import inspect
import importlib.util
from typing import Dict, List, Any, Optional

def analyze_discovery_systems():
    """Analyze all discovery systems in the project"""
    
    print("=" * 80)
    print("COMPLETE DISCOVERY SYSTEMS ANALYSIS")
    print("=" * 80)
    
    discovery_files = [
        # Current active systems
        "solana_tracker_filtered_discovery.py",
        "optimized_dex_discovery.py", 
        "fixed_volume_filtering_discovery.py",
        
        # API-specific systems
        "birdeye_discovery.py",
        "jupiter_discovery.py", 
        "helius_discovery.py",
        "solscan_discovery.py",
        "dexscreener_discovery.py",
        
        # Enhanced systems
        "enhanced_dexscreener_discovery.py",
        "improved_token_discovery.py",
        "unified_token_discovery.py",
        "better_token_discovery.py",
        
        # Rapid/Fast systems
        "rapid_discovery_connector.py",
        "fast_discovery.py",
        "high_frequency_token_discovery.py",
        
        # Unified systems
        "final_unified_discovery.py",
        "unified_enhanced_discovery.py",
        
        # Backup systems
        "backup_old_discovery/enhanced_token_discovery.py",
        "backup_old_discovery/rapid_token_discovery.py"
    ]
    
    systems_analysis = {}
    
    for file_name in discovery_files:
        if os.path.exists(file_name):
            print(f"\n{'='*60}")
            print(f"ANALYZING: {file_name}")
            print(f"{'='*60}")
            
            try:
                analysis = analyze_single_system(file_name)
                systems_analysis[file_name] = analysis
                
                print(f"📋 CLASS: {analysis.get('class_name', 'Unknown')}")
                print(f"🌐 APIS: {', '.join(analysis.get('apis', []))}")
                print(f"📊 VOLUME FILTERING: {analysis.get('volume_filtering', 'Unknown')}")
                print(f"⚙️  PARAMETERS: {len(analysis.get('parameters', []))} found")
                
                if analysis.get('parameters'):
                    for param in analysis['parameters'][:5]:  # Show first 5
                        print(f"   - {param}")
                    if len(analysis['parameters']) > 5:
                        print(f"   ... and {len(analysis['parameters']) - 5} more")
                
                print(f"🔧 STATUS: {analysis.get('status', 'Unknown')}")
                
            except Exception as e:
                print(f"❌ ERROR analyzing {file_name}: {e}")
                systems_analysis[file_name] = {"error": str(e)}
        else:
            print(f"❌ FILE NOT FOUND: {file_name}")
    
    print(f"\n{'='*80}")
    print("SUMMARY OF ALL DISCOVERY SYSTEMS")
    print(f"{'='*80}")
    
    working_systems = []
    broken_systems = []
    
    for file_name, analysis in systems_analysis.items():
        if "error" in analysis:
            broken_systems.append(file_name)
        else:
            status = analysis.get('status', 'Unknown')
            if 'working' in status.lower() or 'active' in status.lower():
                working_systems.append((file_name, analysis))
            else:
                broken_systems.append(file_name)
    
    print(f"\n✅ WORKING SYSTEMS ({len(working_systems)}):")
    for file_name, analysis in working_systems:
        apis = ', '.join(analysis.get('apis', []))
        volume = analysis.get('volume_filtering', 'No')
        print(f"   {file_name}")
        print(f"     APIs: {apis}")
        print(f"     Volume Filtering: {volume}")
    
    print(f"\n❌ BROKEN/INACTIVE SYSTEMS ({len(broken_systems)}):")
    for file_name in broken_systems:
        print(f"   {file_name}")
    
    return systems_analysis

def analyze_single_system(file_path: str) -> Dict[str, Any]:
    """Analyze a single discovery system file"""
    
    analysis = {
        "file_path": file_path,
        "class_name": None,
        "apis": [],
        "parameters": [],
        "volume_filtering": "Unknown",
        "status": "Unknown"
    }
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Find class names
        import re
        class_matches = re.findall(r'class\s+(\w+)', content)
        if class_matches:
            analysis["class_name"] = class_matches[0]
        
        # Identify APIs used
        apis = []
        if 'solanatracker' in content.lower() or 'solana_tracker' in content.lower():
            apis.append("Solana Tracker")
        if 'dexscreener' in content.lower():
            apis.append("DexScreener")
        if 'birdeye' in content.lower():
            apis.append("BirdEye")
        if 'jupiter' in content.lower():
            apis.append("Jupiter")
        if 'helius' in content.lower():
            apis.append("Helius")
        if 'solscan' in content.lower():
            apis.append("Solscan")
        if 'pump.fun' in content.lower() or 'pumpfun' in content.lower():
            apis.append("Pump.fun")
        
        analysis["apis"] = apis
        
        # Check for volume filtering
        volume_filtering = "No"
        if 'volume' in content.lower() and ('filter' in content.lower() or 'min' in content.lower()):
            if 'minvolume' in content.lower() or 'min_volume' in content.lower():
                volume_filtering = "Yes - API Parameter"
            elif 'volume' in content.lower() and '1000' in content:
                volume_filtering = "Yes - Local Filter"
            else:
                volume_filtering = "Partial"
        
        analysis["volume_filtering"] = volume_filtering
        
        # Find parameters
        param_patterns = [
            r'["\']min_volume["\']',
            r'["\']minVolume["\']',
            r'["\']min_market_cap["\']',
            r'["\']minMarketCap["\']',
            r'["\']max_market_cap["\']',
            r'["\']maxMarketCap["\']',
            r'["\']min_liquidity["\']',
            r'["\']minLiquidity["\']',
            r'["\']limit["\']',
            r'["\']offset["\']'
        ]
        
        parameters = []
        for pattern in param_patterns:
            matches = re.findall(pattern, content)
            for match in matches:
                param = match.strip('"\'')
                if param not in parameters:
                    parameters.append(param)
        
        analysis["parameters"] = parameters
        
        # Determine status
        if 'deprecated' in content.lower() or 'old' in file_path.lower() or 'backup' in file_path.lower():
            analysis["status"] = "Deprecated/Backup"
        elif apis and volume_filtering != "No":
            analysis["status"] = "Working with Volume Filter"
        elif apis:
            analysis["status"] = "Working but No Volume Filter"
        else:
            analysis["status"] = "Inactive/Broken"
            
    except Exception as e:
        analysis["status"] = f"Error: {e}"
    
    return analysis

if __name__ == "__main__":
    analyze_discovery_systems()
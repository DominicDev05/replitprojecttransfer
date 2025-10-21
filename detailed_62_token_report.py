#!/usr/bin/env python3
"""
Detailed 62-token report with AI exit reasoning
Format: Token Name | Entry | 1st Exit | 2nd Exit | 3rd Exit | Total ROI | HELD | AI Reasoning
"""
import json
import os
from datetime import datetime
from pathlib import Path

def main():
    tracking_dir = Path('data/token_tracking')
    
    if not tracking_dir.exists():
        print(f"❌ Directory not found: {tracking_dir}")
        return
    
    # Get most recent 62 JSON files (by modification time)
    json_files = sorted(tracking_dir.glob('*.json'), 
                       key=lambda x: os.path.getmtime(x), 
                       reverse=True)[:62]
    
    # Get database exit signals for AI reasoning
    exit_reasoning_db = get_database_exits()
    
    print("\n" + "=" * 200)
    print(f"{'TOKEN NAME':<25} | {'ENTRY MC':<12} | {'1ST EXIT':<18} | {'2ND EXIT':<18} | {'3RD EXIT':<18} | {'TOTAL ROI':<12} | {'HELD':<8} | {'AI REASONING':<50}")
    print("=" * 200)
    
    tokens_data = []
    
    for json_file in json_files:
        try:
            with open(json_file, 'r') as f:
                data = json.load(f)
            
            # Extract basic info
            name = data.get('name', 'Unknown')[:23]
            entry_mc = data.get('entry_market_cap', 0)
            entry_mc_str = f"${entry_mc/1000:.0f}K" if entry_mc > 0 else "N/A"
            
            signals_sent = data.get('signals_sent', [])
            
            # Extract exit signals in order
            tp_signals = [s for s in signals_sent if s.startswith('TP_')]
            sell_signal = 'SELL' in signals_sent
            
            # Format exits
            exit_1 = tp_signals[0] if len(tp_signals) >= 1 else ("SELL" if sell_signal and len(tp_signals) == 0 else "-")
            exit_2 = tp_signals[1] if len(tp_signals) >= 2 else ("SELL" if sell_signal and len(tp_signals) == 1 else "-")
            exit_3 = tp_signals[2] if len(tp_signals) >= 3 else ("SELL" if sell_signal and len(tp_signals) == 2 else "-")
            
            # Get ROI for each exit from database
            token_address = data.get('address', '')
            exit_1_roi = get_exit_roi(exit_reasoning_db, token_address, exit_1)
            exit_2_roi = get_exit_roi(exit_reasoning_db, token_address, exit_2)
            exit_3_roi = get_exit_roi(exit_reasoning_db, token_address, exit_3)
            
            exit_1_str = f"{exit_1} ({exit_1_roi})" if exit_1 != "-" else "-"
            exit_2_str = f"{exit_2} ({exit_2_roi})" if exit_2 != "-" else "-"
            exit_3_str = f"{exit_3} ({exit_3_roi})" if exit_3 != "-" else "-"
            
            # Calculate total ROI
            final_roi = data.get('final_roi_pct', 0) or data.get('max_roi_pct', 0) or data.get('current_roi_pct', 0)
            total_roi_str = f"{final_roi:+.1f}%" if final_roi != 0 else "N/A"
            
            # Held status
            monitoring_active = data.get('monitoring_active', False)
            held_str = "YES 🟢" if monitoring_active else "NO 🔴"
            
            # Get AI reasoning from database
            reasoning = get_ai_reasoning(exit_reasoning_db, token_address)
            
            tokens_data.append({
                'name': name,
                'entry_mc': entry_mc_str,
                'exit_1': exit_1_str,
                'exit_2': exit_2_str,
                'exit_3': exit_3_str,
                'total_roi': total_roi_str,
                'held': held_str,
                'reasoning': reasoning,
                'roi_numeric': final_roi
            })
            
        except Exception as e:
            print(f"Error processing {json_file}: {e}")
    
    # Print all tokens
    for token in tokens_data:
        print(f"{token['name']:<25} | {token['entry_mc']:<12} | {token['exit_1']:<18} | {token['exit_2']:<18} | {token['exit_3']:<18} | {token['total_roi']:<12} | {token['held']:<8} | {token['reasoning']:<50}")
    
    print("=" * 200)
    
    # Summary statistics
    print(f"\n📊 SUMMARY STATISTICS:")
    print(f"Total Tokens: {len(tokens_data)}")
    
    exited_count = sum(1 for t in tokens_data if "SELL" in t['exit_1'] or "TP_" in t['exit_1'])
    held_count = sum(1 for t in tokens_data if "YES" in t['held'])
    
    print(f"Tokens with Exits: {exited_count}")
    print(f"Tokens Still Held: {held_count}")
    print(f"No Action Taken: {len(tokens_data) - exited_count}")
    
    # ROI stats
    rois = [t['roi_numeric'] for t in tokens_data if t['roi_numeric'] != 0]
    if rois:
        print(f"\n💰 ROI STATISTICS:")
        print(f"Average ROI: {sum(rois)/len(rois):.1f}%")
        print(f"Best ROI: {max(rois):.1f}%")
        print(f"Worst ROI: {min(rois):.1f}%")
        print(f"Win Rate: {sum(1 for r in rois if r > 0)}/{len(rois)} ({sum(1 for r in rois if r > 0)/len(rois)*100:.1f}%)")
    
    # Signal statistics
    tp_only = sum(1 for t in tokens_data if "TP_" in t['exit_1'] and "SELL" not in t['exit_1'] + t['exit_2'] + t['exit_3'])
    sell_only = sum(1 for t in tokens_data if "SELL" in (t['exit_1'] + t['exit_2'] + t['exit_3']) and "TP_" not in t['exit_1'])
    both = sum(1 for t in tokens_data if "TP_" in t['exit_1'] and "SELL" in (t['exit_1'] + t['exit_2'] + t['exit_3']))
    
    print(f"\n📤 SIGNAL BREAKDOWN:")
    print(f"TP Signals Only: {tp_only}")
    print(f"SELL Signals Only: {sell_only}")
    print(f"Both TP + SELL: {both}")
    
    print(f"\n⚠️ CRITICAL FINDING:")
    print(f"Tokens where AI made decisions but signals may not have reached Telegram: {exited_count}")
    print(f"This was the bug we just fixed - AI was working, but signals weren't being sent!")

def get_database_exits():
    """Get all exit signals from database"""
    try:
        from models import app, db, ExitSignal
        
        with app.app_context():
            exits = ExitSignal.query.all()
            
            # Group by token address
            exit_map = {}
            for exit_sig in exits:
                addr = exit_sig.token_address
                if addr not in exit_map:
                    exit_map[addr] = []
                
                exit_map[addr].append({
                    'type': exit_sig.exit_type,
                    'roi': exit_sig.exit_roi_pct,
                    'reasoning': exit_sig.ai_exit_reasoning,
                    'timestamp': exit_sig.exit_timestamp
                })
            
            return exit_map
    except Exception as e:
        print(f"Warning: Could not load database: {e}")
        return {}

def get_exit_roi(exit_db, token_address, exit_type):
    """Get ROI for specific exit from database"""
    if not exit_db or token_address not in exit_db or exit_type == "-":
        return ""
    
    exits = exit_db[token_address]
    
    # Find matching exit type
    for exit in exits:
        if exit_type == "SELL" and exit['type'] == 'SELL':
            return f"{exit['roi']:+.1f}%"
        elif exit_type.startswith("TP_") and exit['type'] == 'TAKE_PROFIT':
            return f"{exit['roi']:+.1f}%"
    
    return ""

def get_ai_reasoning(exit_db, token_address):
    """Get AI reasoning for token exits"""
    if not exit_db or token_address not in exit_db:
        return "No exits recorded"
    
    exits = exit_db[token_address]
    
    # Sort by timestamp
    exits_sorted = sorted(exits, key=lambda x: x['timestamp'])
    
    # Get most recent reasoning
    if exits_sorted:
        latest = exits_sorted[-1]
        reasoning = latest['reasoning'] or "AI exit decision"
        
        # Truncate if too long
        if len(reasoning) > 47:
            reasoning = reasoning[:44] + "..."
        
        return reasoning
    
    return "No exits"

if __name__ == "__main__":
    main()

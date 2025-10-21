#!/usr/bin/env python3
"""
Analyze all 62 tokens from user's manual tracking data
Generate comprehensive report with AI exit decisions and reasoning
"""
import json
import os
from datetime import datetime
from pathlib import Path

def analyze_token_file(file_path):
    """Parse token tracking JSON and extract exit data"""
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
        
        # Extract key information
        token_info = {
            'name': data.get('name', 'Unknown'),
            'symbol': data.get('symbol', ''),
            'address': data.get('address', ''),
            'entry_price': data.get('entry_price', 0),
            'entry_market_cap': data.get('entry_market_cap', 0),
            'entry_time': data.get('entry_time', 0),
            'signals_sent': data.get('signals_sent', []),
            'status': data.get('status', 'UNKNOWN'),
            'current_roi_pct': data.get('current_roi_pct', 0),
            'max_roi_pct': data.get('max_roi_pct', 0),
            'final_roi_pct': data.get('final_roi_pct', 0),
            'monitoring_active': data.get('monitoring_active', False),
            'price_history': data.get('price_history', []),
        }
        
        # Extract exit signals and their ROI at time of decision
        exits = {}
        
        # Parse signals_sent array for exit timing
        for signal in token_info['signals_sent']:
            if signal.startswith('TP_'):
                exits[signal] = {'roi': None, 'reasoning': 'Signal sent'}
            elif signal == 'SELL':
                exits['SELL'] = {'roi': None, 'reasoning': 'Full exit signal sent'}
        
        # Try to get more details from price_history if available
        # (AI decisions might be embedded in state updates)
        
        return token_info, exits
        
    except Exception as e:
        print(f"Error parsing {file_path}: {e}")
        return None, None

def get_roi_from_history(price_history, entry_price):
    """Calculate ROI from price history"""
    if not price_history or not entry_price:
        return []
    
    roi_points = []
    for point in price_history:
        if isinstance(point, dict) and 'price' in point:
            price = point['price']
            roi = ((price - entry_price) / entry_price) * 100
            roi_points.append({
                'timestamp': point.get('timestamp', 0),
                'price': price,
                'roi': roi
            })
    return roi_points

def main():
    tracking_dir = Path('data/token_tracking')
    
    if not tracking_dir.exists():
        print(f"❌ Directory not found: {tracking_dir}")
        return
    
    # Get all JSON files
    json_files = list(tracking_dir.glob('*.json'))
    print(f"📊 Found {len(json_files)} token tracking files\n")
    
    # Analyze each token
    results = []
    
    for json_file in sorted(json_files, key=lambda x: os.path.getmtime(x), reverse=True)[:62]:
        token_info, exits = analyze_token_file(json_file)
        
        if token_info:
            # Count TP signals
            tp_count = sum(1 for s in token_info['signals_sent'] if s.startswith('TP_'))
            sell_sent = 'SELL' in token_info['signals_sent']
            
            results.append({
                'info': token_info,
                'exits': exits,
                'tp_count': tp_count,
                'sell_sent': sell_sent
            })
    
    # Generate report
    print("=" * 180)
    print(f"{'Token Name':<25} | {'Entry MC':<12} | {'1st Exit':<20} | {'2nd Exit':<20} | {'3rd Exit':<20} | {'Total ROI':<10} | {'Status':<12} | {'AI Reasoning':<30}")
    print("=" * 180)
    
    for result in results[:62]:
        info = result['info']
        exits = result['exits']
        
        # Format token name
        name = f"{info['name'][:22]}..." if len(info['name']) > 25 else info['name']
        
        # Format entry market cap
        entry_mc = f"${info['entry_market_cap']/1000:.0f}K" if info['entry_market_cap'] > 0 else "N/A"
        
        # Extract exits in order
        signals = info['signals_sent']
        
        exit_1 = "-"
        exit_2 = "-"
        exit_3 = "-"
        
        tp_signals = [s for s in signals if s.startswith('TP_')]
        
        if len(tp_signals) >= 1:
            exit_1 = tp_signals[0]
        if len(tp_signals) >= 2:
            exit_2 = tp_signals[1]
        if len(tp_signals) >= 3:
            exit_3 = tp_signals[2]
        
        if 'SELL' in signals:
            # Find where SELL appears in sequence
            if exit_1 == "-":
                exit_1 = "SELL"
            elif exit_2 == "-":
                exit_2 = "SELL"
            elif exit_3 == "-":
                exit_3 = "SELL"
        
        # Calculate total ROI
        if info['final_roi_pct'] != 0:
            total_roi = f"{info['final_roi_pct']:+.1f}%"
        elif info['max_roi_pct'] != 0:
            total_roi = f"{info['max_roi_pct']:+.1f}%"
        elif info['current_roi_pct'] != 0:
            total_roi = f"{info['current_roi_pct']:+.1f}%"
        else:
            total_roi = "N/A"
        
        # Determine status
        if info['monitoring_active']:
            status = "🟢 HELD"
        elif 'SELL' in signals or len(tp_signals) >= 3:
            status = "🔴 EXITED"
        elif info['status'] == 'STOPPED':
            status = "⚫ STOPPED"
        else:
            status = info['status']
        
        # AI reasoning (simplified for table)
        if result['sell_sent']:
            reasoning = "Full exit"
        elif result['tp_count'] > 0:
            reasoning = f"{result['tp_count']} TP signals"
        else:
            reasoning = "No exits yet"
        
        print(f"{name:<25} | {entry_mc:<12} | {exit_1:<20} | {exit_2:<20} | {exit_3:<20} | {total_roi:<10} | {status:<12} | {reasoning:<30}")
    
    # Summary statistics
    print("=" * 180)
    print(f"\n📈 SUMMARY STATISTICS:")
    print(f"Total Tokens Analyzed: {len(results)}")
    print(f"Tokens with exits: {sum(1 for r in results if r['tp_count'] > 0 or r['sell_sent'])}")
    print(f"Tokens still held: {sum(1 for r in results if r['info']['monitoring_active'])}")
    print(f"Full exits (SELL): {sum(1 for r in results if r['sell_sent'])}")
    print(f"Partial exits (TP only): {sum(1 for r in results if r['tp_count'] > 0 and not r['sell_sent'])}")
    
    # ROI statistics
    rois = [r['info']['final_roi_pct'] or r['info']['max_roi_pct'] or r['info']['current_roi_pct'] 
            for r in results if (r['info']['final_roi_pct'] or r['info']['max_roi_pct'] or r['info']['current_roi_pct'])]
    
    if rois:
        print(f"\n💰 ROI STATISTICS:")
        print(f"Average ROI: {sum(rois)/len(rois):.1f}%")
        print(f"Best ROI: {max(rois):.1f}%")
        print(f"Worst ROI: {min(rois):.1f}%")
        print(f"Positive ROI: {sum(1 for r in rois if r > 0)} / {len(rois)}")
    
    # Check for AI reasoning in database
    print(f"\n🤖 Checking database for detailed AI exit reasoning...")
    check_database_exits()

def check_database_exits():
    """Check database for AI exit reasoning"""
    try:
        from models import app, db, ExitSignal
        
        with app.app_context():
            # Get all exit signals with AI reasoning
            exits = ExitSignal.query.order_by(ExitSignal.exit_timestamp.desc()).limit(62).all()
            
            if exits:
                print(f"\n📊 Found {len(exits)} exit signals in database with AI reasoning:\n")
                print(f"{'Token':<20} | {'Exit Type':<12} | {'ROI':<8} | {'AI Reasoning':<60}")
                print("-" * 120)
                
                for exit_sig in exits:
                    reasoning = exit_sig.ai_exit_reasoning[:57] + "..." if exit_sig.ai_exit_reasoning and len(exit_sig.ai_exit_reasoning) > 60 else exit_sig.ai_exit_reasoning or "N/A"
                    roi = f"{exit_sig.exit_roi_pct:+.1f}%" if exit_sig.exit_roi_pct else "N/A"
                    
                    print(f"{exit_sig.token_name[:20]:<20} | {exit_sig.exit_type:<12} | {roi:<8} | {reasoning:<60}")
            else:
                print("⚠️ No exit signals found in database (this is expected if signals weren't reaching DB)")
                
    except Exception as e:
        print(f"⚠️ Could not check database: {e}")

if __name__ == "__main__":
    main()

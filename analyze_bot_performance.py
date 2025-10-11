"""
Solana Memecoin Discovery Bot - Performance Analysis Script
Analyzes historical trading performance from the database
"""

import os
from datetime import datetime, timedelta
from models import app, db, SignalHistory
from sqlalchemy import func, case

def analyze_bot_performance():
    """
    Comprehensive performance analysis of the trading bot
    Returns detailed metrics on win rate, ROI, signal efficiency, etc.
    """
    with app.app_context():
        # Get all completed positions (tokens with SELL signals OR 3+ TP signals)
        sell_tokens = db.session.query(SignalHistory.token_address).filter(
            SignalHistory.signal_type == 'SELL'
        ).distinct().all()
        
        # Also get tokens with 3+ TP signals (even without SELL)
        tp_tokens = db.session.query(SignalHistory.token_address).filter(
            SignalHistory.signal_type.in_(['TP_1', 'TP_2', 'TP_3', 'TP_4'])
        ).group_by(SignalHistory.token_address).having(
            func.count(SignalHistory.id) >= 3
        ).all()
        
        # Combine both sets
        completed_addresses = list(set([t[0] for t in sell_tokens] + [t[0] for t in tp_tokens]))
        
        if not completed_addresses:
            print("=" * 80)
            print("📊 SOLANA MEMECOIN BOT - PERFORMANCE REPORT")
            print("=" * 80)
            print("\n⚠️  No completed positions yet. The bot is still monitoring active positions.")
            print("\n📈 To see complete performance metrics, wait for positions to exit.")
            
            # Show active monitoring stats
            active_signals = SignalHistory.query.filter(
                SignalHistory.monitoring_active == True
            ).count()
            
            total_signals = SignalHistory.query.count()
            
            print(f"\n📊 Current Activity:")
            print(f"   • Total signals sent: {total_signals}")
            print(f"   • Active positions: {active_signals}")
            
            # Show signal type breakdown
            signal_breakdown = db.session.query(
                SignalHistory.signal_type,
                func.count(SignalHistory.id).label('count'),
                func.avg(SignalHistory.roi_at_signal).label('avg_roi'),
                func.max(SignalHistory.roi_at_signal).label('max_roi')
            ).group_by(SignalHistory.signal_type).all()
            
            print(f"\n📊 Signal Type Breakdown:")
            for sig_type, count, avg_roi, max_roi in signal_breakdown:
                print(f"   • {sig_type}: {count} signals (Avg ROI: {avg_roi:.2f}%, Max: {max_roi:.2f}%)")
            
            return
        
        # Analyze completed positions
        position_data = []
        
        for token_address in completed_addresses:
            signals = SignalHistory.query.filter(
                SignalHistory.token_address == token_address
            ).order_by(SignalHistory.signal_timestamp).all()
            
            if not signals:
                continue
            
            # Find entry and exit
            entry_signal = signals[0]
            
            # Count TP signals
            tp_signals = [s for s in signals if s.signal_type.startswith('TP_')]
            
            # Exit can be either SELL signal or last TP if 3+ TPs were sent
            sell_signal = next((s for s in signals if s.signal_type == 'SELL'), None)
            
            if sell_signal:
                # Normal exit via SELL
                exit_signal = sell_signal
                exit_type = 'SELL'
            elif len(tp_signals) >= 3:
                # Position completed via 3 TP signals
                exit_signal = tp_signals[-1]  # Last TP signal
                exit_type = 'TP_MAX'
            else:
                # Position not truly complete, skip it
                continue
            
            position_data.append({
                'token_name': exit_signal.token_name,
                'token_symbol': exit_signal.token_symbol,
                'entry_time': entry_signal.signal_timestamp,
                'exit_time': exit_signal.signal_timestamp,
                'final_roi': exit_signal.roi_at_signal,
                'tp_count': len(tp_signals),
                'max_roi': max([s.roi_at_signal for s in tp_signals]) if tp_signals else 0,
                'duration_hours': (exit_signal.signal_timestamp - entry_signal.signal_timestamp).total_seconds() / 3600,
                'exit_type': exit_type
            })
        
        # Calculate metrics
        total_positions = len(position_data)
        
        wins = [p for p in position_data if p['final_roi'] >= 30]  # User target: 30% gains
        small_wins = [p for p in position_data if 0 < p['final_roi'] < 30]
        small_losses = [p for p in position_data if -50 < p['final_roi'] <= 0]  # User target: avoid >50% losses
        big_losses = [p for p in position_data if p['final_roi'] <= -50]
        
        win_rate = (len(wins) + len(small_wins)) / total_positions * 100 if total_positions > 0 else 0
        avg_roi = sum(p['final_roi'] for p in position_data) / total_positions if total_positions > 0 else 0
        avg_duration = sum(p['duration_hours'] for p in position_data) / total_positions if total_positions > 0 else 0
        
        # Print comprehensive report
        print("=" * 80)
        print("📊 SOLANA MEMECOIN BOT - PERFORMANCE REPORT")
        print("=" * 80)
        print(f"\n📅 Report Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
        
        print("\n" + "=" * 80)
        print("📈 OVERALL PERFORMANCE")
        print("=" * 80)
        print(f"Total Completed Positions: {total_positions}")
        print(f"Average ROI: {avg_roi:.2f}%")
        print(f"Average Hold Duration: {avg_duration:.2f} hours")
        
        print("\n" + "=" * 80)
        print("🎯 WIN/LOSS BREAKDOWN")
        print("=" * 80)
        print(f"🏆 Big Wins (≥30% ROI): {len(wins)} ({len(wins)/total_positions*100:.1f}%)" if total_positions > 0 else "🏆 Big Wins (≥30% ROI): 0")
        print(f"✅ Small Wins (0-30% ROI): {len(small_wins)} ({len(small_wins)/total_positions*100:.1f}%)" if total_positions > 0 else "✅ Small Wins (0-30% ROI): 0")
        print(f"⚠️  Small Losses (0 to -50%): {len(small_losses)} ({len(small_losses)/total_positions*100:.1f}%)" if total_positions > 0 else "⚠️  Small Losses (0 to -50%): 0")
        print(f"❌ Big Losses (< -50%): {len(big_losses)} ({len(big_losses)/total_positions*100:.1f}%)" if total_positions > 0 else "❌ Big Losses (< -50%): 0")
        print(f"\n📊 Overall Win Rate: {win_rate:.2f}%")
        
        print("\n" + "=" * 80)
        print("🎯 TARGET ACHIEVEMENT")
        print("=" * 80)
        target_wins = len(wins)
        target_losses = len(big_losses)
        print(f"✅ Achieved 30%+ Gains: {target_wins} positions")
        print(f"❌ Losses >50%: {target_losses} positions")
        
        if target_wins > 0 and target_losses == 0:
            print("🏆 EXCELLENT! Meeting user targets: 30% gains, avoiding >50% losses")
        elif target_wins > 0:
            print("⚠️  GOOD! Achieving 30% gains, but need to reduce big losses")
        elif target_losses == 0:
            print("✅ GOOD! Avoiding big losses, but need more 30%+ wins")
        else:
            print("⚠️  NEEDS IMPROVEMENT: Focus on 30% gains and avoiding >50% losses")
        
        # Detailed position breakdown
        print("\n" + "=" * 80)
        print("📋 COMPLETED POSITIONS DETAIL")
        print("=" * 80)
        
        for i, pos in enumerate(sorted(position_data, key=lambda x: x['exit_time'], reverse=True), 1):
            outcome = "🏆" if pos['final_roi'] >= 30 else "✅" if pos['final_roi'] > 0 else "⚠️" if pos['final_roi'] >= -50 else "❌"
            exit_label = "SELL" if pos['exit_type'] == 'SELL' else "3 TPs"
            print(f"\n{i}. {outcome} {pos['token_symbol']} ({pos['token_name']})")
            print(f"   ROI: {pos['final_roi']:.2f}% | Max ROI: {pos['max_roi']:.2f}% | TP Signals: {pos['tp_count']}")
            print(f"   Duration: {pos['duration_hours']:.1f}h | Exit: {exit_label} @ {pos['exit_time'].strftime('%Y-%m-%d %H:%M')}")
        
        # Signal efficiency analysis
        print("\n" + "=" * 80)
        print("📊 SIGNAL EFFICIENCY")
        print("=" * 80)
        
        total_tp_signals = sum(p['tp_count'] for p in position_data)
        avg_tp_per_position = total_tp_signals / total_positions if total_positions > 0 else 0
        
        print(f"Total TP Signals Sent: {total_tp_signals}")
        print(f"Average TP per Position: {avg_tp_per_position:.2f}")
        print(f"Positions with 3+ TPs: {len([p for p in position_data if p['tp_count'] >= 3])}")
        
        # Best and worst performers
        if position_data:
            best = max(position_data, key=lambda x: x['final_roi'])
            worst = min(position_data, key=lambda x: x['final_roi'])
            
            print("\n" + "=" * 80)
            print("🏅 BEST & WORST PERFORMERS")
            print("=" * 80)
            print(f"🏆 Best: {best['token_symbol']} ({best['final_roi']:.2f}% ROI)")
            print(f"❌ Worst: {worst['token_symbol']} ({worst['final_roi']:.2f}% ROI)")
        
        print("\n" + "=" * 80)
        
        # Return summary dict for potential programmatic use
        return {
            "total_positions": total_positions,
            "win_rate": win_rate,
            "avg_roi": avg_roi,
            "big_wins": len(wins),
            "small_wins": len(small_wins),
            "small_losses": len(small_losses),
            "big_losses": len(big_losses),
            "avg_duration_hours": avg_duration,
            "target_achievement": {
                "30_percent_wins": target_wins,
                "losses_over_50": target_losses
            }
        }

if __name__ == "__main__":
    analyze_bot_performance()

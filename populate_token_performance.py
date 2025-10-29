#!/usr/bin/env python3
"""
Populate token_performance table from exit_signals data.
Calculates $10 investment returns following bot's actual exit strategy.
"""

import os
import sys
from datetime import datetime
from models import app, db, TokenPerformance
from sqlalchemy import text

def calculate_10_dollar_return(exits):
    """
    Calculate what a $10 investment would return following bot's exit strategy.
    
    CRITICAL: percent_to_exit is % of ORIGINAL position, not remaining.
    
    Example: 
    - Exit 1: Sold 40% of original at 80% ROI → $4.00 becomes $7.20 (+$3.20)
    - Exit 2: Sold 30% of original at 120% ROI → $3.00 becomes $6.60 (+$3.60)
    - Exit 3: Sold 30% of original at 100% ROI → $3.00 becomes $6.00 (+$3.00)
    - Total: $10 investment returned $19.80 (98% ROI)
    """
    total_return = 0
    original_investment = 10.0
    total_percent_sold = 0
    
    for exit_data in exits:
        percent_sold = exit_data.get('percent_sold', 0) or 0
        roi_pct = exit_data.get('roi_pct', 0) or 0
        
        if percent_sold > 0:
            # Calculate portion of ORIGINAL investment being sold
            portion = original_investment * (percent_sold / 100.0)
            
            # Calculate return on that portion
            portion_return = portion * (1 + roi_pct / 100.0)
            
            # Add to total return
            total_return += portion_return
            total_percent_sold += percent_sold
    
    # If we didn't exit 100%, add remaining at break-even
    if total_percent_sold < 100:
        remaining_percent = 100 - total_percent_sold
        remaining_value = original_investment * (remaining_percent / 100.0)
        total_return += remaining_value
    
    return round(total_return, 2)

def populate_token_performance():
    """
    Populate token_performance table from exit_signals data.
    """
    print("=" * 70)
    print("POPULATING TOKEN_PERFORMANCE TABLE")
    print("=" * 70)
    
    with app.app_context():
        # Create table if it doesn't exist
        db.create_all()
        print("✅ Table created/verified")
        
        # Get all tokens with exits
        query = text("""
            SELECT 
                es.token_address,
                es.token_name,
                es.token_symbol,
                MIN(es.entry_timestamp) as entry_timestamp,
                MIN(es.entry_price) as entry_price,
                MIN(es.entry_market_cap) as entry_market_cap,
                MAX(es.max_roi_pct) as max_roi_pct
            FROM exit_signals es
            GROUP BY es.token_address, es.token_name, es.token_symbol
            ORDER BY MIN(es.entry_timestamp) DESC
        """)
        
        tokens = db.session.execute(query).fetchall()
        print(f"\n📊 Found {len(tokens)} unique tokens with exits")
        
        # Process each token
        processed = 0
        for token in tokens:
            token_address = token[0]
            token_name = token[1]
            token_symbol = token[2]
            entry_timestamp = token[3]
            entry_price = token[4]
            entry_market_cap = token[5]
            max_roi_pct = token[6]
            
            # Get all exits for this token in chronological order
            exit_query = text("""
                SELECT 
                    exit_timestamp,
                    exit_price,
                    exit_market_cap,
                    exit_roi_pct,
                    exit_type,
                    ai_exit_reasoning,
                    percent_to_exit,
                    hours_held
                FROM exit_signals
                WHERE token_address = :addr
                ORDER BY exit_timestamp ASC
            """)
            
            exits = db.session.execute(exit_query, {"addr": token_address}).fetchall()
            
            if not exits:
                continue
            
            # Prepare ALL exit data (including final SELL)
            all_exits = []
            for exit_row in exits:  # Include ALL exits
                all_exits.append({
                    'timestamp': exit_row[0],
                    'price': exit_row[1],
                    'market_cap': exit_row[2],
                    'roi_pct': exit_row[3],
                    'type': exit_row[4],
                    'reason': exit_row[5],
                    'percent_sold': exit_row[6],
                    'hours_held': exit_row[7]
                })
            
            # Calculate total time held (entry to last exit)
            last_exit_timestamp = exits[-1][0]
            total_time_held_hours = (last_exit_timestamp - entry_timestamp).total_seconds() / 3600
            
            # Calculate weighted ROI using ALL exits
            total_weighted_roi = 0
            total_weight = 0
            for ed in all_exits:
                percent_sold = ed.get('percent_sold', 0) or 0
                roi_pct = ed.get('roi_pct', 0) or 0
                if percent_sold > 0:
                    total_weighted_roi += roi_pct * (percent_sold / 100.0)
                    total_weight += (percent_sold / 100.0)
            
            # Final weighted ROI
            if total_weight > 0:
                total_roi_pct = total_weighted_roi / total_weight
            else:
                # If no percent_sold data, use simple average
                total_roi_pct = sum(ed.get('roi_pct', 0) for ed in all_exits) / len(all_exits)
            
            # Calculate $10 investment return using ALL exits
            investment_10_return = calculate_10_dollar_return(all_exits)
            
            # For display in DB: use first 3 exits only
            exit_data = all_exits[:3]
            
            # Determine outcome category
            if total_roi_pct < 0:
                outcome_category = 'FAILURE'
            elif total_roi_pct < 60:
                outcome_category = 'LOW_PERFORMER'
            else:
                outcome_category = 'SUCCESSFUL'
            
            # Check if record exists
            existing = TokenPerformance.query.filter_by(token_address=token_address).first()
            
            if existing:
                # Update existing record
                existing.token_name = token_name
                existing.token_symbol = token_symbol
                existing.entry_timestamp = entry_timestamp
                existing.entry_market_cap = entry_market_cap
                existing.entry_price = entry_price
                existing.total_time_held_hours = total_time_held_hours
                existing.total_roi_pct = total_roi_pct
                existing.max_roi_pct = max_roi_pct
                existing.investment_10_return = investment_10_return
                existing.outcome_category = outcome_category
                
                # Update exits
                for idx, ed in enumerate(exit_data, 1):
                    if idx == 1:
                        existing.exit1_timestamp = ed.get('timestamp')
                        existing.exit1_market_cap = ed.get('market_cap')
                        existing.exit1_price = ed.get('price')
                        existing.exit1_roi_pct = ed.get('roi_pct')
                        existing.exit1_type = ed.get('type')
                        existing.exit1_reason = ed.get('reason')
                        existing.exit1_percent_sold = ed.get('percent_sold')
                    elif idx == 2:
                        existing.exit2_timestamp = ed.get('timestamp')
                        existing.exit2_market_cap = ed.get('market_cap')
                        existing.exit2_price = ed.get('price')
                        existing.exit2_roi_pct = ed.get('roi_pct')
                        existing.exit2_type = ed.get('type')
                        existing.exit2_reason = ed.get('reason')
                        existing.exit2_percent_sold = ed.get('percent_sold')
                    elif idx == 3:
                        existing.exit3_timestamp = ed.get('timestamp')
                        existing.exit3_market_cap = ed.get('market_cap')
                        existing.exit3_price = ed.get('price')
                        existing.exit3_roi_pct = ed.get('roi_pct')
                        existing.exit3_type = ed.get('type')
                        existing.exit3_reason = ed.get('reason')
                        existing.exit3_percent_sold = ed.get('percent_sold')
            else:
                # Create new record
                new_record = TokenPerformance(
                    token_address=token_address,
                    token_name=token_name,
                    token_symbol=token_symbol,
                    entry_timestamp=entry_timestamp,
                    entry_market_cap=entry_market_cap,
                    entry_price=entry_price,
                    total_time_held_hours=total_time_held_hours,
                    total_roi_pct=total_roi_pct,
                    max_roi_pct=max_roi_pct,
                    investment_10_return=investment_10_return,
                    outcome_category=outcome_category
                )
                
                # Add exits
                for idx, ed in enumerate(exit_data, 1):
                    if idx == 1:
                        new_record.exit1_timestamp = ed.get('timestamp')
                        new_record.exit1_market_cap = ed.get('market_cap')
                        new_record.exit1_price = ed.get('price')
                        new_record.exit1_roi_pct = ed.get('roi_pct')
                        new_record.exit1_type = ed.get('type')
                        new_record.exit1_reason = ed.get('reason')
                        new_record.exit1_percent_sold = ed.get('percent_sold')
                    elif idx == 2:
                        new_record.exit2_timestamp = ed.get('timestamp')
                        new_record.exit2_market_cap = ed.get('market_cap')
                        new_record.exit2_price = ed.get('price')
                        new_record.exit2_roi_pct = ed.get('roi_pct')
                        new_record.exit2_type = ed.get('type')
                        new_record.exit2_reason = ed.get('reason')
                        new_record.exit2_percent_sold = ed.get('percent_sold')
                    elif idx == 3:
                        new_record.exit3_timestamp = ed.get('timestamp')
                        new_record.exit3_market_cap = ed.get('market_cap')
                        new_record.exit3_price = ed.get('price')
                        new_record.exit3_roi_pct = ed.get('roi_pct')
                        new_record.exit3_type = ed.get('type')
                        new_record.exit3_reason = ed.get('reason')
                        new_record.exit3_percent_sold = ed.get('percent_sold')
                
                db.session.add(new_record)
            
            processed += 1
            
            # Commit every 50 records
            if processed % 50 == 0:
                db.session.commit()
                print(f"  ... processed {processed}/{len(tokens)} tokens")
        
        # Final commit
        db.session.commit()
        print(f"\n✅ Processed {processed} tokens")
        
        # Show summary
        print(f"\n{'='*70}")
        print("PERFORMANCE SUMMARY")
        print(f"{'='*70}")
        
        summary = db.session.execute(text("""
            SELECT 
                outcome_category,
                COUNT(*) as count,
                ROUND(AVG(total_roi_pct)::numeric, 1) as avg_roi,
                ROUND(AVG(investment_10_return)::numeric, 2) as avg_10_dollar_return
            FROM token_performance
            GROUP BY outcome_category
            ORDER BY avg_roi DESC
        """)).fetchall()
        
        for row in summary:
            category = row[0]
            count = row[1]
            avg_roi = row[2]
            avg_return = row[3]
            
            if category == 'SUCCESSFUL':
                icon = '✅'
            elif category == 'LOW_PERFORMER':
                icon = '⚠️'
            else:
                icon = '❌'
            
            print(f"{icon} {category:15s} {count:3d} tokens | Avg ROI: {avg_roi:+6.1f}% | Avg $10 → ${avg_return:6.2f}")
        
        print(f"\n{'='*70}")
        print("✅ TOKEN_PERFORMANCE TABLE POPULATED")
        print(f"{'='*70}")
        
        # Show top performers with exit percentages
        print(f"\n{'='*70}")
        print("TOP 5 PERFORMERS (WITH EXIT PERCENTAGES)")
        print(f"{'='*70}")
        
        top_performers = db.session.execute(text("""
            SELECT 
                token_symbol,
                entry_market_cap,
                exit1_roi_pct,
                exit1_percent_sold,
                exit2_roi_pct,
                exit2_percent_sold,
                exit3_roi_pct,
                exit3_percent_sold,
                total_time_held_hours,
                total_roi_pct,
                investment_10_return,
                outcome_category
            FROM token_performance
            WHERE outcome_category = 'SUCCESSFUL'
            ORDER BY total_roi_pct DESC
            LIMIT 5
        """)).fetchall()
        
        for row in top_performers:
            symbol = row[0] or 'N/A'
            entry_mc = f"${row[1]:,.0f}" if row[1] else "N/A"
            category = row[11]
            hours = f"{row[8]:.1f}h" if row[8] else "N/A"
            total_roi = f"{row[9]:+.1f}%" if row[9] is not None else "N/A"
            investment = f"${row[10]:.2f}" if row[10] else "$10.00"
            
            print(f"\n🏆 {symbol} | Entry MC: {entry_mc}")
            
            # Show exits with percentages
            if row[2] is not None:
                exit1_roi = f"{row[2]:+.1f}%"
                exit1_pct = f"({row[3]:.0f}% sold)" if row[3] else ""
                print(f"   TP #1: {exit1_roi} {exit1_pct}")
            
            if row[4] is not None:
                exit2_roi = f"{row[4]:+.1f}%"
                exit2_pct = f"({row[5]:.0f}% sold)" if row[5] else ""
                print(f"   TP #2: {exit2_roi} {exit2_pct}")
            
            if row[6] is not None:
                exit3_roi = f"{row[6]:+.1f}%"
                exit3_pct = f"({row[7]:.0f}% sold)" if row[7] else ""
                print(f"   TP #3: {exit3_roi} {exit3_pct}")
            
            print(f"   💰 Total: {total_roi} | ⏱️ {hours} | 💵 $10 → {investment}")
        
        print(f"\n{'='*70}")

if __name__ == "__main__":
    populate_token_performance()

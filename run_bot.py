"""
Run Memecoin Signal Bot

This script provides a simple command-line interface to run the memecoin signal bot,
analyze signals manually, or test the signal cycle.
"""

import os
import logging
import sys
import argparse
import asyncio
from datetime import datetime

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import components
from monitor_solbix_signals import SolbixMonitor
from message_parser import parse_signal_message, test_parser
from simplified_telegram_bot import test_send_message as send_test_message, send_buy_signal
from test_signal_cycle import run_token_signal_cycle
from enhanced_signal_analyzer import main as run_analysis

def print_header():
    """Print the bot header"""
    print("""
    ╭─────────────────────────────────────────────────╮
    │                                                 │
    │       MEMECOIN SIGNAL BOT - SOLBIX EDITION      │
    │                                                 │
    │               Version 1.0.0                     │
    │                                                 │
    ╰─────────────────────────────────────────────────╯
    """)

def print_menu():
    """Print the main menu"""
    print("""
    Select an option:
    
    1. Start monitoring Solbix signals
    2. Analyze a signal message manually
    3. Run enhanced signal analyzer
    4. Test full signal cycle
    5. Send test message
    6. Exit
    
    Enter your choice (1-6): """, end="")

async def start_monitoring():
    """Start the automatic monitoring of Solbix signals"""
    print("\nStarting Solbix signal monitoring...")
    print("Press Ctrl+C to stop monitoring\n")
    
    # Initialize the monitor
    monitor = SolbixMonitor()
    
    try:
        await monitor.run()
    except KeyboardInterrupt:
        print("\nMonitoring stopped by user")
    except Exception as e:
        logger.error(f"Error in monitoring: {e}")
    
    print("\nMonitoring stopped. Returning to menu.\n")

def analyze_manual_signal():
    """Analyze a manually entered signal message"""
    print("\nEnter the Solbix signal message (press Enter twice to finish):\n")
    
    # Collect multi-line input
    lines = []
    while True:
        line = input()
        if not line and lines and not lines[-1]:
            # Two consecutive empty lines
            break
        lines.append(line)
    
    message = "\n".join(lines)
    
    if not message.strip():
        print("No message entered. Returning to menu.\n")
        return
    
    # Parse and analyze the message
    parsed_data = parse_signal_message(message)
    
    if not parsed_data:
        print("\n❌ Failed to parse message. The format may not be recognized.\n")
        return
    
    # Print the parsed data
    print("\n✅ Successfully parsed signal message:")
    print(f"Token: {parsed_data.get('name')} ({parsed_data.get('symbol')})")
    print(f"Address: {parsed_data.get('address')}")
    print(f"Market Cap: ${parsed_data.get('market_cap', 0):,.2f}")
    print(f"5min Volume: ${parsed_data.get('vol_5min', 0):,.2f}")
    print(f"Top Holder: {parsed_data.get('top_holder_pct', 'N/A')}%")
    print(f"Confidence Score: {parsed_data.get('confidence_score', 'N/A')}%")
    print(f"Social Score: {parsed_data.get('social_score', 'N/A')}")
    print(f"Risk Level: {parsed_data.get('risk_level', 'N/A')}/5")
    print(f"Liquidity Burned: {parsed_data.get('liquidity_burned', False)}")
    print(f"Mint Function Disabled: {parsed_data.get('mint_disabled', False)}")
    
    # Check against our criteria
    criteria = {
        'min_market_cap': 70000,
        'max_market_cap': 11000000,
        'min_volume': 10000,
        'max_top_holder': 35,
        'min_confidence': 70,
        'min_social_score': 50,
        'max_risk_level': 2
    }
    
    meets_criteria = (
        parsed_data.get('market_cap', 0) >= criteria['min_market_cap'] and
        parsed_data.get('market_cap', 0) <= criteria['max_market_cap'] and
        parsed_data.get('vol_5min', 0) >= criteria['min_volume'] and
        parsed_data.get('top_holder_pct', 100) <= criteria['max_top_holder'] and
        parsed_data.get('confidence_score', 0) >= criteria['min_confidence'] and
        parsed_data.get('social_score', 0) >= criteria['min_social_score'] and
        parsed_data.get('risk_level', 5) <= criteria['max_risk_level'] and
        parsed_data.get('liquidity_burned', False) and
        parsed_data.get('mint_disabled', False)
    )
    
    # Print the result
    if meets_criteria:
        print("\n✅ This token MEETS our enhanced filtering criteria.\n")
        
        # Generate additional data needed for signals
        parsed_data['min_target_mc'] = parsed_data['market_cap'] * 5  # 5x target
        parsed_data['max_target_mc'] = parsed_data['market_cap'] * 12  # 12x target
        parsed_data['signal_date'] = datetime.now().isoformat()
        parsed_data['token_id'] = hash(parsed_data['address']) % 10000  # For deterministic reason selection
        
        # Ask if they want to send a buy signal
        choice = input("Would you like to send a buy signal for this token? (y/n): ")
        if choice.lower() == 'y':
            success = send_buy_signal(parsed_data)
            if success:
                print("\n✅ Buy signal sent successfully!\n")
            else:
                print("\n❌ Failed to send buy signal.\n")
    else:
        print("\n❌ This token does NOT meet our enhanced filtering criteria.\n")
        
        # Print what criteria it fails
        if parsed_data.get('market_cap', 0) < criteria['min_market_cap']:
            print(f"❌ Market cap too low (< {criteria['min_market_cap']})")
        elif parsed_data.get('market_cap', 0) > criteria['max_market_cap']:
            print(f"❌ Market cap too high (> {criteria['max_market_cap']})")
            
        if parsed_data.get('vol_5min', 0) < criteria['min_volume']:
            print(f"❌ 5-minute volume too low (< {criteria['min_volume']})")
            
        if parsed_data.get('top_holder_pct', 100) > criteria['max_top_holder']:
            print(f"❌ Top holder concentration too high (> {criteria['max_top_holder']}%)")
            
        if parsed_data.get('confidence_score', 0) < criteria['min_confidence']:
            print(f"❌ Confidence score too low (< {criteria['min_confidence']}%)")
            
        if parsed_data.get('social_score', 0) < criteria['min_social_score']:
            print(f"❌ Social score too low (< {criteria['min_social_score']})")
            
        if parsed_data.get('risk_level', 5) > criteria['max_risk_level']:
            print(f"❌ Risk level too high (> {criteria['max_risk_level']})")
            
        if not parsed_data.get('liquidity_burned', False):
            print("❌ Liquidity not burned")
            
        if not parsed_data.get('mint_disabled', False):
            print("❌ Mint function not disabled")
    
    input("\nPress Enter to return to menu...")

def run_enhanced_analysis():
    """Run the enhanced signal analyzer"""
    print("\nRunning enhanced signal analyzer...")
    print("This will generate 500 simulated signals and analyze them against our criteria.")
    print("Results will be saved to the analysis_results directory.\n")
    
    try:
        run_analysis()
        print("\n✅ Analysis completed successfully!")
        print("Check the analysis_results directory for charts and report.\n")
    except Exception as e:
        logger.error(f"Error running analysis: {e}")
        print(f"\n❌ Error running analysis: {e}\n")
    
    input("Press Enter to return to menu...")

def test_signal_cycle():
    """Test the full signal cycle"""
    print("\nRunning full signal cycle test...")
    print("This will simulate a token through buy, take profit, and sell signals.\n")
    
    try:
        success = run_token_signal_cycle()
        if success:
            print("\n✅ Signal cycle test completed successfully!")
        else:
            print("\n❌ Signal cycle test failed!")
    except Exception as e:
        logger.error(f"Error in signal cycle test: {e}")
        print(f"\n❌ Error in signal cycle test: {e}")
    
    print("\nCheck generated_signals.log for the generated signals.\n")
    
    input("Press Enter to return to menu...")

def send_test():
    """Send a test message"""
    print("\nSending test message...")
    
    try:
        success = send_test_message()
        if success:
            print("\n✅ Test message sent successfully!")
        else:
            print("\n❌ Failed to send test message.")
    except Exception as e:
        logger.error(f"Error sending test message: {e}")
        print(f"\n❌ Error sending test message: {e}")
    
    print("\nCheck generated_signals.log for the test message.\n")
    
    input("Press Enter to return to menu...")

async def main():
    """Main function"""
    print_header()
    
    while True:
        print_menu()
        choice = input()
        
        if choice == '1':
            await start_monitoring()
        elif choice == '2':
            analyze_manual_signal()
        elif choice == '3':
            run_enhanced_analysis()
        elif choice == '4':
            test_signal_cycle()
        elif choice == '5':
            send_test()
        elif choice == '6':
            print("\nExiting Memecoin Signal Bot. Goodbye!\n")
            break
        else:
            print("\nInvalid choice. Please try again.\n")

if __name__ == "__main__":
    try:
        # Parse command-line arguments
        parser = argparse.ArgumentParser(description='Run Memecoin Signal Bot')
        parser.add_argument('--monitor', action='store_true', help='Start monitoring immediately')
        parser.add_argument('--analyze', action='store_true', help='Run enhanced signal analyzer')
        parser.add_argument('--test', action='store_true', help='Run signal cycle test')
        args = parser.parse_args()
        
        # Run the appropriate function based on arguments
        if args.monitor:
            asyncio.run(start_monitoring())
        elif args.analyze:
            run_enhanced_analysis()
        elif args.test:
            test_signal_cycle()
        else:
            # Run interactive menu
            asyncio.run(main())
            
    except KeyboardInterrupt:
        print("\nExiting Memecoin Signal Bot. Goodbye!\n")
    except Exception as e:
        logger.error(f"Error in main: {e}")
        print(f"\nAn error occurred: {e}\n")
        sys.exit(1)
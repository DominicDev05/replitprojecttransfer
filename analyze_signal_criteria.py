"""
Analyze Signal Criteria

This script analyzes tokens from Solbix signals to determine how many would meet our buy criteria
"""

import json
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Load the most recent simulation data
def load_simulated_data():
    """Load the most recent simulated signal data"""
    import glob
    import os
    
    # Find the most recent simulation file
    list_of_files = glob.glob('data/simulated_signals_*.json')
    if not list_of_files:
        logger.error("No simulation data found")
        return []
        
    latest_file = max(list_of_files, key=os.path.getctime)
    logger.info(f"Loading data from {latest_file}")
    
    with open(latest_file, 'r') as f:
        return json.load(f)

def analyze_buy_signals(data, confidence_threshold=70, 
                       min_market_cap=500000, 
                       min_social_score=50,
                       max_risk_level=2):
    """
    Analyze which tokens would receive buy signals based on our criteria
    
    Parameters:
    - data: List of token data
    - confidence_threshold: Minimum confidence score (%)
    - min_market_cap: Minimum market cap ($)
    - min_social_score: Minimum social score
    - max_risk_level: Maximum risk level (1-5)
    
    Returns:
    - dict: Analysis results
    """
    total_tokens = len(data)
    buy_signals = []
    successful_tokens = []
    
    for token in data:
        # Check if token is successful (performance > 1)
        is_successful = token.get('performance', 0) > 1
        if is_successful:
            successful_tokens.append(token)
        
        # Check if token meets our buy criteria
        meets_confidence = token.get('confidence_score', 0) >= confidence_threshold
        meets_market_cap = token.get('market_cap', 0) >= min_market_cap
        meets_social_score = token.get('social_score', 0) >= min_social_score
        meets_risk_level = token.get('risk_level', 5) <= max_risk_level
        
        # Only generate buy signal if all criteria are met
        if meets_confidence and meets_market_cap and meets_social_score and meets_risk_level:
            buy_signals.append({
                'name': token.get('name'),
                'symbol': token.get('symbol'),
                'market_cap': token.get('market_cap'),
                'confidence_score': token.get('confidence_score'),
                'social_score': token.get('social_score'),
                'risk_level': token.get('risk_level'),
                'performance': token.get('performance'),
                'is_successful': is_successful
            })
    
    # Calculate success rate of buy signals
    successful_buys = sum(1 for token in buy_signals if token['is_successful'])
    buy_signal_success_rate = (successful_buys / len(buy_signals)) * 100 if buy_signals else 0
    
    # Calculate overall success rate of all tokens
    overall_success_rate = (len(successful_tokens) / total_tokens) * 100 if total_tokens > 0 else 0
    
    # Calculate average performance of buy signals
    avg_performance = sum(token['performance'] for token in buy_signals) / len(buy_signals) if buy_signals else 0
    
    return {
        'total_tokens': total_tokens,
        'total_successful': len(successful_tokens),
        'overall_success_rate': overall_success_rate,
        'buy_signals_count': len(buy_signals),
        'successful_buys': successful_buys,
        'buy_signal_success_rate': buy_signal_success_rate,
        'avg_performance': avg_performance,
        'buy_signals': buy_signals
    }

def main():
    """Main function"""
    # Load data
    data = load_simulated_data()
    if not data:
        return
    
    # Analyze buy signals using our criteria
    results = analyze_buy_signals(data)
    
    # Print results
    print("\n===== SOLBIX SIGNAL ANALYSIS =====\n")
    print(f"Total tokens analyzed: {results['total_tokens']}")
    print(f"Total successful tokens: {results['total_successful']} ({results['overall_success_rate']:.2f}%)")
    print(f"\nTokens meeting buy signal criteria: {results['buy_signals_count']}")
    print(f"Successful buy signals: {results['successful_buys']} ({results['buy_signal_success_rate']:.2f}%)")
    print(f"Average performance of buy signals: {results['avg_performance']:.2f}x")
    
    # Print comparison
    improvement = results['buy_signal_success_rate'] - results['overall_success_rate']
    print(f"\nSuccess rate improvement: {improvement:.2f}% over baseline")
    
    # Print sample of tokens that would receive buy signals
    print("\nSample of tokens that would receive buy signals:")
    for i, token in enumerate(results['buy_signals'][:5]):  # Just show first 5
        print(f"{i+1}. {token['name']} ({token['symbol']})")
        print(f"   Market Cap: ${token['market_cap']:,.2f}")
        print(f"   Confidence: {token['confidence_score']:.2f}%")
        print(f"   Social Score: {token['social_score']:.2f}")
        print(f"   Risk Level: {token['risk_level']}")
        print(f"   Performance: {token['performance']:.2f}x")
        print(f"   Outcome: {'SUCCESS' if token['is_successful'] else 'FAILURE'}")
        print("")
    
    # Print summary
    print("\n===== SUMMARY =====")
    print(f"Our signal algorithm would pick {results['buy_signals_count']} out of {results['total_tokens']} tokens")
    print(f"Success rate: {results['buy_signal_success_rate']:.2f}% (vs {results['overall_success_rate']:.2f}% baseline)")
    print(f"Average return: {results['avg_performance']:.2f}x")
    
    if results['buy_signal_success_rate'] > results['overall_success_rate']:
        print("\nThe signal algorithm significantly improves success rate over raw Solbix signals")
    else:
        print("\nThe signal algorithm does not improve success rate over raw Solbix signals")

if __name__ == "__main__":
    main()
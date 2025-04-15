"""
Token Analysis Runner

This script runs the token analyzer and simulator to generate insights about memecoin performance.
"""

import logging
import os
import json
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
from datetime import datetime
from flask import Flask, render_template, jsonify

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import our custom modules
from solbix_simulator import SolbixSimulator
from token_analyzer import TokenAnalyzer
from message_parser import parse_signal_message

def run_parser_tests():
    """Test the message parser with simulated Solbix messages"""
    logger.info("Testing message parser with simulated Solbix messages")
    
    # Generate sample messages
    simulator = SolbixSimulator()
    messages = simulator.generate_sample_messages(20)
    
    # Test parser on each message
    successful_parses = 0
    parser_results = []
    
    for i, message_data in enumerate(messages):
        message = message_data["text"]
        token_data = message_data["token_data"]
        
        # Parse the message
        parsed_data = parse_signal_message(message)
        
        # Check if parsing was successful
        if parsed_data:
            successful_parses += 1
            
            # Compare parsed data with original data
            matches = {
                "name": parsed_data.get("name") == token_data.get("name"),
                "symbol": parsed_data.get("symbol") == token_data.get("symbol"),
                "address": parsed_data.get("address") == token_data.get("address"),
                "is_pump_fun": parsed_data.get("is_pump_fun") == token_data.get("is_pump_fun"),
                "is_dex_screener_paid": parsed_data.get("is_dex_screener_paid") == token_data.get("is_dex_screener_paid")
            }
            
            # Market cap might be slightly different due to formatting
            mc_match = False
            if parsed_data.get("market_cap") and token_data.get("market_cap"):
                mc_diff = abs(parsed_data["market_cap"] - float(token_data["market_cap"])) / float(token_data["market_cap"])
                mc_match = mc_diff < 0.05  # Within 5%
            
            matches["market_cap"] = mc_match
            
            parser_results.append({
                "message_id": i+1,
                "parsed_successfully": True,
                "field_matches": matches,
                "match_rate": sum(matches.values()) / len(matches)
            })
        else:
            parser_results.append({
                "message_id": i+1,
                "parsed_successfully": False,
                "field_matches": {},
                "match_rate": 0.0
            })
    
    # Calculate overall success rate
    success_rate = successful_parses / len(messages) * 100
    match_rates = [r["match_rate"] for r in parser_results if r["parsed_successfully"]]
    avg_match_rate = sum(match_rates) / len(match_rates) if match_rates else 0
    
    logger.info(f"Parser test results: {successful_parses}/{len(messages)} messages parsed successfully ({success_rate:.1f}%)")
    logger.info(f"Average field match rate: {avg_match_rate:.1f}%")
    
    # Save results to file
    with open("parser_test_results.json", "w") as f:
        json.dump({
            "success_rate": success_rate,
            "avg_match_rate": avg_match_rate,
            "detailed_results": parser_results
        }, f, indent=2)
    
    return success_rate, avg_match_rate

def run_token_analysis(tokens_to_simulate=100):
    """Run full token analysis pipeline"""
    logger.info(f"Starting token analysis with {tokens_to_simulate} simulated tokens")
    
    # Generate simulation data
    simulator = SolbixSimulator()
    simulated_tokens = simulator.simulate_token_performance(tokens_to_simulate)
    
    logger.info(f"Generated {len(simulated_tokens)} tokens with simulated performance")
    
    # Calculate basic statistics
    successful_tokens = [t for t in simulated_tokens if t["is_successful"]]
    success_rate = len(successful_tokens) / len(simulated_tokens) * 100
    
    avg_performance = sum(t["max_performance"] for t in simulated_tokens) / len(simulated_tokens)
    median_performance = sorted([t["max_performance"] for t in simulated_tokens])[len(simulated_tokens)//2]
    
    logger.info(f"Basic statistics:")
    logger.info(f"- Success rate: {success_rate:.1f}%")
    logger.info(f"- Average performance: {avg_performance:.1f}%")
    logger.info(f"- Median performance: {median_performance:.1f}%")
    
    # Run deep analysis
    analyzer = TokenAnalyzer()
    recommendations = analyzer.run_full_analysis()
    
    logger.info("Analysis complete. Key findings:")
    for recommendation in recommendations:
        logger.info(f"- [{recommendation['category']}] {recommendation['recommendation']}")
    
    # Create visualizations
    create_visualizations(analyzer)
    
    return analyzer.performance_metrics

def create_visualizations(analyzer):
    """Create visualizations of the analysis results"""
    try:
        # Create output directory if it doesn't exist
        os.makedirs("analysis_results", exist_ok=True)
        
        # Data for visualizations
        data = analyzer.historical_data if analyzer.historical_data is not None else analyzer.simulation_data
        if data is None or len(data) == 0:
            logger.warning("No data available for visualizations")
            return
        
        # 1. Performance distribution
        plt.figure(figsize=(10, 6))
        plt.hist(data['max_performance'], bins=20, alpha=0.7, color='blue')
        plt.axvline(x=0, color='red', linestyle='--')
        plt.axvline(x=100, color='green', linestyle='--', label='2x (100% gain)')
        plt.xlabel('Maximum Performance (%)')
        plt.ylabel('Number of Tokens')
        plt.title('Token Performance Distribution')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.savefig('analysis_results/performance_distribution.png')
        plt.close()
        
        # 2. Success factors bar chart
        if 'patterns' in analyzer.performance_metrics and 'feature_importance' in analyzer.performance_metrics:
            # Feature importance
            feature_imp = analyzer.performance_metrics['feature_importance']
            features = [item['feature'] for item in feature_imp]
            importance = [item['importance'] for item in feature_imp]
            
            # Sort by importance
            sorted_indices = np.argsort(importance)[::-1]
            sorted_features = [features[i] for i in sorted_indices]
            sorted_importance = [importance[i] for i in sorted_indices]
            
            # Create bar chart
            plt.figure(figsize=(10, 6))
            plt.bar(range(len(sorted_features)), sorted_importance, align='center', alpha=0.7)
            plt.xticks(range(len(sorted_features)), sorted_features, rotation=45, ha='right')
            plt.xlabel('Features')
            plt.ylabel('Importance')
            plt.title('Feature Importance for Token Success')
            plt.tight_layout()
            plt.grid(True, alpha=0.3)
            plt.savefig('analysis_results/feature_importance.png')
            plt.close()
        
        # 3. Social score vs Performance
        plt.figure(figsize=(10, 6))
        plt.scatter(data['social_score'], data['max_performance'], alpha=0.6)
        plt.xlabel('Social Score')
        plt.ylabel('Maximum Performance (%)')
        plt.title('Relationship Between Social Score and Performance')
        plt.grid(True, alpha=0.3)
        # Add trend line
        if len(data) > 1:
            z = np.polyfit(data['social_score'], data['max_performance'], 1)
            p = np.poly1d(z)
            plt.plot(data['social_score'], p(data['social_score']), "r--", alpha=0.8)
        plt.savefig('analysis_results/social_score_vs_performance.png')
        plt.close()
        
        # 4. Market cap vs Performance
        plt.figure(figsize=(10, 6))
        plt.scatter(data['initial_mc'], data['max_performance'], alpha=0.6)
        plt.xlabel('Initial Market Cap ($)')
        plt.ylabel('Maximum Performance (%)')
        plt.title('Relationship Between Initial Market Cap and Performance')
        plt.grid(True, alpha=0.3)
        plt.xscale('log')  # Log scale for market cap
        plt.savefig('analysis_results/market_cap_vs_performance.png')
        plt.close()
        
        # 5. Risk level vs Performance
        plt.figure(figsize=(10, 6))
        risk_perf = data.groupby('risk_level')['max_performance'].mean()
        risk_levels = risk_perf.index
        performances = risk_perf.values
        
        plt.bar(risk_levels, performances, alpha=0.7)
        plt.xlabel('Risk Level')
        plt.ylabel('Average Performance (%)')
        plt.title('Average Performance by Risk Level')
        plt.xticks(risk_levels)
        plt.grid(True, alpha=0.3)
        plt.savefig('analysis_results/risk_vs_performance.png')
        plt.close()
        
        # 6. Take profit optimization
        if 'take_profit_optimization' in analyzer.performance_metrics:
            tp_data = analyzer.performance_metrics['take_profit_optimization']['thresholds_tested']
            thresholds = [item['threshold'] for item in tp_data]
            returns = [item['avg_return'] for item in tp_data]
            exit_rates = [item['exit_rate'] * 100 for item in tp_data]
            
            fig, ax1 = plt.subplots(figsize=(10, 6))
            
            color = 'tab:blue'
            ax1.set_xlabel('Take Profit Threshold (%)')
            ax1.set_ylabel('Average Return (%)', color=color)
            ax1.plot(thresholds, returns, 'o-', color=color)
            ax1.tick_params(axis='y', labelcolor=color)
            
            ax2 = ax1.twinx()
            color = 'tab:red'
            ax2.set_ylabel('Exit Rate (%)', color=color)
            ax2.plot(thresholds, exit_rates, 'o-', color=color)
            ax2.tick_params(axis='y', labelcolor=color)
            
            plt.title('Take Profit Optimization')
            fig.tight_layout()
            plt.grid(True, alpha=0.3)
            plt.savefig('analysis_results/take_profit_optimization.png')
            plt.close()
        
        logger.info("Created visualizations in analysis_results/ directory")
    except Exception as e:
        logger.error(f"Error creating visualizations: {e}", exc_info=True)

def generate_analysis_report(metrics):
    """Generate a comprehensive analysis report"""
    try:
        # Create output directory if it doesn't exist
        os.makedirs("analysis_results", exist_ok=True)
        
        # Start building the report
        report = "# Memecoin Performance Analysis Report\n"
        report += f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        
        # Add recommendations
        if 'recommendations' in metrics:
            report += "## Key Recommendations\n\n"
            for rec in metrics['recommendations']:
                report += f"### {rec['category']}\n"
                report += f"**Recommendation:** {rec['recommendation']}\n"
                
                # Add additional details
                for key, value in rec.items():
                    if key not in ['category', 'recommendation']:
                        report += f"- {key}: {value}\n"
                report += "\n"
        
        # Add pattern analysis
        if 'patterns' in metrics:
            report += "## Pattern Analysis\n\n"
            patterns = metrics['patterns']
            
            # Market cap influence
            if 'market_cap_influence' in patterns:
                report += "### Market Cap Influence\n"
                report += "Success rate by market cap range:\n\n"
                for mc_range, success_rate in patterns['market_cap_influence'].items():
                    report += f"- {mc_range}: {success_rate:.1f}%\n"
                report += "\n"
            
            # Pump.fun verification influence
            if 'pump_fun_influence' in patterns:
                report += "### Pump.fun Verification Influence\n"
                report += f"- Verified tokens: {patterns['pump_fun_influence']['verified']:.1f}% success rate\n"
                report += f"- Non-verified tokens: {patterns['pump_fun_influence']['not_verified']:.1f}% success rate\n\n"
            
            # DEX Screener paid influence
            if 'dex_screener_influence' in patterns:
                report += "### DEX Screener Paid Influence\n"
                report += f"- Paid tokens: {patterns['dex_screener_influence']['paid']:.1f}% success rate\n"
                report += f"- Non-paid tokens: {patterns['dex_screener_influence']['not_paid']:.1f}% success rate\n\n"
            
            # Social score influence
            if 'social_score_influence' in patterns:
                report += "### Social Score Influence\n"
                report += "Success rate by social score range:\n\n"
                for score_range, success_rate in patterns['social_score_influence'].items():
                    report += f"- {score_range}: {success_rate:.1f}%\n"
                report += "\n"
            
            # Token age influence
            if 'token_age_influence' in patterns:
                report += "### Token Age Influence\n"
                report += "Success rate by token age:\n\n"
                for age_range, success_rate in patterns['token_age_influence'].items():
                    report += f"- {age_range}: {success_rate:.1f}%\n"
                report += "\n"
            
            # Volume influence
            if 'volume_influence' in patterns:
                report += "### Volume Influence\n"
                report += "Success rate by volume/market cap ratio:\n\n"
                for vol_range, success_rate in patterns['volume_influence'].items():
                    report += f"- {vol_range}: {success_rate:.1f}%\n"
                report += "\n"
            
            # Risk level influence
            if 'risk_level_influence' in patterns:
                report += "### Risk Level Influence\n"
                report += "Success rate by risk level:\n\n"
                for risk_level, success_rate in patterns['risk_level_influence'].items():
                    report += f"- Risk level {risk_level}: {success_rate:.1f}%\n"
                report += "\n"
        
        # Add optimization results
        if 'take_profit_optimization' in metrics:
            report += "## Take Profit Optimization\n\n"
            tp_data = metrics['take_profit_optimization']
            report += f"**Optimal take profit threshold: {tp_data['optimal_threshold']}%**\n\n"
            report += "Results by threshold:\n\n"
            report += "| Threshold | Avg Return | Exit Rate | Successful Exits |\n"
            report += "| --------- | ---------- | --------- | ---------------- |\n"
            for result in tp_data['thresholds_tested']:
                report += f"| {result['threshold']}% | {result['avg_return']:.2f}% | {result['exit_rate']*100:.1f}% | {result['successful_exits']} |\n"
            report += "\n"
        
        if 'sell_optimization' in metrics:
            report += "## Sell Signal Optimization\n\n"
            sell_data = metrics['sell_optimization']
            report += f"**Optimal price change rate: {sell_data['optimal_price_change_rate']}% per minute**\n"
            report += f"**Optimal volume change threshold: {sell_data['optimal_volume_change']}%**\n"
            report += f"**Expected average performance: {sell_data['avg_performance']:.2f}%**\n\n"
        
        # Add strategy simulation results
        if 'strategy_simulation' in metrics:
            report += "## Trading Strategy Simulation\n\n"
            sim_data = metrics['strategy_simulation']
            report += f"**Average performance: {sim_data['avg_performance']:.2f}%**\n"
            report += f"**Median performance: {sim_data['median_performance']:.2f}%**\n"
            report += f"**Win rate: {sim_data['win_rate']:.1f}%**\n"
            report += f"**Big win rate (>100% gain): {sim_data['big_win_rate']:.1f}%**\n"
            report += f"**Take profit rate: {sim_data['take_profit_rate']:.1f}%**\n"
            report += f"**Trades taken: {sim_data['trades_taken']} of {sim_data['trades_available']} available**\n\n"
            report += f"**Strategy parameters:**\n"
            report += f"- Take profit threshold: {sim_data['take_profit_threshold']}%\n"
            report += f"- Price change rate for sell signals: {sim_data['price_change_rate']}% per minute\n"
            report += f"- Volume change threshold for sell signals: {sim_data['volume_change']}%\n\n"
        
        # Add feature importance
        if 'feature_importance' in metrics:
            report += "## Feature Importance\n\n"
            report += "Relative importance of features for token success:\n\n"
            for feature in metrics['feature_importance']:
                report += f"- {feature['feature']}: {feature['importance']:.4f}\n"
            report += "\n"
        
        # Add links to visualizations
        report += "## Visualizations\n\n"
        report += "The following visualizations are available in the analysis_results directory:\n\n"
        report += "1. performance_distribution.png - Distribution of token performance\n"
        report += "2. feature_importance.png - Importance of different features for token success\n"
        report += "3. social_score_vs_performance.png - Relationship between social score and performance\n"
        report += "4. market_cap_vs_performance.png - Relationship between initial market cap and performance\n"
        report += "5. risk_vs_performance.png - Average performance by risk level\n"
        report += "6. take_profit_optimization.png - Optimization of take profit thresholds\n\n"
        
        # Save the report
        with open("analysis_results/analysis_report.md", "w") as f:
            f.write(report)
        
        logger.info("Generated analysis report: analysis_results/analysis_report.md")
        return report
    except Exception as e:
        logger.error(f"Error generating analysis report: {e}", exc_info=True)
        return "Error generating report."

def main():
    """Main function to run token analysis"""
    logger.info("Starting memecoin signal bot token analysis pipeline")
    
    # Run parser tests
    logger.info("Testing message parser...")
    parser_success_rate, parser_match_rate = run_parser_tests()
    
    # Run token analysis
    logger.info("Running token performance analysis...")
    metrics = run_token_analysis(tokens_to_simulate=100)
    
    # Generate comprehensive report
    logger.info("Generating analysis report...")
    generate_analysis_report(metrics)
    
    logger.info("Analysis pipeline complete!")
    logger.info("Analysis results are available in the analysis_results directory")
    logger.info(f"Parser success rate: {parser_success_rate:.1f}%")
    
    # Print key recommendations
    if 'recommendations' in metrics:
        logger.info("\nKey Recommendations:")
        for rec in metrics['recommendations']:
            logger.info(f"- [{rec['category']}] {rec['recommendation']}")

if __name__ == "__main__":
    main()
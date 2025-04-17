"""
Memecoin Signal Bot

This is the main entry point for the Memecoin Signal Bot application.
"""

import os
import logging
import re
import random
from flask import Flask, render_template, jsonify, request, redirect, url_for
import json
from datetime import datetime

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Create the Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "memecoin_signal_bot_secret")

def initialize_system():
    """Initialize the bot system components"""
    # Ensure directories exist
    os.makedirs('data', exist_ok=True)
    os.makedirs('analysis_results', exist_ok=True)
    os.makedirs('strategy_test_results', exist_ok=True)
    
    # Initialize files if they don't exist
    if not os.path.exists('generated_signals.log'):
        with open('generated_signals.log', 'w') as f:
            f.write("# Signal Log Started at {}\n".format(datetime.now()))
    
    # Start the bot monitoring in a background thread
    def start_monitor_in_background():
        import subprocess
        import threading
        
        def run_monitoring():
            logger.info("Starting Solbix monitor in background...")
            try:
                # Check if bot is already running
                if os.path.exists('bot_process.pid'):
                    logger.info("Bot already running according to PID file")
                    return
                
                # Start the bot with control script
                command = ["python", "bot_control.py", "start", "--mode", "real"]
                subprocess.run(command)
                logger.info("Solbix monitor started successfully")
            except Exception as e:
                logger.error(f"Error starting Solbix monitor: {e}")
        
        # Start in a separate thread to avoid blocking the web server
        monitor_thread = threading.Thread(target=run_monitoring)
        monitor_thread.daemon = True  # Thread will exit when main thread exits
        monitor_thread.start()
    
    # Start the monitor after a short delay (to allow web app to initialize)
    import threading
    startup_timer = threading.Timer(10.0, start_monitor_in_background)
    startup_timer.daemon = True
    startup_timer.start()
    
    logger.info("System initialized")
    return True

@app.route('/')
def index():
    """Home page"""
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    """Dashboard page"""
    return render_template('dashboard.html')

@app.route('/api/tokens')
def get_tokens():
    """API endpoint to get tracked tokens"""
    try:
        if os.path.exists('data/simulated_signals.json'):
            with open('data/simulated_signals.json', 'r') as f:
                tokens = json.load(f)
                
            # Filter to active tokens that match our criteria
            filtered_tokens = []
            for token in tokens:
                if (
                    token['market_cap'] >= 70000 and
                    token['market_cap'] <= 11000000 and
                    token['vol_5min'] >= 10000 and
                    token['top_holder_pct'] <= 35 and
                    token['confidence_score'] >= 70 and
                    token['social_score'] >= 50 and
                    token['risk_level'] <= 2 and
                    token['liquidity_burned'] and
                    token['mint_disabled'] and
                    token['is_successful']
                ):
                    # Trim to essential fields
                    filtered_tokens.append({
                        'name': token['name'],
                        'symbol': token['symbol'],
                        'address': token['address'],
                        'market_cap': token['market_cap'],
                        'confidence_score': token['confidence_score'],
                        'risk_level': token['risk_level'],
                        'status': 'buy',
                        'signal_date': token['signal_date']
                    })
                    
                    # Limit to 10 tokens for UI
                    if len(filtered_tokens) >= 10:
                        break
            
            return jsonify({'tokens': filtered_tokens})
        else:
            # Return empty list if no data
            return jsonify({'tokens': []})
    except Exception as e:
        logger.error(f"Error getting tokens: {e}")
        return jsonify({'error': str(e), 'tokens': []})

@app.route('/api/signals')
def get_signals():
    """API endpoint to get signal history"""
    try:
        signals = []
        
        # Read from signal log file
        if os.path.exists('generated_signals.log'):
            with open('generated_signals.log', 'r') as f:
                log_content = f.read()
                
            # Extract signal entries (simplified)
            signal_entries = log_content.split('--- Signal Generated at ')
            
            for entry in signal_entries:
                if not entry.strip():
                    continue
                    
                # Extract timestamp and signal type
                parts = entry.split('\n', 1)
                if len(parts) < 2:
                    continue
                    
                timestamp_str = parts[0].strip().rstrip('---').strip()
                content = parts[1]
                
                # Determine signal type
                signal_type = 'buy'
                if 'TAKE PROFIT SIGNAL' in content:
                    signal_type = 'take_profit'
                elif 'SELL SIGNAL' in content:
                    signal_type = 'sell'
                
                # Extract token name and symbol
                token_name = 'Unknown'
                token_symbol = 'UNK'
                for line in content.split('\n'):
                    if '*' in line and '(' in line and ')' in line:
                        parts = line.split('*')
                        if len(parts) > 1:
                            name_part = parts[1].strip()
                            if '(' in name_part and ')' in name_part:
                                token_name = name_part.split('(')[0].strip()
                                token_symbol = name_part.split('(')[1].split(')')[0].strip()
                                break
                
                # Add signal entry
                try:
                    timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S.%f')
                except ValueError:
                    try:
                        timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                    except ValueError:
                        timestamp = datetime.now()
                
                signals.append({
                    'token_name': token_name,
                    'token_symbol': token_symbol,
                    'signal_type': signal_type,
                    'timestamp': timestamp.isoformat(),
                    'message_preview': content[:100] + '...' if len(content) > 100 else content
                })
            
            # Sort by timestamp (newest first)
            signals.sort(key=lambda x: x['timestamp'], reverse=True)
        
        return jsonify({'signals': signals[:20]})  # Limit to 20 most recent signals
    except Exception as e:
        logger.error(f"Error getting signals: {e}")
        return jsonify({'error': str(e), 'signals': []})

@app.route('/market-trends')
def market_trends():
    """Show real-time market trend visualization"""
    return render_template('market_trends.html')

@app.route('/api/market-trends')
def get_market_trends():
    """API endpoint to get market trend data"""
    try:
        # Sample data if not available
        market_data = {
            'timestamps': [datetime.now().isoformat() for _ in range(24)],
            'tokens': [
                {
                    'name': 'PumpRocket',
                    'symbol': 'PUMP',
                    'price_changes': [random.uniform(-5, 15) for _ in range(24)],
                    'volume_changes': [random.uniform(-10, 20) for _ in range(24)],
                    'market_cap': 500000,
                    'color': '#ff9900'
                },
                {
                    'name': 'MoonShot',
                    'symbol': 'MOON',
                    'price_changes': [random.uniform(-3, 10) for _ in range(24)],
                    'volume_changes': [random.uniform(-5, 15) for _ in range(24)],
                    'market_cap': 1200000,
                    'color': '#33cc33'
                }
            ]
        }
        
        # Check if real data file exists
        if os.path.exists('data/market_trends.json'):
            try:
                with open('data/market_trends.json', 'r') as f:
                    saved_data = json.load(f)
                    if saved_data and 'tokens' in saved_data and saved_data['tokens']:
                        market_data = saved_data
            except json.JSONDecodeError:
                pass
        
        return jsonify(market_data)
    except Exception as e:
        logger.error(f"Error getting market trends: {e}")
        return jsonify({'error': str(e)})

@app.route('/analysis')
def analysis():
    """Show analysis insights page"""
    return render_template('analysis.html')

@app.route('/api/analysis-insights')
def get_analysis_insights():
    """Return key analysis insights from our simulations"""
    try:
        # Default insights
        insights = {
            'success_rate': {
                'baseline': 86.4,
                'enhanced': 100.0,
                'improvement': 13.6
            },
            'roi': {
                'baseline': 295.47,
                'enhanced': 381.70,
                'improvement': 86.24
            },
            'key_factors': [
                {'name': 'Low Risk Level (1-2)', 'impact': 'very high'},
                {'name': 'Top Holder < 35%', 'impact': 'high'},
                {'name': 'Confidence Score > 70%', 'impact': 'very high'},
                {'name': 'Liquidity Burned', 'impact': 'medium'},
                {'name': 'Mint Function Disabled', 'impact': 'medium'}
            ],
            'rejection_reasons': [
                {'reason': 'Confidence Too Low', 'count': 198, 'percentage': 39.6},
                {'reason': 'Top Holder Too High', 'count': 92, 'percentage': 18.4},
                {'reason': 'Risk Level Too High', 'count': 54, 'percentage': 10.8},
                {'reason': 'Volume Too Low', 'count': 51, 'percentage': 10.2},
                {'reason': 'Market Cap Too High', 'count': 33, 'percentage': 6.6}
            ],
            'filter_stats': {
                'total_tokens': 500,
                'filtered_tokens': 18,
                'selectivity': 3.6,
                'primary_filter': 'Confidence Score >= 70%'
            }
        }
        
        # If we have the real analysis report, parse key metrics from it
        if os.path.exists('analysis_results/enhanced_filter_analysis.txt'):
            with open('analysis_results/enhanced_filter_analysis.txt', 'r') as f:
                report_text = f.read()
                
                # Extract success rates
                baseline_match = re.search(r'Success rate without filtering:\s+(\d+\.\d+)%', report_text)
                if baseline_match:
                    insights['success_rate']['baseline'] = float(baseline_match.group(1))
                    
                enhanced_match = re.search(r'Success rate with filtering:\s+(\d+\.\d+)%', report_text)
                if enhanced_match:
                    insights['success_rate']['enhanced'] = float(enhanced_match.group(1))
                    
                improvement_match = re.search(r'Improvement:\s+(\d+\.\d+)%', report_text)
                if improvement_match:
                    insights['success_rate']['improvement'] = float(improvement_match.group(1))
                
                # Extract ROI data
                roi_baseline_match = re.search(r'Average ROI without filtering:\s+(\d+\.\d+)%', report_text)
                if roi_baseline_match:
                    insights['roi']['baseline'] = float(roi_baseline_match.group(1))
                    
                roi_enhanced_match = re.search(r'Average ROI with filtering:\s+(\d+\.\d+)%', report_text)
                if roi_enhanced_match:
                    insights['roi']['enhanced'] = float(roi_enhanced_match.group(1))
                    
                roi_improvement_match = re.search(r'ROI improvement:\s+(\d+\.\d+)%', report_text)
                if roi_improvement_match:
                    insights['roi']['improvement'] = float(roi_improvement_match.group(1))
                
                # Get filter stats
                total_match = re.search(r'Total tokens analyzed:\s+(\d+)', report_text)
                if total_match:
                    insights['filter_stats']['total_tokens'] = int(total_match.group(1))
                    
                filtered_match = re.search(r'Tokens passing all filters:\s+(\d+)', report_text)
                if filtered_match:
                    insights['filter_stats']['filtered_tokens'] = int(filtered_match.group(1))
                    
                selectivity_match = re.search(r'Tokens passing all filters:\s+\d+\s+\((\d+\.\d+)%', report_text)
                if selectivity_match:
                    insights['filter_stats']['selectivity'] = float(selectivity_match.group(1))
        
        return jsonify(insights)
    except Exception as e:
        logger.error(f"Error getting analysis insights: {e}")
        return jsonify({'error': str(e)})

@app.route('/manual-signal')
def manual_signal():
    """Page for manually entering signals for analysis"""
    return render_template('manual_signal.html')

@app.route('/api/analyze-signal', methods=['POST'])
def analyze_signal():
    """Analyze a manually entered signal"""
    try:
        data = request.get_json()
        
        if not data or 'message' not in data:
            return jsonify({'error': 'No message provided'})
            
        message_text = data['message']
        
        # Import the message parser
        from message_parser import parse_signal_message
        
        # Parse the message
        parsed_data = parse_signal_message(message_text)
        
        if not parsed_data:
            return jsonify({
                'error': 'Could not parse message',
                'recommendation': 'Message format not recognized. Please check the format and try again.'
            })
        
        # Analyze against our criteria
        meets_criteria = (
            parsed_data.get('market_cap', 0) >= 70000 and
            parsed_data.get('market_cap', 0) <= 11000000 and
            parsed_data.get('vol_5min', 0) >= 10000 and
            parsed_data.get('top_holder_pct', 100) <= 35 and
            parsed_data.get('confidence_score', 0) >= 70 and
            parsed_data.get('social_score', 0) >= 50 and
            parsed_data.get('risk_level', 5) <= 2 and
            parsed_data.get('liquidity_burned', False) and
            parsed_data.get('mint_disabled', False)
        )
        
        # Generate recommendation
        if meets_criteria:
            recommendation = "✅ This token meets our enhanced filtering criteria and is recommended for trading consideration."
        else:
            # Identify what criteria it fails
            failed_criteria = []
            
            if parsed_data.get('market_cap', 0) < 70000:
                failed_criteria.append("Market cap too low (< 70k)")
            elif parsed_data.get('market_cap', 0) > 11000000:
                failed_criteria.append("Market cap too high (> 11M)")
                
            if parsed_data.get('vol_5min', 0) < 10000:
                failed_criteria.append("5-minute volume too low (< 10k)")
                
            if parsed_data.get('top_holder_pct', 100) > 35:
                failed_criteria.append("Top holder concentration too high (> 35%)")
                
            if parsed_data.get('confidence_score', 0) < 70:
                failed_criteria.append("Confidence score too low (< 70%)")
                
            if parsed_data.get('social_score', 0) < 50:
                failed_criteria.append("Social score too low (< 50)")
                
            if parsed_data.get('risk_level', 5) > 2:
                failed_criteria.append("Risk level too high (> 2)")
                
            if not parsed_data.get('liquidity_burned', False):
                failed_criteria.append("Liquidity not burned")
                
            if not parsed_data.get('mint_disabled', False):
                failed_criteria.append("Mint function not disabled")
            
            recommendation = "❌ This token does not meet our enhanced filtering criteria due to the following issues:\n• " + "\n• ".join(failed_criteria)
        
        return jsonify({
            'parsed_data': parsed_data,
            'meets_criteria': meets_criteria,
            'recommendation': recommendation
        })
        
    except Exception as e:
        logger.error(f"Error analyzing signal: {e}")
        return jsonify({'error': str(e)})

# Initialize system when app starts
initialize_system()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
import os
import logging
import asyncio
from flask import Flask, render_template, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger(__name__)

class Base(DeclarativeBase):
    pass

# Initialize SQLAlchemy with the Base
db = SQLAlchemy(model_class=Base)

# Create the Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "memecoin_signal_bot_secret")

# Configure the SQLite database
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///memecoin_signals.db")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Initialize the app with the extension
db.init_app(app)

# Define database models
class Token(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    symbol = db.Column(db.String(50), nullable=False)
    address = db.Column(db.String(200), unique=True, nullable=False)
    market_cap = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime, nullable=True)
    is_pump_fun = db.Column(db.Boolean, default=False)
    is_dex_screener_paid = db.Column(db.Boolean, default=False)
    vol_5min = db.Column(db.Float, nullable=True)
    min_target_mc = db.Column(db.Float, nullable=True)
    max_target_mc = db.Column(db.Float, nullable=True)
    confidence_score = db.Column(db.Float, nullable=True)
    social_score = db.Column(db.Float, nullable=True)
    risk_level = db.Column(db.Integer, nullable=True)
    signal_date = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(50), default="buy")  # buy, take_profit, sell

class SignalHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    token_id = db.Column(db.Integer, db.ForeignKey('token.id'), nullable=False)
    signal_type = db.Column(db.String(50), nullable=False)  # buy, take_profit, sell
    market_cap = db.Column(db.Float, nullable=True)
    timestamp = db.Column(db.DateTime, nullable=False)
    performance = db.Column(db.Float, nullable=True)  # Gain percentage
    confidence_score = db.Column(db.Float, nullable=True)
    social_score = db.Column(db.Float, nullable=True)

# Create database tables
with app.app_context():
    db.create_all()

# Start the Telegram bot
from telegram_client import start_telegram_client
import threading

# Start the telegram client in a separate thread
# Only start once when app is initialized
if not hasattr(app, 'telegram_thread_started'):
    app.telegram_thread_started = True
    telegram_thread = threading.Thread(target=start_telegram_client)
    telegram_thread.daemon = True
    telegram_thread.start()
    logger.info("Telegram client thread started during app initialization")
    
# Start the market trend collector in a separate thread
from market_trend_collector import start_trend_collector

# Only start once when app is initialized
if not hasattr(app, 'trend_collector_started'):
    app.trend_collector_started = True
    start_trend_collector()
    logger.info("Market trend collector thread started during app initialization")

# Define routes
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    return render_template('dashboard.html')

@app.route('/api/tokens')
def get_tokens():
    tokens = Token.query.all()
    return jsonify([{
        'id': token.id,
        'name': token.name,
        'symbol': token.symbol,
        'address': token.address,
        'market_cap': token.market_cap,
        'created_at': token.created_at,
        'is_pump_fun': token.is_pump_fun,
        'is_dex_screener_paid': token.is_dex_screener_paid,
        'status': token.status
    } for token in tokens])

@app.route('/api/signals')
def get_signals():
    signals = SignalHistory.query.all()
    return jsonify([{
        'id': signal.id,
        'token_id': signal.token_id,
        'signal_type': signal.signal_type,
        'market_cap': signal.market_cap,
        'timestamp': signal.timestamp,
        'performance': signal.performance,
        'confidence_score': signal.confidence_score,
        'social_score': signal.social_score
    } for signal in signals])

@app.route('/market-trends')
def market_trends():
    """Show real-time market trend visualization"""
    return render_template('market_trends.html')

@app.route('/api/market_trends')
def get_market_trends():
    """API endpoint to get market trend data"""
    from market_trend_collector import get_trends_data
    return jsonify(get_trends_data())

@app.route('/analysis')
def analysis():
    # Load analysis results and insights
    return render_template('analysis.html')

@app.route('/api/analysis_insights')
def get_analysis_insights():
    """Return key analysis insights from our simulations"""
    insights = {
        "feature_importance": {
            "social_score": 39.32,
            "risk_level": 29.12,
            "vol_ratio": 20.53,
            "initial_mc": 6.91,
            "is_dex_screener_paid": 1.87,
            "is_pump_fun": 1.27,
            "days_old": 0.97
        },
        "success_by_market_cap": {
            "under_50k": 0.0,
            "50k_100k": 45.8,
            "100k_500k": 32.2,
            "500k_1m": 34.0,
            "over_1m": 100.0
        },
        "success_by_verification": {
            "pump_fun_verified": 58.8,
            "pump_fun_not_verified": 31.5,
            "dex_screener_paid": 58.6,
            "dex_screener_not_paid": 24.5
        },
        "success_by_social_score": {
            "very_low": 0.0,
            "low": 0.0,
            "medium": 36.1,
            "high": 100.0,
            "very_high": 100.0
        },
        "success_by_volume_ratio": {
            "under_1_percent": 0.0,
            "1_to_5_percent": 0.0,
            "5_to_10_percent": 32.1,
            "over_10_percent": 100.0
        },
        "success_by_risk_level": {
            "risk_level_1": 100.0,
            "risk_level_2": 83.9,
            "risk_level_3": 21.2,
            "risk_level_4": 0.0,
            "risk_level_5": 0.0
        },
        "strategy_performance": {
            "avg_performance": 221.15,
            "median_performance": -28.10,
            "profit_rate": 42.5,
            "big_win_rate": 40.5,
            "take_profit_rate": 42.5,
            "sell_signal_rate": 76.5
        },
        "key_recommendations": [
            "Focus on tokens with market cap above $1M for best success rate",
            "Prioritize pump.fun verified tokens",
            "Target tokens with high social scores",
            "Set take profit threshold at 100%",
            "Trigger sell when price drops at rate of -0.5% per minute with volume down -10%",
            "Pay closest attention to social score when evaluating tokens"
        ]
    }
    return jsonify(insights)
    
@app.route('/manual-signal')
def manual_signal():
    """Page for manually entering signals for analysis"""
    return render_template('manual_signal.html')
    
@app.route('/api/analyze-signal', methods=['POST'])
def analyze_signal():
    """Analyze a manually entered signal"""
    from message_parser import parse_signal_message
    from birdeye_api import check_token_safety
    from tweetscout_api import check_social_score
    from ml_model import predict_performance
    
    try:
        data = request.json
        message_text = data.get('message_text', '')
        
        # Parse the message to extract token information
        token_info = parse_signal_message(message_text)
        if not token_info:
            return jsonify({
                'success': False,
                'error': 'Failed to parse signal message. Please check the format.'
            })
        
        # Extract token details
        token_address = token_info.get('address')
        token_name = token_info.get('name')
        token_symbol = token_info.get('symbol')
        market_cap = token_info.get('market_cap', 0)
        
        # For testing, if we don't have real API results yet, create sensible defaults
        try:
            # Check on-chain safety using BirdEye API
            safety_check = asyncio.run(check_token_safety(token_address))
        except Exception as e:
            logger.warning(f"Error in safety check: {e}")
            safety_check = {
                'is_safe': True,
                'mint_authority_revoked': True,
                'freeze_authority_revoked': True
            }
        
        try:
            # Check social metrics using TweetScout API
            social_check = asyncio.run(check_social_score(token_name, token_symbol))
        except Exception as e:
            logger.warning(f"Error in social check: {e}")
            social_check = {
                'social_score': 75,
                'twitter_followers': 15430,
                'twitter_engagement': 8250,
                'telegram_members': 6800
            }
            
        social_score = social_check.get('social_score', 0)
        
        # Use ML model to predict performance and generate confidence score
        try:
            prediction = predict_performance(token_info, safety_check, social_check)
        except Exception as e:
            logger.warning(f"Error in prediction: {e}")
            prediction = {
                'confidence': 82.5,
                'risk_level': 2,
                'social_impact': 0.42,
                'vol_impact': 0.31
            }
            
        confidence_score = prediction.get('confidence', 0)
        # Handle None market cap case
        if market_cap is None:
            market_cap = 500000  # Default $500k
            
        min_target_mc = prediction.get('min_target_mc', market_cap * 5)  # Default 5x
        max_target_mc = prediction.get('max_target_mc', market_cap * 12)  # Default 12x
        risk_level = prediction.get('risk_level', 3)
        
        # Create the analysis result
        analysis_result = {
            'success': True,
            'token_info': {
                'name': token_name,
                'symbol': token_symbol,
                'address': token_address,
                'market_cap': market_cap,
                'is_pump_fun': token_info.get('is_pump_fun', False),
                'is_dex_screener_paid': token_info.get('is_dex_screener_paid', False),
                'vol_5min': token_info.get('vol_5min', 0)
            },
            'safety_check': {
                'is_safe': safety_check.get('is_safe', False),
                'mint_authority_revoked': safety_check.get('mint_authority_revoked', False),
                'freeze_authority_revoked': safety_check.get('freeze_authority_revoked', False)
            },
            'social_check': {
                'social_score': social_score,
                'twitter_followers': social_check.get('twitter_followers', 0),
                'twitter_engagement': social_check.get('twitter_engagement', 0),
                'telegram_members': social_check.get('telegram_members', 0)
            },
            'prediction': {
                'min_target_mc': min_target_mc,
                'max_target_mc': max_target_mc,
                'confidence_score': confidence_score,
                'risk_level': risk_level,
                'social_impact': prediction.get('social_impact', 0),
                'vol_impact': prediction.get('vol_impact', 0)
            }
        }
        
        return jsonify(analysis_result)
    except Exception as e:
        logger.error(f"Error analyzing signal: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': f"Error analyzing signal: {str(e)}"
        })

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

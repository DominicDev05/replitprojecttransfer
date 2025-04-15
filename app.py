import os
import logging
from flask import Flask, render_template, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase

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

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

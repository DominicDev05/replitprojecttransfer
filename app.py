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

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)

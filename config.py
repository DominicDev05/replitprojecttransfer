import os

# Telegram Configuration
TELEGRAM_API_ID = 24136646  # App api_id from my.telegram.org (no quotes)
TELEGRAM_API_HASH = "08afd7ec5b8ff80f0256242e66c7e8c9"  # App api_hash from my.telegram.org
TELEGRAM_PHONE = "+491625872979"  # Your phone number in international format (no spaces)
TELEGRAM_BOT_TOKEN = "7776583040:AAHZw8ebLJYa11hB3Wt0CYOswtP2zafvp30"  # Bot token from BotFather

# Channel to monitor (updated with the correct channel ID)
TARGET_CHANNEL = "solbixsignal"  # Channel username from t.me/solbixsignal
TARGET_CHANNEL_URL = "https://t.me/solbixsignal"  # Full channel URL

# Where to send notifications
NOTIFICATION_TELEGRAM_ID = 7426699378  # Your user ID for receiving signals

# API Keys
BIRDEYE_API_KEY = "f5abae078099498994db03fa3ecda585"  # Updated Birdeye API key
BIRDEYE_TRACKING_API_KEY = "f5abae078099498994db03fa3ecda585"  # Using same key for tracking
TWEETSCOUT_API_KEY = "4d96907e-5221-474a-ad3a-4fd8053e1c0e"

# On-Chain Safety Filter Settings
MIN_MARKET_CAP = 15000  # $15k
MINT_AUTHORITY_REVOKED = True
FREEZE_AUTHORITY_REVOKED = True
BONDING_CURVE_PERCENT = 100.0

# Take Profit and Sell Triggers (optimized based on 500 token analysis)
TAKE_PROFIT_THRESHOLD = 100.0  # 100% gain (primary trigger)
TAKE_PROFIT_PERCENT_DEFAULT = 50  # Take out 50% by default
PRICE_DROP_THRESHOLD = -0.5  # -0.5% per minute price change rate
VOLUME_DROP_THRESHOLD = -10.0  # -10% volume change
CATASTROPHIC_DROP_THRESHOLD = -2.0  # -2% per minute (immediate sell)

# Token Tracking Settings
MIN_TRACKING_INTERVAL = 180  # Check every 3 minutes by default
CRITICAL_TRACKING_INTERVAL = 60  # Check every 1 minute for volatile tokens

# ML Model Settings (based on feature importance analysis)
MODEL_CONFIDENCE_THRESHOLD = 70  # 70% confidence to trigger buy
RISK_LEVEL_THRESHOLD = 3  # Risk level >= 3 triggers conservative strategy
SOCIAL_SCORE_WEIGHT = 0.393  # 39.3% importance weight
RISK_LEVEL_WEIGHT = 0.291  # 29.1% importance weight
VOLUME_RATIO_WEIGHT = 0.205  # 20.5% importance weight

# File paths
DATABASE_PATH = "memecoin_signals.db"
MODEL_SAVE_PATH = "ml_model.pkl"

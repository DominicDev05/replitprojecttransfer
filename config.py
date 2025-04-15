import os

# Telegram Configuration
TELEGRAM_API_ID = os.getenv('TELEGRAM_API_ID')
TELEGRAM_API_HASH = os.getenv('TELEGRAM_API_HASH')
TELEGRAM_BOT_TOKEN = "7776583040:AAHZw8ebLJYa11hB3Wt0CYOswtP2zafvp30"
TELEGRAM_PHONE = os.getenv('TELEGRAM_PHONE')
TARGET_CHANNEL = "Solbix_Bot Signals"
NOTIFICATION_TELEGRAM_ID = 7426699378

# API Keys
BIRDEYE_API_KEY = "001d14dee7104dedb8534ccb0e0e7fd1"
BIRDEYE_TRACKING_API_KEY = "b1136ceb087643c68063c16f00525ce9"
TWEETSCOUT_API_KEY = "4d96907e-5221-474a-ad3a-4fd8053e1c0e"

# On-Chain Safety Filter Settings
MIN_MARKET_CAP = 15000  # $15k
MINT_AUTHORITY_REVOKED = True
FREEZE_AUTHORITY_REVOKED = True
BONDING_CURVE_PERCENT = 100.0

# Take Profit Triggers
TAKE_PROFIT_THRESHOLD = 50.0  # 50% gain
TAKE_PROFIT_PERCENT_DEFAULT = 30  # Take out 30% by default

# ML Model Settings
MODEL_CONFIDENCE_THRESHOLD = 70  # 70% confidence to trigger buy
RISK_LEVEL_THRESHOLD = 3  # Risk level >= 3 triggers conservative strategy

# File paths
DATABASE_PATH = "memecoin_signals.db"
MODEL_SAVE_PATH = "ml_model.pkl"

import os

# Telegram Configuration
# You'll need to add your API ID and Hash as environment variables
# or directly replace the os.getenv calls with your values
TELEGRAM_API_ID = os.getenv('TELEGRAM_API_ID')
TELEGRAM_API_HASH = os.getenv('TELEGRAM_API_HASH')
TELEGRAM_PHONE = os.getenv('TELEGRAM_PHONE')  # Your phone number in international format

# Channel to monitor (updated with the correct channel ID)
TARGET_CHANNEL = "solbixsignal"  # Channel username from t.me/solbixsignal
TARGET_CHANNEL_URL = "https://t.me/solbixsignal"  # Full channel URL

# Where to send notifications (you'll need to update this)
NOTIFICATION_TELEGRAM_ID = None  # Replace with your user ID or a channel/group ID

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

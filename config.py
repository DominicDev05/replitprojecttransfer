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

# ============================================================================
# 🆕 ONBOARDING MODE (Dec 3, 2025)
# Purpose: Collect clean training data by relaxing conviction/duplicate gates
# Security checks remain strict - only AI thresholds are relaxed
# ============================================================================

# Master switch for onboarding mode
ONBOARDING_MODE_ENABLED = True  # Set to False after collecting enough clean data

# Target: How many clean signals to collect before disabling onboarding
ONBOARDING_TARGET_SIGNALS = 40  # Architect recommendation: 40 signals with complete data
ONBOARDING_TARGET_EXITS = 10    # Need at least 10 exits with ROI labels

# Relaxed thresholds during onboarding (only affects conviction, NOT security)
ONBOARDING_MIN_CONFIDENCE = 50   # Lower from 65% to 50% (allows LEARNING signals through)
ONBOARDING_MIN_CONVICTION = 5    # Lower from 9 to 5 points (captures more opportunities)

# Normal thresholds (used when onboarding is disabled)
NORMAL_MIN_CONFIDENCE = 65       # Dual-gate: ≥65% AI confidence for BUY
NORMAL_MIN_CONVICTION = 9        # Dual-gate: ≥9 conviction for BUY

# Per-day caps during onboarding (prevent flooding)
ONBOARDING_MAX_SIGNALS_PER_DAY = 15  # Allow more signals during data collection

# Track progress file (stores current counts)
ONBOARDING_PROGRESS_FILE = "onboarding_progress.json"

# ============================================================================
# 🆕 TIGHT SIMILARITY MATCHING (Dec 6, 2025)
# Purpose: Replace loose "everything matches everything" with precision matching
# Only tokens with TRULY similar characteristics are considered matches
# ============================================================================

# Similarity thresholds
SIMILARITY_MIN_SCORE = 50           # Minimum composite score (0-100) to be "similar"
SIMILARITY_MIN_CATEGORIES = 3       # Minimum categories that must match (out of 5)
SIMILARITY_MIN_MATCHES = 5          # Minimum similar tokens needed for confidence boost

# Win rate thresholds for signal routing
SIMILARITY_WIN_RATE_BUY = 0.60      # 60%+ win rate from similar tokens → BUY candidate
SIMILARITY_WIN_RATE_NEUTRAL = 0.40  # 40-60% win rate → LEARNING (neutral)
# Below 40% → LEARNING (no penalty, collect data)

# Category weights (must sum to 100)
SIMILARITY_WEIGHT_MARKET = 25       # Market cap, liquidity, volume
SIMILARITY_WEIGHT_TECHNICAL = 30    # Candlestick, trend, RSI, S/R
SIMILARITY_WEIGHT_SOCIAL = 20       # Social score, tweets, users
SIMILARITY_WEIGHT_LIFECYCLE = 15    # Age, lifecycle stage, peak distance
SIMILARITY_WEIGHT_SECURITY = 10     # Holder concentration, LP lock

# Market matching thresholds
SIMILARITY_MC_RATIO_MAX = 2.0       # Market cap within 2x (0.5x to 2x)
SIMILARITY_LIQ_DIFF_MAX = 15        # Liquidity ratio difference ±15%
SIMILARITY_VOL_RATIO_MAX = 3.0      # Volume within 3x
SIMILARITY_AGE_DIFF_MAX = 6         # Age within ±6 hours

# ============================================================================
# Macro Timeframe Exit Filter (Mar 2026)
# ============================================================================
# Defaults False for 48-hour observation run.
# While False: logs MACRO_FILTER_DELAY OBSERVATION + sends Telegram info message — does not delay exits.
# Flip to True after 48h confirms correct delay behavior without bad false holds.
ENABLE_MACRO_EXIT_FILTER = False

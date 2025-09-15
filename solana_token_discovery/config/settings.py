"""
Configuration Settings for the Solana Token Discovery System

This module centralizes all configuration settings and provides access to
environment variables in a structured way using Pydantic.
"""

import os
from typing import Dict, List, Optional, Any
from pydantic import Field
from pydantic_settings import BaseSettings

# Try to load .env file if it exists
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

class APISettings(BaseSettings):
    """API-specific settings"""
    birdeye_key: str = Field(default=os.environ.get("BIRDEYE_API_KEY", "5c7065736ea347cc930b7e5918384782"))
    birdeye_backup_key: Optional[str] = Field(default=os.environ.get("BIRDEYE_BACKUP_API_KEY"))
    birdeye_api_key: Optional[str] = Field(default=os.environ.get("BIRDEYE_API_KEY"))
    
    solscan_key: str = Field(default=os.environ.get("SOLSCAN_API_KEY", "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJjcmVhdGVkQXQiOjE3NDE4NjIwMzk3NTUsImVtYWlsIjoibm9sbGRvbWluaWNAeWFob28uY29tIiwiYWN0aW9uIjoidG9rZW4tYXBpIiwiYXBpVmVyc2lvbiI6InYyIiwiaWF0IjoxNzQxODYyMDM5fQ.HhZLDtZfeppFae9_R2sNStWpxmMDj6-mjB0RE0TyGZk"))
    solscan_backup_key: Optional[str] = Field(default=os.environ.get("SOLSCAN_BACKUP_API_KEY"))
    
    tweetscout_key: str = Field(default=os.environ.get("TWEETSCOUT_API_KEY", "4d96907e-5221-474a-ad3a-4fd8053e1c0e"))
    tweetscout_api_key: Optional[str] = Field(default=os.environ.get("TWEETSCOUT_API_KEY"))
    
    # Rate limits (requests per minute)
    birdeye_rate_limit: int = Field(default=os.environ.get("BIRDEYE_RATE_LIMIT", 60), ge=1)
    solscan_rate_limit: int = Field(default=os.environ.get("SOLSCAN_RATE_LIMIT", 60), ge=1)
    tweetscout_rate_limit: int = Field(default=os.environ.get("TWEETSCOUT_RATE_LIMIT", 60), ge=1)
    dex_rate_limit: int = Field(default=os.environ.get("DEX_RATE_LIMIT", 30), ge=1)
    
    # Apply safety factor to rate limits (0.9 = 90% of the limit)
    rate_limit_safety_factor: float = Field(default=os.environ.get("RATE_LIMIT_SAFETY_FACTOR", 0.9), ge=0.1, le=1.0)

class SolanaSettings(BaseSettings):
    """Solana blockchain settings"""
    # RPC endpoints
    rpc_endpoints: List[str] = Field(default=[
        "https://api.mainnet-beta.solana.com",
        "https://solana-api.projectserum.com",
        "https://rpc.ankr.com/solana"
    ])
    
    # Number of confirmations to wait for finality
    confirmation_blocks: int = Field(default=os.environ.get("CONFIRMATION_BLOCKS", 32), ge=1)
    
    # Default commitment level
    commitment: str = Field(default=os.environ.get("SOLANA_COMMITMENT", "confirmed"))

class DatabaseSettings(BaseSettings):
    """Database connection settings"""
    # MongoDB
    mongodb_uri: str = Field(default=os.environ.get("MONGODB_URI", "mongodb://localhost:27017"))
    mongodb_db_name: str = Field(default=os.environ.get("MONGODB_DB_NAME", "token_discovery"))
    
    # Redis (for rate limiting and caching)
    redis_uri: str = Field(default=os.environ.get("REDIS_URI", "redis://localhost:6379"))
    redis_db: int = Field(default=os.environ.get("REDIS_DB", 0), ge=0)
    
    # Time series database (InfluxDB or TimescaleDB)
    tsdb_enabled: bool = Field(default=os.environ.get("TSDB_ENABLED", False))
    tsdb_uri: Optional[str] = Field(default=os.environ.get("TSDB_URI"))
    tsdb_type: str = Field(default=os.environ.get("TSDB_TYPE", "influxdb"))

class PipelineSettings(BaseSettings):
    """Token discovery pipeline settings"""
    # Discovery pipeline
    discovery_enabled: bool = Field(default=os.environ.get("DISCOVERY_ENABLED", True))
    discovery_interval_seconds: int = Field(default=os.environ.get("DISCOVERY_INTERVAL_SECONDS", 60), ge=1)
    
    # SWEET SPOT FILTERING CRITERIA: Optimized for 86% success rate based on winner analysis
    min_liquidity_usd: float = Field(default=os.environ.get("MIN_LIQUIDITY_USD", 55000), ge=0)  # Winner range
    max_liquidity_usd: float = Field(default=os.environ.get("MAX_LIQUIDITY_USD", 65000), ge=0)  # Tight sweet spot  
    min_market_cap_usd: float = Field(default=os.environ.get("MIN_MARKET_CAP_USD", 175000), ge=0)  # 86% success rate
    max_market_cap_usd: float = Field(default=os.environ.get("MAX_MARKET_CAP_USD", 250000), ge=0)  # Avoid 70% of losers
    min_volume_24h_usd: float = Field(default=os.environ.get("MIN_VOLUME_24H_USD", 1000000), ge=0)  # Winner threshold
    max_volume_24h_usd: float = Field(default=os.environ.get("MAX_VOLUME_24H_USD", 2000000), ge=0)  # Avoid overhyped
    max_pair_age_hours: float = Field(default=os.environ.get("MAX_PAIR_AGE_HOURS", 6), ge=0)  # Ultra-early window
    
    # Verification pipeline
    max_top_holder_percentage: float = Field(default=os.environ.get("MAX_TOP_HOLDER_PERCENTAGE", 35), ge=0, le=100)
    min_social_score: float = Field(default=os.environ.get("MIN_SOCIAL_SCORE", 50), ge=0, le=100)
    max_risk_level: int = Field(default=os.environ.get("MAX_RISK_LEVEL", 2), ge=1, le=5)
    
    # Tracking pipeline
    tracking_enabled: bool = Field(default=os.environ.get("TRACKING_ENABLED", True))
    take_profit_percentage: float = Field(default=os.environ.get("TAKE_PROFIT_PERCENTAGE", 100), ge=0)
    stop_loss_percentage: float = Field(default=os.environ.get("STOP_LOSS_PERCENTAGE", 10), ge=0)
    price_decline_threshold: float = Field(default=os.environ.get("PRICE_DECLINE_THRESHOLD", 0.5), ge=0)
    volume_decline_threshold: float = Field(default=os.environ.get("VOLUME_DECLINE_THRESHOLD", 10), ge=0)
    
    # Tracking frequency settings
    initial_check_interval_seconds: int = Field(default=os.environ.get("INITIAL_CHECK_INTERVAL_SECONDS", 60), ge=1)
    standard_check_interval_seconds: int = Field(default=os.environ.get("STANDARD_CHECK_INTERVAL_SECONDS", 300), ge=1)
    low_priority_check_interval_seconds: int = Field(default=os.environ.get("LOW_PRIORITY_CHECK_INTERVAL_SECONDS", 900), ge=1)

class NotificationSettings(BaseSettings):
    """Notification settings"""
    # Telegram
    telegram_bot_token: Optional[str] = Field(default=os.environ.get("TELEGRAM_BOT_TOKEN"))
    telegram_chat_id: Optional[str] = Field(default=os.environ.get("TELEGRAM_CHAT_ID"))
    telegram_api_id: Optional[str] = Field(default=os.environ.get("TELEGRAM_API_ID"))
    telegram_api_hash: Optional[str] = Field(default=os.environ.get("TELEGRAM_API_HASH"))
    
    # Email
    smtp_server: Optional[str] = Field(default=os.environ.get("SMTP_SERVER"))
    smtp_port: int = Field(default=os.environ.get("SMTP_PORT", 587), ge=1, le=65535)
    smtp_username: Optional[str] = Field(default=os.environ.get("SMTP_USERNAME"))
    smtp_password: Optional[str] = Field(default=os.environ.get("SMTP_PASSWORD"))
    email_from: Optional[str] = Field(default=os.environ.get("EMAIL_FROM"))
    email_to: List[str] = Field(default=[])

class LoggingSettings(BaseSettings):
    """Logging settings"""
    log_level: str = Field(default=os.environ.get("LOG_LEVEL", "INFO"))
    log_format: str = Field(default=os.environ.get("LOG_FORMAT", "json"))
    log_file: Optional[str] = Field(default=os.environ.get("LOG_FILE"))
    
    # Enable detailed debug logging for specific components
    debug_apis: bool = Field(default=os.environ.get("DEBUG_APIS", False))
    debug_blockchain: bool = Field(default=os.environ.get("DEBUG_BLOCKCHAIN", False))
    debug_database: bool = Field(default=os.environ.get("DEBUG_DATABASE", False))

class Settings(BaseSettings):
    """Global settings object that combines all settings"""
    # Environment - development, testing, production
    environment: str = Field(default=os.environ.get("ENVIRONMENT", "development"))
    
    # Component-specific settings
    api: APISettings = APISettings()
    solana: SolanaSettings = SolanaSettings()
    database: DatabaseSettings = DatabaseSettings()
    pipeline: PipelineSettings = PipelineSettings()
    notification: NotificationSettings = NotificationSettings()
    logging: LoggingSettings = LoggingSettings()
    
    # Bot mode (live, test, simulate)
    bot_mode: str = Field(default=os.environ.get("BOT_MODE", "test"))
    
    # Development mode flag
    debug: bool = Field(default=os.environ.get("DEBUG", environment == "development"))
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False

# Create a global settings object
settings = Settings()
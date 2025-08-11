# COMPREHENSIVE SOLANA MEMECOIN DISCOVERY BOT DOCUMENTATION
**Technical Blueprint for Exact System Replication**

---

## TABLE OF CONTENTS

**PART 1: MISSION & ARCHITECTURE**
1. Mission Statement & Objectives
2. System Architecture Overview
3. Pipeline Flow & Components
4. Technology Stack & Dependencies

**PART 2: CORE SYSTEMS**
5. Discovery Engine Implementation
6. Chart Analysis Engine
7. Market Validation System
8. Security Verification Framework

**PART 3: ADVANCED SYSTEMS**
9. Social Media Analysis
10. Conviction Scoring Algorithm V2
11. Signal Generation & Delivery
12. Database & Storage Management

**PART 4: INTEGRATION & OPERATIONS**
13. API Management & Resilience
14. Configuration & Environment
15. Monitoring & Health Checks
16. Error Handling & Recovery

**PART 5: PERFORMANCE ANALYSIS**
17. 7-Day Log Analysis
18. Pipeline Performance Metrics
19. Signal Success Analysis
20. ROI Performance Evaluation

---

# PART 1: MISSION & ARCHITECTURE

## 1. MISSION STATEMENT & OBJECTIVES

### 1.1 Primary Mission

The Solana Memecoin Discovery Bot is an autonomous cryptocurrency trading intelligence system designed to identify and analyze emerging memecoin tokens on the Solana blockchain within their first 48 hours of existence. The bot's core mission is to generate high-conviction trading signals for early-stage tokens that demonstrate genuine community traction, technical viability, and profit potential while actively preventing catastrophic losses from death spiral tokens.

### 1.2 Strategic Objectives

**Primary Objectives:**
- **Early Discovery:** Identify tokens within 1-48 hours of launch before mainstream adoption
- **Quality Filtering:** Maintain 95%+ rejection rate to ensure only highest-quality signals
- **Death Spiral Prevention:** Block signals for tokens experiencing >50% crashes from recent peaks
- **Profit Optimization:** Generate signals with 3.5x - 8.0x profit potential based on conviction scoring
- **Risk Mitigation:** Prevent GIGAMASK-type scenarios through comprehensive chart analysis

**Secondary Objectives:**
- **Community Verification:** Validate genuine social media traction through TweetScout integration
- **Security Assessment:** Analyze contract risks and honeypot potential via GoPlus API
- **Market Cap Targeting:** Focus on $30K-$5M market cap range for optimal growth potential
- **Liquidity Assurance:** Require minimum $15K liquidity to prevent trading failures
- **Signal Delivery:** Automated Telegram delivery to @coincatcheraibot channel

### 1.3 Success Metrics

**Quality Metrics:**
- Signal Accuracy: >70% of signals showing positive ROI within 24 hours
- Death Spiral Prevention: 0% false signals for tokens crashing >50%
- Processing Efficiency: >85% token discovery to analysis completion rate
- API Reliability: >95% uptime across all critical service integrations

**Performance Benchmarks:**
- Daily Signal Generation: 1-3 high-conviction signals per day
- Pipeline Throughput: Process 500+ tokens per discovery cycle
- Response Time: <5 seconds per token analysis completion
- Memory Efficiency: 24-hour duplicate prevention with minimal resource usage

### 1.4 Core Value Proposition

The bot transforms the chaotic memecoin landscape into a systematic, data-driven opportunity identification system. By combining real-time blockchain analysis, social media verification, technical chart analysis, and security assessment, it provides early access to potentially profitable tokens while maintaining strict quality controls to prevent significant losses.

**Unique Differentiators:**
- **Death Spiral Detection:** Advanced chart analysis preventing catastrophic loss scenarios
- **Multi-Source Verification:** Integration of 6+ data sources for comprehensive analysis
- **Conviction-Based Scoring:** 15-point weighted algorithm ensuring signal quality
- **Real-Time Processing:** Sub-5-second analysis enabling early-mover advantage

---

## 2. SYSTEM ARCHITECTURE OVERVIEW

### 2.1 High-Level Architecture

The Solana Memecoin Discovery Bot employs a modular, event-driven architecture built on Flask with asynchronous processing capabilities. The system operates as a continuous discovery pipeline that processes hundreds of tokens through multiple validation stages, ultimately generating 1-3 high-quality trading signals daily.

```
┌─────────────────────────────────────────────────────────────────┐
│                    DISCOVERY PIPELINE FLOW                      │
└─────────────────────────────────────────────────────────────────┘
│
│  ┌─────────────┐    ┌──────────────┐    ┌─────────────────┐
│  │   Token     │    │   Chart      │    │   Hard Filter   │
│  │ Discovery   │───▶│  Analysis    │───▶│   Validation    │
│  │   (500+)    │    │  (90% cov)   │    │   (89% reject)  │
│  └─────────────┘    └──────────────┘    └─────────────────┘
│                                                  │
│  ┌─────────────┐    ┌──────────────┐    ┌─────────────────┐
│  │   Signal    │    │   Social     │    │    Market       │
│  │ Generation  │◀───│Verification  │◀───│  Validation     │
│  │  (1-3/day)  │    │  (Community) │    │  (Real-time)    │
│  └─────────────┘    └──────────────┘    └─────────────────┘
│                                                  │
│  ┌─────────────┐    ┌──────────────┐    ┌─────────────────┐
│  │  Telegram   │    │ Conviction   │    │   Security      │
│  │  Delivery   │◀───│   Scoring    │◀───│ Verification    │
│  │ (@channel)  │    │ (V2: 0-15pt) │    │ (GoPlus API)    │
│  └─────────────┘    └──────────────┘    └─────────────────┘
```

### 2.2 Core Components

**Primary Systems:**
1. **Discovery Engine** - Solana Tracker & DexScreener token identification
2. **Chart Analyzer** - Multi-timeframe technical analysis with death spiral detection
3. **Market Validator** - Real-time price, volume, and liquidity verification
4. **Security Verifier** - Contract analysis and risk assessment
5. **Social Analyzer** - TweetScout API community verification
6. **Conviction Scorer** - 15-point weighted algorithm for signal classification
7. **Signal Generator** - Telegram delivery with ROI tracking

**Supporting Infrastructure:**
- **Token Memory System** - 24-hour duplicate prevention
- **API Health Monitor** - Circuit breakers and fallback mechanisms
- **Performance Tracker** - Real-time metrics and logging
- **Configuration Manager** - Environment and threshold management

### 2.3 Data Flow Architecture

```
External APIs          Processing Layers         Output Systems
┌─────────────┐       ┌──────────────────┐     ┌─────────────┐
│ Solana      │──────▶│    Discovery     │────▶│   Token     │
│ Tracker API │       │     Engine       │     │   Memory    │
└─────────────┘       └──────────────────┘     └─────────────┘
                                │
┌─────────────┐       ┌──────────────────┐     ┌─────────────┐
│ DexScreener │──────▶│  Data Verifier   │────▶│  Corrected  │
│    API      │       │  & Corrector     │     │    Data     │
└─────────────┘       └──────────────────┘     └─────────────┘
                                │
┌─────────────┐       ┌──────────────────┐     ┌─────────────┐
│   Chart     │──────▶│   Technical      │────▶│   Trend     │
│ Data APIs   │       │   Indicators     │     │   Scores    │
└─────────────┘       └──────────────────┘     └─────────────┘
                                │
┌─────────────┐       ┌──────────────────┐     ┌─────────────┐
│ TweetScout  │──────▶│     Social       │────▶│ Community   │
│    API      │       │   Verification   │     │   Scores    │
└─────────────┘       └──────────────────┘     └─────────────┘
                                │
┌─────────────┐       ┌──────────────────┐     ┌─────────────┐
│  GoPlus     │──────▶│    Security      │────▶│   Risk      │
│    API      │       │   Assessment     │     │  Analysis   │
└─────────────┘       └──────────────────┘     └─────────────┘
                                │
                      ┌──────────────────┐     ┌─────────────┐
                      │   Conviction     │────▶│   Signal    │
                      │   Scoring V2     │     │ Generation  │
                      └──────────────────┘     └─────────────┘
                                │
                      ┌──────────────────┐     ┌─────────────┐
                      │    Telegram      │────▶│  Channel    │
                      │    Delivery      │     │  Delivery   │
                      └──────────────────┘     └─────────────┘
```

### 2.4 Processing Pipeline Stages

**Stage 1: Discovery (500+ tokens/cycle)**
- Solana Tracker API query for new tokens
- Server-side filtering: Market cap $30K-$5M, Age 1-48h, Volume >$500K
- DexScreener data verification and correction
- Token memory check for 24h duplicate prevention

**Stage 2: Chart Analysis (90% coverage)**
- Multi-timeframe price history retrieval (5m, 1h, 4h, 24h)
- Technical indicator calculation (EMA, RSI, MACD)
- Death spiral detection (>50% crash + volume decline)
- Trend classification: bullish (+3), neutral (0), bearish (-4), death spiral (-5)

**Stage 3: Hard Filter Validation (89% rejection)**
- Market cap ceiling: $5M maximum
- Liquidity floor: $15K minimum
- Age verification: 1h minimum (prevents fresh traps)
- Volume validation: Real trading activity confirmation

**Stage 4: Market Validation (100% pass rate)**
- Real-time price verification
- Liquidity depth analysis
- Trading pair validation
- Volume spike detection

**Stage 5: Security Verification (Risk assessment)**
- GoPlus API contract analysis
- Honeypot detection
- Top holder concentration
- Mint/freeze authority checks

**Stage 6: Social Verification (Community validation)**
- TweetScout API engagement analysis
- Mention count and user diversity
- Sentiment analysis
- Viral potential assessment

**Stage 7: Conviction Scoring (0-15 points)**
- Weighted factor analysis
- Threshold-based classification
- Signal type determination (Early Entry vs Sniper)
- Final approval/rejection decision

**Stage 8: Signal Generation & Delivery**
- Message formatting with technical details
- Telegram bot delivery to @coincatcheraibot
- Signal tracking initialization
- Performance monitoring setup

---

## 3. PIPELINE FLOW & COMPONENTS

### 3.1 Discovery Flow Detailed Process

The discovery process begins every 5 minutes with a comprehensive scan of newly created Solana tokens. The system employs intelligent filtering at multiple stages to ensure only viable candidates proceed through the expensive analysis pipeline.

**Discovery Initialization:**
```python
# Discovery cycle trigger (every 5 minutes)
async def discovery_cycle():
    logger.info("🔍 Starting discovery cycle...")
    
    # Fetch new tokens from Solana Tracker
    tokens = await fetch_new_tokens()
    logger.info(f"✅ Found {len(tokens)} tokens for processing")
    
    # Process each token through the pipeline
    for token in tokens:
        await process_token_pipeline(token)
        
    logger.info("⏱️ Waiting 5 minutes before next discovery...")
    await asyncio.sleep(300)
```

**Server-Side Pre-Filtering:**
The Solana Tracker API query includes server-side filters to reduce bandwidth and processing overhead:

```
API Parameters:
- market_cap_min: 30000 ($30K minimum)
- market_cap_max: 5000000 ($5M maximum)  
- age_min: 3600 (1 hour minimum)
- age_max: 172800 (48 hours maximum)
- volume_24h_min: 500000 ($500K minimum daily volume)
- liquidity_min: 15000 ($15K minimum liquidity)
```

### 3.2 Token Processing Pipeline

Each discovered token flows through the following sequential stages:

**Stage 1: Memory Check**
```python
def check_token_memory(token_address):
    """Prevent reprocessing tokens within 24 hours"""
    memory_file = "token_memory.json"
    
    if os.path.exists(memory_file):
        with open(memory_file, 'r') as f:
            memory = json.load(f)
        
        current_time = time.time()
        
        # Check if token was processed in last 24 hours
        if token_address in memory:
            last_processed = memory[token_address]
            if current_time - last_processed < 86400:  # 24 hours
                return True  # Skip this token
    
    # Add token to memory
    memory[token_address] = current_time
    with open(memory_file, 'w') as f:
        json.dump(memory, f)
    
    return False  # Process this token
```

**Stage 2: DexScreener Data Verification**
```python
async def verify_dexscreener_data(token_data):
    """Cross-reference and correct token data using DexScreener API"""
    token_address = token_data.get("address")
    
    dex_url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
    
    async with aiohttp.ClientSession() as session:
        await asyncio.sleep(0.4)  # Rate limiting: 400ms delay
        
        try:
            async with session.get(dex_url, timeout=10) as response:
                if response.status == 200:
                    dex_data = await response.json()
                    
                    if dex_data.get("pairs"):
                        pair = dex_data["pairs"][0]  # Primary trading pair
                        
                        # Correct market cap discrepancies
                        if abs(token_data["market_cap"] - pair["marketCap"]) > 50000:
                            logger.info(f"🔧 Correcting market_cap: {token_data['market_cap']:,} → {pair['marketCap']:,}")
                            token_data["market_cap"] = pair["marketCap"]
                        
                        # Update real-time metrics
                        token_data["volume_24h"] = pair.get("volume", {}).get("h24", 0)
                        token_data["volume_5m"] = pair.get("volume", {}).get("m5", 0)
                        token_data["liquidity"] = pair.get("liquidity", {}).get("usd", 0)
                        
                        return True, token_data
                        
        except Exception as e:
            logger.warning(f"DexScreener verification failed: {e}")
            return False, token_data
```

**Stage 3: Chart Analysis Integration**
```python
async def analyze_chart_trends(token_data):
    """Comprehensive technical analysis with death spiral detection"""
    token_address = token_data.get("address")
    
    # Initialize chart analyzer
    analyzer = ChartAnalyzer()
    
    # Get price history across multiple timeframes
    price_data = await analyzer.get_price_history(token_address)
    
    if not price_data or len(price_data) < 3:
        return {"trend_direction": "neutral", "trend_score": 0, "stage": "unknown"}
    
    # Calculate technical indicators
    indicators = analyzer.calculate_indicators(price_data)
    
    # Death spiral detection (critical for GIGAMASK prevention)
    death_signals = analyzer.detect_death_spiral(indicators)
    
    if death_signals >= 3:
        logger.warning(f"🚨 DEATH SPIRAL detected: {token_data['name']}")
        return {
            "trend_direction": "death_spiral", 
            "trend_score": -5,
            "stage": "decline",
            "block_signal": True
        }
    
    # Bullish trend detection
    bullish_signals = analyzer.detect_bullish_trend(indicators)
    
    if bullish_signals >= 3:
        return {
            "trend_direction": "bullish",
            "trend_score": 3,
            "stage": "growth",
            "conviction_boost": True
        }
    
    # Default neutral classification
    return {
        "trend_direction": "neutral",
        "trend_score": 0,
        "stage": "birth"
    }
```

### 3.3 Hard Filter Validation Logic

The hard filter serves as the primary quality gate, rejecting approximately 89% of discovered tokens based on fundamental viability criteria:

**Market Cap Validation:**
```python
def validate_market_cap(token_data):
    """Unified market cap validation across all pipeline stages"""
    market_cap = token_data.get("market_cap", 0)
    
    # Handle nested market cap structures
    if isinstance(market_cap, dict):
        market_cap = market_cap.get("market_cap", 0) or market_cap.get("value", 0) or 0
    
    # Ensure numeric format
    if not isinstance(market_cap, (int, float)):
        market_cap = 0
    
    # Apply unified thresholds
    if market_cap < 30000:  # $30K minimum
        return False, f"Market cap ${market_cap:,} below $30K minimum"
    
    if market_cap > 5000000:  # $5M maximum
        return False, f"Market cap ${market_cap:,} above $5M maximum"
    
    return True, f"Market cap ${market_cap:,} within acceptable range"
```

**Liquidity Validation:**
```python
def validate_liquidity(token_data):
    """Critical liquidity validation preventing trading failures"""
    liquidity = token_data.get("liquidity", 0)
    
    if liquidity < 15000:  # $15K minimum requirement
        return False, f"Liquidity ${liquidity:,} below $15K minimum"
    
    return True, f"Liquidity ${liquidity:,} sufficient for trading"
```

**Age Validation (Trap Prevention):**
```python
def validate_token_age(token_data):
    """Prevent fresh token traps with minimum age requirement"""
    created_timestamp = token_data.get("created_timestamp", 0)
    current_time = time.time()
    
    age_hours = (current_time - created_timestamp) / 3600
    
    if age_hours < 1.0:  # 1 hour minimum
        return False, f"Token age {age_hours:.1f}h below 1h minimum (likely trap)"
    
    if age_hours > 48.0:  # 48 hour maximum
        return False, f"Token age {age_hours:.1f}h above 48h maximum (missed opportunity)"
    
    return True, f"Token age {age_hours:.1f}h within acceptable window"
```

### 3.4 Component Integration Points

**Data Flow Synchronization:**
Each pipeline component receives standardized token data structures and returns consistent result formats:

```python
# Standardized token data structure
TokenData = {
    "address": str,           # Solana token address
    "name": str,             # Human-readable name
    "symbol": str,           # Trading symbol
    "market_cap": float,     # USD market capitalization
    "liquidity": float,      # USD liquidity depth
    "volume_24h": float,     # 24-hour trading volume
    "volume_5m": float,      # 5-minute volume spike
    "created_timestamp": int, # Unix timestamp creation
    "price": float,          # Current USD price
    "age_hours": float,      # Hours since creation
    
    # Analysis results
    "chart_analysis": dict,   # Technical indicators
    "market_validation": dict, # Real-time verification
    "security_check": dict,   # Risk assessment
    "social_metrics": dict,   # Community analysis
    "conviction_score": int,  # Final scoring (0-15)
    "signal_type": str,      # early_entry | sniper | rejected
}
```

**Error Handling Chain:**
```python
async def process_token_pipeline(token_data):
    """Main pipeline processing with comprehensive error handling"""
    token_name = token_data.get("name", "Unknown")
    
    try:
        # Stage 1: Memory check
        if check_token_memory(token_data["address"]):
            logger.info(f"⏭️ Skipping {token_name} - processed within last 24 hours")
            return
        
        # Stage 2: Data verification
        verified, corrected_data = await verify_dexscreener_data(token_data)
        if verified:
            token_data = corrected_data
            logger.info(f"✅ Data corrected by DexScreener for {token_name}")
        
        # Stage 3: Chart analysis
        chart_result = await analyze_chart_trends(token_data)
        token_data["chart_analysis"] = chart_result
        
        # Death spiral hard block
        if chart_result.get("block_signal"):
            logger.warning(f"❌ CHART FILTER: {token_name} blocked - Death spiral detected")
            return
        
        # Stage 4: Hard filter validation
        if not pass_hard_filter(token_data):
            return
        
        # Stage 5: Market validation
        market_valid = await validate_market_metrics(token_data)
        if not market_valid:
            logger.warning(f"❌ Market validation FAILED for {token_name}")
            return
        
        # Stage 6: Security verification
        security_result = await verify_token_security(token_data)
        token_data["security_check"] = security_result
        
        # Stage 7: Social verification
        social_result = await verify_social_metrics(token_data)
        token_data["social_metrics"] = social_result
        
        # Stage 8: Conviction scoring
        conviction_score = calculate_conviction_score(token_data)
        token_data["conviction_score"] = conviction_score
        
        # Stage 9: Signal generation
        if conviction_score >= 10:  # Early entry threshold
            await generate_trading_signal(token_data)
        
    except Exception as e:
        logger.error(f"Pipeline error for {token_name}: {e}")
        return
```

---

## 4. TECHNOLOGY STACK & DEPENDENCIES

### 4.1 Core Technology Stack

**Backend Framework:**
- **Flask 2.3.0** - Web application framework
- **Python 3.8+** - Core runtime environment
- **asyncio** - Asynchronous processing support
- **aiohttp** - Async HTTP client for API calls

**Key Libraries:**
```python
# requirements.txt core dependencies
flask==2.3.0
flask-sqlalchemy==3.1.1
aiohttp==3.9.1
requests==2.31.0
numpy==1.24.3
pandas==1.5.3
python-telegram-bot==20.7
psycopg2-binary==2.9.7
tenacity==8.2.3
python-dotenv==1.0.0
structlog==23.2.0
```

**Database & Storage:**
- **PostgreSQL** - Primary database for signal tracking
- **JSON Files** - Token memory and configuration storage
- **SQLAlchemy** - Database ORM and migration management

**API Integration Libraries:**
```python
# External service integrations
requests==2.31.0        # HTTP client with session pooling
aiohttp==3.9.1          # Async HTTP for concurrent API calls
tenacity==8.2.3         # Retry logic and circuit breakers
python-telegram-bot==20.7  # Telegram bot API wrapper
```

### 4.2 External API Dependencies

**Primary Data Sources:**
1. **Solana Tracker API** - Token discovery and metadata
2. **DexScreener API** - Price data and market validation
3. **TweetScout API** - Social media analysis
4. **GoPlus API** - Security verification and risk assessment

**Secondary Data Sources (Fallbacks):**
1. **BirdEye API** - Alternative price data source
2. **Jupiter API** - Token list and price verification
3. **Helius API** - Solana RPC and on-chain data
4. **SolScan API** - Blockchain explorer data

**API Rate Limits & Throttling:**
```python
# Rate limiting configuration
API_RATE_LIMITS = {
    "dexscreener": {
        "delay": 0.4,        # 400ms between requests
        "max_retries": 3,    # Maximum retry attempts
        "backoff_factor": 2  # Exponential backoff multiplier
    },
    "tweetscout": {
        "delay": 1.0,        # 1 second between requests
        "max_retries": 3,
        "timeout": 30        # 30 second timeout
    },
    "goplus": {
        "delay": 0.5,        # 500ms between requests
        "max_retries": 2,
        "timeout": 15
    }
}
```

### 4.3 Infrastructure Requirements

**Minimum System Requirements:**
- **CPU:** 2 vCPU cores minimum, 4 vCPU recommended
- **RAM:** 2GB minimum, 4GB recommended for optimal performance
- **Storage:** 10GB minimum for logs and data storage
- **Network:** Stable internet connection with low latency to APIs

**Environment Configuration:**
```bash
# .env file structure
# Database Configuration
DATABASE_URL=postgresql://user:password@localhost:5432/memecoin_bot
PGHOST=localhost
PGPORT=5432
PGUSER=memecoin_user
PGPASSWORD=secure_password
PGDATABASE=memecoin_bot

# API Keys (Required)
TWEETSCOUT_API_KEY=your_tweetscout_key_here
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHANNEL_ID=your_channel_id

# Optional API Keys (Fallbacks)
BIRDEYE_API_KEY=optional_birdeye_key
HELIUS_API_KEY=optional_helius_key

# System Configuration
FLASK_ENV=production
FLASK_DEBUG=False
SESSION_SECRET=your_session_secret_here
LOG_LEVEL=INFO
```

**Deployment Configuration:**
```python
# gunicorn configuration (wsgi.py)
bind = "0.0.0.0:5000"
workers = 1
worker_class = "sync"
timeout = 60
keepalive = 2
max_requests = 1000
max_requests_jitter = 100
preload_app = True
reload = False
```

### 4.4 File Structure & Organization

**Active Production Files:**
```
├── start_bot.py                 # Main application entry point
├── chart_analyzer.py            # Technical analysis engine
├── V2_conviction_scoring_complete.py  # Conviction scoring system
├── dexscreener_data_verifier.py # Data verification and correction
├── social_verification.py       # TweetScout integration
├── market_validator.py          # Real-time market validation
├── reliable_telegram_sender.py  # Signal delivery system
├── simple_signal_tracker.py     # Performance tracking
├── models.py                    # Database models
├── main.py                      # Flask application factory
├── .env                         # Environment configuration
├── requirements.txt             # Python dependencies
├── tracked_signals.json         # Signal performance data
├── token_memory.json           # 24-hour processing memory
└── logs/                       # Application logs directory
    ├── discovery.log
    ├── chart_analysis.log
    ├── social_verification.log
    └── signal_generation.log
```

**Configuration Files:**
```python
# Filter configuration (embedded in start_bot.py)
HARD_FILTERS = {
    "min_market_cap": 30000,      # $30K minimum
    "max_market_cap": 5000000,    # $5M maximum
    "min_liquidity": 15000,       # $15K minimum
    "min_age_hours": 1.0,         # 1 hour minimum
    "max_age_hours": 48.0,        # 48 hour maximum
    "min_volume_24h": 500000,     # $500K minimum daily volume
}

# Chart analysis thresholds
CHART_THRESHOLDS = {
    "death_spiral_peak_distance": 50.0,    # 50% from peak
    "death_spiral_hourly_drop": 30.0,      # 30% hourly decline
    "bullish_growth_threshold": 200.0,     # 200% growth
    "volume_correlation_min": 0.5,         # Volume correlation
}

# Conviction scoring weights
CONVICTION_WEIGHTS = {
    "tweet_count": 2,           # Tweet volume factor
    "unique_users": 2,          # User diversity factor  
    "engagement": 2,            # Community engagement
    "volume_spike": 2,          # Trading activity
    "chart_momentum": 2,        # Technical indicators
    "narrative_match": 1,       # Trend alignment
    "chart_trend": 3,           # Chart analysis bonus/penalty
}
```

This completes Part 1 of the comprehensive documentation, covering the mission, architecture, pipeline flow, and technology stack. The foundation establishes the context and structure needed for the detailed implementation analysis in subsequent parts.
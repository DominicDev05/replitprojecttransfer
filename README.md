# Solana Memecoin Signal Bot

A robust crypto trading intelligence system that discovers, verifies, and generates trading signals for Solana memecoins. The platform uses a multi-stage pipeline to identify promising tokens and provide timely buy/sell recommendations.

## Overview

This system autonomously discovers new Solana tokens through on-chain data, applies multi-stage verification (security checks and social metrics analysis), and generates optimized trading signals. The process follows a well-defined pipeline:

1. **Token Discovery**: Finding new Solana tokens via multiple data sources
2. **Verification**: Security analysis and social metrics evaluation
3. **Signal Generation**: Creating buy, take profit, and sell signals

## Key Features

- **Resilient Discovery**: Uses multiple data sources (BirdEye, DexScreener, Jupiter) with automatic fallback mechanisms
- **API Health Monitoring**: Real-time monitoring of API availability with caching for continuity during outages
- **Multi-stage Pipeline**: Comprehensive discovery → verification → signals process
- **Database Integration**: PostgreSQL database for token storage and tracking
- **Web Dashboard**: Monitor discovery status, signals, and API health

## Architecture

The system is built with a modular architecture allowing for easy maintenance and extensibility:

### Core Components

- **Discovery Module**: Finds new tokens via multiple sources with resilient fallback
- **Verification Module**: Assesses token security and social metrics
- **Signal Generation**: Creates and manages trading signals
- **API Cache & Health Monitor**: Ensures continuity during API outages
- **Web Dashboard**: User interface for monitoring and control

### Data Sources

The system can use multiple data sources with automatic fallback:

| Source | Type of Data | Status |
|--------|--------------|--------|
| BirdEye | Token data, security checks | Primary (when available) |
| DexScreener | Trading pairs, price data | Secondary |
| Jupiter | On-chain swap data | Tertiary |

### Data Flow

1. **Discovery Pipeline**:
   - Checks API availability and selects best source
   - Retrieves new token data
   - Applies initial filtering
   - Caches results for resilience
   - Saves to database

2. **Verification Pipeline**:
   - Security checks (mint status, liquidity, etc.)
   - Social metrics evaluation
   - Risk scoring
   - Status update in database

3. **Signal Generation**:
   - Monitors verified tokens
   - Generates buy signals based on criteria
   - Tracks active positions
   - Creates take-profit and sell signals

## Technology Stack

- **Backend**: Python, Flask
- **Database**: PostgreSQL
- **APIs**: BirdEye, DexScreener, Jupiter
- **Frontend**: Bootstrap, Chart.js
- **Automation**: Scheduled tasks, continuous monitoring

## Resilience Features

The system has been built with resilience as a primary concern:

- **API Caching**: Reduces API calls and provides continuity during outages
- **Health Monitoring**: Real-time monitoring of external services
- **Automatic Fallback**: Seamlessly switches between data sources
- **Error Recovery**: Handles and recovers from various failure scenarios

## Installation & Setup

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Set up environment variables:
   ```
   BIRDEYE_API_KEY=your_key_here
   DATABASE_URL=postgresql://user:pass@localhost/db_name
   TELEGRAM_BOT_TOKEN=your_bot_token (optional)
   ```
4. Initialize the database: `flask db upgrade`
5. Start the application: `python main.py`

## Usage

### Web Dashboard

- **Home**: Overview of the system status
- **Dashboard**: Token data and signals
- **API Health**: Monitor external API status
- **Market Trends**: Visualize market data
- **Analysis**: View performance insights

### Command Line

- Run discovery: `python run_discovery.py --source dexscreener`
- Verify tokens: `python token_verification.py --limit 10`
- Generate signals: `python generate_signals.py`

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## License

This project is licensed under the MIT License - see the LICENSE file for details.
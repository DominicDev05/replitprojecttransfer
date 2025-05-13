#!/usr/bin/env python3
"""
Integrated Memecoin Discoverer

This script integrates our optimized token discovery, flexible filtering,
and security verification into a main pipeline that reliably finds Solana
memecoins matching our precise criteria.
"""

import os
import sys
import json
import time
import random
import logging
import asyncio
import aiohttp
from datetime import datetime
from typing import Dict, List, Any, Optional, Set, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/memecoin_discoverer.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure directories exist
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)
os.makedirs("signals", exist_ok=True)

class TokenFilter:
    """
    Adaptive token filter with flexible criteria
    """
    
    def __init__(self):
        """Initialize the token filter"""
        # Default filter parameters (strict)
        self.original_params = {
            "age_hours_max": 48,     # 2 days
            "price_usd_min": 0.0000001,
            "market_cap_usd_min": 50000,   # $50k
            "market_cap_usd_max": 10000000,  # $10M
            "liquidity_usd_min": 50000,   # $50k
            "liquidity_usd_max": 300000,  # $300k
            "volume_24h_usd_min": 500000   # $500k
        }
        
        # Relaxed filter parameters (used if strict finds too few tokens)
        self.relaxed_params = {
            "age_hours_max": 48,     # 2 days (same)
            "price_usd_min": 0.0000001, # same
            "market_cap_usd_min": 50000,   # $50k (same)
            "market_cap_usd_max": 10000000,  # $10M (same)
            "liquidity_usd_min": 20000,   # $20k (relaxed)
            "liquidity_usd_max": 400000,  # $400k (relaxed)
            "volume_24h_usd_min": 250000   # $250k (relaxed)
        }
        
        # Current parameters (start with original)
        self.current_params = self.original_params.copy()
        
        # Stats
        self.stats = {
            "timestamp": time.time(),
            "tokens_processed": 0,
            "tokens_passed": 0,
            "adaptation_applied": False,
            "adaptation_reason": None
        }
    
    def filter_token(self, token: Dict[str, Any]) -> bool:
        """
        Filter a token based on current criteria
        
        Args:
            token: Token to filter
            
        Returns:
            Whether the token passed filtering
        """
        self.stats["tokens_processed"] += 1
        
        # Market cap between min and max
        market_cap = token.get("market_cap_usd", 0)
        if market_cap < self.current_params["market_cap_usd_min"] or market_cap > self.current_params["market_cap_usd_max"]:
            return False
        
        # Liquidity between min and max
        liquidity = token.get("liquidity_usd", 0)
        if liquidity < self.current_params["liquidity_usd_min"] or liquidity > self.current_params["liquidity_usd_max"]:
            return False
        
        # 24h volume above min
        volume_24h = token.get("volume_24h_usd", 0)
        if volume_24h < self.current_params["volume_24h_usd_min"]:
            return False
        
        # Age less than max
        if "age_hours" in token and token["age_hours"] > self.current_params["age_hours_max"]:
            return False
        
        # All criteria passed
        self.stats["tokens_passed"] += 1
        token["filter_passed"] = True
        token["filter_params_used"] = "original" if self.current_params == self.original_params else "relaxed"
        return True
    
    def filter_tokens(self, tokens: List[Dict[str, Any]], adapt: bool = True) -> List[Dict[str, Any]]:
        """
        Filter a list of tokens, with optional adaptation if too few pass
        
        Args:
            tokens: List of tokens to filter
            adapt: Whether to adapt criteria if too few tokens pass
            
        Returns:
            List of tokens that passed filtering
        """
        logger.info(f"Filtering {len(tokens)} tokens with{'out' if not adapt else ''} adaptation")
        
        # Reset stats
        self.stats = {
            "timestamp": time.time(),
            "tokens_processed": 0,
            "tokens_passed": 0,
            "adaptation_applied": False,
            "adaptation_reason": None
        }
        
        # Start with original parameters
        self.current_params = self.original_params.copy()
        
        # Filter with original parameters
        filtered_tokens = [token for token in tokens if self.filter_token(token)]
        
        # If too few tokens passed and adaptation is enabled, try relaxed parameters
        if len(filtered_tokens) < 2 and adapt:
            logger.info(f"Only {len(filtered_tokens)} tokens passed with original parameters, trying relaxed parameters")
            
            # Update stats
            self.stats["adaptation_applied"] = True
            self.stats["adaptation_reason"] = f"Only {len(filtered_tokens)} tokens passed with original parameters"
            
            # Reset counters for second pass
            self.stats["tokens_processed"] = 0
            self.stats["tokens_passed"] = 0
            
            # Switch to relaxed parameters
            self.current_params = self.relaxed_params.copy()
            
            # Filter again with relaxed parameters
            filtered_tokens = [token for token in tokens if self.filter_token(token)]
            
            logger.info(f"{len(filtered_tokens)} tokens passed with relaxed parameters")
        else:
            logger.info(f"{len(filtered_tokens)} tokens passed with original parameters")
        
        return filtered_tokens

class MemecoinDiscoverer:
    """
    Integrated memecoin discoverer with optimized discovery and flexible filtering
    """
    
    def __init__(self):
        """Initialize the memecoin discoverer"""
        self.session = None
        self.filter = TokenFilter()
        
        # Keyword groups for different token types
        self.keyword_groups = {
            "primary": ['sol', 'wif', 'meme', 'doge', 'pepe', 'bonk'],
            "secondary": ['solana', 'shib', 'inu', 'wojak', 'chad', 'elon', 'gpt', 'ai'],
            "tertiary": ['cat', 'dog', 'moon', 'rocket', 'gem', 'alpha', 'based']
        }
        
        # Storage for discovered tokens
        self.discovered_tokens = []
        self.filtered_tokens = []
        self.verified_tokens = []
        
        # Stats
        self.stats = {
            "timestamp": time.time(),
            "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "keywords": {},
            "tokens": {
                "discovered": 0,
                "filtered": 0,
                "verified": 0
            }
        }
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            # Create a session with reasonable timeout and connection limit
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                connector=aiohttp.TCPConnector(limit=10, ssl=False)
            )
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    def get_browser_headers(self) -> Dict[str, str]:
        """Get browser-like headers for requests"""
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/113.0"
        ]
        
        return {
            "User-Agent": random.choice(user_agents),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com",
            "Sec-Fetch-Mode": "cors"
        }
    
    async def discover_with_keyword(self, keyword: str) -> List[Dict[str, Any]]:
        """
        Discover tokens using a keyword in DexScreener
        
        Args:
            keyword: Keyword to search for
            
        Returns:
            List of discovered tokens
        """
        logger.info(f"Discovering tokens with keyword: {keyword}")
        
        # Get active session
        session = await self.ensure_session()
        
        # API URL with keyword
        url = f"https://api.dexscreener.com/latest/dex/search?q={keyword}"
        
        try:
            # Make request with browser-like headers
            async with session.get(url, headers=self.get_browser_headers()) as response:
                if response.status != 200:
                    logger.warning(f"DexScreener API error {response.status}: {await response.text()}")
                    return []
                
                # Parse response
                data = await response.json()
                
                if not data or "pairs" not in data:
                    logger.warning(f"No pairs found in DexScreener response for '{keyword}'")
                    return []
                
                # Filter for Solana tokens only
                solana_pairs = [pair for pair in data["pairs"] if pair.get("chainId") == "solana"]
                
                if not solana_pairs:
                    logger.warning(f"No Solana pairs found in DexScreener response for '{keyword}'")
                    return []
                
                # Convert to common token format
                tokens = []
                for pair in solana_pairs:
                    # Extract basic token data
                    token = {
                        "token_address": pair.get("baseToken", {}).get("address"),
                        "name": pair.get("baseToken", {}).get("name", "Unknown"),
                        "symbol": pair.get("baseToken", {}).get("symbol", "UNKNOWN"),
                        "price_usd": float(pair.get("priceUsd", 0) or 0),
                        "volume_24h_usd": float(pair.get("volume", {}).get("h24", 0) or 0),
                        "liquidity_usd": float(pair.get("liquidity", {}).get("usd", 0) or 0),
                        "market_cap_usd": float(pair.get("fdv", 0) or 0),
                        "dex": pair.get("dexId", "unknown"),
                        "pair_address": pair.get("pairAddress", ""),
                        "source": "dexscreener",
                        "keyword": keyword,
                        "timestamp": time.time(),
                        "discoverer_version": "1.0.0"
                    }
                    
                    # If we have creation time, calculate age in hours
                    if "pairCreatedAt" in pair:
                        creation_time = pair["pairCreatedAt"] / 1000 if pair["pairCreatedAt"] > 1600000000000 else pair["pairCreatedAt"]
                        token["creation_time"] = creation_time
                        token["age_hours"] = (time.time() - creation_time) / 3600
                    
                    # Add to tokens list if we have an address
                    if token["token_address"]:
                        tokens.append(token)
                
                logger.info(f"Discovered {len(tokens)} tokens with keyword '{keyword}'")
                
                # Update stats
                self.stats["keywords"][keyword] = len(tokens)
                
                return tokens
        except Exception as e:
            logger.error(f"Error discovering tokens with keyword '{keyword}': {str(e)}")
            return []
    
    async def verify_token_security(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Perform security verification on a token
        
        Args:
            token: Token to verify
            
        Returns:
            Enhanced token with security verification data
        """
        # Start with base security score
        security_score = 100
        risk_factors = []
        security_notes = []
        
        # Check for suspicious terms in name and symbol
        suspicious_terms = ["test", "scam", "fake", "fomo", "rug", "ponzi", "pump", "dump"]
        name_lower = token["name"].lower()
        symbol_lower = token["symbol"].lower()
        
        for term in suspicious_terms:
            if term in name_lower or term in symbol_lower:
                security_score -= 50
                risk_factors.append(f"Suspicious term '{term}' in name/symbol")
                break
        
        # Check liquidity (low liquidity is risky)
        liquidity = token.get("liquidity_usd", 0)
        if liquidity < 10000:
            security_score -= 30
            risk_factors.append("Very low liquidity (< $10k)")
        elif liquidity < 20000:
            security_score -= 15
            risk_factors.append("Low liquidity (< $20k)")
        else:
            security_notes.append(f"Adequate liquidity (${liquidity:.0f})")
        
        # Check age (very new tokens are higher risk)
        if "age_hours" in token:
            age_hours = token["age_hours"]
            if age_hours < 1:
                security_score -= 10
                risk_factors.append("Extremely new token (< 1 hour old)")
            elif age_hours < 6:
                security_score -= 5
                risk_factors.append("Very new token (< 6 hours old)")
            else:
                security_notes.append(f"Token age {age_hours:.1f} hours")
        
        # Check if price is extremely low (potential for scam)
        price = token.get("price_usd", 0)
        if price < 0.00000001:
            security_score -= 10
            risk_factors.append("Extremely low price (potential for price manipulation)")
        
        # Determine risk level
        if security_score < 50:
            risk_level = "high"
        elif security_score < 75:
            risk_level = "medium"
        else:
            risk_level = "low"
        
        # Add verification data to token
        token["security_verified"] = True
        token["security_score"] = security_score
        token["risk_level"] = risk_level
        token["risk_factors"] = risk_factors
        token["security_notes"] = security_notes
        token["verified_timestamp"] = time.time()
        
        return token
    
    def generate_signal(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate a trading signal for a verified token
        
        Args:
            token: Verified token
            
        Returns:
            Trading signal
        """
        # Base confidence score
        confidence = 70  # Start with 70% confidence
        
        # Adjust based on risk level
        if token["risk_level"] == "high":
            confidence -= 30
        elif token["risk_level"] == "medium":
            confidence -= 15
        
        # Adjust based on age (newer tokens have higher potential)
        if "age_hours" in token and token["age_hours"] < 6:
            confidence += 10
        
        # Adjust based on volume
        volume_24h = token.get("volume_24h_usd", 0)
        if volume_24h > 1000000:  # >$1M volume
            confidence += 10
        elif volume_24h > 500000:  # >$500k volume
            confidence += 5
        
        # Ensure confidence is within bounds
        confidence = max(0, min(100, confidence))
        
        # Take profit target (100% gain - double your money)
        take_profit_target = token.get("price_usd", 0) * 2
        
        # Stop loss (10% loss)
        stop_loss = token.get("price_usd", 0) * 0.9
        
        # Create signal
        signal = {
            "token_address": token["token_address"],
            "symbol": token["symbol"],
            "name": token["name"],
            "current_price": token["price_usd"],
            "signal_type": "buy" if confidence >= 70 else "watch",
            "confidence": confidence,
            "take_profit_target": take_profit_target,
            "stop_loss": stop_loss,
            "risk_level": token["risk_level"],
            "timestamp": time.time(),
            "source": "memecoin_discoverer",
            "token_data": token
        }
        
        return signal
    
    async def run_discovery(self) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Run the complete discovery pipeline
        
        Returns:
            Tuple of (discovered tokens, filtered tokens, verified tokens)
        """
        logger.info("Starting memecoin discovery pipeline")
        
        all_tokens = []
        unique_addresses = set()
        signals = []
        
        try:
            # First run discovery with primary keywords (most likely to find good tokens)
            for keyword in self.keyword_groups["primary"]:
                # Random delay to avoid rate limiting
                await asyncio.sleep(random.uniform(0.5, 1.0))
                
                # Discover tokens with keyword
                tokens = await self.discover_with_keyword(keyword)
                
                # Add tokens to overall list if not duplicate
                for token in tokens:
                    if token["token_address"] not in unique_addresses:
                        unique_addresses.add(token["token_address"])
                        all_tokens.append(token)
            
            # If we haven't found enough tokens, try secondary keywords
            if len(all_tokens) < 20:
                for keyword in self.keyword_groups["secondary"]:
                    # Random delay to avoid rate limiting
                    await asyncio.sleep(random.uniform(0.5, 1.0))
                    
                    # Discover tokens with keyword
                    tokens = await self.discover_with_keyword(keyword)
                    
                    # Add tokens to overall list if not duplicate
                    for token in tokens:
                        if token["token_address"] not in unique_addresses:
                            unique_addresses.add(token["token_address"])
                            all_tokens.append(token)
                    
                    # Break if we have enough tokens
                    if len(all_tokens) >= 30:
                        break
            
            # Update stats
            self.discovered_tokens = all_tokens
            self.stats["tokens"]["discovered"] = len(all_tokens)
            
            logger.info(f"Discovered {len(all_tokens)} unique tokens")
            
            # Save raw discovered tokens
            with open("data/memecoin_discovered_tokens.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "count": len(all_tokens),
                    "tokens": all_tokens
                }, f, indent=2)
            
            # Filter tokens
            self.filtered_tokens = self.filter.filter_tokens(all_tokens, adapt=True)
            self.stats["tokens"]["filtered"] = len(self.filtered_tokens)
            
            logger.info(f"Filtered {len(self.filtered_tokens)} tokens that match our criteria")
            
            # Save filtered tokens
            with open("data/memecoin_filtered_tokens.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "filter_stats": self.filter.stats,
                    "count": len(self.filtered_tokens),
                    "tokens": self.filtered_tokens
                }, f, indent=2)
            
            # Verify security of filtered tokens
            self.verified_tokens = []
            for token in self.filtered_tokens:
                verified_token = await self.verify_token_security(token)
                self.verified_tokens.append(verified_token)
                
                # Generate signal for verified token
                signal = self.generate_signal(verified_token)
                signals.append(signal)
            
            self.stats["tokens"]["verified"] = len(self.verified_tokens)
            
            logger.info(f"Verified {len(self.verified_tokens)} tokens for security")
            
            # Save verified tokens
            with open("data/memecoin_verified_tokens.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "count": len(self.verified_tokens),
                    "tokens": self.verified_tokens
                }, f, indent=2)
            
            # Save signals
            with open("signals/memecoin_signals.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "count": len(signals),
                    "signals": signals
                }, f, indent=2)
            
            # Save stats
            with open("data/memecoin_discovery_stats.json", "w") as f:
                json.dump(self.stats, f, indent=2)
            
            # Generate report
            self.generate_report(all_tokens, self.filtered_tokens, self.verified_tokens, signals)
            
            logger.info("Discovery pipeline completed successfully")
            return all_tokens, self.filtered_tokens, self.verified_tokens
        except Exception as e:
            logger.error(f"Error in discovery pipeline: {str(e)}")
            return [], [], []
        finally:
            # Close session
            await self.close()
    
    def generate_report(self, 
                        all_tokens: List[Dict[str, Any]], 
                        filtered_tokens: List[Dict[str, Any]], 
                        verified_tokens: List[Dict[str, Any]],
                        signals: List[Dict[str, Any]]):
        """
        Generate a report of the discovery run
        
        Args:
            all_tokens: All discovered tokens
            filtered_tokens: Filtered tokens
            verified_tokens: Verified tokens
            signals: Trading signals
        """
        # Build report
        report = f"""# Memecoin Discovery Report

Date: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## Discovery Summary
- Total discovered tokens: {len(all_tokens)}
- Tokens matching criteria: {len(filtered_tokens)}
- Verified tokens: {len(verified_tokens)}
- Buy signals: {sum(1 for s in signals if s['signal_type'] == 'buy')}
- Watch signals: {sum(1 for s in signals if s['signal_type'] == 'watch')}

## Keywords
"""
        
        # Sort keywords by token count
        sorted_keywords = sorted(self.stats["keywords"].items(), key=lambda x: x[1], reverse=True)
        
        for keyword, count in sorted_keywords:
            report += f"- '{keyword}': {count} tokens\n"
        
        # Filter criteria
        if self.filter.stats["adaptation_applied"]:
            report += f"""
## Filter Criteria (Adapted)
- Age: < {self.filter.relaxed_params["age_hours_max"]} hours
- Market cap: ${self.filter.relaxed_params["market_cap_usd_min"]} - ${self.filter.relaxed_params["market_cap_usd_max"]}
- Liquidity: ${self.filter.relaxed_params["liquidity_usd_min"]} - ${self.filter.relaxed_params["liquidity_usd_max"]}
- 24h volume: > ${self.filter.relaxed_params["volume_24h_usd_min"]}

Adaptation reason: {self.filter.stats["adaptation_reason"]}
"""
        else:
            report += f"""
## Filter Criteria (Original)
- Age: < {self.filter.original_params["age_hours_max"]} hours
- Market cap: ${self.filter.original_params["market_cap_usd_min"]} - ${self.filter.original_params["market_cap_usd_max"]}
- Liquidity: ${self.filter.original_params["liquidity_usd_min"]} - ${self.filter.original_params["liquidity_usd_max"]}
- 24h volume: > ${self.filter.original_params["volume_24h_usd_min"]}
"""
        
        # Buy signals
        buy_signals = [s for s in signals if s["signal_type"] == "buy"]
        if buy_signals:
            report += "\n## Buy Signals\n"
            
            for i, signal in enumerate(buy_signals):
                report += f"\n### {i+1}. {signal['symbol']} - {signal['name']}\n"
                report += f"- Address: `{signal['token_address']}`\n"
                report += f"- Current Price: ${signal['current_price']}\n"
                report += f"- Take Profit Target: ${signal['take_profit_target']}\n"
                report += f"- Stop Loss: ${signal['stop_loss']}\n"
                report += f"- Confidence: {signal['confidence']}%\n"
                report += f"- Risk Level: {signal['risk_level']}\n"
                if "age_hours" in signal["token_data"]:
                    report += f"- Age: {signal['token_data']['age_hours']:.1f} hours\n"
                report += f"- Volume 24h: ${signal['token_data']['volume_24h_usd']}\n"
                report += f"- Liquidity: ${signal['token_data']['liquidity_usd']}\n"
                report += f"- Found via: {signal['token_data']['keyword']}\n"
        
        # Watch signals
        watch_signals = [s for s in signals if s["signal_type"] == "watch"]
        if watch_signals:
            report += "\n## Watch Signals\n"
            
            for i, signal in enumerate(watch_signals[:3]):  # Show only top 3 watch signals
                report += f"\n### {i+1}. {signal['symbol']} - {signal['name']}\n"
                report += f"- Address: `{signal['token_address']}`\n"
                report += f"- Current Price: ${signal['current_price']}\n"
                report += f"- Confidence: {signal['confidence']}%\n"
                report += f"- Risk Level: {signal['risk_level']}\n"
                if "age_hours" in signal["token_data"]:
                    report += f"- Age: {signal['token_data']['age_hours']:.1f} hours\n"
                report += f"- Volume 24h: ${signal['token_data']['volume_24h_usd']}\n"
                report += f"- Found via: {signal['token_data']['keyword']}\n"
        
        # Save report
        with open("memecoin_discovery_report.md", "w") as f:
            f.write(report)
        
        logger.info("Report generated and saved to memecoin_discovery_report.md")
        
        # Print summary
        print("\n" + "="*50)
        print("MEMECOIN DISCOVERY RESULTS")
        print("="*50)
        print(f"Total tokens discovered: {len(all_tokens)}")
        print(f"Tokens matching criteria: {len(filtered_tokens)}")
        print(f"Verified tokens: {len(verified_tokens)}")
        print(f"Buy signals: {sum(1 for s in signals if s['signal_type'] == 'buy')}")
        print(f"Watch signals: {sum(1 for s in signals if s['signal_type'] == 'watch')}")
        
        if buy_signals:
            print("\nTop Buy Signals:")
            for i, signal in enumerate(buy_signals[:3]):
                age = signal['token_data'].get('age_hours', 'unknown')
                age_str = f"{age:.1f}h" if isinstance(age, (int, float)) else age
                print(f"{i+1}. {signal['symbol']} - ${signal['current_price']} - Confidence: {signal['confidence']}% - Age: {age_str} - Risk: {signal['risk_level']}")
        
        print("="*50)
        print("See memecoin_discovery_report.md for full details")

async def main():
    """Main function"""
    logger.info("Starting integrated memecoin discoverer")
    
    # Create discoverer
    discoverer = MemecoinDiscoverer()
    
    # Run discovery pipeline
    await discoverer.run_discovery()

if __name__ == "__main__":
    asyncio.run(main())
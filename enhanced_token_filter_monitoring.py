"""
Enhanced Token Filter Monitoring

This module provides detailed monitoring of the token filtering process to identify
exactly why potential tokens are being excluded from discovery.
"""

import os
import json
import time
import logging
import asyncio
from typing import Dict, List, Any, Optional, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("filter_monitoring.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("filter_monitoring")

# Create directory for filter reports
os.makedirs("data/filter_reports", exist_ok=True)

class TokenFilterMonitor:
    """
    Monitors the token filtering process to identify why tokens are being excluded.
    """
    
    def __init__(self):
        """Initialize the token filter monitor"""
        self.filter_stats = {
            "timestamp": time.time(),
            "total_tokens_seen": 0,
            "tokens_included": 0,
            "tokens_excluded": 0,
            "exclusion_reasons": {},
            "filter_passes": {}
        }
        
        self.current_batch = {
            "timestamp": time.time(),
            "tokens_seen": 0,
            "tokens_included": 0,
            "tokens_excluded": 0,
            "excluded_tokens": []
        }
        
        # Define the filter criteria for easy reference
        self.filter_criteria = {
            "market_cap": {
                "min": 40000,   # $40K minimum market cap
                "max": 15000000  # $15M maximum market cap
            },
            "volume": {
                "min_5min": 5000,  # $5K minimum 5-minute volume
            },
            "age": {
                "max_hours": 72  # Maximum 72 hours age
            },
            "social": {
                "min_mentions": 3,  # Minimum 3 Twitter mentions
                "min_unique_accounts": 2,  # Minimum 2 unique accounts
                "min_engagement_rate": 0.003  # Minimum 0.3% engagement rate
            }
        }
    
    def log_token_processing(self, token: Dict[str, Any], included: bool, reason: Optional[str] = None):
        """
        Log token processing result.
        
        Args:
            token: Token data
            included: Whether token was included
            reason: Reason for exclusion (if not included)
        """
        # Update overall stats
        self.filter_stats["total_tokens_seen"] += 1
        
        if included:
            self.filter_stats["tokens_included"] += 1
            self.current_batch["tokens_included"] += 1
        else:
            self.filter_stats["tokens_excluded"] += 1
            self.current_batch["tokens_excluded"] += 1
            
            # Track exclusion reason
            if reason:
                if reason not in self.filter_stats["exclusion_reasons"]:
                    self.filter_stats["exclusion_reasons"][reason] = 0
                self.filter_stats["exclusion_reasons"][reason] += 1
                
                # Store excluded token for analysis
                token_symbol = token.get("symbol", "UNKNOWN")
                token_address = token.get("address", "UNKNOWN")
                token_name = token.get("name", "")
                
                # Record key fields for excluded token
                excluded_token_data = {
                    "symbol": token_symbol,
                    "address": token_address,
                    "name": token_name,
                    "market_cap": token.get("marketCap", 0),
                    "volume_5m": token.get("volume_5m", 0),
                    "volume_24h": token.get("volume_24h", 0),
                    "age_hours": token.get("age_hours", 0),
                    "reason": reason
                }
                
                self.current_batch["excluded_tokens"].append(excluded_token_data)
        
        # Update batch stats
        self.current_batch["tokens_seen"] += 1
        
        # Every 100 tokens or when 20+ are excluded, generate a mini-report
        if (self.current_batch["tokens_seen"] >= 100 or 
            self.current_batch["tokens_excluded"] >= 20):
            self._save_batch_report()
            self._reset_batch()
            
    def log_filter_pass(self, filter_name: str, tokens_before: int, tokens_after: int):
        """
        Log results of a filter pass.
        
        Args:
            filter_name: Name of the filter
            tokens_before: Number of tokens before filtering
            tokens_after: Number of tokens after filtering
        """
        if filter_name not in self.filter_stats["filter_passes"]:
            self.filter_stats["filter_passes"][filter_name] = {
                "total_processed": 0,
                "total_passed": 0,
                "total_filtered": 0
            }
            
        stats = self.filter_stats["filter_passes"][filter_name]
        stats["total_processed"] += tokens_before
        stats["total_passed"] += tokens_after
        stats["total_filtered"] += (tokens_before - tokens_after)
        
        # Log the filter pass
        filtered_count = tokens_before - tokens_after
        logger.info(f"Filter '{filter_name}': {tokens_before} in, {tokens_after} out, {filtered_count} filtered ({filtered_count/max(1, tokens_before):.1%})")
        
    def _save_batch_report(self):
        """Save the current batch report to a file"""
        # Generate filename with timestamp
        timestamp = int(time.time())
        filename = f"data/filter_reports/batch_report_{timestamp}.json"
        
        # Add filter criteria to the report
        self.current_batch["filter_criteria"] = self.filter_criteria
        
        try:
            with open(filename, "w") as f:
                json.dump(self.current_batch, f, indent=2)
                
            logger.info(f"Saved filter batch report: {self.current_batch['tokens_included']} included, "
                       f"{self.current_batch['tokens_excluded']} excluded")
        except Exception as e:
            logger.error(f"Error saving batch report: {e}")
    
    def _reset_batch(self):
        """Reset the current batch stats"""
        self.current_batch = {
            "timestamp": time.time(),
            "tokens_seen": 0,
            "tokens_included": 0,
            "tokens_excluded": 0,
            "excluded_tokens": []
        }
    
    def save_filter_stats(self):
        """Save the overall filter stats to a file"""
        filename = "data/filter_reports/filter_stats.json"
        
        try:
            with open(filename, "w") as f:
                json.dump(self.filter_stats, f, indent=2)
                
            logger.info(f"Saved filter stats: {self.filter_stats['tokens_included']} included, "
                       f"{self.filter_stats['tokens_excluded']} excluded")
        except Exception as e:
            logger.error(f"Error saving filter stats: {e}")
    
    def get_filter_summary(self) -> Dict[str, Any]:
        """
        Get a summary of filter statistics.
        
        Returns:
            Summary of filter statistics
        """
        total_tokens = self.filter_stats["total_tokens_seen"]
        included = self.filter_stats["tokens_included"]
        excluded = self.filter_stats["tokens_excluded"]
        
        # Calculate percentages
        include_rate = (included / max(1, total_tokens)) * 100
        exclude_rate = (excluded / max(1, total_tokens)) * 100
        
        # Get top exclusion reasons
        exclusion_reasons = self.filter_stats["exclusion_reasons"]
        sorted_reasons = sorted(exclusion_reasons.items(), key=lambda x: x[1], reverse=True)
        top_reasons = sorted_reasons[:5]
        
        return {
            "total_tokens": total_tokens,
            "included_tokens": included,
            "excluded_tokens": excluded,
            "include_rate": include_rate,
            "exclude_rate": exclude_rate,
            "top_exclusion_reasons": top_reasons,
            "filter_passes": self.filter_stats["filter_passes"]
        }

# Global instance
filter_monitor = TokenFilterMonitor()

def log_token_processing(token: Dict[str, Any], included: bool, reason: Optional[str] = None):
    """
    Log token processing result.
    
    Args:
        token: Token data
        included: Whether token was included
        reason: Reason for exclusion (if not included)
    """
    filter_monitor.log_token_processing(token, included, reason)

def log_filter_pass(filter_name: str, tokens_before: int, tokens_after: int):
    """
    Log results of a filter pass.
    
    Args:
        filter_name: Name of the filter
        tokens_before: Number of tokens before filtering
        tokens_after: Number of tokens after filtering
    """
    filter_monitor.log_filter_pass(filter_name, tokens_before, tokens_after)

def save_filter_stats():
    """Save the filter stats to a file"""
    filter_monitor.save_filter_stats()

def get_filter_summary() -> Dict[str, Any]:
    """
    Get a summary of filter statistics.
    
    Returns:
        Summary of filter statistics
    """
    return filter_monitor.get_filter_summary()

async def test_monitor():
    """Test the filter monitor"""
    # Sample tokens
    tokens = [
        {
            "symbol": "TEST1",
            "address": "addr1",
            "name": "Test Token 1",
            "marketCap": 50000,
            "volume_5m": 6000,
            "volume_24h": 100000,
            "age_hours": 24
        },
        {
            "symbol": "TEST2",
            "address": "addr2",
            "name": "Test Token 2",
            "marketCap": 30000,  # Below min market cap
            "volume_5m": 6000,
            "volume_24h": 100000,
            "age_hours": 24
        },
        {
            "symbol": "TEST3",
            "address": "addr3",
            "name": "Test Token 3",
            "marketCap": 50000,
            "volume_5m": 4000,  # Below min volume
            "volume_24h": 80000,
            "age_hours": 24
        },
        {
            "symbol": "TEST4",
            "address": "addr4",
            "name": "Test Token 4",
            "marketCap": 50000,
            "volume_5m": 6000,
            "volume_24h": 100000,
            "age_hours": 80  # Too old
        }
    ]
    
    # Test filter passes
    log_filter_pass("market_cap_filter", 100, 75)
    log_filter_pass("volume_filter", 75, 50)
    log_filter_pass("age_filter", 50, 30)
    
    # Test token processing
    log_token_processing(tokens[0], True)
    log_token_processing(tokens[1], False, "market_cap_too_low")
    log_token_processing(tokens[2], False, "volume_too_low")
    log_token_processing(tokens[3], False, "token_too_old")
    
    # Save stats
    save_filter_stats()
    
    # Print summary
    summary = get_filter_summary()
    print(f"Filter Summary:")
    print(f"Total tokens: {summary['total_tokens']}")
    print(f"Included: {summary['included_tokens']} ({summary['include_rate']:.1f}%)")
    print(f"Excluded: {summary['excluded_tokens']} ({summary['exclude_rate']:.1f}%)")
    print(f"Top exclusion reasons:")
    for reason, count in summary["top_exclusion_reasons"]:
        print(f"  - {reason}: {count}")

if __name__ == "__main__":
    asyncio.run(test_monitor())
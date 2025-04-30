#!/usr/bin/env python3
"""
Statistics Collection for Memecoin Bot

This script collects statistics about the bot's operation over a period of time.
"""

import os
import re
import time
import json
import datetime
from pathlib import Path
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("stats_collector")

class StatsCollector:
    def __init__(self, duration_minutes=10):
        """Initialize the stats collector"""
        self.duration_minutes = duration_minutes
        self.stats = {
            "bot_status": "unknown",
            "pipeline_status": "unknown",
            "tokens_discovered": 0,
            "tokens_analyzed": 0,
            "messages_processed": 0,
            "errors_encountered": 0,
            "api_calls": {
                "birdeye": 0,
                "dexscreener": 0,
                "solscan": 0,
                "jupiter": 0
            },
            "memory_usage_mb": 0,
            "cpu_usage_percent": 0,
            "uptime_seconds": 0,
            "start_time": datetime.datetime.now().isoformat(),
            "end_time": None
        }
        
        # File paths for logs
        self.log_paths = [
            "bot_listener.log",
            "discovery_pipeline.log",
            "api_cache.log",
            "token_filter.log",
            "security_verification.log",
            "social_verification.log"
        ]
        
        # Store last read positions
        self.last_positions = {}
        for log_file in self.log_paths:
            path = Path(log_file)
            if path.exists():
                self.last_positions[log_file] = path.stat().st_size
            else:
                self.last_positions[log_file] = 0
    
    def check_process_status(self):
        """Check if key processes are running"""
        # Check bot status
        try:
            result = os.popen("pgrep -f 'python.*bot_listener.py'").read().strip()
            self.stats["bot_status"] = "running" if result else "stopped"
        except Exception as e:
            logger.error(f"Error checking bot status: {e}")
            
        # Check pipeline status
        try:
            result = os.popen("pgrep -f 'python.*run_monitored_pipeline.py'").read().strip()
            self.stats["pipeline_status"] = "running" if result else "stopped"
        except Exception as e:
            logger.error(f"Error checking pipeline status: {e}")
    
    def analyze_log_files(self):
        """Analyze log files for statistics"""
        for log_file in self.log_paths:
            path = Path(log_file)
            if not path.exists():
                continue
                
            # Get current file size
            current_size = path.stat().st_size
            if current_size <= self.last_positions.get(log_file, 0):
                # File hasn't grown
                continue
                
            # Read only new content
            with open(path, 'r') as f:
                f.seek(self.last_positions.get(log_file, 0))
                new_content = f.read()
                
            # Update last position
            self.last_positions[log_file] = current_size
            
            # Process new content
            self._process_log_content(log_file, new_content)
    
    def _process_log_content(self, log_file, content):
        """Process log content to extract statistics"""
        # Different patterns based on log file
        if "bot_listener" in log_file:
            # Count message processing
            self.stats["messages_processed"] += content.count("Processing message")
            
            # Count errors
            self.stats["errors_encountered"] += content.count("ERROR")
            
        elif "discovery_pipeline" in log_file or "token_filter" in log_file:
            # Count discovered tokens
            discovered = re.findall(r"Discovered (\d+) new tokens", content)
            for count in discovered:
                self.stats["tokens_discovered"] += int(count)
                
            # Count analyzed tokens
            analyzed = re.findall(r"Analyzed (\d+) tokens", content)
            for count in analyzed:
                self.stats["tokens_analyzed"] += int(count)
                
            # Count errors
            self.stats["errors_encountered"] += content.count("ERROR")
            
        elif "api_cache" in log_file:
            # Count API calls
            self.stats["api_calls"]["birdeye"] += content.count("birdeye")
            self.stats["api_calls"]["dexscreener"] += content.count("dexscreener")
            self.stats["api_calls"]["solscan"] += content.count("solscan")
            self.stats["api_calls"]["jupiter"] += content.count("jupiter")
    
    def get_system_stats(self):
        """Get system statistics like memory and CPU usage"""
        try:
            # Get memory usage of relevant processes
            cmd = "ps -o rss= -p $(pgrep -f 'python.*bot_listener.py') $(pgrep -f 'python.*run_monitored_pipeline.py') | awk '{sum+=$1} END {print sum/1024}'"
            memory = os.popen(cmd).read().strip()
            if memory:
                self.stats["memory_usage_mb"] = float(memory)
                
            # Get CPU usage
            cmd = "ps -o %cpu= -p $(pgrep -f 'python.*bot_listener.py') $(pgrep -f 'python.*run_monitored_pipeline.py') | awk '{sum+=$1} END {print sum}'"
            cpu = os.popen(cmd).read().strip()
            if cpu:
                self.stats["cpu_usage_percent"] = float(cpu)
                
            # Get uptime
            cmd = "ps -o etimes= -p $(pgrep -f 'python.*bot_listener.py') | head -1"
            uptime = os.popen(cmd).read().strip()
            if uptime:
                self.stats["uptime_seconds"] = int(uptime)
        except Exception as e:
            logger.error(f"Error getting system stats: {e}")
    
    def collect_stats(self):
        """Collect all statistics"""
        start_time = time.time()
        end_time = start_time + (self.duration_minutes * 60)
        
        logger.info(f"Starting statistics collection for {self.duration_minutes} minutes")
        
        while time.time() < end_time:
            # Collect current stats
            self.check_process_status()
            self.analyze_log_files()
            self.get_system_stats()
            
            # Wait before next collection
            time.sleep(30)  # Check every 30 seconds
        
        # Final collection at the end
        self.check_process_status()
        self.analyze_log_files()
        self.get_system_stats()
        
        # Update end time
        self.stats["end_time"] = datetime.datetime.now().isoformat()
        
        # Save results
        self.save_stats()
        return self.stats
    
    def save_stats(self):
        """Save statistics to a file"""
        with open("bot_stats.json", "w") as f:
            json.dump(self.stats, f, indent=2)
        logger.info("Statistics saved to bot_stats.json")
        
        # Create a human-readable report
        with open("bot_stats_report.txt", "w") as f:
            f.write("===== MEMECOIN BOT PERFORMANCE REPORT =====\n")
            f.write(f"Collection period: {self.stats['start_time']} to {self.stats['end_time']}\n\n")
            
            f.write("=== SYSTEM STATUS ===\n")
            f.write(f"Bot status: {self.stats['bot_status']}\n")
            f.write(f"Pipeline status: {self.stats['pipeline_status']}\n")
            f.write(f"Memory usage: {self.stats['memory_usage_mb']:.2f} MB\n")
            f.write(f"CPU usage: {self.stats['cpu_usage_percent']:.2f}%\n")
            f.write(f"Uptime: {self.stats['uptime_seconds'] // 3600}h {(self.stats['uptime_seconds'] % 3600) // 60}m {self.stats['uptime_seconds'] % 60}s\n\n")
            
            f.write("=== PERFORMANCE METRICS ===\n")
            f.write(f"Tokens discovered: {self.stats['tokens_discovered']}\n")
            f.write(f"Tokens analyzed: {self.stats['tokens_analyzed']}\n")
            f.write(f"Messages processed: {self.stats['messages_processed']}\n")
            f.write(f"Errors encountered: {self.stats['errors_encountered']}\n\n")
            
            f.write("=== API USAGE ===\n")
            for api, count in self.stats['api_calls'].items():
                f.write(f"{api.capitalize()}: {count} calls\n")
        
        logger.info("Report saved to bot_stats_report.txt")

def main():
    """Main function"""
    # Run stats collection for 10 minutes
    collector = StatsCollector(duration_minutes=10)
    stats = collector.collect_stats()
    
    # Print summary
    print("\n===== BOT PERFORMANCE SUMMARY =====")
    print(f"Bot status: {stats['bot_status']}")
    print(f"Pipeline status: {stats['pipeline_status']}")
    print(f"Tokens discovered: {stats['tokens_discovered']}")
    print(f"Tokens analyzed: {stats['tokens_analyzed']}")
    print(f"Messages processed: {stats['messages_processed']}")
    print(f"Errors encountered: {stats['errors_encountered']}")
    print(f"Memory usage: {stats['memory_usage_mb']:.2f} MB")
    print(f"Uptime: {stats['uptime_seconds'] // 3600}h {(stats['uptime_seconds'] % 3600) // 60}m {stats['uptime_seconds'] % 60}s")
    print("=====================================\n")
    print("Detailed report saved to bot_stats_report.txt")

if __name__ == "__main__":
    main()
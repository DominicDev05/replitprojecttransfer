#!/usr/bin/env python3
"""
Comprehensive Pipeline Statistics Tracker

Tracks statistics at every stage of the token discovery pipeline to provide
complete visibility into system performance and filter effectiveness.
"""

import json
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)

class PipelineStatsTracker:
    """
    Comprehensive statistics tracker for the entire pipeline.
    Tracks every stage from discovery to final signals.
    """
    
    def __init__(self, stats_dir: str = "data/pipeline_stats"):
        self.stats_dir = Path(stats_dir)
        self.stats_dir.mkdir(parents=True, exist_ok=True)
        
        # Current session stats
        self.session_stats = {
            "session_start": time.time(),
            "discovery": {
                "total_attempts": 0,
                "api_successes": 0,
                "api_failures": 0,
                "fallback_activations": 0,
                "tokens_found": 0,
                "tokens_after_filters": 0
            },
            "filters": {
                "market_cap": {"total": 0, "passed": 0, "rejected": 0},
                "liquidity": {"total": 0, "passed": 0, "rejected": 0}, 
                "volume": {"total": 0, "passed": 0, "rejected": 0},
                "age": {"total": 0, "passed": 0, "rejected": 0},
                "volume_mc_ratio": {"total": 0, "passed": 0, "rejected": 0}
            },
            "pipeline_stages": {
                "discovery_input": 0,
                "post_filter": 0,
                "security_check": 0,
                "social_verification": 0,
                "conviction_scoring": 0,
                "signals_generated": 0
            },
            "conviction_scores": {
                "score_distribution": {},
                "signals_by_score": {},
                "avg_score": 0
            },
            "performance": {
                "discovery_efficiency": 0.0,  # % of discovered tokens passing filters
                "pipeline_efficiency": 0.0,   # % making it through full pipeline
                "avg_processing_time": 0.0
            }
        }
        
        # Load historical stats
        self.daily_stats = self.load_daily_stats()
    
    def load_daily_stats(self) -> Dict[str, Any]:
        """Load today's cumulative statistics"""
        today = datetime.now().strftime("%Y-%m-%d")
        daily_file = self.stats_dir / f"daily_stats_{today}.json"
        
        if daily_file.exists():
            with open(daily_file, 'r') as f:
                return json.load(f)
        
        return {
            "date": today,
            "total_discovery_attempts": 0,
            "total_tokens_discovered": 0,
            "total_tokens_filtered": 0,
            "total_signals_generated": 0,
            "api_success_rate": 0.0,
            "filter_pass_rates": {},
            "best_performing_tokens": [],
            "rejection_reasons": {}
        }
    
    def track_discovery_attempt(self, success: bool, api_used: str, tokens_found: int = 0):
        """Track a discovery API attempt"""
        self.session_stats["discovery"]["total_attempts"] += 1
        self.daily_stats["total_discovery_attempts"] += 1
        
        if success:
            self.session_stats["discovery"]["api_successes"] += 1
            self.session_stats["discovery"]["tokens_found"] += tokens_found
            self.daily_stats["total_tokens_discovered"] += tokens_found
        else:
            self.session_stats["discovery"]["api_failures"] += 1
            if api_used == "fallback":
                self.session_stats["discovery"]["fallback_activations"] += 1
        
        self._update_success_rate()
        logger.info(f"📊 Discovery attempt: {api_used}, Success: {success}, Tokens: {tokens_found}")
    
    def track_filter_stage(self, filter_name: str, total: int, passed: int, rejected: int):
        """Track filter effectiveness"""
        if filter_name not in self.session_stats["filters"]:
            self.session_stats["filters"][filter_name] = {"total": 0, "passed": 0, "rejected": 0}
        
        self.session_stats["filters"][filter_name]["total"] += total
        self.session_stats["filters"][filter_name]["passed"] += passed
        self.session_stats["filters"][filter_name]["rejected"] += rejected
        
        pass_rate = (passed / total * 100) if total > 0 else 0
        self.daily_stats["filter_pass_rates"][filter_name] = pass_rate
        
        logger.info(f"📊 Filter {filter_name}: {passed}/{total} passed ({pass_rate:.1f}%)")
    
    def track_pipeline_stage(self, stage: str, count: int):
        """Track tokens passing through pipeline stages"""
        if stage in self.session_stats["pipeline_stages"]:
            self.session_stats["pipeline_stages"][stage] += count
            
        logger.info(f"📊 Pipeline {stage}: {count} tokens")
    
    def track_conviction_score(self, score: int, signal_generated: bool = False):
        """Track conviction score distribution"""
        scores = self.session_stats["conviction_scores"]
        
        # Update distribution
        if str(score) not in scores["score_distribution"]:
            scores["score_distribution"][str(score)] = 0
        scores["score_distribution"][str(score)] += 1
        
        # Track signals by score
        if signal_generated:
            if str(score) not in scores["signals_by_score"]:
                scores["signals_by_score"][str(score)] = 0
            scores["signals_by_score"][str(score)] += 1
            self.daily_stats["total_signals_generated"] += 1
        
        # Update average
        total_scores = sum(int(s) * c for s, c in scores["score_distribution"].items())
        total_count = sum(scores["score_distribution"].values())
        scores["avg_score"] = total_scores / total_count if total_count > 0 else 0
        
        logger.info(f"📊 Conviction score {score}, Signal: {signal_generated}")
    
    def track_token_rejection(self, reason: str, token_name: str = "Unknown"):
        """Track token rejection reasons"""
        if reason not in self.daily_stats["rejection_reasons"]:
            self.daily_stats["rejection_reasons"][reason] = 0
        self.daily_stats["rejection_reasons"][reason] += 1
        
        logger.info(f"📊 Token rejected: {token_name} - {reason}")
    
    def _update_success_rate(self):
        """Update API success rate"""
        discovery = self.session_stats["discovery"]
        total_attempts = discovery["total_attempts"]
        
        if total_attempts > 0:
            self.daily_stats["api_success_rate"] = (discovery["api_successes"] / total_attempts) * 100
        
        # Update discovery efficiency
        if discovery["tokens_found"] > 0:
            self.session_stats["performance"]["discovery_efficiency"] = (
                self.session_stats["discovery"]["tokens_after_filters"] / 
                discovery["tokens_found"] * 100
            )
    
    def get_current_stats_summary(self) -> Dict[str, Any]:
        """Get formatted current statistics summary"""
        discovery = self.session_stats["discovery"]
        performance = self.session_stats["performance"]
        
        return {
            "session_duration_minutes": int((time.time() - self.session_stats["session_start"]) / 60),
            "discovery_summary": {
                "total_attempts": discovery["total_attempts"],
                "success_rate": f"{self.daily_stats['api_success_rate']:.1f}%",
                "tokens_discovered": discovery["tokens_found"],
                "fallback_used": discovery["fallback_activations"],
                "efficiency": f"{performance['discovery_efficiency']:.1f}%"
            },
            "filter_effectiveness": {
                name: {
                    "total": data["total"],
                    "pass_rate": f"{(data['passed']/data['total']*100) if data['total'] > 0 else 0:.1f}%"
                }
                for name, data in self.session_stats["filters"].items()
            },
            "pipeline_flow": self.session_stats["pipeline_stages"],
            "conviction_analysis": {
                "avg_score": f"{self.session_stats['conviction_scores']['avg_score']:.1f}",
                "score_distribution": self.session_stats["conviction_scores"]["score_distribution"],
                "signals_by_score": self.session_stats["conviction_scores"]["signals_by_score"]
            },
            "top_rejection_reasons": dict(
                sorted(self.daily_stats["rejection_reasons"].items(), 
                       key=lambda x: x[1], reverse=True)[:5]
            )
        }
    
    def save_session_stats(self):
        """Save session and daily statistics"""
        try:
            # Save session stats
            session_file = self.stats_dir / f"session_{int(time.time())}.json"
            with open(session_file, 'w') as f:
                json.dump(self.session_stats, f, indent=2)
            
            # Save/update daily stats
            today = datetime.now().strftime("%Y-%m-%d")
            daily_file = self.stats_dir / f"daily_stats_{today}.json"
            with open(daily_file, 'w') as f:
                json.dump(self.daily_stats, f, indent=2)
            
            logger.info(f"📊 Statistics saved to {self.stats_dir}")
            
        except Exception as e:
            logger.error(f"Failed to save statistics: {e}")
    
    def generate_comprehensive_report(self) -> str:
        """Generate a comprehensive statistics report"""
        stats = self.get_current_stats_summary()
        
        report = f"""
📊 COMPREHENSIVE PIPELINE STATISTICS REPORT
==========================================

🕐 Session Duration: {stats['session_duration_minutes']} minutes

🔍 DISCOVERY PERFORMANCE:
  • Total Attempts: {stats['discovery_summary']['total_attempts']}
  • Success Rate: {stats['discovery_summary']['success_rate']}  
  • Tokens Found: {stats['discovery_summary']['tokens_discovered']}
  • Fallback Used: {stats['discovery_summary']['fallback_used']} times
  • Filter Efficiency: {stats['discovery_summary']['efficiency']}

🎯 FILTER EFFECTIVENESS:
"""
        for filter_name, data in stats['filter_effectiveness'].items():
            report += f"  • {filter_name.title()}: {data['pass_rate']} ({data['total']} total)\n"
        
        report += f"""
🏭 PIPELINE FLOW:
  • Discovery Input: {stats['pipeline_flow']['discovery_input']} tokens
  • Post-Filter: {stats['pipeline_flow']['post_filter']} tokens  
  • Security Check: {stats['pipeline_flow']['security_check']} tokens
  • Social Verification: {stats['pipeline_flow']['social_verification']} tokens
  • Conviction Scoring: {stats['pipeline_flow']['conviction_scoring']} tokens
  • Signals Generated: {stats['pipeline_flow']['signals_generated']} signals

🎯 CONVICTION ANALYSIS:
  • Average Score: {stats['conviction_analysis']['avg_score']}/16
  • Score Distribution: {stats['conviction_analysis']['score_distribution']}
  • Signals by Score: {stats['conviction_analysis']['signals_by_score']}

❌ TOP REJECTION REASONS:
"""
        for reason, count in stats['top_rejection_reasons'].items():
            report += f"  • {reason}: {count} times\n"
        
        return report

# Global statistics tracker instance
pipeline_stats = PipelineStatsTracker()

# Helper functions for easy integration
def track_discovery(success: bool, api: str, tokens_found: int = 0):
    pipeline_stats.track_discovery_attempt(success, api, tokens_found)

def track_filter(filter_name: str, total: int, passed: int, rejected: int):
    pipeline_stats.track_filter_stage(filter_name, total, passed, rejected)

def track_stage(stage: str, count: int):
    pipeline_stats.track_pipeline_stage(stage, count)

def track_conviction(score: int, signal_generated: bool = False):
    pipeline_stats.track_conviction_score(score, signal_generated)

def track_rejection(reason: str, token_name: str = "Unknown"):
    pipeline_stats.track_token_rejection(reason, token_name)

def get_stats_report() -> str:
    return pipeline_stats.generate_comprehensive_report()

def save_stats():
    pipeline_stats.save_session_stats()
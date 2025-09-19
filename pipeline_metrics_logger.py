#!/usr/bin/env python3
"""
Pipeline Metrics Logger

Logs AI confidence scores, signal categories, and decision metrics to data/pipeline_stats
for comprehensive tracking and analysis.
"""

import json
import time
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

logger = logging.getLogger(__name__)

class PipelineMetricsLogger:
    """
    Comprehensive logging of AI decisions and pipeline metrics
    """
    
    def __init__(self):
        self.stats_dir = Path("data/pipeline_stats")
        self.stats_dir.mkdir(exist_ok=True)
        
        self.ai_decisions_file = self.stats_dir / "ai_decisions.json"
        self.daily_metrics_file = self.stats_dir / "daily_metrics.json"
        self.confidence_history_file = self.stats_dir / "confidence_history.json"
        
        logger.info("📊 Pipeline Metrics Logger initialized")
    
    def log_ai_decision(self, decision_data: Dict[str, Any]):
        """
        Log AI decision with confidence scores and reasoning
        
        Args:
            decision_data: Dictionary containing:
                - token_name, token_address, timestamp
                - ai_confidence, confidence_analyzer_score, learning_ai_score
                - signal_category, conviction_score, market_cap
                - ai_reasoning, historical_sample_size, pattern_score, risk_adjustment
        """
        try:
            # Load existing decisions
            decisions = self._load_json_file(self.ai_decisions_file, [])
            
            # Add timestamp if not present
            if 'timestamp' not in decision_data:
                decision_data['timestamp'] = time.time()
            
            # Add formatted datetime for readability
            decision_data['datetime'] = datetime.fromtimestamp(decision_data['timestamp']).strftime("%Y-%m-%d %H:%M:%S")
            
            # Append new decision
            decisions.append(decision_data)
            
            # Keep only last 1000 decisions to prevent huge files
            if len(decisions) > 1000:
                decisions = decisions[-1000:]
            
            # Save updated decisions
            self._save_json_file(self.ai_decisions_file, decisions)
            
            # Update daily metrics
            self._update_daily_metrics(decision_data)
            
            # Update confidence history
            self._update_confidence_history(decision_data)
            
            logger.info(f"📊 AI decision logged: {decision_data['token_name']} - {decision_data['signal_category']} ({decision_data['ai_confidence']:.1f}% confidence)")
            
        except Exception as e:
            logger.error(f"❌ Failed to log AI decision: {e}")
    
    def _update_daily_metrics(self, decision_data: Dict[str, Any]):
        """Update daily aggregated metrics"""
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            
            # Load existing daily metrics
            daily_metrics = self._load_json_file(self.daily_metrics_file, {})
            
            if today not in daily_metrics:
                daily_metrics[today] = {
                    'date': today,
                    'total_decisions': 0,
                    'high_confidence_bullish': 0,
                    'learning_signals': 0,
                    'avg_ai_confidence': 0,
                    'avg_conviction_score': 0,
                    'confidence_sum': 0,
                    'conviction_sum': 0,
                    'tokens_processed': []
                }
            
            day_data = daily_metrics[today]
            day_data['total_decisions'] += 1
            day_data['tokens_processed'].append(decision_data['token_name'])
            
            if decision_data['signal_category'] == 'HIGH_CONFIDENCE_BULLISH':
                day_data['high_confidence_bullish'] += 1
            else:
                day_data['learning_signals'] += 1
            
            # Update averages
            day_data['confidence_sum'] += decision_data.get('ai_confidence', 0)
            day_data['conviction_sum'] += decision_data.get('conviction_score', 0)
            day_data['avg_ai_confidence'] = day_data['confidence_sum'] / day_data['total_decisions']
            day_data['avg_conviction_score'] = day_data['conviction_sum'] / day_data['total_decisions']
            
            # Calculate ratios
            day_data['bullish_ratio'] = day_data['high_confidence_bullish'] / day_data['total_decisions']
            day_data['learning_ratio'] = day_data['learning_signals'] / day_data['total_decisions']
            
            # Keep only last 30 days
            cutoff_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d") if 'timedelta' in locals() else None
            if cutoff_date:
                daily_metrics = {k: v for k, v in daily_metrics.items() if k >= cutoff_date}
            
            self._save_json_file(self.daily_metrics_file, daily_metrics)
            
        except Exception as e:
            logger.error(f"❌ Failed to update daily metrics: {e}")
    
    def _update_confidence_history(self, decision_data: Dict[str, Any]):
        """Update confidence score history for trend analysis"""
        try:
            # Load existing confidence history
            confidence_history = self._load_json_file(self.confidence_history_file, [])
            
            confidence_entry = {
                'timestamp': decision_data['timestamp'],
                'datetime': decision_data['datetime'],
                'token_name': decision_data['token_name'],
                'ai_confidence': decision_data.get('ai_confidence', 0),
                'confidence_analyzer_score': decision_data.get('confidence_analyzer_score', 0),
                'learning_ai_score': decision_data.get('learning_ai_score', 0),
                'signal_category': decision_data['signal_category'],
                'historical_sample_size': decision_data.get('historical_sample_size', 0),
                'pattern_score': decision_data.get('pattern_score', 0)
            }
            
            confidence_history.append(confidence_entry)
            
            # Keep only last 500 entries
            if len(confidence_history) > 500:
                confidence_history = confidence_history[-500:]
            
            self._save_json_file(self.confidence_history_file, confidence_history)
            
        except Exception as e:
            logger.error(f"❌ Failed to update confidence history: {e}")
    
    def _load_json_file(self, file_path: Path, default: Any) -> Any:
        """Safely load JSON file with default fallback"""
        try:
            if file_path.exists():
                with open(file_path, 'r') as f:
                    return json.load(f)
            return default
        except Exception as e:
            logger.warning(f"⚠️ Failed to load {file_path}: {e}")
            return default
    
    def _save_json_file(self, file_path: Path, data: Any):
        """Safely save JSON file"""
        try:
            with open(file_path, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"❌ Failed to save {file_path}: {e}")
    
    def get_stats_summary(self) -> Dict[str, Any]:
        """Get current pipeline statistics summary"""
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            daily_metrics = self._load_json_file(self.daily_metrics_file, {})
            
            if today in daily_metrics:
                today_stats = daily_metrics[today]
                return {
                    'today_decisions': today_stats.get('total_decisions', 0),
                    'bullish_signals': today_stats.get('high_confidence_bullish', 0),
                    'learning_signals': today_stats.get('learning_signals', 0),
                    'avg_confidence': today_stats.get('avg_ai_confidence', 0),
                    'avg_conviction': today_stats.get('avg_conviction_score', 0),
                    'bullish_ratio': today_stats.get('bullish_ratio', 0),
                    'learning_ratio': today_stats.get('learning_ratio', 0)
                }
            else:
                return {
                    'today_decisions': 0,
                    'bullish_signals': 0,
                    'learning_signals': 0,
                    'avg_confidence': 0,
                    'avg_conviction': 0,
                    'bullish_ratio': 0,
                    'learning_ratio': 0
                }
        except Exception as e:
            logger.error(f"❌ Failed to get stats summary: {e}")
            return {}

# Fix import issue
try:
    from datetime import timedelta
except ImportError:
    pass

# Global instance
pipeline_metrics_logger = PipelineMetricsLogger()

def log_ai_decision(decision_data: Dict[str, Any]):
    """Convenience function for logging AI decisions"""
    pipeline_metrics_logger.log_ai_decision(decision_data)
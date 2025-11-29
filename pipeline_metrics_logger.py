#!/usr/bin/env python3
"""
Pipeline Metrics Logger

Logs AI confidence scores, signal categories, and decision metrics to data/pipeline_stats
for comprehensive tracking and analysis.

🔥 FIX (Nov 29, 2025): Now also writes to PostgreSQL processing_stats table for AI learning
"""

import json
import time
import logging
import threading
import queue
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

class PipelineMetricsLogger:
    """
    Comprehensive logging of AI decisions and pipeline metrics
    
    🔥 FIX (Nov 29, 2025): Now writes to BOTH JSON files AND PostgreSQL database
    """
    
    def __init__(self):
        self.stats_dir = Path("data/pipeline_stats")
        self.stats_dir.mkdir(exist_ok=True)
        
        self.ai_decisions_file = self.stats_dir / "ai_decisions.json"
        self.daily_metrics_file = self.stats_dir / "daily_metrics.json"
        self.confidence_history_file = self.stats_dir / "confidence_history.json"
        
        # 🔥 FIX: Initialize database worker for processing_stats table
        self._queue_lock = threading.Lock()
        self._db_write_queue: Optional[queue.Queue] = queue.Queue(maxsize=100)
        self._db_worker_running = True
        self._db_engine = None
        self._init_db_worker()
        
        logger.info("📊 Pipeline Metrics Logger initialized (JSON + PostgreSQL)")
    
    def _init_db_worker(self):
        """Initialize dedicated database worker thread"""
        from sqlalchemy import create_engine
        
        database_url = os.environ.get('DATABASE_URL')
        if database_url:
            try:
                self._db_engine = create_engine(
                    database_url,
                    pool_pre_ping=True,
                    pool_recycle=300,
                    pool_size=2,
                    max_overflow=1
                )
                self._db_worker_thread = threading.Thread(target=self._db_worker_loop, daemon=True)
                self._db_worker_thread.start()
                logger.info("💾 Pipeline Metrics Logger: Database worker started")
            except Exception as e:
                logger.error(f"❌ Failed to initialize DB worker: {e}")
        else:
            logger.warning("⚠️ DATABASE_URL not set, pipeline stats DB writes disabled")
    
    def _db_worker_loop(self):
        """Long-lived worker that processes database writes sequentially"""
        while self._db_worker_running:
            try:
                daily_data = self._db_write_queue.get(timeout=1.0)
                try:
                    self._do_single_db_write(daily_data)
                except Exception as write_error:
                    logger.error(f"❌ DB worker error: {write_error}")
                finally:
                    self._db_write_queue.task_done()
            except queue.Empty:
                continue
            except Exception as e:
                logger.error(f"❌ DB worker loop error: {e}")
    
    def _do_single_db_write(self, daily_data: Dict[str, Any]):
        """Execute a single database write for daily processing stats"""
        from models import TokenProcessingStats
        from sqlalchemy.orm import sessionmaker
        from datetime import date
        import time as time_module
        
        if not self._db_engine:
            return
        
        max_retries = 3
        for attempt in range(max_retries):
            session = None
            try:
                Session = sessionmaker(bind=self._db_engine)
                session = Session()
                
                # Parse date from daily_data
                today_str = daily_data.get('date', datetime.now().strftime("%Y-%m-%d"))
                today_date = datetime.strptime(today_str, "%Y-%m-%d").date()
                
                # Check if record exists for today
                existing = session.query(TokenProcessingStats).filter_by(date=today_date).first()
                
                if existing:
                    # Update existing record
                    existing.total_tokens_processed = daily_data.get('total_decisions', 0)
                    existing.passed_filters = daily_data.get('high_confidence_bullish', 0)
                    existing.failed_filters = daily_data.get('learning_signals', 0)
                    existing.avg_ai_confidence = daily_data.get('avg_ai_confidence', 0)
                    existing.avg_conviction_score = daily_data.get('avg_conviction_score', 0)
                    existing.high_conviction_count = daily_data.get('high_confidence_bullish', 0)
                    existing.learning_signals_count = daily_data.get('learning_signals', 0)
                else:
                    # Create new record
                    new_record = TokenProcessingStats(
                        date=today_date,
                        total_tokens_processed=daily_data.get('total_decisions', 0),
                        passed_filters=daily_data.get('high_confidence_bullish', 0),
                        failed_filters=daily_data.get('learning_signals', 0),
                        avg_processing_time=0.0,
                        avg_ai_confidence=daily_data.get('avg_ai_confidence', 0),
                        avg_conviction_score=daily_data.get('avg_conviction_score', 0),
                        high_conviction_count=daily_data.get('high_confidence_bullish', 0),
                        learning_signals_count=daily_data.get('learning_signals', 0)
                    )
                    session.add(new_record)
                
                session.commit()
                logger.debug(f"💾 Processing stats saved to DB for {today_str}")
                return  # Success
                
            except Exception as e:
                logger.warning(f"⚠️ DB write attempt {attempt + 1}/{max_retries} failed: {e}")
                if session:
                    try:
                        session.rollback()
                    except:
                        pass
                if attempt < max_retries - 1:
                    time_module.sleep(0.5 * (2 ** attempt))
            finally:
                if session:
                    try:
                        session.close()
                    except:
                        pass
    
    def _enqueue_db_write(self, daily_data: Dict[str, Any]):
        """Enqueue daily data for database persistence"""
        if self._db_engine and self._db_write_queue:
            try:
                self._db_write_queue.put_nowait(daily_data.copy())
            except queue.Full:
                logger.warning("⚠️ Processing stats DB queue full")
    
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
            
            # 🔥 FIX (Nov 29, 2025): Also persist to PostgreSQL processing_stats table
            self._enqueue_db_write(day_data)
            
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
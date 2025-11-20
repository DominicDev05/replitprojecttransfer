import logging
import json
import os
from datetime import datetime, timedelta
from typing import Dict, Optional
from threading import Lock
from exit_performance_analyzer import ExitPerformanceAnalyzer

logger = logging.getLogger(__name__)


class AdaptiveThresholds:
    """
    Manages learned priors from exit performance analysis.
    Stores thresholds, ROI targets, and hold boosts that replace hard-coded values.
    
    Auto-refreshes daily to continuously learn from new exits.
    """
    
    _instance = None
    _lock = Lock()
    
    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        if hasattr(self, '_initialized'):
            return
        
        self._initialized = True
        self.priors = {}
        self.last_refresh = None
        self.refresh_interval_hours = 24
        self.cache_file = 'data/learned_priors.json'
        
        self._ensure_data_dir()
        self.load_or_analyze()
    
    def _ensure_data_dir(self):
        """Ensure data directory exists."""
        os.makedirs('data', exist_ok=True)
    
    def load_or_analyze(self):
        """
        Load priors from cache if recent, otherwise analyze from database.
        """
        cached = self._load_from_cache()
        
        if cached and self._is_cache_fresh(cached):
            self.priors = cached
            logger.info(f"📚 Loaded learned priors from cache (age: {self._get_cache_age_hours(cached):.1f}h)")
            return
        
        logger.info("🔄 Cache stale or missing - analyzing exit performance...")
        self.analyze_and_save()
    
    def analyze_and_save(self):
        """
        Run exit performance analysis and save learned priors.
        """
        try:
            from app import db
            
            analyzer = ExitPerformanceAnalyzer(db.session)
            self.priors = analyzer.analyze_all()
            self.last_refresh = datetime.utcnow()
            
            self._save_to_cache()
            logger.info("✅ Learned priors updated and saved")
            
        except Exception as e:
            logger.error(f"❌ Failed to analyze and save priors: {e}")
            self.priors = ExitPerformanceAnalyzer.get_default_priors()
    
    def should_refresh(self) -> bool:
        """Check if priors should be refreshed."""
        if not self.last_refresh:
            return True
        
        hours_since_refresh = (datetime.utcnow() - self.last_refresh).total_seconds() / 3600
        return hours_since_refresh >= self.refresh_interval_hours
    
    def refresh_if_needed(self):
        """Refresh priors if cache is stale."""
        if self.should_refresh():
            logger.info("🔄 Refreshing learned priors (daily update)...")
            self.analyze_and_save()
    
    def get_roi_targets(self) -> Dict:
        """Get learned ROI targets for TP levels."""
        return self.priors.get('roi_targets', ExitPerformanceAnalyzer.get_default_roi_targets())
    
    def get_hold_priors(self) -> Dict:
        """Get learned hold time protection boosts."""
        return self.priors.get('hold_priors', ExitPerformanceAnalyzer.get_default_hold_priors())
    
    def get_exit_threshold(self) -> float:
        """Get learned base exit threshold."""
        threshold_data = self.priors.get('exit_threshold', {'base_threshold': 0.55})
        return threshold_data.get('base_threshold', 0.55)
    
    def get_drawdown_config(self) -> Dict:
        """Get learned drawdown tolerance configuration."""
        return self.priors.get('drawdown_tolerance', {
            'use_as_signal': True,
            'block_threshold': None
        })
    
    def get_hold_boost_for_age(self, minutes_held: float) -> float:
        """
        Calculate adaptive hold boost based on position age.
        Replaces fixed 45-minute / +0.30 boost.
        
        Args:
            minutes_held: Minutes since position entry
            
        Returns:
            Hold boost value (0.0 to 0.5)
        """
        hold_priors = self.get_hold_priors()
        
        very_early_boost = hold_priors.get('very_early_boost', 0.30)
        early_boost = hold_priors.get('early_boost', 0.15)
        decay_minutes = hold_priors.get('decay_minutes', 30)
        
        if minutes_held < 10:
            decay_factor = 1.0 - (minutes_held / 10)
            return very_early_boost * decay_factor
        elif minutes_held < decay_minutes:
            decay_factor = 1.0 - ((minutes_held - 10) / (decay_minutes - 10))
            return early_boost * decay_factor
        else:
            return 0.0
    
    def get_tp_signal_type_for_roi(self, roi_pct: float) -> Optional[str]:
        """
        Determine TP signal type based on learned ROI targets.
        Returns None if ROI doesn't match any TP level.
        
        Args:
            roi_pct: Current ROI percentage
            
        Returns:
            'TP_1', 'TP_2', 'TP_3', 'TP_4', or None
        """
        roi_targets = self.get_roi_targets()
        
        tp1 = roi_targets.get('tp1_roi', 80.0)
        tp2 = roi_targets.get('tp2_roi', 50.0)
        tp3 = roi_targets.get('tp3_roi', 25.0)
        tp4 = roi_targets.get('tp4_roi', 15.0)
        
        if roi_pct >= tp1:
            return 'TP_1'
        elif roi_pct >= tp2:
            return 'TP_2'
        elif roi_pct >= tp3:
            return 'TP_3'
        elif roi_pct >= tp4:
            return 'TP_4'
        else:
            return None
    
    def should_use_drawdown_as_signal(self) -> bool:
        """Check if drawdown should be AI signal vs hard block."""
        config = self.get_drawdown_config()
        return config.get('use_as_signal', True)
    
    def get_all_priors(self) -> Dict:
        """Get all learned priors for logging/debugging."""
        return self.priors
    
    def _save_to_cache(self):
        """Save priors to JSON cache file."""
        try:
            cache_data = {
                'priors': self.priors,
                'last_refresh': self.last_refresh.isoformat() if self.last_refresh else None,
            }
            
            with open(self.cache_file, 'w') as f:
                json.dump(cache_data, f, indent=2)
                
            logger.debug(f"💾 Saved priors to {self.cache_file}")
            
        except Exception as e:
            logger.error(f"❌ Failed to save priors cache: {e}")
    
    def _load_from_cache(self) -> Optional[Dict]:
        """Load priors from JSON cache file."""
        try:
            if not os.path.exists(self.cache_file):
                return None
            
            with open(self.cache_file, 'r') as f:
                cache_data = json.load(f)
            
            if 'last_refresh' in cache_data and cache_data['last_refresh']:
                self.last_refresh = datetime.fromisoformat(cache_data['last_refresh'])
            
            return cache_data.get('priors')
            
        except Exception as e:
            logger.error(f"❌ Failed to load priors cache: {e}")
            return None
    
    def _is_cache_fresh(self, cached_priors: Dict) -> bool:
        """Check if cached priors are still fresh."""
        if not self.last_refresh:
            return False
        
        hours_old = (datetime.utcnow() - self.last_refresh).total_seconds() / 3600
        return hours_old < self.refresh_interval_hours
    
    def _get_cache_age_hours(self, cached_priors: Dict) -> float:
        """Get age of cached priors in hours."""
        if not self.last_refresh:
            return 999.0
        
        return (datetime.utcnow() - self.last_refresh).total_seconds() / 3600
    
    def force_refresh(self):
        """Force immediate refresh of learned priors."""
        logger.info("🔄 Forcing immediate refresh of learned priors...")
        self.analyze_and_save()
    
    def log_summary(self):
        """Log summary of current learned priors."""
        roi_targets = self.get_roi_targets()
        hold_priors = self.get_hold_priors()
        threshold = self.get_exit_threshold()
        
        logger.info("="*60)
        logger.info("🧠 LEARNED PRIORS SUMMARY")
        logger.info("="*60)
        logger.info(f"📊 ROI Targets:")
        logger.info(f"   TP1: {roi_targets.get('tp1_roi', 0):.1f}% ROI")
        logger.info(f"   TP2: {roi_targets.get('tp2_roi', 0):.1f}% ROI")
        logger.info(f"   TP3: {roi_targets.get('tp3_roi', 0):.1f}% ROI")
        logger.info(f"   TP4: {roi_targets.get('tp4_roi', 0):.1f}% ROI")
        logger.info(f"⏱️ Hold Protection:")
        logger.info(f"   Very early (<10min): +{hold_priors.get('very_early_boost', 0):.2f} boost")
        logger.info(f"   Early (<{hold_priors.get('decay_minutes', 30)}min): +{hold_priors.get('early_boost', 0):.2f} boost")
        logger.info(f"🎯 Exit Threshold: {threshold:.2f}")
        logger.info(f"📈 Total Exits Analyzed: {self.priors.get('total_exits_analyzed', 0)}")
        logger.info(f"🕐 Last Refresh: {self.last_refresh.strftime('%Y-%m-%d %H:%M UTC') if self.last_refresh else 'Never'}")
        logger.info("="*60)


adaptive_thresholds = AdaptiveThresholds()

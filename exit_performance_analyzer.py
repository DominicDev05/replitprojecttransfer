import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import statistics

logger = logging.getLogger(__name__)


class ExitPerformanceAnalyzer:
    """
    Analyzes historical exit performance from exit_signals table
    to learn optimal ROI targets, hold times, and exit thresholds.
    
    Replaces hard-coded thresholds with data-driven learned priors.
    """
    
    def __init__(self, db_session):
        self.db = db_session
        self.learned_priors = {}
    
    def analyze_all(self) -> Dict:
        """
        Run all analysis and return learned priors.
        
        Returns:
            Dict with learned thresholds, ROI targets, hold priors, etc.
        """
        logger.info("🧠 Starting exit performance analysis...")
        
        try:
            priors = {
                'roi_targets': self.analyze_optimal_roi_targets(),
                'hold_priors': self.analyze_hold_time_performance(),
                'exit_threshold': self.analyze_exit_threshold_optimization(),
                'drawdown_tolerance': self.analyze_drawdown_outcomes(),
                'analysis_timestamp': datetime.utcnow().isoformat(),
                'total_exits_analyzed': self.get_total_exits(),
            }
            
            self.learned_priors = priors
            logger.info(f"✅ Analysis complete - Analyzed {priors['total_exits_analyzed']} exits")
            
            return priors
            
        except Exception as e:
            logger.error(f"❌ Exit performance analysis failed: {e}")
            return self.get_default_priors()
    
    def analyze_optimal_roi_targets(self) -> Dict:
        """
        Learn what ROI levels had best capture rates.
        Replaces fixed TP levels (80%, 50%, 25%).
        """
        query = """
        SELECT 
            exit_roi_pct,
            max_roi_pct,
            CASE 
                WHEN max_roi_pct > 0 THEN exit_roi_pct / max_roi_pct
                ELSE 0
            END as capture_rate
        FROM exit_signals
        WHERE exit_roi_pct IS NOT NULL 
        AND max_roi_pct IS NOT NULL
        AND max_roi_pct > 0
        ORDER BY exit_timestamp DESC
        LIMIT 368;
        """
        
        try:
            from app import db
            from sqlalchemy import text
            result = db.session.execute(text(query))
            exits = result.fetchall()
            
            if not exits:
                logger.warning("⚠️ No exit data found - using defaults")
                return self.get_default_roi_targets()
            
            # Group by ROI ranges and calculate metrics
            buckets = {
                'very_high': [],  # 100%+
                'high': [],       # 50-100%
                'medium': [],     # 25-50%
                'low': [],        # 10-25%
                'minimal': []     # <10%
            }
            
            for exit in exits:
                roi = exit[0]
                max_roi = exit[1]
                capture = exit[2]
                
                if roi >= 100:
                    buckets['very_high'].append((roi, max_roi, capture))
                elif roi >= 50:
                    buckets['high'].append((roi, max_roi, capture))
                elif roi >= 25:
                    buckets['medium'].append((roi, max_roi, capture))
                elif roi >= 10:
                    buckets['low'].append((roi, max_roi, capture))
                else:
                    buckets['minimal'].append((roi, max_roi, capture))
            
            # Calculate optimal targets based on data
            roi_targets = {
                'tp1_roi': self._find_optimal_tp_level(buckets, 'very_high', default=80.0),
                'tp2_roi': self._find_optimal_tp_level(buckets, 'high', default=50.0),
                'tp3_roi': self._find_optimal_tp_level(buckets, 'medium', default=25.0),
                'tp4_roi': self._find_optimal_tp_level(buckets, 'low', default=15.0),
                'avg_capture_rate': statistics.mean([e[2] for e in exits if e[2] > 0]) if exits else 0.7,
                'bucket_distribution': {k: len(v) for k, v in buckets.items()},
            }
            
            logger.info(f"📊 ROI Targets learned: TP1={roi_targets['tp1_roi']:.1f}%, "
                       f"TP2={roi_targets['tp2_roi']:.1f}%, "
                       f"TP3={roi_targets['tp3_roi']:.1f}%, "
                       f"Avg capture={roi_targets['avg_capture_rate']:.2f}")
            
            return roi_targets
            
        except Exception as e:
            logger.error(f"❌ ROI analysis failed: {e}")
            return self.get_default_roi_targets()
    
    def analyze_hold_time_performance(self) -> Dict:
        """
        Learn if early exits (<15min) performed badly.
        Replaces fixed 45-minute hold boost.
        """
        query = """
        SELECT 
            hours_held,
            exit_roi_pct,
            max_roi_pct,
            (max_roi_pct - exit_roi_pct) as missed_roi
        FROM exit_signals
        WHERE hours_held IS NOT NULL
        AND exit_roi_pct IS NOT NULL
        ORDER BY exit_timestamp DESC
        LIMIT 368;
        """
        
        try:
            from app import db
            from sqlalchemy import text
            result = db.session.execute(text(query))
            exits = result.fetchall()
            
            if not exits:
                return self.get_default_hold_priors()
            
            # Group by time buckets
            buckets = {
                'very_early': [],   # <10 min
                'early': [],        # 10-30 min
                'medium': [],       # 30-60 min
                'long': []          # 60+ min
            }
            
            for exit in exits:
                hours = exit[0]
                roi = exit[1]
                max_roi = exit[2]
                missed = exit[3] if exit[3] is not None else 0
                
                minutes = hours * 60
                
                if minutes < 10:
                    buckets['very_early'].append((minutes, roi, max_roi, missed))
                elif minutes < 30:
                    buckets['early'].append((minutes, roi, max_roi, missed))
                elif minutes < 60:
                    buckets['medium'].append((minutes, roi, max_roi, missed))
                else:
                    buckets['long'].append((minutes, roi, max_roi, missed))
            
            # Calculate performance by bucket
            hold_priors = {}
            for bucket_name, exits_list in buckets.items():
                if exits_list:
                    avg_roi = statistics.mean([e[1] for e in exits_list])
                    avg_missed = statistics.mean([e[3] for e in exits_list])
                    count = len(exits_list)
                    
                    hold_priors[bucket_name] = {
                        'avg_roi': avg_roi,
                        'avg_missed_roi': avg_missed,
                        'count': count,
                        'mistake_rate': sum(1 for e in exits_list if e[1] < 0) / count if count > 0 else 0
                    }
            
            # Determine adaptive hold boost based on data
            very_early_mistakes = hold_priors.get('very_early', {}).get('mistake_rate', 0.5)
            early_mistakes = hold_priors.get('early', {}).get('mistake_rate', 0.3)
            
            adaptive_boost = {
                'very_early_boost': min(0.5, very_early_mistakes * 0.8),  # Higher boost if many mistakes
                'early_boost': min(0.3, early_mistakes * 0.6),
                'decay_minutes': 30 if very_early_mistakes > 0.4 else 20,  # Longer decay if risky
                'very_early_performance': hold_priors.get('very_early', {}),
                'early_performance': hold_priors.get('early', {}),
            }
            
            logger.info(f"⏱️ Hold time analysis: Very early boost={adaptive_boost['very_early_boost']:.2f}, "
                       f"Early boost={adaptive_boost['early_boost']:.2f}, "
                       f"Decay={adaptive_boost['decay_minutes']}min")
            
            return adaptive_boost
            
        except Exception as e:
            logger.error(f"❌ Hold time analysis failed: {e}")
            return self.get_default_hold_priors()
    
    def analyze_exit_threshold_optimization(self) -> Dict:
        """
        Learn optimal exit confidence threshold based on outcomes.
        Replaces fixed 0.55 base threshold.
        """
        query = """
        SELECT 
            exit_roi_pct,
            max_roi_pct,
            hours_held
        FROM exit_signals
        WHERE exit_roi_pct IS NOT NULL
        ORDER BY exit_timestamp DESC
        LIMIT 368;
        """
        
        try:
            from app import db
            from sqlalchemy import text
            result = db.session.execute(text(query))
            exits = result.fetchall()
            
            if not exits:
                return {'base_threshold': 0.55, 'confidence': 'low'}
            
            # Calculate optimal threshold based on outcomes
            profitable_exits = [e for e in exits if e[0] > 20]  # >20% ROI
            total_exits = len(exits)
            
            if total_exits == 0:
                return {'base_threshold': 0.55, 'confidence': 'low'}
            
            profit_rate = len(profitable_exits) / total_exits
            avg_roi = statistics.mean([e[0] for e in exits])
            
            # Adjust threshold based on performance
            if profit_rate > 0.7 and avg_roi > 30:
                # System is too conservative, lower threshold (exit more often)
                learned_threshold = 0.50
            elif profit_rate < 0.4 or avg_roi < 10:
                # System is too aggressive, raise threshold (hold more)
                learned_threshold = 0.60
            else:
                # Balanced performance
                learned_threshold = 0.55
            
            threshold_data = {
                'base_threshold': learned_threshold,
                'profit_rate': profit_rate,
                'avg_roi': avg_roi,
                'total_exits': total_exits,
                'confidence': 'high' if total_exits > 100 else 'medium' if total_exits > 30 else 'low'
            }
            
            logger.info(f"🎯 Exit threshold learned: {learned_threshold:.2f} "
                       f"(profit_rate={profit_rate:.2f}, avg_roi={avg_roi:.1f}%)")
            
            return threshold_data
            
        except Exception as e:
            logger.error(f"❌ Threshold optimization failed: {e}")
            return {'base_threshold': 0.55, 'confidence': 'low'}
    
    def analyze_drawdown_outcomes(self) -> Dict:
        """
        Learn if drawdown protection helped or hurt performance.
        Informs whether to keep drawdown as AI signal vs hard block.
        """
        query = """
        SELECT 
            ai_exit_reasoning,
            exit_roi_pct,
            max_roi_pct,
            hours_held
        FROM exit_signals
        WHERE ai_exit_reasoning IS NOT NULL
        ORDER BY exit_timestamp DESC
        LIMIT 368;
        """
        
        try:
            from app import db
            from sqlalchemy import text
            result = db.session.execute(text(query))
            exits = result.fetchall()
            
            if not exits:
                return {'use_as_signal': True, 'block_threshold': None}
            
            # Find exits that were due to drawdown
            drawdown_exits = [e for e in exits if 'drawdown' in e[0].lower() or 'dump' in e[0].lower()]
            
            if not drawdown_exits:
                return {'use_as_signal': True, 'block_threshold': None}
            
            avg_drawdown_roi = statistics.mean([e[1] for e in drawdown_exits])
            
            # If drawdown exits were profitable, it's working well
            # If they were losses, we need AI to be smarter
            drawdown_analysis = {
                'use_as_signal': True,  # Always use as signal, not hard block
                'block_threshold': None,  # No hard blocking
                'avg_drawdown_exit_roi': avg_drawdown_roi,
                'drawdown_exit_count': len(drawdown_exits),
                'recommendation': 'Use drawdown as AI input signal, not hard gate'
            }
            
            logger.info(f"📉 Drawdown analysis: {len(drawdown_exits)} drawdown exits, "
                       f"avg ROI={avg_drawdown_roi:.1f}%")
            
            return drawdown_analysis
            
        except Exception as e:
            logger.error(f"❌ Drawdown analysis failed: {e}")
            return {'use_as_signal': True, 'block_threshold': None}
    
    def get_total_exits(self) -> int:
        """Get total number of exits in database."""
        try:
            from app import db
            from sqlalchemy import text
            result = db.session.execute(text("SELECT COUNT(*) FROM exit_signals"))
            count = result.fetchone()[0]
            return count
        except Exception as e:
            logger.error(f"❌ Failed to count exits: {e}")
            return 0
    
    def _find_optimal_tp_level(self, buckets: Dict, bucket_name: str, default: float) -> float:
        """
        Find optimal TP level for a bucket based on capture rates.
        
        🔧 Jan 23, 2026: HARD CAPS ADDED (Expert recommendation)
        The adaptive learner was learning insane values like TP1=149.6% from outlier winners.
        This caused the system to ignore +60%, +100%, +160% gains as "not enough".
        
        Now the learner can only move INSIDE fixed bands:
        - TP1: [25%, 60%]   - First profit MUST happen in this range
        - TP2: [40%, 100%]  - Second profit range
        - TP3: [15%, 50%]   - Third profit range
        - TP4: [10%, 25%]   - Final range
        """
        exits = buckets.get(bucket_name, [])
        
        if not exits or len(exits) < 5:
            return default
        
        # Calculate median ROI in this bucket (more robust than mean)
        rois = [e[0] for e in exits]
        optimal_roi = statistics.median(rois)
        
        # 🔧 Jan 23, 2026: HARD CAPS per bucket (Expert recommendation)
        # Learner can only move INSIDE these bands, never outside
        tp_caps = {
            'very_high': (25.0, 60.0),   # TP1: Must be in 25-60% range
            'high': (40.0, 100.0),        # TP2: Must be in 40-100% range  
            'medium': (15.0, 50.0),       # TP3: Must be in 15-50% range
            'low': (10.0, 25.0),          # TP4: Must be in 10-25% range
            'minimal': (5.0, 15.0),       # Minimal profits
        }
        
        min_cap, max_cap = tp_caps.get(bucket_name, (5.0, 200.0))
        
        # Clamp optimal_roi to the allowed band
        capped_roi = max(min_cap, min(max_cap, optimal_roi))
        
        if abs(capped_roi - optimal_roi) > 1.0:
            logger.info(f"📊 TP cap applied for {bucket_name}: learned {optimal_roi:.1f}% → capped to {capped_roi:.1f}% (band: {min_cap}-{max_cap}%)")
        
        return capped_roi
    
    @staticmethod
    def get_default_priors() -> Dict:
        """Return default priors when no data available."""
        return {
            'roi_targets': ExitPerformanceAnalyzer.get_default_roi_targets(),
            'hold_priors': ExitPerformanceAnalyzer.get_default_hold_priors(),
            'exit_threshold': {'base_threshold': 0.55, 'confidence': 'low'},
            'drawdown_tolerance': {'use_as_signal': True, 'block_threshold': None},
            'analysis_timestamp': datetime.utcnow().isoformat(),
            'total_exits_analyzed': 0,
        }
    
    @staticmethod
    def get_default_roi_targets() -> Dict:
        """
        Default ROI targets when no data.
        
        🔧 Jan 23, 2026: SENSIBLE DEFAULTS (Expert recommendation)
        Changed from 80/50/25/15 to 40/60/25/15 to match actual memecoin behavior.
        TP1 MUST fire early to lock in profits - waiting for 80% is crazy.
        """
        return {
            'tp1_roi': 40.0,   # 🔧 Changed from 80% - first profit at 40%
            'tp2_roi': 60.0,   # TP2 at 60%
            'tp3_roi': 25.0,   # TP3 unchanged
            'tp4_roi': 15.0,   # TP4 unchanged
            'avg_capture_rate': 0.7,
            'bucket_distribution': {},
        }
    
    @staticmethod
    def get_default_hold_priors() -> Dict:
        """Default hold priors when no data."""
        return {
            'very_early_boost': 0.30,
            'early_boost': 0.15,
            'decay_minutes': 30,
            'very_early_performance': {},
            'early_performance': {},
        }

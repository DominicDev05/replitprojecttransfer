#!/usr/bin/env python3
"""
Comprehensive Learning Scheduler

Orchestrates the complete AI learning system by running all components
on a scheduled basis for continuous improvement.
"""

import os
import json
import logging
import time
import schedule
from datetime import datetime, timedelta
from typing import Dict, Any
import threading

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("comprehensive_learning_scheduler")

class ComprehensiveLearningScheduler:
    """Scheduler for comprehensive AI learning system"""
    
    def __init__(self):
        self.learning_dir = "ai_learning"
        self.is_running = False
        self.scheduler_thread = None
        
        # Ensure learning directory exists
        os.makedirs(self.learning_dir, exist_ok=True)
        
        logger.info("📅 Comprehensive Learning Scheduler initialized")
    
    def run_rejection_analysis(self):
        """Run comprehensive rejection analysis"""
        try:
            logger.info("🔍 Starting scheduled rejection analysis...")
            
            from comprehensive_rejection_tracker import run_comprehensive_analysis
            analysis_results = run_comprehensive_analysis()
            
            if analysis_results:
                logger.info(f"✅ Rejection analysis complete: {analysis_results.get('analyzed_count', 0)} tokens analyzed")
            else:
                logger.warning("⚠️ No rejection analysis results")
            
        except Exception as e:
            logger.error(f"Error in scheduled rejection analysis: {e}")
    
    def run_enhanced_learning_cycle(self):
        """Run enhanced AI learning cycle"""
        try:
            logger.info("🧠 Starting scheduled enhanced learning cycle...")
            
            from enhanced_ai_learning_system import run_enhanced_learning
            learning_results = run_enhanced_learning()
            
            if learning_results:
                logger.info("✅ Enhanced learning cycle complete")
            else:
                logger.warning("⚠️ No enhanced learning results")
            
        except Exception as e:
            logger.error(f"Error in enhanced learning cycle: {e}")
    
    def run_dynamic_adjustments(self):
        """Run dynamic filter adjustments"""
        try:
            logger.info("🔧 Starting scheduled dynamic adjustments...")
            
            from dynamic_filter_adjustment import run_dynamic_adjustments
            adjustment_results = run_dynamic_adjustments()
            
            if adjustment_results and adjustment_results.get("adjustments_applied"):
                logger.info(f"✅ Dynamic adjustments applied: {len(adjustment_results['adjustments_applied'])} changes")
            else:
                logger.info("✅ Dynamic adjustments complete - no changes needed")
            
        except Exception as e:
            logger.error(f"Error in dynamic adjustments: {e}")
    
    def run_comprehensive_learning_cycle(self):
        """Run complete comprehensive learning cycle"""
        logger.info("🚀 STARTING COMPREHENSIVE LEARNING CYCLE")
        start_time = datetime.now()
        
        try:
            # Step 1: Analyze all rejection outcomes
            self.run_rejection_analysis()
            
            # Step 2: Update AI learning from all data
            self.run_enhanced_learning_cycle()
            
            # Step 3: Apply dynamic filter adjustments
            self.run_dynamic_adjustments()
            
            # Step 4: Generate summary report
            self.generate_learning_summary()
            
            duration = (datetime.now() - start_time).total_seconds()
            logger.info(f"🎉 COMPREHENSIVE LEARNING CYCLE COMPLETE ({duration:.1f}s)")
            
        except Exception as e:
            logger.error(f"Error in comprehensive learning cycle: {e}")
    
    def generate_learning_summary(self):
        """Generate comprehensive learning summary"""
        try:
            summary = {
                "timestamp": datetime.now().isoformat(),
                "cycle_type": "comprehensive_learning",
                "components_run": [
                    "rejection_analysis",
                    "enhanced_learning", 
                    "dynamic_adjustments"
                ],
                "status": "completed"
            }
            
            # Try to load latest results from each component
            try:
                # Rejection analysis results
                analysis_file = os.path.join(self.learning_dir, "latest_comprehensive_analysis.json")
                if os.path.exists(analysis_file):
                    with open(analysis_file, 'r') as f:
                        analysis_data = json.load(f)
                        summary["rejection_analysis"] = {
                            "total_analyzed": analysis_data.get("analyzed_count", 0),
                            "decision_accuracy": analysis_data.get("performance_summary", {}).get("decision_accuracy_percentage", 0),
                            "opportunities_missed": analysis_data.get("performance_summary", {}).get("incorrect_rejections", 0)
                        }
            except Exception as e:
                logger.warning(f"Could not load rejection analysis summary: {e}")
            
            try:
                # Dynamic adjustment results
                adjustment_file = os.path.join(self.learning_dir, "latest_adjustment_summary.json")
                if os.path.exists(adjustment_file):
                    with open(adjustment_file, 'r') as f:
                        adjustment_data = json.load(f)
                        summary["dynamic_adjustments"] = {
                            "adjustments_applied": len(adjustment_data.get("adjustments_applied", {})),
                            "current_settings": adjustment_data.get("current_filter_values", {})
                        }
            except Exception as e:
                logger.warning(f"Could not load adjustment summary: {e}")
            
            # Save learning summary
            summary_file = os.path.join(self.learning_dir, "latest_learning_cycle_summary.json")
            with open(summary_file, 'w') as f:
                json.dump(summary, f, indent=2)
            
            # Also save to dated file
            date_str = datetime.now().strftime("%Y%m%d_%H%M%S")
            dated_file = os.path.join(self.learning_dir, f"learning_cycle_{date_str}.json")
            with open(dated_file, 'w') as f:
                json.dump(summary, f, indent=2)
            
            logger.info("📊 Learning cycle summary saved")
            
        except Exception as e:
            logger.error(f"Error generating learning summary: {e}")
    
    def run_defer_accuracy_report(self):
        """Send daily defer audit accuracy report to Telegram (8am Berlin)."""
        try:
            import asyncio
            from defer_audit_system import defer_audit_logger
            asyncio.run(defer_audit_logger.send_defer_accuracy_report())
            logger.info("✅ Defer accuracy daily report sent")
        except Exception as e:
            logger.error(f"Error in defer accuracy report: {e}")

    def run_trade_accuracy_report(self):
        """Send daily trade audit accuracy report to Telegram (8am Berlin)."""
        try:
            import asyncio
            from defer_audit_system import defer_audit_logger
            asyncio.run(defer_audit_logger.send_trade_accuracy_report())
            logger.info("✅ Trade accuracy daily report sent")
        except Exception as e:
            logger.error(f"Error in trade accuracy report: {e}")

    def setup_schedule(self):
        """Setup the learning schedule"""
        
        # Comprehensive learning cycle every 6 hours
        schedule.every(6).hours.do(self.run_comprehensive_learning_cycle)
        
        # Quick rejection analysis every 2 hours
        schedule.every(2).hours.do(self.run_rejection_analysis)
        
        # Dynamic adjustments daily at 3 AM
        schedule.every().day.at("03:00").do(self.run_dynamic_adjustments)

        # Defer audit accuracy report daily at 8 AM (Berlin local time on scheduler host)
        schedule.every().day.at("08:00").do(self.run_defer_accuracy_report)

        # Trade audit accuracy report daily at 8 AM (same window as defer report)
        schedule.every().day.at("08:01").do(self.run_trade_accuracy_report)
        
        logger.info("📅 Learning schedule configured:")
        logger.info("   • Comprehensive cycle: Every 6 hours")
        logger.info("   • Rejection analysis: Every 2 hours")  
        logger.info("   • Dynamic adjustments: Daily at 3 AM")
        logger.info("   • Defer accuracy report: Daily at 8:00 AM")
        logger.info("   • Trade accuracy report: Daily at 8:01 AM")
    
    def run_scheduler_loop(self):
        """Run the scheduler loop in a separate thread"""
        logger.info("🔄 Starting scheduler loop...")
        
        while self.is_running:
            try:
                schedule.run_pending()
                time.sleep(60)  # Check every minute
            except Exception as e:
                logger.error(f"Error in scheduler loop: {e}")
                time.sleep(60)
    
    def start_scheduler(self):
        """Start the learning scheduler"""
        if self.is_running:
            logger.warning("Scheduler is already running")
            return
        
        logger.info("🚀 Starting Comprehensive Learning Scheduler...")
        
        # Setup the schedule
        self.setup_schedule()
        
        # Start scheduler in background thread
        self.is_running = True
        self.scheduler_thread = threading.Thread(target=self.run_scheduler_loop, daemon=True)
        self.scheduler_thread.start()
        
        # Run initial comprehensive cycle
        logger.info("🔥 Running initial comprehensive learning cycle...")
        self.run_comprehensive_learning_cycle()
        
        logger.info("✅ Comprehensive Learning Scheduler started successfully")
    
    def stop_scheduler(self):
        """Stop the learning scheduler"""
        logger.info("🛑 Stopping Comprehensive Learning Scheduler...")
        
        self.is_running = False
        if self.scheduler_thread:
            self.scheduler_thread.join(timeout=5)
        
        logger.info("✅ Comprehensive Learning Scheduler stopped")
    
    def get_scheduler_status(self) -> Dict[str, Any]:
        """Get current scheduler status"""
        return {
            "is_running": self.is_running,
            "scheduled_jobs": len(schedule.jobs),
            "next_run": str(schedule.next_run()) if schedule.jobs else "No jobs scheduled",
            "last_cycle": self.get_last_cycle_info()
        }
    
    def get_last_cycle_info(self) -> Dict[str, Any]:
        """Get information about the last learning cycle"""
        try:
            summary_file = os.path.join(self.learning_dir, "latest_learning_cycle_summary.json")
            if os.path.exists(summary_file):
                with open(summary_file, 'r') as f:
                    return json.load(f)
            return {"status": "No cycles run yet"}
        except Exception as e:
            return {"error": str(e)}

# Global scheduler instance
comprehensive_scheduler = ComprehensiveLearningScheduler()

def start_comprehensive_learning():
    """Start the comprehensive learning scheduler"""
    comprehensive_scheduler.start_scheduler()

def stop_comprehensive_learning():
    """Stop the comprehensive learning scheduler"""
    comprehensive_scheduler.stop_scheduler()

def get_learning_status():
    """Get comprehensive learning status"""
    return comprehensive_scheduler.get_scheduler_status()

def run_manual_learning_cycle():
    """Manually run a comprehensive learning cycle"""
    comprehensive_scheduler.run_comprehensive_learning_cycle()

if __name__ == "__main__":
    # Start scheduler if run directly
    start_comprehensive_learning()
    
    try:
        # Keep running
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        stop_comprehensive_learning()
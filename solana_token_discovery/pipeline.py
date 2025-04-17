"""
Pipeline Orchestrator Module

Orchestrates the end-to-end token discovery and signal generation pipeline.
"""

import time
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.models.schemas import PipelineMetrics, PipelineStage
from solana_token_discovery.database.mongodb.client import mongodb_client

# Import pipeline components
from solana_token_discovery.discovery.discovery import token_discovery
from solana_token_discovery.discovery.filtering import token_filtering
from solana_token_discovery.verification.security import security_verification
from solana_token_discovery.verification.social import social_verification
from solana_token_discovery.verification.final import final_verification
from solana_token_discovery.discovery.signals import signal_generator
from solana_token_discovery.tracking.tracker import token_tracker
from solana_token_discovery.notifications.telegram import telegram_notifier

logger = Logger("pipeline")

class PipelineOrchestrator:
    """
    Orchestrates the end-to-end token discovery and signal generation pipeline.
    Handles the execution of all pipeline stages in the correct order and
    manages the flow of tokens through the pipeline.
    """
    
    def __init__(self):
        """Initialize the pipeline orchestrator."""
        self.db = mongodb_client
        
        # Initialize last run times for each pipeline stage
        self.last_run_times = {
            PipelineStage.DISCOVERY: datetime.utcnow() - timedelta(minutes=10),
            PipelineStage.INITIAL_FILTERING: datetime.utcnow() - timedelta(minutes=5),
            PipelineStage.SECURITY_VERIFICATION: datetime.utcnow() - timedelta(minutes=3),
            PipelineStage.SOCIAL_VERIFICATION: datetime.utcnow() - timedelta(minutes=2),
            PipelineStage.FINAL_VERIFICATION: datetime.utcnow() - timedelta(minutes=1),
            PipelineStage.SIGNAL_GENERATION: datetime.utcnow() - timedelta(minutes=1),
            PipelineStage.TRACKING: datetime.utcnow() - timedelta(seconds=30),
        }
        
        # Set minimum intervals between pipeline stages
        self.min_intervals = {
            PipelineStage.DISCOVERY: timedelta(minutes=5),
            PipelineStage.INITIAL_FILTERING: timedelta(minutes=1),
            PipelineStage.SECURITY_VERIFICATION: timedelta(minutes=1),
            PipelineStage.SOCIAL_VERIFICATION: timedelta(minutes=1),
            PipelineStage.FINAL_VERIFICATION: timedelta(minutes=1),
            PipelineStage.SIGNAL_GENERATION: timedelta(seconds=30),
            PipelineStage.TRACKING: timedelta(seconds=15),
        }
        
        # Pipeline metrics
        self.metrics = {
            PipelineStage.DISCOVERY: {"tokens_processed": 0, "tokens_passed": 0},
            PipelineStage.INITIAL_FILTERING: {"tokens_processed": 0, "tokens_passed": 0, "tokens_rejected": 0},
            PipelineStage.SECURITY_VERIFICATION: {"tokens_processed": 0, "tokens_passed": 0, "tokens_rejected": 0},
            PipelineStage.SOCIAL_VERIFICATION: {"tokens_processed": 0, "tokens_passed": 0, "tokens_rejected": 0},
            PipelineStage.FINAL_VERIFICATION: {"tokens_processed": 0, "tokens_passed": 0, "tokens_rejected": 0},
            PipelineStage.SIGNAL_GENERATION: {"tokens_processed": 0, "signals_generated": 0},
            PipelineStage.TRACKING: {"tokens_processed": 0, "take_profits": 0, "sells": 0},
        }
        
        logger.info("Initialized pipeline orchestrator")
    
    async def run_pipeline_iteration(self) -> Dict[str, Any]:
        """
        Run a single iteration of the complete pipeline.
        
        Returns:
            Dictionary with pipeline metrics
        """
        logger.info("Starting pipeline iteration")
        iteration_start_time = datetime.utcnow()
        
        # Reset metrics for this iteration
        for stage in self.metrics:
            for key in self.metrics[stage]:
                self.metrics[stage][key] = 0
        
        # Run each pipeline stage if it's time
        results = {}
        
        # 1. Discovery
        if self._should_run_stage(PipelineStage.DISCOVERY):
            start_time = time.time()
            discovered_tokens = await self._run_discovery()
            elapsed = time.time() - start_time
            
            self.metrics[PipelineStage.DISCOVERY]["tokens_processed"] = len(discovered_tokens)
            self.metrics[PipelineStage.DISCOVERY]["tokens_passed"] = len(discovered_tokens)
            
            results["discovery"] = {
                "discovered_tokens": len(discovered_tokens),
                "elapsed_seconds": elapsed
            }
            
            self.last_run_times[PipelineStage.DISCOVERY] = datetime.utcnow()
        
        # 2. Initial Filtering
        if self._should_run_stage(PipelineStage.INITIAL_FILTERING):
            start_time = time.time()
            accepted, rejected = await self._run_initial_filtering()
            elapsed = time.time() - start_time
            
            self.metrics[PipelineStage.INITIAL_FILTERING]["tokens_processed"] = len(accepted) + len(rejected)
            self.metrics[PipelineStage.INITIAL_FILTERING]["tokens_passed"] = len(accepted)
            self.metrics[PipelineStage.INITIAL_FILTERING]["tokens_rejected"] = len(rejected)
            
            results["initial_filtering"] = {
                "accepted_tokens": len(accepted),
                "rejected_tokens": len(rejected),
                "elapsed_seconds": elapsed
            }
            
            self.last_run_times[PipelineStage.INITIAL_FILTERING] = datetime.utcnow()
        
        # 3. Security Verification
        if self._should_run_stage(PipelineStage.SECURITY_VERIFICATION):
            start_time = time.time()
            accepted, rejected = await self._run_security_verification()
            elapsed = time.time() - start_time
            
            self.metrics[PipelineStage.SECURITY_VERIFICATION]["tokens_processed"] = len(accepted) + len(rejected)
            self.metrics[PipelineStage.SECURITY_VERIFICATION]["tokens_passed"] = len(accepted)
            self.metrics[PipelineStage.SECURITY_VERIFICATION]["tokens_rejected"] = len(rejected)
            
            results["security_verification"] = {
                "accepted_tokens": len(accepted),
                "rejected_tokens": len(rejected),
                "elapsed_seconds": elapsed
            }
            
            self.last_run_times[PipelineStage.SECURITY_VERIFICATION] = datetime.utcnow()
        
        # 4. Social Verification
        if self._should_run_stage(PipelineStage.SOCIAL_VERIFICATION):
            start_time = time.time()
            accepted, rejected = await self._run_social_verification()
            elapsed = time.time() - start_time
            
            self.metrics[PipelineStage.SOCIAL_VERIFICATION]["tokens_processed"] = len(accepted) + len(rejected)
            self.metrics[PipelineStage.SOCIAL_VERIFICATION]["tokens_passed"] = len(accepted)
            self.metrics[PipelineStage.SOCIAL_VERIFICATION]["tokens_rejected"] = len(rejected)
            
            results["social_verification"] = {
                "accepted_tokens": len(accepted),
                "rejected_tokens": len(rejected),
                "elapsed_seconds": elapsed
            }
            
            self.last_run_times[PipelineStage.SOCIAL_VERIFICATION] = datetime.utcnow()
        
        # 5. Final Verification
        if self._should_run_stage(PipelineStage.FINAL_VERIFICATION):
            start_time = time.time()
            accepted, rejected = await self._run_final_verification()
            elapsed = time.time() - start_time
            
            self.metrics[PipelineStage.FINAL_VERIFICATION]["tokens_processed"] = len(accepted) + len(rejected)
            self.metrics[PipelineStage.FINAL_VERIFICATION]["tokens_passed"] = len(accepted)
            self.metrics[PipelineStage.FINAL_VERIFICATION]["tokens_rejected"] = len(rejected)
            
            results["final_verification"] = {
                "accepted_tokens": len(accepted),
                "rejected_tokens": len(rejected),
                "elapsed_seconds": elapsed
            }
            
            self.last_run_times[PipelineStage.FINAL_VERIFICATION] = datetime.utcnow()
        
        # 6. Signal Generation
        if self._should_run_stage(PipelineStage.SIGNAL_GENERATION):
            start_time = time.time()
            signals = await self._run_signal_generation()
            elapsed = time.time() - start_time
            
            self.metrics[PipelineStage.SIGNAL_GENERATION]["tokens_processed"] = len(signals)
            self.metrics[PipelineStage.SIGNAL_GENERATION]["signals_generated"] = len(signals)
            
            results["signal_generation"] = {
                "signals_generated": len(signals),
                "elapsed_seconds": elapsed
            }
            
            self.last_run_times[PipelineStage.SIGNAL_GENERATION] = datetime.utcnow()
        
        # 7. Token Tracking
        if self._should_run_stage(PipelineStage.TRACKING):
            start_time = time.time()
            take_profits, sells = await self._run_token_tracking()
            elapsed = time.time() - start_time
            
            self.metrics[PipelineStage.TRACKING]["tokens_processed"] = len(take_profits) + len(sells)
            self.metrics[PipelineStage.TRACKING]["take_profits"] = len(take_profits)
            self.metrics[PipelineStage.TRACKING]["sells"] = len(sells)
            
            results["tracking"] = {
                "take_profit_signals": len(take_profits),
                "sell_signals": len(sells),
                "elapsed_seconds": elapsed
            }
            
            self.last_run_times[PipelineStage.TRACKING] = datetime.utcnow()
        
        # 8. Notifications
        start_time = time.time()
        notifications_sent = await self._send_notifications()
        elapsed = time.time() - start_time
        
        results["notifications"] = {
            "notifications_sent": notifications_sent,
            "elapsed_seconds": elapsed
        }
        
        # Calculate total pipeline execution time
        total_elapsed = (datetime.utcnow() - iteration_start_time).total_seconds()
        results["total_elapsed_seconds"] = total_elapsed
        
        # Store pipeline metrics
        for stage in self.metrics:
            self._store_pipeline_metrics(stage)
        
        logger.info(
            f"Pipeline iteration completed",
            total_elapsed_seconds=total_elapsed,
            results=results
        )
        
        return results
    
    def _should_run_stage(self, stage: str) -> bool:
        """
        Check if a pipeline stage should be run based on the minimum interval.
        
        Args:
            stage: Pipeline stage
            
        Returns:
            True if the stage should be run
        """
        if stage not in self.last_run_times:
            return True
        
        time_since_last_run = datetime.utcnow() - self.last_run_times[stage]
        min_interval = self.min_intervals.get(stage, timedelta(minutes=1))
        
        return time_since_last_run >= min_interval
    
    async def _run_discovery(self) -> List[str]:
        """
        Run the discovery stage.
        
        Returns:
            List of discovered token addresses
        """
        try:
            logger.info("Running discovery stage")
            return await token_discovery.discover_tokens()
        except Exception as e:
            logger.error(f"Error in discovery stage", error=str(e))
            return []
    
    async def _run_initial_filtering(self) -> Tuple[List[str], List[str]]:
        """
        Run the initial filtering stage.
        
        Returns:
            Tuple of (accepted_tokens, rejected_tokens)
        """
        try:
            logger.info("Running initial filtering stage")
            return await token_filtering.filter_tokens()
        except Exception as e:
            logger.error(f"Error in initial filtering stage", error=str(e))
            return [], []
    
    async def _run_security_verification(self) -> Tuple[List[str], List[str]]:
        """
        Run the security verification stage.
        
        Returns:
            Tuple of (accepted_tokens, rejected_tokens)
        """
        try:
            logger.info("Running security verification stage")
            return await security_verification.verify_tokens()
        except Exception as e:
            logger.error(f"Error in security verification stage", error=str(e))
            return [], []
    
    async def _run_social_verification(self) -> Tuple[List[str], List[str]]:
        """
        Run the social verification stage.
        
        Returns:
            Tuple of (accepted_tokens, rejected_tokens)
        """
        try:
            logger.info("Running social verification stage")
            return await social_verification.verify_tokens()
        except Exception as e:
            logger.error(f"Error in social verification stage", error=str(e))
            return [], []
    
    async def _run_final_verification(self) -> Tuple[List[str], List[str]]:
        """
        Run the final verification stage.
        
        Returns:
            Tuple of (accepted_tokens, rejected_tokens)
        """
        try:
            logger.info("Running final verification stage")
            return await final_verification.verify_tokens()
        except Exception as e:
            logger.error(f"Error in final verification stage", error=str(e))
            return [], []
    
    async def _run_signal_generation(self) -> List[Any]:
        """
        Run the signal generation stage.
        
        Returns:
            List of generated signals
        """
        try:
            logger.info("Running signal generation stage")
            return await signal_generator.generate_buy_signals()
        except Exception as e:
            logger.error(f"Error in signal generation stage", error=str(e))
            return []
    
    async def _run_token_tracking(self) -> Tuple[List[Any], List[Any]]:
        """
        Run the token tracking stage.
        
        Returns:
            Tuple of (take_profit_signals, sell_signals)
        """
        try:
            logger.info("Running token tracking stage")
            return await token_tracker.track_tokens()
        except Exception as e:
            logger.error(f"Error in token tracking stage", error=str(e))
            return [], []
    
    async def _send_notifications(self) -> int:
        """
        Send notifications for new signals.
        
        Returns:
            Number of notifications sent
        """
        try:
            logger.info("Sending notifications")
            return await telegram_notifier.send_notifications()
        except Exception as e:
            logger.error(f"Error sending notifications", error=str(e))
            return 0
    
    def _store_pipeline_metrics(self, stage: str) -> None:
        """
        Store pipeline metrics in the database.
        
        Args:
            stage: Pipeline stage
        """
        try:
            # Create pipeline metrics
            metrics = PipelineMetrics(
                pipeline_stage=stage,
                tokens_processed=self.metrics[stage].get("tokens_processed", 0),
                tokens_passed=self.metrics[stage].get("tokens_passed", 0),
                tokens_rejected=self.metrics[stage].get("tokens_rejected", 0)
            )
            
            # Insert metrics into database
            self.db.insert_pipeline_metrics(metrics)
        except Exception as e:
            logger.error(f"Error storing pipeline metrics", stage=stage, error=str(e))

# Create a global pipeline orchestrator instance
pipeline_orchestrator = PipelineOrchestrator()
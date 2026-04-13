"""
Berlin Timezone Hourly Report Scheduler
Sends reports EXACTLY at XX:00 Berlin time, once per hour only
Shows overall bot performance and all currently tracked positions
DURABLE PERSISTENCE: All metrics stored in PostgreSQL database
"""
import os
import time
import asyncio
import logging
import requests
import math
import fcntl
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from typing import Dict, List, Optional
import json
import threading
from token_tracking_state import TrackingStateManager, MonitoringStatus
from hourly_metrics_db import metrics_db

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

BERLIN_TZ = ZoneInfo("Europe/Berlin")
SCHEDULER_LOCK_FILE = "/tmp/berlin_scheduler.lock"

class BerlinHourlyScheduler:
    """Scheduler that sends reports at exact top of hour in Berlin timezone"""
    
    def __init__(self, state_manager=None):
        self.telegram_token = os.environ.get("TELEGRAM_BOT_TOKEN")
        # Admin channel for hourly reports only
        self.admin_channel = "-1002792384211"
        
        # Reference to the global state manager (injected to avoid circular imports)
        self.state_manager = state_manager
        
        # DURABLE METRICS: All counters now persisted in PostgreSQL via metrics_db
        # No more in-memory counters - everything survives restarts
        
        logger.info("✅ Berlin Hourly Scheduler initialized with DURABLE PostgreSQL persistence")
        logger.info(f"   Timezone: Europe/Berlin")
    
    def _get_last_report_slot_from_db(self) -> Optional[datetime]:
        """Load the last report slot from PostgreSQL database"""
        return metrics_db.get_last_report_slot()
    
    def _save_report_timestamp_to_db(self, report_slot: datetime):
        """Save the report timestamp to PostgreSQL database"""
        metrics_db.update_last_report_time(report_slot)
    
    def _get_current_hour_timestamp(self) -> str:
        """Get current hour timestamp in format: YYYY-MM-DD-HH (e.g., 2025-10-04-18)"""
        now = datetime.now(BERLIN_TZ)
        return now.strftime("%Y-%m-%d-%H")
    
    def _seconds_until_next_hour(self) -> int:
        """Calculate seconds until next XX:00 in Berlin time"""
        now = datetime.now(BERLIN_TZ)
        next_hour = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        delta = (next_hour - now).total_seconds()
        # Use ceil() to round up - ensures we wake AFTER hour boundary, not before
        # Prevents early wake-ups (e.g., 10:59:59 → waits until 11:00:00+)
        return math.ceil(delta)
    
    async def run(self):
        """Main scheduler loop - sleeps until XX:00 then sends report"""
        logger.info("="*80)
        logger.info("🕐 Berlin Hourly Scheduler STARTING")
        logger.info("="*80)
        
        # Initial sleep to next top of hour
        now_berlin = datetime.now(BERLIN_TZ)
        initial_sleep = self._seconds_until_next_hour()
        next_hour = now_berlin + timedelta(seconds=initial_sleep)
        logger.info(f"⏰ Current Berlin time: {now_berlin.strftime('%H:%M:%S')}")
        logger.info(f"⏰ Sleeping {initial_sleep}s until next top of hour: {next_hour.strftime('%H:%M:%S')}")
        await asyncio.sleep(initial_sleep)
        
        logger.info("✅ Wake up! Starting hourly loop...")
        
        while True:
            try:
                # SAFETY CHECK: Ensure we're truly at or past the hour boundary
                # Prevents 04:59:XX wake-ups from being treated as 05:00:00
                now = datetime.now(BERLIN_TZ)
                if now.minute > 0:
                    # We woke up BEFORE the hour boundary (e.g., 04:59:30) - sleep to next hour
                    next_hour_boundary = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
                    seconds_to_sleep = (next_hour_boundary - now).total_seconds()
                    logger.warning(f"⚠️ EARLY WAKE-UP: {now.strftime('%H:%M:%S')} - sleeping {seconds_to_sleep:.1f}s more to reach {next_hour_boundary.strftime('%H:%M')}")
                    await asyncio.sleep(seconds_to_sleep + 0.1)  # Add 100ms buffer
                    now = datetime.now(BERLIN_TZ)
                
                # Now we're guaranteed to be at or past the hour boundary
                current_hour_timestamp = self._get_current_hour_timestamp()
                
                logger.info("="*80)
                logger.info(f"🕐 TOP OF HOUR CHECK: {now.strftime('%Y-%m-%d %H:%M:%S')} Berlin")
                logger.info(f"📌 Current hour timestamp: {current_hour_timestamp}")
                logger.info("="*80)
                
                # CROSS-PROCESS LOCK: Acquire exclusive lock to prevent duplicate sends
                # This prevents both old and new bot processes from sending simultaneously
                lock_file = None
                try:
                    lock_file = open(SCHEDULER_LOCK_FILE, 'w')
                    # Try to acquire exclusive lock (blocks until available)
                    fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
                    logger.info("🔒 Acquired file lock - performing atomic DB check-and-set")
                    
                    # Create datetime object for this hour slot (for database comparison)
                    # Now safe because we're guaranteed to be at XX:00:YY or later
                    current_hour_dt = now.replace(minute=0, second=0, microsecond=0)
                    
                    # 🚀 ATOMIC DATABASE CHECK-AND-SET: Prevents ALL race conditions
                    # This uses SELECT FOR UPDATE to lock the database row during check+update
                    should_send = metrics_db.check_and_set_report_slot(current_hour_dt)
                    
                    if should_send:
                        logger.info(f"📊 SENDING REPORT: {current_hour_dt.strftime('%H:%M')} Berlin")
                        logger.info(f"   [AUDIT] Report slot {current_hour_timestamp} atomically reserved")
                        
                        # Send the report with exact hour slot (prevents 04:59 vs 05:00 display bugs)
                        await self.send_report(hour_slot=current_hour_dt)
                        
                        logger.info(f"✅ Report sent successfully for {current_hour_timestamp}")
                    else:
                        logger.warning(f"⏭️ SKIPPING: Another scheduler already sent report for {current_hour_timestamp}")
                        logger.warning(f"   [AUDIT] Database lock prevented duplicate")
                    
                finally:
                    # Release file lock
                    if lock_file:
                        fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
                        lock_file.close()
                        logger.debug("🔓 Released file lock")
                        logger.info("🔓 Released scheduler lock")
                
                # Sleep until next top of hour
                sleep_duration = self._seconds_until_next_hour()
                
                # Prevent tight loop: minimum 10 seconds sleep
                if sleep_duration < 10:
                    sleep_duration = max(10, 3600 - sleep_duration % 3600)
                
                next_report_time = (now + timedelta(seconds=sleep_duration)).strftime('%H:%M:%S')
                logger.info(f"⏰ Sleeping {sleep_duration}s until next report at {next_report_time} Berlin")
                await asyncio.sleep(sleep_duration)
                
            except Exception as e:
                logger.error(f"❌ SCHEDULER ERROR: {e}", exc_info=True)
                # On error, sleep 1 minute then retry
                logger.info("⏰ Error recovery: sleeping 60s then retrying...")
                await asyncio.sleep(60)
    
    async def send_report(self, hour_slot: Optional[datetime] = None):
        """Generate and send pipeline-aware hourly report - reads from PostgreSQL"""
        if hour_slot is None:
            hour_slot = datetime.now(BERLIN_TZ).replace(minute=0, second=0, microsecond=0)
        
        logger.info(f"📝 Generating report for hour slot: {hour_slot.strftime('%H:%M')} Berlin...")
        
        # ATOMIC: Get stats snapshot and reset in single transaction
        stats = metrics_db.get_and_reset_stats()
        logger.info(f"📊 Atomic snapshot: {stats['discovered']} discovered, {stats['buy_signals']} buy signals (stats now reset)")
        
        # ── Active positions (for monitoring count) ────────────────────────────
        active_positions = []
        if self.state_manager:
            try:
                active_positions = self.state_manager.get_all_active_states()
                logger.info(f"📊 Retrieved {len(active_positions)} active positions")
            except Exception as e:
                logger.error(f"Failed to get active positions: {e}", exc_info=True)
        
        # ── Next report time ────────────────────────────────────────────────────
        next_report_time = (hour_slot + timedelta(hours=1)).strftime('%H:%M')
        
        # ── Section 1: FLOW OVERVIEW ───────────────────────────────────────────
        discovered   = stats.get('discovered', 0)
        vol_passed   = stats.get('validation_passed', 0)
        sec_passed   = stats.get('security_passed', 0)
        pipeline_in  = stats.get('pipeline_entered', sec_passed)
        ai_analyzed  = stats.get('ai_analyzed', 0)
        total_signals= stats.get('total_signals', 0)
        
        tier_counts  = stats.get('signal_tier_counts', {})
        strong_cnt   = tier_counts.get('STRONG_BUY', 0)
        buy_cnt      = tier_counts.get('BUY', 0)
        spec_cnt     = tier_counts.get('SPECULATIVE', 0)

        # Task #25 (Mar 2026): OVERFILTERING METRIC
        # If fewer than 5% of AI-analyzed tokens become signals, the bot is likely
        # over-filtering and missing real opportunities.  Alert the admin channel.
        _overfilter_alert = ""
        if ai_analyzed >= 10 and total_signals == 0:
            _overfilter_alert = f"\n⚠️ OVERFILTER ALERT: 0 signals from {ai_analyzed} AI-analyzed tokens — check gate thresholds!"
        elif ai_analyzed >= 10:
            _conversion_rate = total_signals / ai_analyzed
            if _conversion_rate < 0.05:
                _overfilter_alert = (
                    f"\n⚠️ OVERFILTER ALERT: {_conversion_rate:.1%} AI→Signal conversion "
                    f"({total_signals}/{ai_analyzed}) — possible threshold misconfiguration!"
                )

        flow_text = (
            f"🚦 FLOW OVERVIEW\n\n"
            f"Discovered:          {discovered}\n"
            f"After Volume:        {vol_passed}\n"
            f"After Security:      {sec_passed}\n"
            f"→ Entered Pipeline:  {pipeline_in}\n"
            f"→ AI Analyzed:       {ai_analyzed}\n\n"
            f"Signals Sent:        {total_signals}\n"
            f"  (Pipeline score breakdown — not all were sent):\n"
            f"  • Strong scored:   {strong_cnt}\n"
            f"  • Standard scored: {buy_cnt}\n"
            f"  • Speculative:     {spec_cnt}\n"
            f"{_overfilter_alert}"
        )
        
        # ── Section 2: STAGE DISTRIBUTION ─────────────────────────────────────
        stage_dist = stats.get('stage_distribution', {})
        GOOD_STAGES = {'launch', 'shakeout', 'accumulation', 'pre_breakout', 'breakout',
                       'trend', 'reclassified_bounce', 'reclassified_pressure'}
        BAD_STAGES  = {'blow_off', 'blow-off', 'blowoff', 'distribution', 'dump', 'dead'}
        
        good_lines = []
        bad_lines  = []
        for stage, cnt in sorted(stage_dist.items(), key=lambda x: x[1], reverse=True):
            label = stage.replace('_', ' ').title()
            if stage in BAD_STAGES:
                bad_lines.append(f"• {label}: {cnt}")
            else:
                good_lines.append(f"   {label}: {cnt}")
        
        stage_text = "🧠 STAGE DISTRIBUTION (KEY INSIGHT)\n\n"
        if good_lines:
            stage_text += "\n".join(good_lines) + "\n"
        else:
            stage_text += "   No stage data yet\n"
        if bad_lines:
            stage_text += "\nBad Stages:\n" + "\n".join(bad_lines) + "\n"
        
        # ── Section 3: PATH SPLIT ──────────────────────────────────────────────
        path_split = stats.get('path_split', {})
        mom_cnt  = path_split.get('MOMENTUM', 0)
        str_cnt  = path_split.get('STRUCTURE', 0)
        both_cnt = path_split.get('BOTH', 0)
        
        etype_counts = stats.get('entry_type_counts', {})
        mom_signals  = etype_counts.get('BREAKOUT', 0)  # Momentum → Breakout entries
        str_signals  = etype_counts.get('SUPPORT', 0) + etype_counts.get('TREND', 0)
        
        path_text = (
            f"⚡ PATH SPLIT\n\n"
            f"Momentum Path:   {mom_cnt} tokens\n"
            f"Structure Path:  {str_cnt} tokens\n"
        )
        if both_cnt:
            path_text += f"Both Path:       {both_cnt} tokens\n"
        path_text += (
            f"\nSignals:\n"
            f"• Momentum:      {mom_signals}\n"
            f"• Structure:     {str_signals}\n"
        )
        
        # ── Section 4: STAGE DEFER ANALYSIS ───────────────────────────────────
        rejected_reasons = stats.get('rejected_reasons', {})
        s1_defers    = (rejected_reasons.get('STAGE1_BAD_PHASE', 0)
                        + rejected_reasons.get('LIVE_REGIME', 0))
        s2_defers    = rejected_reasons.get('STAGE2_NO_PATTERN', 0)
        s3_defers    = rejected_reasons.get('STAGE3_REAL_FLAG', 0)
        s3_fk_defers = rejected_reasons.get('STAGE3_FK', 0)
        s3_dt_defers = rejected_reasons.get('STAGE3_DT', 0)
        s3_holder_defers = rejected_reasons.get('STAGE3_HOLDER', 0)
        s3_wyckoff_defers = (rejected_reasons.get('STAGE3_WYCKOFF', 0)
                             + rejected_reasons.get('WYCKOFF', 0))
        s3_struct_defers = (rejected_reasons.get('STRUCTURE', 0)
                            + rejected_reasons.get('STRUCTURE_TYPE', 0))
        s3_pump_defers = (rejected_reasons.get('STAGE3_VERT_PUMP', 0)
                          + rejected_reasons.get('STAGE3_PAST_PUMP', 0)
                          + rejected_reasons.get('PND_HISTORY', 0))
        s3_near_res_defers = rejected_reasons.get('STAGE3_NEAR_RES', 0)
        s3_young_down_defers = rejected_reasons.get('STAGE3_YOUNG_DOWN', 0)
        s4_defers         = rejected_reasons.get('STAGE4_ENTRY_TIMING', 0)
        s4_floor_vol      = rejected_reasons.get('STAGE_FLOOR_VOL', 0)
        s4_floor_pressure = rejected_reasons.get('STAGE_FLOOR_PRESSURE', 0)
        s4_no_pattern     = rejected_reasons.get('NO_CONFIRMED_BULLISH_PATTERN_STAGE4', 0)
        s4_zombie         = rejected_reasons.get('STAGE4_ZOMBIE_EVICT', 0)
        s4_score_low      = rejected_reasons.get('STAGE_SCORE_LOW', 0)
        s4_speculative    = rejected_reasons.get('SPECULATIVE_SAFETY_LOCK', 0)
        s4_bqf_defer      = rejected_reasons.get('BQF_DEFER', 0)
        s4_bqf_reject     = rejected_reasons.get('BQF_REJECT', 0)

        # Pass counters — how many tokens cleared each gate
        s1_passed = max(0, pipeline_in - s1_defers)   # entered Stage 1 minus blocked at Stage 1
        s2_passed = stats.get('stage2_passed', 0)      # tracked in DB by entry_gates
        s3_passed = stats.get('stage3_passed', 0)      # tracked in DB by entry_gates
        s4_passed = ai_analyzed                         # cleared all gates → AI analysis

        # ── Stage 2 fallbacks ─────────────────────────────────────────────────
        # in-memory counter covers only STAGE2_NO_PATTERN; STAGE2_NO_BULLISH_PATTERN
        # and STAGE2_NO_STRUCTURE use different keys.  When the merged counter is 0,
        # query PipelineOutcomeLog by stage_blocked prefix — captures all three paths
        # without touching Stage-4 no-pattern rows that share the NO_PATTERN outcome.
        if s2_defers == 0:
            try:
                from models import PipelineOutcomeLog as _POL2
                from app import db as _db2, app as _app2
                import datetime as _dt_s2
                _s2_end   = hour_slot.astimezone(_dt_s2.timezone.utc).replace(tzinfo=None)
                _s2_start = _s2_end - timedelta(hours=1)
                with _app2.app_context():
                    s2_defers = _db2.session.query(_POL2).filter(
                        _POL2.evaluated_at >= _s2_start,
                        _POL2.evaluated_at <  _s2_end,
                        _POL2.stage_blocked.like('STAGE2%'),
                    ).count()
            except Exception:
                pass

        # s2_passed: when the DB counter is 0 (bot restart mid-hour, or stats reset
        # by duplicate-send), derive it from s1_passed − s2_defers.  This is the same
        # arithmetic the user naturally expects: tokens that entered Stage 2 minus those
        # blocked = tokens that passed through to Stage 3.
        if s2_passed == 0 and s1_passed > 0:
            s2_passed = max(0, s1_passed - s2_defers)

        # ── s3_passed fallback ────────────────────────────────────────────────
        # Same problem as s2_passed: stage3_passed DB counter can be 0 when the
        # deployed DB is missing the column (db.create_all doesn't ADD columns to
        # existing tables) or after a mid-hour restart.  When 0, derive it by
        # querying PipelineOutcomeLog for all STAGE3% blocks in the hour window
        # and computing: s3_passed = s2_passed − stage3_blocked_from_log.
        # This gives correct Stage 3 pass counts so Stage 4 is also accurate.
        if s3_passed == 0 and s2_passed > 0:
            try:
                from models import PipelineOutcomeLog as _POL3
                from app import db as _db3, app as _app3
                import datetime as _dt_s3
                _s3_end   = hour_slot.astimezone(_dt_s3.timezone.utc).replace(tzinfo=None)
                _s3_start = _s3_end - timedelta(hours=1)
                with _app3.app_context():
                    _s3_blocked_db = _db3.session.query(_POL3).filter(
                        _POL3.evaluated_at >= _s3_start,
                        _POL3.evaluated_at <  _s3_end,
                        _POL3.stage_blocked.like('STAGE3%'),
                    ).count()
                s3_passed = max(0, s2_passed - _s3_blocked_db)
            except Exception:
                pass

        # Stage 3 true total = gap between entering (s2_passed) and passing (s3_passed).
        # Task #28: when s2_passed=0 (DB counter unavailable), fall back to sum of all named
        # Stage 3 reasons rather than just STAGE3_REAL_FLAG — avoids the "1 vs 21" mismatch.
        _s3_named = (s3_fk_defers + s3_dt_defers + s3_holder_defers
                     + s3_wyckoff_defers + s3_struct_defers
                     + s3_pump_defers + s3_near_res_defers + s3_young_down_defers
                     + s3_defers)  # STAGE3_REAL_FLAG
        s3_total_blocked = max(0, s2_passed - s3_passed) if s2_passed > 0 else _s3_named
        s3_other_defers  = max(0, s3_total_blocked - _s3_named)

        _stage4_bypassed = False
        try:
            from entry_gates import STAGE4_BYPASS as _s4bp
            _stage4_bypassed = _s4bp
        except Exception:
            pass

        if _stage4_bypassed:
            s4_total_blocked = 0
            s4_other_blocked = 0
            s4_passed = s3_passed
        else:
            s4_total_blocked = max(0, s3_passed - ai_analyzed)
            _s4_named = (s4_defers + s4_floor_vol + s4_floor_pressure + s4_no_pattern + s4_zombie
                         + s4_score_low + s4_speculative + s4_bqf_defer + s4_bqf_reject)
            s4_other_blocked = max(0, s4_total_blocked - _s4_named)

        def _pass_arrow(passed: int, dest: str) -> str:
            if passed > 0:
                return f"  → {passed} passed to {dest}\n"
            return f"  → 0 passed to {dest} ⛔\n"

        _is_ai_mode = os.environ.get('USE_AI_AGENT', 'false').lower() == 'true'
        if _is_ai_mode and pipeline_in > 0 and s1_defers == 0 and s2_defers == 0:
            _ai_evals = stats.get('ai_agent_evals', ai_analyzed)
            _ai_buys = stats.get('ai_agent_buys', 0)
            _ai_waits = stats.get('ai_agent_waits', 0)
            _ai_skips = stats.get('ai_agent_skips', 0)
            _tp_scalp = stats.get('ai_tp_mode_scalp', 0)
            _tp_swing = stats.get('ai_tp_mode_swing', 0)
            _tp_runner = stats.get('ai_tp_mode_runner', 0)
            _tp_total = _tp_scalp + _tp_swing + _tp_runner
            _tp_dist = ""
            if _tp_total > 0:
                _tp_dist = (
                    f"\n📊 TP Modes: ⚡SCALP {_tp_scalp} | 📈SWING {_tp_swing} | 🚀RUNNER {_tp_runner}\n"
                )
                _dominant_pct = max(_tp_scalp, _tp_swing, _tp_runner) / _tp_total * 100
                if _dominant_pct > 70:
                    _tp_dist += f"  ⚠️ Dominant mode >70% — review diversity\n"
            defer_text = (
                "🧬 AI PIPELINE FLOW (Stages 2-4 bypassed)\n\n"
                f"Security passed:  {sec_passed} tokens\n"
                f"→ AI evaluated:   {_ai_evals}\n"
                f"  🟢 BUY:  {_ai_buys}\n"
                f"  🟡 WAIT: {_ai_waits}\n"
                f"  🔴 SKIP: {_ai_skips}\n"
                f"→ Signals sent:   {total_signals}\n"
                f"{_tp_dist}"
            )
        else:
            defer_text = "🧬 STAGE DEFER ANALYSIS (MOST IMPORTANT)\n(counts = evaluation events — same token re-evaluated multiple times counts each time)\n\n"

            defer_text += f"Stage 1 (Bad Phase):             {s1_defers} blocked\n"
            defer_text += _pass_arrow(s1_passed, "Stage 2")

            s2_warn = " ⚠️" if s2_defers > 5 else ""
            defer_text += f"\nStage 2 (No Pattern / Pressure): {s2_defers} blocked{s2_warn}\n"
            defer_text += _pass_arrow(s2_passed, "Stage 3")

            defer_text += f"\nStage 3 (Entry Quality):         {s3_total_blocked} blocked\n"
            if s3_total_blocked > 0:
                bk_lines = []
                if s3_near_res_defers: bk_lines.append(f"    Near Resistance: {s3_near_res_defers}")
                if s3_pump_defers:  bk_lines.append(f"    Bad R/R:         {s3_pump_defers}")
                if s3_fk_defers:    bk_lines.append(f"    Falling Knife:   {s3_fk_defers}")
                if s3_other_defers: bk_lines.append(f"    Other:           {s3_other_defers}")
                if bk_lines:
                    defer_text += "  breakdown:\n" + "\n".join(bk_lines) + "\n"
            defer_text += _pass_arrow(s3_passed, "Stage 4")

            if _stage4_bypassed:
                defer_text += f"\nStage 4: ⏩ BYPASSED — {s3_passed} sent directly to AI\n"
            else:
                defer_text += f"\nStage 4 (All Gates):             {s4_total_blocked} blocked\n"
                if s4_total_blocked > 0:
                    s4_lines = []
                    if s4_defers:        s4_lines.append(f"    Entry Timing:    {s4_defers}")
                    if s4_floor_vol:     s4_lines.append(f"    Low Volume:      {s4_floor_vol}")
                    if s4_floor_pressure: s4_lines.append(f"    Low Pressure:    {s4_floor_pressure}")
                    if s4_no_pattern:    s4_lines.append(f"    No Pattern:      {s4_no_pattern}")
                    if s4_zombie:        s4_lines.append(f"    Zombie Evict:    {s4_zombie}")
                    if s4_score_low:     s4_lines.append(f"    Low Score:       {s4_score_low}")
                    if s4_speculative:   s4_lines.append(f"    Speculative Lock:{s4_speculative}")
                    if s4_bqf_defer:     s4_lines.append(f"    BQF Defer:       {s4_bqf_defer}")
                    if s4_bqf_reject:    s4_lines.append(f"    BQF Reject:      {s4_bqf_reject}")
                    if s4_other_blocked: s4_lines.append(f"    Other gates:     {s4_other_blocked}")
                    if s4_lines:
                        defer_text += "  breakdown:\n" + "\n".join(s4_lines) + "\n"
                defer_text += _pass_arrow(s4_passed, "AI analysis")
        
        # Auto-detect bottleneck (use true totals for each stage)
        stage_defer_map = {
            'Stage 1 (Bad Phase)': s1_defers,
            'Stage 2 (No Pattern / Pressure)': s2_defers,
            'Stage 3 (Entry Quality)': s3_total_blocked,
            'Stage 4 (All Gates)': s4_total_blocked,
        }
        bottleneck_stage, bottleneck_count = max(stage_defer_map.items(), key=lambda x: x[1])
        bottleneck_line = ""
        if bottleneck_count > 0:
            bottleneck_line = f"\n⚠️ PIPELINE BOTTLENECK: {bottleneck_stage}\n"
        
        # ── Section 5: SCORE DISTRIBUTION ─────────────────────────────────────
        # All-token distribution (Task #17)
        all_score_dist = stats.get('all_score_distribution', {})
        score_sum   = stats.get('score_sum', 0.0)
        score_count = stats.get('score_count', 0)
        avg_score   = round(score_sum / score_count) if score_count > 0 else 0
        SIGNAL_THRESHOLD = stats.get('signal_threshold', 60)  # sourced from entry_gates._SIGNAL_BUY_FLOOR

        score_text = (
            f"📊 SCORE DISTRIBUTION (all scored tokens)\n\n"
            f"80+:    {all_score_dist.get('80_plus', 0)}\n"
            f"60–79:  {all_score_dist.get('60_80', 0)}\n"
            f"40–59:  {all_score_dist.get('40_60', 0)}\n"
            f"20–39:  {all_score_dist.get('20_40', 0)}\n"
            f"0–19:   {all_score_dist.get('0_20', 0)}\n\n"
            f"Avg: {avg_score} | Signal threshold: {SIGNAL_THRESHOLD}\n"
        )
        
        # ── Section 6: ENTRY TYPE BREAKDOWN ───────────────────────────────────
        support_cnt  = etype_counts.get('SUPPORT', 0)
        breakout_cnt = etype_counts.get('BREAKOUT', 0)
        trend_cnt    = etype_counts.get('TREND', 0)
        
        entry_note = ""
        if breakout_cnt == 0 and total_signals > 0:
            entry_note = "\n👉 NOTE: No breakout entries — check breakout logic"
        
        entry_text = (
            f"🎯 ENTRY TYPE BREAKDOWN\n\n"
            f"Support Entries:    {support_cnt}\n"
            f"Breakout Entries:   {breakout_cnt}\n"
            f"Trend Entries:      {trend_cnt}\n"
            f"{entry_note}"
        )
        
        # ── Section 7: GATE ACCURACY (Task #17) ───────────────────────────────
        # Fetch WINNER_MISSED structured breakdown for annotation
        _wm_data = {'gate_wrong_counts': {}, 'top_tokens': []}
        try:
            from defer_audit_system import defer_audit_logger as _dal17
            _wm_data = _dal17.get_hourly_winner_missed_breakdown()
        except Exception:
            pass
        _gate_wrongs = _wm_data.get('gate_wrong_counts', {})
        _top_tokens  = _wm_data.get('top_tokens', [])

        # Compact one-line gate accuracy: FK(12 ❌3) DT(4 ❌1) WYCKOFF(8 ✅) ...
        _GATE_KEYS = [
            'STAGE3_FK', 'STAGE3_DT', 'STAGE3_WYCKOFF', 'STAGE3_CONT',
            'STAGE3_VERT_PUMP', 'STAGE3_PAST_PUMP', 'STAGE3_HOLDER',
            'STAGE3_NEAR_RES', 'STAGE3_ATH', 'STAGE3_YOUNG_DOWN',
        ]
        _GATE_SHORT = {
            'STAGE3_FK': 'FK', 'STAGE3_DT': 'DT', 'STAGE3_WYCKOFF': 'WYCKOFF',
            'STAGE3_CONT': 'CONT', 'STAGE3_VERT_PUMP': 'VERT_PUMP',
            'STAGE3_PAST_PUMP': 'PAST_PUMP', 'STAGE3_HOLDER': 'HOLDER',
            'STAGE3_NEAR_RES': 'NEAR_RES', 'STAGE3_ATH': 'ATH',
            'STAGE3_YOUNG_DOWN': 'YOUNG_DOWN',
        }
        gate_parts = []
        for key in _GATE_KEYS:
            cnt = rejected_reasons.get(key, 0)
            if cnt == 0:
                continue
            wrong = _gate_wrongs.get(key, 0)
            label = _GATE_SHORT[key]
            if wrong > 0:
                gate_parts.append(f"{label}({cnt} ❌{wrong})")
            else:
                gate_parts.append(f"{label}({cnt} ✅)")
        gate_accuracy_line = " ".join(gate_parts) if gate_parts else "none triggered"

        # Pipeline funnel: Disc → Vol → Sec → Pipe → Signal
        stage2_p = stats.get('stage2_passed', 0)
        stage3_p = stats.get('stage3_passed', 0)
        funnel_str = f"{discovered} → {vol_passed} → {sec_passed} → {pipeline_in} → {total_signals}"

        # Stage pass rates with percentages
        def _pct(num, den):
            return f"{num}/{den} ({int(num/den*100)}%)" if den > 0 else f"0/0 (0%)"
        s2_rate = _pct(stage2_p, pipeline_in)
        s3_rate = _pct(stage3_p, stage2_p)
        sig_rate = _pct(total_signals, stage3_p)
        pass_rates = f"Stage 2: {s2_rate} | Stage 3: {s3_rate} | Signal: {sig_rate}"

        # Pipeline funnel text (used in section and pipeline pressure block)
        funnel_text = f"{funnel_str}  (Disc→Vol→Sec→Pipe→Signal)"

        # Section A: Gate accuracy block
        gate_accuracy_text = (
            f"⚠️ GATE ACCURACY\n\n"
            f"Gates: {gate_accuracy_line}\n"
        )

        # Section C: WINNER_MISSED severity list (most actionable — stays expanded)
        # Severity: 🔥 HIGH (>=3x/200%), ⚠️ MEDIUM (>=2x/100%), 🟡 LOW (<2x)
        if _top_tokens:
            total_wm = sum(_gate_wrongs.values())
            winner_missed_lines = [f"🔴 WINNER_MISSED (1h): {total_wm} false blocks"]
            for tok in _top_tokens:
                _roi = tok.get('roi', 0)
                _sev = tok.get('severity') or ('🔥' if _roi >= 200 else '⚠️' if _roi >= 100 else '🟡')
                winner_missed_lines.append(
                    f"  {_sev} {tok['name']} +{_roi:.0f}% — {tok['cause']}"
                )
            gate_accuracy_text += "\n" + "\n".join(winner_missed_lines) + "\n"

        # Task #19: FK/DT sub-reason breakdown
        try:
            from defer_audit_system import defer_audit_logger as _dal19
            _fk_sub = _dal19.get_fk_sub_reason_breakdown()
            if _fk_sub:
                gate_accuracy_text += "\n" + _fk_sub + "\n"
        except Exception:
            pass

        blocking_text = gate_accuracy_text

        # ── Section D: PIPELINE PRESSURE (compact bottom block) ────────────────
        pipeline_pressure_text = (
            f"📊 PIPELINE PRESSURE\n"
            f"{funnel_text}\n"
            f"{pass_rates}\n"
        )
        
        # ── Section 8: WATCHLIST HEALTH ────────────────────────────────────────
        watchlist_text = ""
        try:
            with open('/tmp/watchlist_hourly.json', 'r') as _wf:
                _wl_data = json.load(_wf)
            _wl_total    = _wl_data.get('total', 0)
            _wl_tiers    = _wl_data.get('tiers', {})
            _wl_triggered= _wl_data.get('triggered_this_hour', 0)
            if _wl_total > 0 or _wl_triggered > 0:
                watchlist_text = (
                    f"👀 WATCHLIST HEALTH\n\n"
                    f"Tracked:              {_wl_total}\n"
                    f"High priority:        {_wl_tiers.get('HIGH', 0)}\n"
                    f"Watching (MEDIUM):    {_wl_tiers.get('MEDIUM', 0)}\n"
                    f"Low priority:         {_wl_tiers.get('LOW', 0)}\n"
                    f"Re-check triggered:   {_wl_triggered}\n"
                )
            _wl_data['triggered_this_hour'] = 0
            with open('/tmp/watchlist_hourly.json', 'w') as _wf:
                json.dump(_wl_data, _wf)
        except Exception:
            watchlist_text = ""
        
        # ── Section 9: TOP 3 CANDIDATES ───────────────────────────────────────
        top_candidates_text = "🏆 TOP 3 CANDIDATES\n\n"
        try:
            with open('/tmp/pipeline_top_candidates.json', 'r') as _cf:
                candidates = json.load(_cf)
            if not isinstance(candidates, list):
                candidates = []
            candidates = sorted(candidates, key=lambda x: x.get('score', 0), reverse=True)[:3]
            if candidates:
                for i, c in enumerate(candidates, 1):
                    sym    = c.get('symbol', c.get('token_name', '?'))[:12]
                    score  = c.get('score', 0)
                    stage  = c.get('token_stage', '?').replace('_', ' ').title()
                    path   = c.get('pipeline_path', '?')
                    status_raw = c.get('status', '?')
                    dreq       = c.get('defer_reason', '')[:50]
                    if status_raw == 'Signal':
                        status_display = 'Scored as signal (check log for send)'
                    else:
                        status_display = status_raw
                    top_candidates_text += f"{i}. {sym}\n"
                    top_candidates_text += f"   Score: {score} | Stage: {stage} | Path: {path}\n"
                    top_candidates_text += f"   Status: {status_display}"
                    if dreq:
                        top_candidates_text += f" ({dreq})"
                    top_candidates_text += "\n"
                    _sf = c.get('score_factors', {})
                    if _sf:
                        _sf_sorted = sorted(_sf.items(), key=lambda x: abs(x[1]), reverse=True)[:5]
                        _sf_parts = [f"{k}:{v:+.0f}" for k, v in _sf_sorted]
                        top_candidates_text += f"   Factors: {' | '.join(_sf_parts)}\n"
                    top_candidates_text += "\n"
            else:
                top_candidates_text += "   No candidates tracked yet\n"
            # Clear file so next hour starts fresh (hourly window semantics)
            with open('/tmp/pipeline_top_candidates.json', 'w') as _cf:
                json.dump([], _cf)
        except Exception:
            top_candidates_text += "   No candidates tracked yet\n"
        
        ai_rejection_text = ""
        try:
            from models import AIRejection as _AIR
            from app import db as _db_air, app as _app_air
            import datetime as _dt_air
            _air_end = hour_slot.astimezone(_dt_air.timezone.utc).replace(tzinfo=None)
            _air_start = _air_end - timedelta(hours=1)
            with _app_air.app_context():
                _rejections = _db_air.session.query(_AIR).filter(
                    _AIR.rejection_timestamp >= _air_start,
                    _AIR.rejection_timestamp < _air_end,
                ).order_by(_AIR.ai_confidence.desc()).limit(10).all()
                if _rejections:
                    _cat_counts = {}
                    for r in _rejections:
                        cat = r.rejection_category or 'UNKNOWN'
                        _cat_counts[cat] = _cat_counts.get(cat, 0) + 1
                    ai_rejection_text = f"🤖 AI REJECTIONS ({len(_rejections)} this hour)\n\n"
                    _cat_parts = [f"{k}: {v}" for k, v in sorted(_cat_counts.items(), key=lambda x: x[1], reverse=True)]
                    ai_rejection_text += f"By category: {' | '.join(_cat_parts)}\n"
                    _top_rej = _rejections[:3]
                    for r in _top_rej:
                        _r_name = (r.token_symbol or r.token_name or '?')[:12]
                        _r_conf = r.ai_confidence or 0
                        _r_conv = r.ai_conviction or 0
                        _r_mc = r.market_cap or 0
                        _r_reason = (r.rejection_reason or '')[:60]
                        ai_rejection_text += (
                            f"  • {_r_name} conf={_r_conf:.0f} conv={_r_conv} "
                            f"MC=${_r_mc/1000:.0f}K — {_r_reason}\n"
                        )
        except Exception:
            pass

        ai_agent_text = ""
        try:
            _use_ai = os.environ.get('USE_AI_AGENT', 'false').lower() == 'true'
            if _use_ai:
                from models import AIDecision as _AID, AIWaitQueue as _AWQ
                from app import db as _db_aid, app as _app_aid
                import datetime as _dt_aid
                _aid_end = hour_slot.astimezone(_dt_aid.timezone.utc).replace(tzinfo=None)
                _aid_start = _aid_end - timedelta(hours=1)
                with _app_aid.app_context():
                    _all_ai = _db_aid.session.query(_AID).filter(
                        _AID.created_at >= _aid_start,
                        _AID.created_at < _aid_end,
                    ).all()
                    if _all_ai:
                        _ai_model = os.environ.get('AI_AGENT_MODEL', 'gpt-4o-mini')
                        _ai_total = len(_all_ai)
                        _ai_buys = [d for d in _all_ai if d.decision == 'BUY']
                        _ai_buy = len(_ai_buys)
                        _ai_wait = sum(1 for d in _all_ai if d.decision == 'WAIT')
                        _ai_skip = sum(1 for d in _all_ai if d.decision == 'SKIP')
                        _ai_reeval = sum(1 for d in _all_ai if d.evaluation_type == 'WAIT_REEVAL')
                        _ai_cost = sum(d.api_cost_usd or 0 for d in _all_ai)
                        _ai_avg_latency = sum(d.total_latency_ms or 0 for d in _all_ai) / _ai_total
                        _ai_avg_q = sum(d.token_quality_score or 0 for d in _all_ai if d.token_quality_score) / max(1, sum(1 for d in _all_ai if d.token_quality_score))
                        _ai_avg_t = sum(d.entry_timing_score or 0 for d in _all_ai if d.entry_timing_score) / max(1, sum(1 for d in _all_ai if d.entry_timing_score))
                        _ai_avg_conf = sum(d.confidence or 0 for d in _all_ai) / _ai_total

                        _buy_avg_line = ""
                        if _ai_buys:
                            _buy_avg_q = sum(d.token_quality_score or 0 for d in _ai_buys) / len(_ai_buys)
                            _buy_avg_t = sum(d.entry_timing_score or 0 for d in _ai_buys) / len(_ai_buys)
                            _buy_avg_conf = sum(d.confidence or 0 for d in _ai_buys) / len(_ai_buys)
                            _buy_avg_line = f"BUY avg:      Q={_buy_avg_q:.0f} T={_buy_avg_t:.0f} Conf={_buy_avg_conf:.0f}\n"

                        _size_counts = {}
                        for d in _ai_buys:
                            if d.position_size:
                                _size_counts[d.position_size] = _size_counts.get(d.position_size, 0) + 1
                        _size_parts = [f"{k}: {v}" for k, v in sorted(_size_counts.items())]
                        _size_line = f"  Position sizes: {' | '.join(_size_parts)}\n" if _size_parts else ""

                        _filtered_line = ""
                        _filtered_count = sum(1 for d in _all_ai if d.decision == 'BUY' and (
                            (d.token_quality_score or 0) < 55 or (d.confidence or 0) < 50
                        ))
                        if _filtered_count > 0:
                            _filtered_line = f"  Filtered (below threshold): {_filtered_count}\n"

                        _wq_line = ""
                        try:
                            from ai_wait_queue_manager import ai_wait_queue as _awq
                            _wqs = _awq.get_queue_status()
                            _wq_active = _wqs.get('active_count', 0)
                            if _wq_active > 0:
                                _wq_line = f"  WAIT queue active: {_wq_active}\n"
                        except Exception:
                            pass

                        _wait_conv_line = ""
                        try:
                            _resolved_this_hour = _db_aid.session.query(_AWQ).filter(
                                _AWQ.resolved_at >= _aid_start,
                                _AWQ.resolved_at < _aid_end,
                            ).all()
                            if _resolved_this_hour:
                                _wc_buy = sum(1 for w in _resolved_this_hour if w.resolution_reason in ('BUY_SIGNAL', 'CONVERTED_BUY'))
                                _wc_skip = sum(1 for w in _resolved_this_hour if w.resolution_reason in ('AI_SKIP_ON_REEVAL', 'MAX_EVALS_SKIP', 'BUY_BELOW_THRESHOLD'))
                                _wc_expired = sum(1 for w in _resolved_this_hour if w.resolution_reason == 'EXPIRED')
                                _wc_invalid = sum(1 for w in _resolved_this_hour if w.resolution_reason == 'INVALIDATED')
                                _wc_total = len(_resolved_this_hour)
                                _wc_rate = f" ({_wc_buy/_wc_total*100:.0f}% success)" if _wc_total > 0 and _wc_buy > 0 else ""
                                _wc_parts = []
                                if _wc_buy: _wc_parts.append(f"→BUY: {_wc_buy}")
                                if _wc_skip: _wc_parts.append(f"→SKIP: {_wc_skip}")
                                if _wc_expired: _wc_parts.append(f"Expired: {_wc_expired}")
                                if _wc_invalid: _wc_parts.append(f"Invalid: {_wc_invalid}")
                                if _wc_parts:
                                    _wait_conv_line = f"  WAIT resolved: {' | '.join(_wc_parts)}{_wc_rate}\n"
                        except Exception:
                            pass

                        _recent_lines = ""
                        _sorted_ai = sorted(_all_ai, key=lambda d: d.created_at or _aid_start, reverse=True)
                        _recent = _sorted_ai[:8]
                        if _recent:
                            _recent_lines = "\nRecent decisions:\n"
                            for d in _recent:
                                _d_sym = (d.token_symbol or d.token_name or '?')[:10]
                                _d_dec = d.decision or '?'
                                _d_q = d.token_quality_score or 0
                                _d_t = d.entry_timing_score or 0
                                _d_reason = (d.reasoning or '')[:60]
                                _d_emoji = {'BUY': '🟢', 'WAIT': '🟡', 'SKIP': '🔴'}.get(_d_dec, '⚪')
                                _d_type = ''
                                if d.evaluation_type == 'WAIT_REEVAL':
                                    _d_type = ' [RE]'
                                _recent_lines += (
                                    f"  {_d_emoji} {_d_sym}{_d_type} Q={_d_q} T={_d_t} — {_d_reason}\n"
                                )

                        ai_agent_text = (
                            f"🤖 AI AGENT ({_ai_model})\n\n"
                            f"Evaluations:  {_ai_total} ({_ai_reeval} re-evals)\n"
                            f"  BUY: {_ai_buy} | WAIT: {_ai_wait} | SKIP: {_ai_skip}\n"
                            f"{_size_line}"
                            f"{_filtered_line}"
                            f"Avg scores:   Q={_ai_avg_q:.0f} T={_ai_avg_t:.0f} Conf={_ai_avg_conf:.0f}\n"
                            f"{_buy_avg_line}"
                            f"Avg latency:  {_ai_avg_latency:.0f}ms | Cost: ${_ai_cost:.4f}\n"
                            f"{_wq_line}"
                            f"{_wait_conv_line}"
                            f"{_recent_lines}"
                        )
        except Exception as _aie:
            logger.debug(f"AI agent metrics skipped: {_aie}")

        # ── Defer Audit accuracy snippet (Task #13) ──────────────────────────
        defer_accuracy_snippet = ""
        try:
            from defer_audit_system import defer_audit_logger as _dal
            defer_accuracy_snippet = _dal.get_hourly_accuracy_snippet()
        except Exception:
            defer_accuracy_snippet = ""

        # ── Trade Audit accuracy snippet (Task #14) ───────────────────────────
        trade_accuracy_snippet = ""
        try:
            from defer_audit_system import defer_audit_logger as _tal
            trade_accuracy_snippet = _tal.get_hourly_trade_snippet()
        except Exception:
            trade_accuracy_snippet = ""

        # ── Monitoring summary ────────────────────────────────────────────────
        monitoring_text = (
            f"📊 Monitoring: {len(active_positions)} positions | "
            f"TP: {stats.get('tp_signals', 0)} | "
            f"Sell: {stats.get('sell_signals', 0)}\n"
        )
        
        # ── Task #21: Hourly evaluation timeline ──────────────────────────────
        evaluation_timeline_text = ""
        try:
            from defer_audit_system import defer_audit_logger as _dal21
            evaluation_timeline_text = _dal21.get_hourly_evaluation_timeline(hour_slot=hour_slot)
        except Exception:
            evaluation_timeline_text = ""

        # ── Signal outcome win-rate ──────────────────────────────────────────
        signal_outcome_snippet = ""
        try:
            from signal_outcome_tracker import signal_outcome_tracker as _sot18
            signal_outcome_snippet = _sot18.get_hourly_win_rate_snippet()
        except Exception:
            pass

        # ── Lifecycle stage accuracy ────────────────────────────────────────
        lifecycle_accuracy_snippet = ""
        try:
            from defer_audit_system import defer_audit_logger as _dal19b
            lifecycle_accuracy_snippet = _dal19b.get_lifecycle_stage_accuracy()
        except Exception:
            pass

        # ── Assemble report ────────────────────────────────────────────────────
        sep = "━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"

        _is_ai_report = os.environ.get('USE_AI_AGENT', 'false').lower() == 'true'

        if _is_ai_report:
            _funnel_line = f"{discovered} → {vol_passed} → {sec_passed} → {ai_analyzed} AI → {total_signals} signals"
            _sec_rate = f"{sec_passed}/{vol_passed} ({int(sec_passed/vol_passed*100)}%)" if vol_passed > 0 else "0"
            _ai_sig_rate = f"{total_signals}/{ai_analyzed} ({int(total_signals/ai_analyzed*100)}%)" if ai_analyzed > 0 else "0/0"

            _sec_blocks = {k.replace('SEC_', ''): v for k, v in rejected_reasons.items() if k.startswith('SEC_') and v > 0}
            _sec_block_line = ""
            if _sec_blocks:
                _sec_parts = [f"{reason.lower().replace('_', ' ')}: {cnt}" for reason, cnt in sorted(_sec_blocks.items(), key=lambda x: -x[1])]
                _sec_block_line = f"Security blocks: {', '.join(_sec_parts)}\n"

            report = (
                f"📊 HOURLY REPORT\n"
                f"⏰ {hour_slot.strftime('%H:%M')} Berlin\n\n"
                f"{sep}\n"
                f"🔍 DISCOVERY → SIGNAL\n\n"
                f"{_funnel_line}\n"
                f"Security pass: {_sec_rate} | AI→Signal: {_ai_sig_rate}\n"
                f"{_sec_block_line}"
                f"{_overfilter_alert}\n"
            )

            if ai_agent_text:
                report += f"\n{sep}\n{ai_agent_text}\n"
            else:
                report += f"\n{sep}\n🤖 AI AGENT — no evaluations this hour\n\n"

            report += f"{sep}\n{monitoring_text}"

            if signal_outcome_snippet:
                report += f"{sep}\n{signal_outcome_snippet}\n"

            if defer_accuracy_snippet or lifecycle_accuracy_snippet:
                report += f"{sep}\n🎯 ACCURACY (24h)\n\n"
                if defer_accuracy_snippet:
                    report += f"{defer_accuracy_snippet}\n"
                if lifecycle_accuracy_snippet:
                    _lca_lines = lifecycle_accuracy_snippet.strip().split('\n')
                    _lca_data = [l for l in _lca_lines if l.strip().startswith(('Accumulation', 'Breakout', 'Distribution', 'Pre ', 'Shakeout', 'Launch'))]
                    if _lca_data:
                        report += "Lifecycle: " + " | ".join(l.strip() for l in _lca_data[:4]) + "\n"

            if watchlist_text:
                report += f"\n{sep}\n{watchlist_text}"

            report += f"\n{sep}\n⏱️ NEXT: {next_report_time}\n"

        else:
            report = (
                f"📊 HOURLY PIPELINE REPORT\n"
                f"⏰ {hour_slot.strftime('%H:%M')} Berlin\n\n"
                f"{sep}\n"
                f"{flow_text}\n"
                f"{sep}\n"
                f"{stage_text}\n"
                f"{sep}\n"
                f"{path_text}\n"
                f"{sep}\n"
                f"{defer_text}\n"
                f"{sep}\n"
                f"{score_text}\n"
                f"{sep}\n"
                f"{entry_text}\n"
                f"{sep}\n"
                f"{blocking_text}"
            )
            if watchlist_text:
                report += f"\n{sep}\n{watchlist_text}"
            if ai_rejection_text:
                report += f"\n{sep}\n{ai_rejection_text}"
            if ai_agent_text:
                report += f"\n{sep}\n{ai_agent_text}"
            report += (
                f"\n{sep}\n"
                f"{top_candidates_text}"
                f"{bottleneck_line}\n"
                f"{sep}\n"
                f"{monitoring_text}"
            )
            if defer_accuracy_snippet:
                report += f"{defer_accuracy_snippet}\n"
            if trade_accuracy_snippet:
                report += f"{trade_accuracy_snippet}\n"
            if signal_outcome_snippet:
                report += f"{sep}\n{signal_outcome_snippet}\n"
            if lifecycle_accuracy_snippet:
                report += f"{sep}\n{lifecycle_accuracy_snippet}\n"
            report += f"{sep}\n{pipeline_pressure_text}"
            report += f"⏱️ NEXT REPORT: {next_report_time}\n"
        
        # Send to Admin Telegram channel
        if self.telegram_token and self.admin_channel:
            try:
                url = f"https://api.telegram.org/bot{self.telegram_token}/sendMessage"
                logger.info(f"📤 Sending report to ADMIN channel {self.admin_channel}...")
                logger.info(f"📝 Report length: {len(report)} characters")

                # Safety chunking — Telegram rejects messages > 4096 chars.
                # The main report is typically ~2-3k chars but can grow with
                # many watchlist / candidate entries.  Split at newlines so
                # the structure stays readable.
                _REPORT_CHUNK = 4000
                _report_chunks = []
                _rr = report
                while _rr:
                    if len(_rr) <= _REPORT_CHUNK:
                        _report_chunks.append(_rr)
                        break
                    _cut = _rr[:_REPORT_CHUNK].rfind('\n')
                    if _cut == -1:
                        _cut = _REPORT_CHUNK
                    _report_chunks.append(_rr[:_cut])
                    _rr = _rr[_cut:].lstrip('\n')

                response = None
                for _ci, _chunk in enumerate(_report_chunks):
                    _prefix = f"(part {_ci+1}/{len(_report_chunks)})\n" if len(_report_chunks) > 1 else ""
                    payload = {
                        'chat_id': self.admin_channel,
                        'text': _prefix + _chunk,
                        'disable_web_page_preview': True
                    }
                    response = requests.post(url, json=payload, timeout=10)
                    if response.status_code != 200:
                        logger.error(f"❌ Telegram chunk {_ci+1} failed: {response.status_code}")
                        break
                
                logger.info(f"📡 Telegram response status: {response.status_code if response else 'no response'}")
                
                if response and response.status_code == 200:
                    logger.info(f"✅ REPORT SENT SUCCESSFULLY to ADMIN channel at {hour_slot.strftime('%H:%M')} Berlin time")
                    logger.info(f"✅ Message delivered to channel {self.admin_channel}")
                    
                    # Log successful send to audit table
                    metrics_db.log_telegram_send(
                        message_type='HOURLY_REPORT',
                        channel_id=self.admin_channel,
                        message_text=report,
                        status_code=response.status_code,
                        success=True,
                        report_hour_slot=hour_slot,
                        telegram_response=response.text[:500]  # Truncate response
                    )
                    
                    # Stats already reset atomically by get_and_reset_stats() - no separate reset needed
                    logger.info("✅ Report sent and stats reset atomically")

                    # ── Task #21: Send evaluated-token timeline as separate follow-up ──────
                    # Sent AFTER the main report, chunked at 4096 chars so every token
                    # and its full CA are visible without truncation.
                    if evaluation_timeline_text:
                        try:
                            CHUNK = 4000
                            chunks = []
                            remaining = evaluation_timeline_text
                            while remaining:
                                if len(remaining) <= CHUNK:
                                    chunks.append(remaining)
                                    break
                                # Split at last newline before the limit
                                cut = remaining[:CHUNK].rfind('\n')
                                if cut == -1:
                                    cut = CHUNK
                                chunks.append(remaining[:cut])
                                remaining = remaining[cut:].lstrip('\n')
                            for i, chunk in enumerate(chunks, 1):
                                prefix = f"(part {i}/{len(chunks)})\n" if len(chunks) > 1 else ""
                                tl_payload = {
                                    'chat_id': self.admin_channel,
                                    'text': prefix + chunk,
                                    'disable_web_page_preview': True
                                }
                                requests.post(url, json=tl_payload, timeout=10)
                            logger.info(f"✅ Evaluation timeline sent ({len(chunks)} part(s))")
                        except Exception as _tl_err:
                            logger.warning(f"⚠️ Timeline follow-up failed: {_tl_err}")

                    # Stage defer detail removed — EVALUATED TOKENS (DB-based timeline)
                    # already covers the same data with more detail per token.
                else:
                    _fail_status = response.status_code if response else 'no response'
                    _fail_body   = response.text if response else ''
                    logger.error(f"❌ Telegram API error: {_fail_status}")
                    logger.error(f"❌ Response: {_fail_body}")
                    
                    # Log failed send to audit table
                    metrics_db.log_telegram_send(
                        message_type='HOURLY_REPORT',
                        channel_id=self.admin_channel,
                        message_text=report,
                        status_code=_fail_status if isinstance(_fail_status, int) else None,
                        success=False,
                        error_message=_fail_body[:500],
                        report_hour_slot=hour_slot
                    )
            except Exception as e:
                logger.error(f"❌ Failed to send report: {e}", exc_info=True)
                
                # Log exception to audit table
                metrics_db.log_telegram_send(
                    message_type='HOURLY_REPORT',
                    channel_id=self.admin_channel,
                    message_text=report if 'report' in locals() else 'Report generation failed',
                    status_code=None,
                    success=False,
                    error_message=str(e),
                    report_hour_slot=hour_slot
                )
        else:
            logger.error("⚠️ Missing Telegram credentials!")
            logger.error(f"   Token present: {bool(self.telegram_token)}")
            logger.error(f"   Channel ID: {self.admin_channel}")
    
    # ===== STAGE DEFER DETAIL ======================================================

    def _build_stage_defer_detail(self, since_ts: float, hour_label: str = "") -> str:
        """
        Read today's rejection JSON, filter to the last reporting window, and build
        a per-token breakdown table for each stage bucket (Stage 1-4 + AI scored).
        Returns a formatted string ready for Telegram, or '' if nothing to show.
        hour_label: e.g. "09:00 → 10:00 Berlin" — shown in the header.
        """
        import os
        from datetime import date as _date, datetime as _dt

        # ── Stage bucket config: (stage code, display header) ─────────────────
        STAGE_BUCKETS = [
            ("STAGE1_BAD_PHASE",    "📊 Stage 1 — Bad Phase (blow-off/distribution)"),
            ("STAGE2_NO_PATTERN",   "🔎 Stage 2 — No Pattern / Low Pressure"),
            ("STAGE3_REAL_FLAG",    "🚩 Stage 3 — Real Red Flags"),
            ("STAGE4_ENTRY_TIMING", "⏱️ Stage 4 — Entry Timing"),
            ("PIPELINE_STAGE2",     "🔎 Stage 2 — Other Gates (Pressure/Volume/etc.)"),
            ("PIPELINE_STAGE3",     "🚩 Stage 3 — Other Gates (Structure/Wyckoff/Holder/etc.)"),
            ("PIPELINE_STAGE4",     "⏱️ Stage 4 — Other Timing Gates"),
            ("SUPER_AI_REJECT",     "🤖 AI Scored Under Threshold"),
        ]
        BUCKET_KEYS = {b[0] for b in STAGE_BUCKETS}

        rejection_file = os.path.join(
            "rejection_data",
            f"rejections_{_date.today().isoformat()}.json"
        )
        if not os.path.exists(rejection_file):
            return ""

        # ── Read and filter records for this hour window ───────────────────────
        records_by_stage: dict = {k: [] for k, _ in STAGE_BUCKETS}
        since_dt = _dt.utcfromtimestamp(since_ts)

        try:
            with open(rejection_file, "r") as fh:
                for raw_line in fh:
                    raw_line = raw_line.strip()
                    if not raw_line:
                        continue
                    try:
                        rec = json.loads(raw_line)
                    except json.JSONDecodeError:
                        continue
                    stage = rec.get("rejection_stage", "")
                    if stage not in BUCKET_KEYS:
                        continue
                    ts_str = rec.get("timestamp", "")
                    try:
                        rec_dt = _dt.fromisoformat(ts_str)
                    except (ValueError, TypeError):
                        continue
                    if rec_dt < since_dt:
                        continue
                    mc_raw = rec.get("market_cap", 0) or rec.get("fdv", 0) or 0
                    records_by_stage[stage].append({
                        "name":       rec.get("token_name", "Unknown"),
                        "address":    rec.get("token_address", ""),
                        "time":       rec_dt.strftime("%H:%M"),
                        "reason":     rec.get("rejection_reason", "")[:150],
                        "market_cap": float(mc_raw),
                        "sort_ts":    rec_dt,
                    })
        except Exception as err:
            logger.warning(f"⚠️ Stage defer detail read error: {err}")
            return ""

        # ── Build formatted output ─────────────────────────────────────────────
        total = sum(len(v) for v in records_by_stage.values())
        if total == 0:
            return ""

        def _fmt_mc(mc: float) -> str:
            """Format market cap as $XK / $XM"""
            if mc <= 0:
                return "MC: —"
            if mc >= 1_000_000:
                return f"MC: ${mc/1_000_000:.1f}M"
            return f"MC: ${mc/1_000:.0f}K"

        title_suffix = f" — {hour_label}" if hour_label else " — this hour"
        lines = [f"📋 STAGE DEFER DETAIL{title_suffix}\n"]
        for stage_key, header in STAGE_BUCKETS:
            recs = records_by_stage.get(stage_key, [])
            if not recs:
                continue

            # ── Deduplicate by token address ──────────────────────────────────
            # Group all events for the same CA; keep the most recent reason/time
            # but show total re-defer count so repeated loops are clear.
            seen: dict = {}  # address → {name, time, reason, market_cap, count, sort_ts}
            for r in recs:
                addr = r["address"]
                if addr not in seen:
                    seen[addr] = {**r, "count": 1}
                else:
                    seen[addr]["count"] += 1
                    # Keep the most recent occurrence
                    if r["sort_ts"] > seen[addr]["sort_ts"]:
                        seen[addr]["time"]   = r["time"]
                        seen[addr]["reason"] = r["reason"]
                        if r["market_cap"] > 0:
                            seen[addr]["market_cap"] = r["market_cap"]

            unique_recs = sorted(seen.values(), key=lambda r: r["name"].lower())
            total_events = len(recs)
            unique_count  = len(unique_recs)
            header_suffix = (
                f"({unique_count} tokens, {total_events} total events)"
                if total_events != unique_count
                else f"({unique_count})"
            )
            lines.append(f"\n{header} {header_suffix}")
            lines.append("─" * 40)
            for r in unique_recs:
                re_tag = f" (×{r['count']} re-deferred)" if r["count"] > 1 else ""
                reason_short = r["reason"][:130] if r["reason"] else "—"
                lines.append(f"[{r['time']}] {r['name']}{re_tag} | {_fmt_mc(r['market_cap'])}")
                lines.append(f"  CA: {r['address']}")
                lines.append(f"  {reason_short}")
        return "\n".join(lines)

    # ===== DATABASE LOGGING METHODS =====
    # All metrics now persisted in PostgreSQL for durability
    
    def log_discovery(self, count: int):
        """Log discovered tokens count to PostgreSQL"""
        metrics_db.increment_counter('discovered', count)
    
    def log_pipeline_entry(self, token_stage: str, pipeline_path: str):
        """Log pipeline entry with stage distribution and path split to PostgreSQL"""
        metrics_db.log_pipeline_entry(token_stage, pipeline_path)

    def log_volume_passed(self, count: int = 1):
        """Log tokens that passed volume screening to PostgreSQL"""
        metrics_db.increment_counter('validation_passed', count)
    
    def log_security_passed(self):
        """Log security verification passed to PostgreSQL"""
        metrics_db.increment_counter('security_passed', 1)
    
    def log_social_passed(self):
        """Log social verification passed to PostgreSQL"""
        metrics_db.increment_counter('social_passed', 1)
    
    def log_ai_analyzed(self, signal_type: str):
        """Log AI analysis to PostgreSQL (tracks all AI-analyzed tokens regardless of send status)"""
        metrics_db.increment_counter('ai_analyzed', 1)

    def log_ai_agent_eval(self, decision: str, tp_mode: str = None):
        """Log AI agent evaluation decision (BUY/WAIT/SKIP) to PostgreSQL"""
        metrics_db.increment_counter('ai_agent_evals', 1)
        if decision == 'BUY':
            metrics_db.increment_counter('ai_agent_buys', 1)
            if tp_mode:
                metrics_db.increment_counter(f'ai_tp_mode_{tp_mode.lower()}', 1)
        elif decision == 'WAIT':
            metrics_db.increment_counter('ai_agent_waits', 1)
        elif decision == 'SKIP':
            metrics_db.increment_counter('ai_agent_skips', 1)
    
    def log_signal_sent(self, signal_type: str):
        """
        Log signal sent to PostgreSQL after successful Telegram delivery.
        This increments buy_signals/learning_signals counters only for actually sent signals.
        Args:
            signal_type: The signal type (SNIPER, HIGH_CONVICTION, EARLY_ENTRY, LEARNING, DATA_COLLECTION)
        """
        metrics_db.increment_counter('total_signals', 1)
        
        if signal_type in ['SNIPER', 'HIGH_CONVICTION', 'EARLY_ENTRY']:
            metrics_db.increment_counter('buy_signals', 1)
        elif signal_type in ['LEARNING', 'DATA_COLLECTION']:
            metrics_db.increment_counter('learning_signals', 1)
    
    def log_tp_signal(self):
        """Log take-profit signal to PostgreSQL"""
        metrics_db.increment_counter('tp_signals', 1)
    
    def log_sell_signal(self):
        """Log sell signal to PostgreSQL"""
        metrics_db.increment_counter('sell_signals', 1)
    
    def log_token_roi(self, token_name: str, roi_percent: float):
        """Log token ROI for exit signals (TP/SELL)"""
        try:
            logger.info(f"📊 Recording ROI: {token_name} at {roi_percent:+.1f}%")
            # Store ROI data in PostgreSQL for performance tracking
            # This helps track average exit ROI and improve AI learning
            metrics_db.log_exit_roi(token_name, roi_percent)
        except Exception as e:
            logger.error(f"❌ Failed to log token ROI: {e}")


# Global instance - state_manager will be injected after initialization in start_bot.py
berlin_scheduler = BerlinHourlyScheduler(state_manager=None)

"""
Task #18: Signal Outcome Tracker (Buy Signal Judge)

Records every BUY signal at the moment it fires, then independently tracks
price for up to 4 hours and assigns an outcome:

  WIN       — peak price reached >= +30% above entry
  LOSS      — price dropped >= -20% below entry
  BREAKEVEN — after 4 h neither threshold was hit

This runs completely independently from the real exit-signal system so it
measures raw post-signal price action, not our exit timing.
"""

import logging
from datetime import datetime, timedelta
from typing import Optional

import aiohttp

logger = logging.getLogger(__name__)

WIN_THRESHOLD_PCT  =  30.0   # peak_roi >= +30 % → WIN
LOSS_THRESHOLD_PCT = -20.0   # trough_roi <= -20 % → LOSS
TRACKING_HOURS     =   4.0   # resolve after 4 h of tracking


class SignalOutcomeTracker:
    """
    Singleton — import the module-level `signal_outcome_tracker` instance.
    """

    def log_buy_signal(self, token_data: dict) -> None:
        """
        Write one SignalOutcome row for a BUY signal.
        Silently swallows all exceptions — must never block signal delivery.
        """
        try:
            from app import db
            from models import SignalOutcome

            address = (
                token_data.get("address")
                or token_data.get("mint")
                or token_data.get("token_address")
                or ""
            )
            name = token_data.get("name", "Unknown") or "Unknown"

            # Apr 21, 2026: Added `price_at_signal` to the candidate field list.
            # The AI-agent BUY path (active since Apr 6) populates `price_at_signal`
            # in the unified_sender token_data payload but does NOT set the legacy
            # `price` / `price_usd` / `priceUsd` keys. As a result `price` resolved
            # to 0.0 and every BUY since Apr 6 silently skipped the write,
            # producing the empty signal_outcomes table observed on Apr 21.
            # Also upgraded the price<=0 log from debug→warning so future
            # field-name drift is visible in production INFO logs.
            price = float(
                token_data.get("price")
                or token_data.get("price_usd")
                or token_data.get("priceUsd")
                or token_data.get("price_at_signal")
                or token_data.get("entry_price")
                or token_data.get("current_price")
                or 0.0
            )
            if price <= 0:
                logger.warning(
                    "[SignalOutcome] Skipping %s — no usable entry price in "
                    "token_data (keys=%s)",
                    name, sorted(list(token_data.keys()))[:25]
                )
                return

            record = SignalOutcome(
                token_address=address[:64],
                token_name=name[:200],
                token_symbol=str(token_data.get("symbol", "") or "")[:50],
                entry_price=price,
                signal_tier=str(token_data.get("signal_tier", "") or "")[:30],
                entry_type=str(token_data.get("entry_type", "") or "")[:30],
                entry_score=_safe_int(token_data.get("entry_score")),
                conviction_score=_safe_int(token_data.get("conviction_score")),
                ai_confidence=_safe_float(
                    token_data.get("ai_confidence") or token_data.get("confidence_score")
                ),
                lifecycle_stage=str(
                    token_data.get("token_stage")
                    or token_data.get("lifecycle_stage")
                    or token_data.get("chart_stage")
                    or ""
                )[:50],
                tracking_prices_json=[],
            )
            db.session.add(record)
            db.session.commit()
            logger.debug("[SignalOutcome] Logged BUY for %s @ %.8f", name, price)

        except Exception as exc:
            logger.debug("[SignalOutcome] log_buy_signal non-fatal: %s", exc)
            try:
                from app import db
                db.session.rollback()
            except Exception:
                pass

    async def check_signal_outcomes(self) -> None:
        """Alias for check_pending_outcomes() — spec-aligned name."""
        return await self.check_pending_outcomes()

    async def check_pending_outcomes(self) -> None:
        """
        Run every 30 minutes.  For each pending (unresolved) SignalOutcome:
          1. Fetch current price via DexScreener.
          2. Append price snapshot to tracking_prices_json.
          3. Compute running peak_roi and trough_roi.
          4. If early-WIN or early-LOSS threshold crossed → resolve immediately.
          5. If record is >= 4 h old → resolve with BREAKEVEN (or WIN/LOSS if hit).
        """
        try:
            from app import db
            from models import SignalOutcome

            now = datetime.utcnow()
            pending = db.session.query(SignalOutcome).filter(
                SignalOutcome.outcome.is_(None),
                SignalOutcome.token_address.isnot(None),
                SignalOutcome.entry_price.isnot(None),
            ).all()

            for record in pending:
                try:
                    age_h = (now - record.created_at).total_seconds() / 3600.0

                    # Try to get a fresh price snapshot
                    current_price = await self._fetch_current_price(record.token_address)

                    tracking = list(record.tracking_prices_json or [])
                    if current_price:
                        tracking.append({"ts": now.isoformat(), "price": current_price})
                        record.tracking_prices_json = tracking

                    # Compute peak/trough from all historical snapshots
                    all_rois = [
                        (p["price"] - record.entry_price) / record.entry_price * 100.0
                        for p in tracking
                        if p.get("price") and record.entry_price
                    ]

                    roi_now = (
                        (current_price - record.entry_price) / record.entry_price * 100.0
                        if current_price else (all_rois[-1] if all_rois else 0.0)
                    )
                    peak   = max(all_rois) if all_rois else roi_now
                    trough = min(all_rois) if all_rois else roi_now
                    record.peak_roi   = peak
                    record.trough_roi = trough

                    should_resolve = False
                    outcome = "BREAKEVEN"
                    if peak >= WIN_THRESHOLD_PCT:
                        outcome = "WIN"
                        should_resolve = True
                    elif trough <= LOSS_THRESHOLD_PCT:
                        outcome = "LOSS"
                        should_resolve = True
                    elif age_h >= TRACKING_HOURS:
                        # Expire even if price fetch failed — use best available data
                        outcome = "BREAKEVEN"
                        should_resolve = True

                    if should_resolve:
                        record.outcome      = outcome
                        record.exit_roi     = round(roi_now, 2)
                        record.hold_minutes = int(age_h * 60)
                        record.resolved_at  = now
                        logger.info(
                            "[SignalOutcome] %s → %s | peak=%+.1f%% trough=%+.1f%% hold=%dmin",
                            record.token_name, outcome, peak, trough, record.hold_minutes
                        )

                    db.session.commit()

                except Exception as rec_exc:
                    logger.debug(
                        "[SignalOutcome] Record %s error: %s", record.id, rec_exc
                    )
                    db.session.rollback()

        except Exception as exc:
            logger.debug("[SignalOutcome] check_pending_outcomes error: %s", exc)

    def get_hourly_win_rate_snippet(self) -> str:
        """
        Returns a multi-line win-rate block for the Berlin hourly report.

        Shows outcomes resolved in the last hour, broken down by:
          • Signal tier   (STRONG_BUY / BUY / SPECULATIVE)
          • Entry type    (SUPPORT / BREAKOUT / TREND)

        Always returns a block (N/A when no data).
        """
        try:
            from app import db
            from models import SignalOutcome

            since   = datetime.utcnow() - timedelta(hours=1)
            records = db.session.query(SignalOutcome).filter(
                SignalOutcome.resolved_at >= since,
                SignalOutcome.outcome.isnot(None),
            ).all()

            header = "📈 SIGNAL OUTCOMES (4h tracker, last hour)"

            if not records:
                return "\n".join([
                    header,
                    "",
                    "Win Rate: N/A — no signals resolved in last hour",
                ])

            total   = len(records)
            wins    = sum(1 for r in records if r.outcome == "WIN")
            rois    = [r.exit_roi for r in records if r.exit_roi is not None]
            avg_roi = sum(rois) / len(rois) if rois else 0.0
            win_pct = wins / total * 100 if total else 0

            flag = " ⚠️" if win_pct < 60 else ""

            lines = [
                header,
                "",
                f"Win Rate: {win_pct:.0f}% ({wins}/{total}) | avg ROI: {avg_roi:+.1f}%{flag}",
                "",
            ]

            tier_order = ["STRONG_BUY", "BUY", "SPECULATIVE"]
            tier_lines = []
            for tier in tier_order:
                t_recs = [r for r in records if (r.signal_tier or "") == tier]
                if not t_recs:
                    continue
                t_wins = sum(1 for r in t_recs if r.outcome == "WIN")
                t_rois = [r.exit_roi for r in t_recs if r.exit_roi is not None]
                t_avg  = sum(t_rois) / len(t_rois) if t_rois else 0.0
                label  = tier.replace("_", " ")
                tier_lines.append(
                    f"  {label}: {t_wins}/{len(t_recs)} wins | avg {t_avg:+.1f}%"
                )
            if tier_lines:
                lines.append("By tier:")
                lines.extend(tier_lines)
                lines.append("")

            etype_order = ["BREAKOUT", "SUPPORT", "TREND"]
            etype_lines = []
            for et in etype_order:
                e_recs = [r for r in records if (r.entry_type or "") == et]
                if not e_recs:
                    continue
                e_wins = sum(1 for r in e_recs if r.outcome == "WIN")
                e_rois = [r.exit_roi for r in e_recs if r.exit_roi is not None]
                e_avg  = sum(e_rois) / len(e_rois) if e_rois else 0.0
                etype_lines.append(
                    f"  {et}: {e_wins}/{len(e_recs)} wins | avg {e_avg:+.1f}%"
                )
            if etype_lines:
                lines.append("By entry type:")
                lines.extend(etype_lines)

            return "\n".join(lines)

        except Exception as exc:
            logger.debug("[SignalOutcome] get_hourly_win_rate_snippet error: %s", exc)
            return "📈 SIGNAL OUTCOMES — N/A (error)"

    async def _fetch_current_price(self, token_address: str) -> Optional[float]:
        """DexPaprika first, DexScreener fallback — same pattern as defer_audit_system."""
        try:
            from dexpaprika_adapter import dexpaprika
            price_data = await dexpaprika.get_token_price(token_address)
            if price_data and float(price_data.get("price_usd", 0)) > 0:
                return float(price_data["price_usd"])
        except Exception:
            pass

        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10)
            ) as session:
                url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        pairs = data.get("pairs") or []
                        if pairs:
                            p = float(pairs[0].get("priceUsd", 0) or 0)
                            if p > 0:
                                return p
        except Exception:
            pass

        return None


def _safe_int(val) -> Optional[int]:
    try:
        return int(val) if val is not None else None
    except (TypeError, ValueError):
        return None


def _safe_float(val) -> Optional[float]:
    try:
        return float(val) if val is not None else None
    except (TypeError, ValueError):
        return None


signal_outcome_tracker = SignalOutcomeTracker()

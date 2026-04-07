import json
import logging
import time
from datetime import datetime, date

logger = logging.getLogger(__name__)

_MAX_RETRIES = 3
_RETRY_DELAY = 1.0


def _do_insert(ai_result, data_packet, evaluation_type, evaluation_number, wait_token_id, previous_decision_id, data_collection_ms):
    from app import db
    from models import AIDecision, AISystemMetrics

    tq = ai_result.get('token_quality', {})
    et = ai_result.get('entry_timing', {})
    market = data_packet.get('market', {})
    holders = data_packet.get('holders', {})
    social = data_packet.get('social', {})
    technical = data_packet.get('technical', {})
    token = data_packet.get('token', {})

    ai_call_ms = ai_result.get('_ai_call_ms', 0)
    total_ms = data_collection_ms + ai_call_ms

    decision_record = AIDecision(
        token_address=token.get('address', ''),
        token_name=token.get('name', ''),
        token_symbol=token.get('symbol', ''),
        decision=ai_result.get('decision', 'SKIP'),
        confidence=ai_result.get('confidence', 0),
        token_quality_score=tq.get('score'),
        token_quality_grade=tq.get('grade'),
        entry_timing_score=et.get('score'),
        entry_timing_grade=et.get('grade'),
        position_size=ai_result.get('position_size'),
        reasoning=ai_result.get('reasoning', ''),
        quality_strengths=json.dumps(tq.get('strengths', [])),
        quality_weaknesses=json.dumps(tq.get('weaknesses', [])),
        timing_structure=et.get('structure', ''),
        timing_momentum=et.get('momentum', ''),
        risk_reward=et.get('risk_reward', ''),
        market_cap=market.get('market_cap'),
        liquidity=market.get('liquidity'),
        volume_24h=market.get('volume_24h'),
        volume_5m=market.get('volume_5m'),
        price_at_eval=market.get('price'),
        age_hours=market.get('age_hours'),
        holder_count=holders.get('count'),
        top10_concentration=holders.get('top10_concentration'),
        social_score=social.get('social_score'),
        rsi=technical.get('rsi'),
        trend_direction=data_packet.get('timeframe_trends', {}).get('5m', {}).get('trend'),
        evaluation_type=evaluation_type,
        evaluation_number=evaluation_number,
        wait_token_id=wait_token_id,
        previous_decision_id=previous_decision_id,
        data_collection_ms=data_collection_ms,
        ai_call_ms=ai_call_ms,
        total_latency_ms=total_ms,
        model_used=ai_result.get('_model'),
        prompt_version=ai_result.get('_prompt_version'),
        api_cost_usd=ai_result.get('_api_cost', 0),
    )

    db.session.add(decision_record)
    db.session.flush()

    _update_daily_metrics(ai_result, decision_record.id)

    db.session.commit()

    token = data_packet.get('token', {})
    logger.info(
        f"AI_LOG: {token.get('symbol', '?')} → {ai_result.get('decision')} "
        f"(id={decision_record.id}, {total_ms}ms)"
    )
    return decision_record.id


def log_decision(ai_result, data_packet, evaluation_type='NEW', evaluation_number=1, wait_token_id=None, previous_decision_id=None, data_collection_ms=0):
    from app import db
    last_err = None
    for attempt in range(_MAX_RETRIES):
        try:
            return _do_insert(ai_result, data_packet, evaluation_type, evaluation_number, wait_token_id, previous_decision_id, data_collection_ms)
        except Exception as e:
            last_err = e
            try:
                db.session.rollback()
            except Exception:
                pass
            _is_conn_err = any(s in str(e).lower() for s in ['ssl', 'connection', 'closed unexpectedly', 'operational'])
            if _is_conn_err and attempt < _MAX_RETRIES - 1:
                logger.warning(f"AI_LOG_RETRY: attempt {attempt+1}/{_MAX_RETRIES} — {str(e)[:80]}")
                try:
                    db.engine.dispose()
                except Exception:
                    pass
                time.sleep(_RETRY_DELAY * (attempt + 1))
            else:
                break
    logger.error(f"AI_LOG_ERROR: {last_err}")
    return None


def _update_daily_metrics(ai_result, decision_id):
    from app import db
    from models import AISystemMetrics

    today = date.today()
    metrics = AISystemMetrics.query.filter_by(date=today).first()

    if not metrics:
        metrics = AISystemMetrics(
            date=today,
            prompt_version=ai_result.get('_prompt_version'),
        )
        db.session.add(metrics)

    metrics.total_evaluations = (metrics.total_evaluations or 0) + 1
    metrics.total_api_calls = (metrics.total_api_calls or 0) + 1
    metrics.total_api_cost_usd = round((metrics.total_api_cost_usd or 0) + (ai_result.get('_api_cost', 0)), 4)

    decision = ai_result.get('decision')
    if decision == 'BUY':
        metrics.buy_count = (metrics.buy_count or 0) + 1
    elif decision == 'WAIT':
        metrics.wait_count = (metrics.wait_count or 0) + 1
    else:
        metrics.skip_count = (metrics.skip_count or 0) + 1

    latency = ai_result.get('_ai_call_ms', 0) + (ai_result.get('_data_ms', 0))
    if latency > 0:
        if metrics.max_total_latency_ms is None or latency > metrics.max_total_latency_ms:
            metrics.max_total_latency_ms = latency
        if metrics.avg_total_latency_ms is None:
            metrics.avg_total_latency_ms = latency
        else:
            n = metrics.total_evaluations
            metrics.avg_total_latency_ms = int(
                (metrics.avg_total_latency_ms * (n - 1) + latency) / n
            )

    metrics.updated_at = datetime.utcnow()


def log_outcome(decision_id, roi_1h=None, roi_4h=None, roi_24h=None, category=None):
    try:
        from app import db
        from models import AIDecision

        decision = AIDecision.query.get(decision_id)
        if not decision:
            return False

        if roi_1h is not None:
            decision.outcome_roi_1h = roi_1h
        if roi_4h is not None:
            decision.outcome_roi_4h = roi_4h
        if roi_24h is not None:
            decision.outcome_roi_24h = roi_24h
        if category:
            decision.outcome_category = category
        decision.outcome_updated_at = datetime.utcnow()

        db.session.commit()
        return True

    except Exception as e:
        logger.error(f"AI_OUTCOME_LOG_ERROR: {e}")
        try:
            from app import db
            db.session.rollback()
        except:
            pass
        return False


def get_daily_summary(target_date=None):
    try:
        from models import AISystemMetrics
        if target_date is None:
            target_date = date.today()
        return AISystemMetrics.query.filter_by(date=target_date).first()
    except Exception as e:
        logger.error(f"AI_SUMMARY_ERROR: {e}")
        return None

import json
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)

MAX_QUEUE_SIZE = 15
MAX_WAIT_MINUTES = 30
MAX_EVALUATIONS = 3
MIN_EVAL_SPACING_SECONDS = 180

_wait_queue: Dict[str, Dict[str, Any]] = {}


def _parse_triggers(trigger_json):
    if isinstance(trigger_json, str):
        return json.loads(trigger_json)
    return trigger_json


def _parse_invalidation(inv_json):
    if isinstance(inv_json, str):
        try:
            return json.loads(inv_json)
        except:
            return {'price': float(inv_json)}
    return inv_json if inv_json else {}


def add_token(token_address, ai_result, token_data, decision_id):
    from app import db
    from models import AIWaitQueue

    if token_address in _wait_queue:
        logger.info(f"WAIT_QUEUE: {token_address} already in queue, skipping add")
        return None

    if len(_wait_queue) >= MAX_QUEUE_SIZE:
        evicted = _evict_lowest_priority()
        if not evicted:
            logger.warning(f"WAIT_QUEUE: Full ({MAX_QUEUE_SIZE}), cannot add {token_data.get('symbol', '?')}")
            return None

    watch_details = ai_result.get('watch_details', {})
    triggers = watch_details.get('triggers', [])
    invalidation_price = watch_details.get('invalidation_price')
    max_wait_min = watch_details.get('max_wait_min', MAX_WAIT_MINUTES)

    priority = (ai_result.get('token_quality', {}).get('score', 0) * 0.6 +
                ai_result.get('entry_timing', {}).get('score', 0) * 0.4)

    now = datetime.utcnow()
    max_wait = now + timedelta(minutes=min(max_wait_min, MAX_WAIT_MINUTES))

    try:
        db_entry = AIWaitQueue(
            token_address=token_address,
            token_name=token_data.get('name', ''),
            token_symbol=token_data.get('symbol', ''),
            status='WAITING',
            priority_score=priority,
            initial_decision_id=decision_id,
            latest_decision_id=decision_id,
            trigger_conditions=json.dumps(triggers),
            invalidation_condition=json.dumps({'price': invalidation_price}) if invalidation_price else None,
            evaluation_count=1,
            price_at_creation=token_data.get('price', ai_result.get('entry_timing', {}).get('_price', 0)),
            current_price=token_data.get('price', 0),
            created_at=now,
            max_wait_until=max_wait,
            last_evaluation_at=now,
        )
        db.session.add(db_entry)
        db.session.commit()

        _wait_queue[token_address] = {
            'db_id': db_entry.id,
            'symbol': token_data.get('symbol', ''),
            'name': token_data.get('name', ''),
            'triggers': triggers,
            'invalidation_price': invalidation_price,
            'priority': priority,
            'evaluation_count': 1,
            'max_wait_until': max_wait,
            'last_evaluation_at': now,
            'latest_decision_id': decision_id,
            'latest_eval': {
                'decision': ai_result.get('decision'),
                'reasoning': ai_result.get('reasoning'),
                'price_at_eval': token_data.get('price', 0),
                'evaluation_number': 1,
            },
            'token_data': token_data,
            'social_data': ai_result.get('_social_snapshot'),
        }

        logger.info(
            f"WAIT_QUEUE_ADD: {token_data.get('symbol', '?')} "
            f"(priority={priority:.0f}, triggers={len(triggers)}, "
            f"expires={max_wait.strftime('%H:%M')}) "
            f"[{len(_wait_queue)}/{MAX_QUEUE_SIZE}]"
        )
        return db_entry.id

    except Exception as e:
        logger.error(f"WAIT_QUEUE_ADD_ERROR: {e}")
        try:
            db.session.rollback()
        except:
            pass
        return None


def _evict_lowest_priority():
    if not _wait_queue:
        return False

    lowest_addr = min(_wait_queue, key=lambda a: _wait_queue[a].get('priority', 0))
    resolve(lowest_addr, 'EVICTED')
    logger.info(f"WAIT_QUEUE_EVICT: {_wait_queue.get(lowest_addr, {}).get('symbol', lowest_addr)}")
    return True


def check_all_triggers(current_prices=None):
    triggered = []
    now = datetime.utcnow()

    for address, entry in list(_wait_queue.items()):
        if entry.get('evaluation_count', 0) >= MAX_EVALUATIONS:
            continue

        last_eval = entry.get('last_evaluation_at')
        if last_eval and (now - last_eval).total_seconds() < MIN_EVAL_SPACING_SECONDS:
            continue

        current_price = None
        if current_prices and address in current_prices:
            current_price = current_prices[address]

        if current_price is None:
            continue

        inv_price = entry.get('invalidation_price')
        if inv_price and current_price < inv_price:
            resolve(address, 'INVALIDATED')
            logger.info(f"WAIT_INVALIDATED: {entry.get('symbol')} price={current_price} < inv={inv_price}")
            continue

        triggers = entry.get('triggers', [])
        fired_trigger = None

        for trigger in triggers:
            trigger_type = trigger.get('type')
            trigger_price = trigger.get('price')

            if trigger_type == 'breakout_above' and trigger_price and current_price > trigger_price:
                fired_trigger = trigger
                break
            elif trigger_type == 'pullback_to' and trigger_price and current_price <= trigger_price * 1.02:
                fired_trigger = trigger
                break
            elif trigger_type == 'volume_expansion':
                pass
            elif trigger_type == 'higher_high' and trigger_price and current_price > trigger_price:
                fired_trigger = trigger
                break
            elif trigger_type == 'consolidation_break' and trigger_price and current_price > trigger_price:
                fired_trigger = trigger
                break

        if fired_trigger:
            triggered.append({
                'address': address,
                'entry': entry,
                'trigger': fired_trigger,
                'current_price': current_price,
            })

    triggered.sort(key=lambda t: t['entry'].get('priority', 0), reverse=True)
    return triggered


def update_after_reeval(token_address, ai_result, new_decision_id):
    from app import db
    from models import AIWaitQueue

    if token_address not in _wait_queue:
        return

    entry = _wait_queue[token_address]
    now = datetime.utcnow()

    entry['evaluation_count'] = entry.get('evaluation_count', 0) + 1
    entry['last_evaluation_at'] = now
    entry['latest_decision_id'] = new_decision_id

    if ai_result.get('decision') == 'WAIT':
        new_watch = ai_result.get('watch_details', {})
        if new_watch.get('triggers'):
            entry['triggers'] = new_watch['triggers']
        if new_watch.get('invalidation_price'):
            entry['invalidation_price'] = new_watch['invalidation_price']

        entry['latest_eval'] = {
            'decision': 'WAIT',
            'reasoning': ai_result.get('reasoning'),
            'price_at_eval': entry.get('token_data', {}).get('price', 0),
            'evaluation_number': entry['evaluation_count'],
        }

    try:
        db_entry = AIWaitQueue.query.get(entry['db_id'])
        if db_entry:
            db_entry.evaluation_count = entry['evaluation_count']
            db_entry.last_evaluation_at = now
            db_entry.latest_decision_id = new_decision_id
            if ai_result.get('decision') == 'WAIT':
                new_watch = ai_result.get('watch_details', {})
                if new_watch.get('triggers'):
                    db_entry.trigger_conditions = json.dumps(new_watch['triggers'])
                if new_watch.get('invalidation_price'):
                    db_entry.invalidation_condition = json.dumps({'price': new_watch['invalidation_price']})
            db.session.commit()
    except Exception as e:
        logger.error(f"WAIT_QUEUE_UPDATE_ERROR: {e}")
        try:
            db.session.rollback()
        except:
            pass


def resolve(token_address, reason):
    from app import db
    from models import AIWaitQueue, AISystemMetrics
    from datetime import date

    entry = _wait_queue.pop(token_address, None)

    try:
        if entry and entry.get('db_id'):
            db_entry = AIWaitQueue.query.get(entry['db_id'])
            if db_entry:
                db_entry.status = reason
                db_entry.resolution_reason = reason
                db_entry.resolved_at = datetime.utcnow()

        today = date.today()
        metrics = AISystemMetrics.query.filter_by(date=today).first()
        if metrics:
            if reason in ('CONVERTED_BUY', 'BUY_SIGNAL'):
                metrics.wait_to_buy_conversions = (metrics.wait_to_buy_conversions or 0) + 1
            elif reason == 'EXPIRED':
                metrics.wait_expired = (metrics.wait_expired or 0) + 1
            elif reason == 'INVALIDATED':
                metrics.wait_invalidated = (metrics.wait_invalidated or 0) + 1

        db.session.commit()
    except Exception as e:
        logger.error(f"WAIT_QUEUE_RESOLVE_ERROR: {e}")
        try:
            db.session.rollback()
        except:
            pass

    symbol = entry.get('symbol', token_address[:8]) if entry else token_address[:8]
    logger.info(f"WAIT_QUEUE_RESOLVE: {symbol} → {reason} [{len(_wait_queue)}/{MAX_QUEUE_SIZE}]")


def cleanup_expired():
    now = datetime.utcnow()
    expired = []

    for address, entry in list(_wait_queue.items()):
        max_wait = entry.get('max_wait_until')
        if max_wait and now > max_wait:
            expired.append(address)

        if entry.get('evaluation_count', 0) >= MAX_EVALUATIONS:
            latest = entry.get('latest_eval', {})
            if latest.get('decision') != 'BUY':
                expired.append(address)

    for address in set(expired):
        entry = _wait_queue.get(address, {})
        if entry.get('evaluation_count', 0) >= MAX_EVALUATIONS:
            resolve(address, 'MAX_EVALS_SKIP')
        else:
            resolve(address, 'EXPIRED')


def rebuild_from_db():
    global _wait_queue
    try:
        from models import AIWaitQueue
        active = AIWaitQueue.query.filter_by(status='WAITING').all()
        now = datetime.utcnow()
        rebuilt = 0
        expired_count = 0

        for entry in active:
            if entry.max_wait_until and now > entry.max_wait_until:
                entry.status = 'EXPIRED'
                entry.resolution_reason = 'EXPIRED'
                entry.resolved_at = now
                expired_count += 1
                continue

            triggers = json.loads(entry.trigger_conditions) if entry.trigger_conditions else []
            inv = json.loads(entry.invalidation_condition) if entry.invalidation_condition else {}

            _wait_queue[entry.token_address] = {
                'db_id': entry.id,
                'symbol': entry.token_symbol or '',
                'name': entry.token_name or '',
                'triggers': triggers,
                'invalidation_price': inv.get('price'),
                'priority': entry.priority_score or 0,
                'evaluation_count': entry.evaluation_count or 1,
                'max_wait_until': entry.max_wait_until,
                'last_evaluation_at': entry.last_evaluation_at,
                'latest_decision_id': entry.latest_decision_id,
                'latest_eval': {
                    'decision': 'WAIT',
                    'evaluation_number': entry.evaluation_count or 1,
                    'price_at_eval': entry.current_price,
                },
                'token_data': {
                    'name': entry.token_name or '',
                    'symbol': entry.token_symbol or '',
                    'price': entry.current_price,
                },
            }
            rebuilt += 1

        from app import db
        db.session.commit()
        logger.info(f"WAIT_QUEUE_REBUILD: {rebuilt} active, {expired_count} expired on restart")
        return rebuilt

    except Exception as e:
        logger.error(f"WAIT_QUEUE_REBUILD_ERROR: {e}")
        return 0


def get_queue_status():
    return {
        'active_count': len(_wait_queue),
        'max_size': MAX_QUEUE_SIZE,
        'tokens': [
            {
                'symbol': e.get('symbol'),
                'priority': e.get('priority'),
                'eval_count': e.get('evaluation_count'),
                'triggers': len(e.get('triggers', [])),
                'expires_in_min': max(0, int((e.get('max_wait_until', datetime.utcnow()) - datetime.utcnow()).total_seconds() / 60)),
            }
            for e in _wait_queue.values()
        ],
    }


def is_in_queue(token_address):
    return token_address in _wait_queue


def get_entry(token_address):
    return _wait_queue.get(token_address)

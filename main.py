import os
import threading
import asyncio
import json
import time
import traceback
import sys
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from simple_signal_tracker import signal_tracker

class StatusHandler(BaseHTTPRequestHandler):
    """Simple HTTP handler for bot status"""
    
    def do_GET(self):
        """Handle GET requests"""
        parsed_path = urlparse(self.path)
        
        if parsed_path.path == '/':
            self.serve_status_page()
        elif parsed_path.path == '/api/status':
            self.serve_api_status()
        else:
            self.send_error(404)
    
    def serve_status_page(self):
        """Serve status HTML page"""
        try:
            summary = signal_tracker.generate_performance_summary(days=7)
            
            # Get detailed bot status
            bot_status = get_bot_status()
            bot_healthy = is_bot_healthy()
            bot_uptime = bot_status['uptime_seconds']
            
            # Format uptime
            if bot_uptime > 0:
                uptime_hours = bot_uptime / 3600
                if uptime_hours < 1:
                    uptime_str = f"{int(bot_uptime / 60)} minutes"
                else:
                    uptime_str = f"{uptime_hours:.1f} hours"
            else:
                uptime_str = "N/A"
            
            # Status text based on actual bot state
            if bot_healthy:
                status_emoji = "✅"
                status_text = "Bot Running - CRASH-PROOF MODE"
                status_color = "#48bb78"
            elif bot_status['thread_alive'] and not bot_status['running']:
                status_emoji = "⏳"
                status_text = f"Bot Restarting (attempt #{bot_status['crash_count']})"
                status_color = "#f59e0b"
            else:
                status_emoji = "⚠️"
                status_text = "Bot Stopped"
                status_color = "#f56565"
            
            # Simple status page HTML
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>Solana Bot Status</title>
                <meta http-equiv="refresh" content="30">
                <style>
                    body {{ font-family: Arial; margin: 40px; background: #0f1419; color: white; }}
                    .card {{ background: #1a1f2e; padding: 20px; border-radius: 8px; margin: 20px 0; }}
                    .metric {{ display: inline-block; margin: 10px 20px 10px 0; }}
                    .value {{ font-size: 24px; color: #00d4ff; font-weight: bold; }}
                    .label {{ font-size: 14px; color: #a0aec0; }}
                    .status {{ color: {status_color}; }}
                </style>
            </head>
            <body>
                <h1>Solana Token Discovery Bot</h1>
                <div class="card">
                    <h2>System Status</h2>
                    <p class="status">{status_emoji} {status_text}</p>
                    <p>Uptime: {uptime_str}</p>
                    <p>Crashes this session: {bot_status['crash_count']}</p>
                    <p>Auto-restart: Enabled (50 max retries)</p>
                    <p>Crash logs: /tmp/bot_crash.log</p>
                    <p>Channel: @coincatcheraibot</p>
                    <p>Discovery Interval: 5 minutes</p>
                </div>
                
                <div class="card">
                    <h2>Signal Performance (7 days)</h2>
                    <div class="metric">
                        <div class="value">{summary.get('total_signals', 0)}</div>
                        <div class="label">Total Signals</div>
                    </div>
                    <div class="metric">
                        <div class="value">{summary.get('sniper_signals', 0)}</div>
                        <div class="label">Sniper Signals</div>
                    </div>
                    <div class="metric">
                        <div class="value">{summary.get('avg_conviction_score', 0):.1f}</div>
                        <div class="label">Avg Conviction</div>
                    </div>
                    {"<div class='metric'><div class='value' style='color: " + ("#48bb78" if summary.get('avg_roi_24h', 0) > 0 else "#f56565") + "'>" + f"{summary.get('avg_roi_24h', 0):.1f}%" + "</div><div class='label'>Avg ROI (24h)</div></div>" if summary.get('avg_roi_24h') else ""}
                </div>
                
                <div class="card">
                    <h2>Filter Criteria</h2>
                    <ul>
                        <li>Market Cap: $30K - $200K</li>
                        <li>5-min Volume: $2K+</li>
                        <li>Token Age: 45min - 72 hours</li>
                        <li>Conviction Score: 6+ (Early Entry), 10+ (Sniper)</li>
                    </ul>
                </div>
            </body>
            </html>
            """
            
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            self.wfile.write(html.encode())
            
        except Exception as e:
            self.send_error(500, f"Status Error: {e}")
    
    def serve_api_status(self):
        """Serve API status JSON"""
        try:
            summary = signal_tracker.generate_performance_summary(days=7)
            bot_status = get_bot_status()
            bot_healthy = is_bot_healthy()
            
            response = {
                "status": "healthy" if bot_healthy else ("degraded" if bot_status['thread_alive'] else "stopped"),
                "bot_running": bot_status['running'],
                "bot_thread_alive": bot_status['thread_alive'],
                "uptime_seconds": bot_status['uptime_seconds'],
                "crash_count": bot_status['crash_count'],
                "last_crash_timestamp": bot_status['last_crash'],
                "crash_proof": True,
                "max_retries": 50,
                "telegram_channel": "@coincatcheraibot",
                "performance": summary
            }
            
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())
            
        except Exception as e:
            self.send_error(500, f"API Error: {e}")
    
    def log_message(self, format, *args):
        """Suppress request logging"""
        pass

def log_crash(error_msg, exc_info=None):
    """Log crashes to a dedicated crash log file"""
    crash_log_path = '/tmp/bot_crash.log'
    timestamp = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')
    
    with open(crash_log_path, 'a') as f:
        f.write(f"\n{'='*80}\n")
        f.write(f"CRASH at {timestamp}\n")
        f.write(f"{'='*80}\n")
        f.write(f"{error_msg}\n")
        if exc_info:
            f.write("\nFull Stack Trace:\n")
            f.write(exc_info)
        f.write(f"\n{'='*80}\n\n")
    
    print(f"❌ CRASH LOGGED to {crash_log_path}: {error_msg}")

def start_bot_thread():
    """
    Start the token discovery bot with auto-restart on crash.
    
    Features:
    - Automatic restart after crashes
    - Exponential backoff (30s, 60s, 120s, max 300s)
    - Detailed crash logging to /tmp/bot_crash.log
    - Max 50 restarts per session to prevent infinite loops
    """
    global _bot_actually_running, _last_crash_time, _crash_count
    restart_count = 0
    max_restarts = 50
    base_delay = 30  # Start with 30 second delay
    
    while restart_count < max_restarts:
        try:
            if restart_count > 0:
                # Bot is NOT running during backoff
                _bot_actually_running = False
                # Calculate exponential backoff delay (30s, 60s, 120s, 240s, max 300s)
                delay = min(base_delay * (2 ** (restart_count - 1)), 300)
                print(f"⏰ Waiting {delay}s before restart #{restart_count}...")
                time.sleep(delay)
            
            print(f"🚀 Starting bot (attempt #{restart_count + 1})...")
            _bot_actually_running = True  # Mark as running
            import start_bot
            asyncio.run(start_bot.main())
            
            # If we reach here, bot exited cleanly (shouldn't happen in normal operation)
            _bot_actually_running = False
            print("⚠️ Bot exited cleanly - this shouldn't happen during normal operation")
            break
            
        except KeyboardInterrupt:
            _bot_actually_running = False
            print("🛑 Bot stopped by user (Ctrl+C)")
            break
            
        except Exception as e:
            _bot_actually_running = False  # Mark as NOT running after crash
            restart_count += 1
            _crash_count = restart_count
            _last_crash_time = time.time()
            error_msg = f"Bot crashed (restart #{restart_count}/{max_restarts}): {str(e)}"
            
            # Get full stack trace
            exc_info = ''.join(traceback.format_exception(*sys.exc_info()))
            
            # Log to crash file
            log_crash(error_msg, exc_info)
            
            # Print to console
            print(f"\n{'='*80}")
            print(f"❌ {error_msg}")
            print(f"{'='*80}")
            print("Stack trace:")
            print(exc_info)
            print(f"{'='*80}\n")
            
            if restart_count >= max_restarts:
                final_msg = f"🚨 FATAL: Bot crashed {max_restarts} times - giving up"
                log_crash(final_msg)
                print(final_msg)
                print("Check /tmp/bot_crash.log for details")
                break
            
            print(f"♻️ Auto-restarting bot in {min(base_delay * (2 ** restart_count), 300)}s...")

def start_status_server():
    """Start the status web server"""
    try:
        server = HTTPServer(('0.0.0.0', 5000), StatusHandler)
        print("Status server running on http://0.0.0.0:5000")
        server.serve_forever()
    except Exception as e:
        print(f"Status server error: {e}")

# CRITICAL FIX: Ensure only ONE bot instance runs (prevents duplicate hourly reports)
# Gunicorn spawns multiple workers, each importing this file - use lock to start bot only once
import fcntl

# Module-level variable to hold the lock file handle (prevents lock from being released)
_bot_lock_file = None
_bot_thread = None
_bot_start_time = None
_bot_actually_running = False  # Tracks if asyncio.run() is actively running
_last_crash_time = None
_crash_count = 0

def is_bot_healthy():
    """Check if bot is actually running (not just thread alive)"""
    global _bot_thread, _bot_actually_running
    if _bot_thread is None:
        return False
    # Thread must be alive AND bot must be actually running (not in backoff)
    return _bot_thread.is_alive() and _bot_actually_running

def get_bot_uptime():
    """Get bot uptime in seconds"""
    global _bot_start_time
    if _bot_start_time is None:
        return 0
    return time.time() - _bot_start_time

def get_bot_status():
    """Get detailed bot status"""
    global _last_crash_time, _crash_count, _bot_actually_running
    return {
        'running': _bot_actually_running,
        'thread_alive': _bot_thread.is_alive() if _bot_thread else False,
        'crash_count': _crash_count,
        'last_crash': _last_crash_time,
        'uptime_seconds': get_bot_uptime()
    }

def start_bot_with_lock():
    """Start bot only if we can acquire the lock (prevents duplicate instances)"""
    global _bot_lock_file, _bot_thread, _bot_start_time
    lock_file_path = '/tmp/solana_bot.lock'
    try:
        _bot_lock_file = open(lock_file_path, 'w')
        # Try to acquire exclusive lock (non-blocking)
        fcntl.flock(_bot_lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        
        # We got the lock! Start the bot
        print("✅ Lock acquired - starting CRASH-PROOF bot (this worker is the master)")
        print("📝 Crash logs will be written to: /tmp/bot_crash.log")
        _bot_start_time = time.time()
        _bot_thread = threading.Thread(target=start_bot_thread, daemon=True)
        _bot_thread.start()
        
        # Keep lock file open by storing in module-level variable
        # Lock will be held until process dies
        
    except IOError:
        # Another worker already has the lock - don't start bot
        print("⏭️ Lock held by another worker - skipping bot start (prevents duplicates)")

# AUTO-START ENABLED: Start bot ONLY on deployment (Reserved VM)
# CRITICAL: Console bot completely disabled - only deployment bot runs
# Lock mechanism prevents duplicate instances across gunicorn workers
if os.getenv('REPLIT_DEPLOYMENT') or os.getenv('REPL_DEPLOYMENT') or os.getenv('IS_DEPLOYMENT'):
    print("🚀 DEPLOYMENT MODE DETECTED - Starting bot...")
    start_bot_with_lock()
else:
    print("🛑 CONSOLE MODE DETECTED - Bot startup DISABLED (deployment only)")
    print("ℹ️ This is the workspace console - bot will NOT run here")
    print("✅ Only the deployment bot on reversed VM is active")

# Create a simple app object for gunicorn compatibility
class SimpleApp:
    def __call__(self, environ, start_response):
        # Simple WSGI application for gunicorn
        path = environ.get('PATH_INFO', '/')

        # 🆕 v1.6 (Apr 22, 2026): admin route — per-setup performance breakdown
        if path == '/admin/setup_performance':
            return _serve_setup_performance(environ, start_response)

        try:
            summary = signal_tracker.generate_performance_summary(days=7)
            bot_status = get_bot_status()
            bot_healthy = is_bot_healthy()
            
            response_body = json.dumps({
                "status": "healthy" if bot_healthy else ("degraded" if bot_status['thread_alive'] else "stopped"),
                "bot_running": bot_status['running'],
                "bot_thread_alive": bot_status['thread_alive'],
                "uptime_seconds": bot_status['uptime_seconds'],
                "crash_count": bot_status['crash_count'],
                "last_crash_timestamp": bot_status['last_crash'],
                "crash_proof": True,
                "max_retries": 50,
                "telegram_channel": "@coincatcheraibot", 
                "performance": summary
            })
            
            status = '200 OK'
            headers = [('Content-type', 'application/json')]
            start_response(status, headers)
            return [response_body.encode()]
        except Exception as e:
            status = '500 Internal Server Error'
            headers = [('Content-type', 'text/plain')]
            start_response(status, headers)
            return [f"Error: {e}".encode()]


def _serve_setup_performance(environ, start_response):
    """v1.6 admin page: aggregates ExitSignal rows by (setup_type,
    lifecycle_phase) and shows sample count, win rate, average R, total R.

    Win rate is computed against realized_r (positive = win). Total R sums
    every recorded R-multiple, so partial TPs each contribute their own R
    capture — high-quality setups will show large positive total_r.
    """
    try:
        from app import app as flask_app, db
        from models import ExitSignal
        from sqlalchemy import func, case as sa_case

        with flask_app.app_context():
            q = (
                db.session.query(
                    ExitSignal.setup_type,
                    ExitSignal.lifecycle_phase,
                    func.count(ExitSignal.id).label('n'),
                    func.sum(
                        sa_case((ExitSignal.realized_r > 0, 1), else_=0)
                    ).label('wins'),
                    func.avg(ExitSignal.realized_r).label('avg_r'),
                    func.sum(ExitSignal.realized_r).label('total_r'),
                    func.min(ExitSignal.realized_r).label('worst_r'),
                    func.max(ExitSignal.realized_r).label('best_r'),
                )
                .filter(ExitSignal.realized_r.isnot(None))
                .filter(ExitSignal.setup_type.isnot(None))
                .group_by(ExitSignal.setup_type, ExitSignal.lifecycle_phase)
                .order_by(func.sum(ExitSignal.realized_r).desc())
            )
            rows = q.all()

            total_signals = (
                db.session.query(func.count(ExitSignal.id))
                .filter(ExitSignal.setup_type.isnot(None))
                .scalar()
            ) or 0

        def _r_color(r):
            if r is None:
                return '#a0aec0'
            return '#48bb78' if r > 0 else ('#f56565' if r < 0 else '#a0aec0')

        rows_html = []
        for r in rows:
            n = r.n or 0
            wins = r.wins or 0
            winrate = (wins / n * 100.0) if n else 0.0
            avg_r = r.avg_r
            total_r = r.total_r
            best_r = r.best_r
            worst_r = r.worst_r
            rows_html.append(
                f"<tr>"
                f"<td>{r.setup_type}</td>"
                f"<td>{r.lifecycle_phase or '—'}</td>"
                f"<td style='text-align:right'>{n}</td>"
                f"<td style='text-align:right'>{winrate:.1f}%</td>"
                f"<td style='text-align:right;color:{_r_color(avg_r)}'>"
                f"{(avg_r if avg_r is not None else 0):+.2f}R</td>"
                f"<td style='text-align:right;color:{_r_color(total_r)}'>"
                f"{(total_r if total_r is not None else 0):+.2f}R</td>"
                f"<td style='text-align:right;color:#48bb78'>"
                f"{(best_r if best_r is not None else 0):+.2f}R</td>"
                f"<td style='text-align:right;color:#f56565'>"
                f"{(worst_r if worst_r is not None else 0):+.2f}R</td>"
                f"</tr>"
            )

        if not rows_html:
            rows_html.append(
                "<tr><td colspan='8' style='text-align:center;padding:20px;"
                "color:#a0aec0'>No v1.6-tagged exits recorded yet. Once "
                "positions close on signals from the v1.6 prompt, this table "
                "will populate.</td></tr>"
            )

        html = f"""<!DOCTYPE html>
<html><head><title>v1.6 Setup Performance</title>
<meta http-equiv="refresh" content="60">
<style>
body {{ font-family: -apple-system, Segoe UI, Arial, sans-serif;
       margin: 30px; background: #0f1419; color: #e6e6e6; }}
h1 {{ color: #00d4ff; margin-bottom: 4px; }}
.sub {{ color: #a0aec0; margin-bottom: 20px; font-size: 13px; }}
table {{ width: 100%; border-collapse: collapse; background: #1a1f2e;
         border-radius: 8px; overflow: hidden; }}
th, td {{ padding: 10px 14px; border-bottom: 1px solid #2d3748;
          font-size: 14px; }}
th {{ background: #2d3748; color: #00d4ff; text-align: left;
      font-weight: 600; }}
tr:hover td {{ background: #232936; }}
.note {{ color: #718096; font-size: 12px; margin-top: 16px; }}
</style></head><body>
<h1>v1.6 Setup Performance</h1>
<div class="sub">Realized R-multiples grouped by setup &times; lifecycle phase.
Total v1.6-tagged exits: <b>{total_signals}</b>. Auto-refreshes every 60s.</div>
<table>
  <thead><tr>
    <th>Setup</th><th>Phase</th><th>N</th><th>Win&nbsp;%</th>
    <th>Avg&nbsp;R</th><th>Total&nbsp;R</th><th>Best&nbsp;R</th><th>Worst&nbsp;R</th>
  </tr></thead>
  <tbody>{''.join(rows_html)}</tbody>
</table>
<div class="note">
  Sorted by Total R descending. R = (exit_price &minus; planned_entry) /
  (planned_entry &minus; planned_stop). Each ExitSignal row contributes its
  own R-capture, so partial TPs each count.
</div>
</body></html>"""

        body = html.encode('utf-8')
        start_response('200 OK', [
            ('Content-type', 'text/html; charset=utf-8'),
            ('Content-length', str(len(body))),
        ])
        return [body]
    except Exception as e:
        traceback.print_exc()
        body = f"setup_performance error: {e}".encode('utf-8')
        start_response('500 Internal Server Error',
                       [('Content-type', 'text/plain'),
                        ('Content-length', str(len(body)))])
        return [body]

app = SimpleApp()

if __name__ == '__main__':
    start_status_server()
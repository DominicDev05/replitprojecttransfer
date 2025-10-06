import os
import threading
import asyncio
import json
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
            
            # Simple status page HTML
            html = f"""
            <!DOCTYPE html>
            <html>
            <head>
                <title>Solana Bot Status</title>
                <style>
                    body {{ font-family: Arial; margin: 40px; background: #0f1419; color: white; }}
                    .card {{ background: #1a1f2e; padding: 20px; border-radius: 8px; margin: 20px 0; }}
                    .metric {{ display: inline-block; margin: 10px 20px 10px 0; }}
                    .value {{ font-size: 24px; color: #00d4ff; font-weight: bold; }}
                    .label {{ font-size: 14px; color: #a0aec0; }}
                    .status {{ color: #48bb78; }}
                </style>
            </head>
            <body>
                <h1>Solana Token Discovery Bot</h1>
                <div class="card">
                    <h2>System Status</h2>
                    <p class="status">✅ Bot Running - Telegram Delivery Active</p>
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
            response = {
                "status": "running",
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

def start_bot_thread():
    """Start the token discovery bot in a separate thread"""
    try:
        import start_bot
        asyncio.run(start_bot.main())
    except Exception as e:
        print(f"Bot error: {e}")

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

def start_bot_with_lock():
    """Start bot only if we can acquire the lock (prevents duplicate instances)"""
    global _bot_lock_file
    lock_file_path = '/tmp/solana_bot.lock'
    try:
        _bot_lock_file = open(lock_file_path, 'w')
        # Try to acquire exclusive lock (non-blocking)
        fcntl.flock(_bot_lock_file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        
        # We got the lock! Start the bot
        print("✅ Lock acquired - starting bot (this worker is the master)")
        bot_thread = threading.Thread(target=start_bot_thread, daemon=True)
        bot_thread.start()
        
        # Keep lock file open by storing in module-level variable
        # Lock will be held until process dies
        
    except IOError:
        # Another worker already has the lock - don't start bot
        print("⏭️ Lock held by another worker - skipping bot start (prevents duplicates)")

# Start bot with lock protection
start_bot_with_lock()

# Create a simple app object for gunicorn compatibility
class SimpleApp:
    def __call__(self, environ, start_response):
        # Simple WSGI application for gunicorn
        try:
            summary = signal_tracker.generate_performance_summary(days=7)
            response_body = json.dumps({
                "status": "running",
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

app = SimpleApp()

if __name__ == '__main__':
    start_status_server()
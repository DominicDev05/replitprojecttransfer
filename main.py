import os
import logging
from flask import Flask, render_template, jsonify
from simple_signal_tracker import signal_tracker
import asyncio

# Setup logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

# Create Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev-key-change-in-production")

@app.route('/')
def dashboard():
    """Main dashboard showing signal performance"""
    try:
        # Get performance summary
        summary = signal_tracker.generate_performance_summary(days=7)
        top_performers = signal_tracker.get_top_performers(timeframe='24h', limit=5)
        
        return render_template('dashboard.html', 
                             summary=summary, 
                             top_performers=top_performers)
    except Exception as e:
        logger.error(f"Dashboard error: {e}")
        return f"Dashboard Error: {e}", 500

@app.route('/api/signals')
def api_signals():
    """API endpoint for signal data"""
    try:
        summary = signal_tracker.generate_performance_summary(days=7)
        return jsonify(summary)
    except Exception as e:
        logger.error(f"API error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/update-signals')
def api_update_signals():
    """API endpoint to trigger signal updates"""
    try:
        # Run async update in sync context
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        updated_count = loop.run_until_complete(signal_tracker.update_all_active_signals())
        loop.close()
        
        return jsonify({"updated_signals": updated_count})
    except Exception as e:
        logger.error(f"Update error: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
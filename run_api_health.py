"""
Run API Health Dashboard

This script runs the standalone API health dashboard.
"""

from api_health import app

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
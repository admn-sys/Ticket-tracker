# College Bug Tracker - Starter (Flask + SQLite)

Lightweight LAN-facing bug tracker for testing your college management software.

## Quick start

1. Create and activate a virtualenv:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. Create upload dir (already present in this package):
```bash
mkdir -p static/uploads
```

3. (Optional) set environment variables:
```bash
export SECRET_KEY='change-me'
export BUG_ADMIN_EMAIL='admin@college.local'
export BUG_ADMIN_PW='strongpassword'
```

4. Run:
```bash
export FLASK_APP=app.py
flask run --host=0.0.0.0 --port=5000
```

Visit `http://<server-ip>:5000/` from the LAN.

## Included files
- app.py - main Flask application
- templates/ - HTML templates (Tailwind + Alpine.js via CDN)
- static/uploads - screenshots (empty)
- instance/bugtracker.sqlite - created on first run

## Notes
- This is a starter. Recommended improvements are listed in the app and the canvas.

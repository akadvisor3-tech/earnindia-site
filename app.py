# app.py

import os
import hmac
import hashlib
import json
import requests
from dotenv import load_dotenv
from flask import Flask, request, render_template, jsonify

# Load environment variables
load_dotenv()

# Configuration
RAZORPAY_SECRET = os.getenv('RAZORPAY_SECRET', '')
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '').strip()
ADMIN_TELEGRAM_ID = os.getenv('ADMIN_TELEGRAM_ID', '').strip()

CONTACTS_FILE = 'contacts.json'

app = Flask(__name__, static_folder='static', template_folder='templates')


# -----------------------------------------
# Telegram Helper
# -----------------------------------------
def send_telegram_message(chat_id: str, text: str, parse_mode: str = "HTML"):
    """Send formatted Telegram message to admin."""
    if not TELEGRAM_BOT_TOKEN or not chat_id:
        return False

    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": parse_mode,
        "disable_web_page_preview": True
    }

    try:
        r = requests.post(url, data=payload, timeout=10)
        return r.status_code == 200
    except Exception as e:
        print("Telegram send error:", e)
        return False


# -----------------------------------------
# HTML Escaping for Telegram
# -----------------------------------------
def escape_html(text: str) -> str:
    if not text:
        return ""
    return (text.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace('"', "&quot;"))


# -----------------------------------------
# Lightweight Index Data (No yfinance)
# -----------------------------------------
def get_live_index_prices():
    """
    Lightweight fallback (Termux friendly).
    No external API calls, no dependencies.
    """
    return {
        "NIFTY50": {"price": "N/A", "chg": ""},
        "BANKNIFTY": {"price": "N/A", "chg": ""},
        "SENSEX": {"price": "N/A", "chg": ""},
        "BANKEX": {"price": "N/A", "chg": ""}
    }


# -----------------------------------------
# Routes
# -----------------------------------------

@app.route('/')
def index():
    prices = get_live_index_prices()
    return render_template('index.html', prices=prices)


@app.route('/pricing')
def pricing():
    return render_template('pricing.html')


@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip()
        message = request.form.get('message', '').strip()
        now = __import__('datetime').datetime.utcnow().isoformat()

        entry = {
            "name": name,
            "email": email,
            "message": message,
            "time_utc": now
        }

        # Save contact entry locally
        try:
            existing = []
            if os.path.exists(CONTACTS_FILE):
                with open(CONTACTS_FILE, 'r', encoding='utf-8') as f:
                    try:
                        existing = json.load(f)
                    except:
                        existing = []

            existing.append(entry)
            with open(CONTACTS_FILE, 'w', encoding='utf-8') as f:
                json.dump(existing, f, indent=2)

        except Exception as e:
            print("Contact save error:", e)

        # Notify admin on Telegram
        msg = (
            "<b>📩 NEW WEBSITE CONTACT</b>\n\n"
            f"<b>Name:</b> {escape_html(name)}\n"
            f"<b>Email:</b> {escape_html(email)}\n\n"
            f"<b>Message:</b>\n{escape_html(message)}\n\n"
            f"<b>Time (UTC):</b> {now}"
        )
        send_telegram_message(ADMIN_TELEGRAM_ID, msg)

        return render_template('contact.html', submitted=True, name=name)

    return render_template('contact.html', submitted=False)


@app.route('/privacy')
def privacy():
    return render_template('privacy.html')


@app.route('/terms')
def terms():
    return render_template('terms.html')


@app.route('/healthz')
def health():
    return jsonify({"status": "ok"}), 200


# -----------------------------------------
# Razorpay Webhook Handler
# -----------------------------------------
@app.route('/webhook/razorpay', methods=['POST'])
def razorpay_webhook():
    payload = request.data or b''
    signature = request.headers.get('X-Razorpay-Signature', '')

    if RAZORPAY_SECRET:
        computed = hmac.new(
            RAZORPAY_SECRET.encode('utf-8'),
            payload,
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(computed, signature):
            return jsonify({"ok": False, "reason": "invalid signature"}), 403

    data = request.get_json(silent=True)
    with open('last_webhook.json', 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)

    return jsonify({"ok": True}), 200


@app.route('/admin/last-webhook')
def last_webhook():
    if not os.path.exists('last_webhook.json'):
        return render_template('webhook_resp.html', payload=None)

    with open('last_webhook.json', 'r', encoding='utf-8') as f:
        payload = json.load(f)

    return render_template('webhook_resp.html', payload=payload)


# -----------------------------------------
# Run Server (Local + Render)
# -----------------------------------------
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)

import os
from datetime import datetime, timezone

import mysql.connector
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)

# Allow your portfolio's GitHub Pages domain to call this API.
# Add your custom domain here too if you ever attach one.
CORS(app, resources={r"/contact": {"origins": [
    "https://kirubbakaran.github.io",
]}})

DB_CONFIG = {
    "host": os.environ["DB_HOST"],
    "user": os.environ["DB_USER"],
    "password": os.environ["DB_PASSWORD"],
    "database": os.environ["DB_NAME"],
    "port": int(os.environ.get("DB_PORT", 3306)),
}


def get_connection():
    return mysql.connector.connect(**DB_CONFIG)


def ensure_table():
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS contact_messages (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            email VARCHAR(255) NOT NULL,
            message TEXT NOT NULL,
            submitted_at DATETIME NOT NULL
        )
    """)
    conn.commit()
    cursor.close()
    conn.close()


@app.route("/contact", methods=["POST"])
def contact():
    data = request.get_json(silent=True) or {}

    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip()
    message = (data.get("message") or "").strip()

    # Honeypot: if this hidden field has anything in it, silently pretend success
    if data.get("botcheck"):
        return jsonify({"success": True}), 200

    if not name or not email or not message:
        return jsonify({"success": False, "error": "All fields are required."}), 400

    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO contact_messages (name, email, message, submitted_at) VALUES (%s, %s, %s, %s)",
            (name, email, message, datetime.now(timezone.utc)),
        )
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"success": True}), 200
    except Exception as e:
        app.logger.error(f"DB error: {e}")
        return jsonify({"success": False, "error": "Server error. Please try again later."}), 500


@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


@app.route("/messages", methods=["GET"])
def view_messages():
    # Simple password check using a URL like: /messages?key=YOUR_SECRET
    secret = os.environ.get("ADMIN_KEY", "")
    if not secret or request.args.get("key") != secret:
        return "Not authorized. Add ?key=YOUR_SECRET to the URL.", 401

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT name, email, message, submitted_at FROM contact_messages ORDER BY submitted_at DESC")
    rows = cursor.fetchall()
    cursor.close()
    conn.close()

    html = ["<h2>Contact Messages</h2><table border='1' cellpadding='8'>",
            "<tr><th>Name</th><th>Email</th><th>Message</th><th>Date</th></tr>"]
    for name, email, message, submitted_at in rows:
        html.append(f"<tr><td>{name}</td><td>{email}</td><td>{message}</td><td>{submitted_at}</td></tr>")
    html.append("</table>")
    return "".join(html)



# Create the table automatically whenever the app starts
# (works whether started with "python app.py" or with gunicorn)
try:
    ensure_table()
except Exception as e:
    app.logger.error(f"Could not create table on startup: {e}")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))

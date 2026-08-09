"""
The Shipping Leak Check - ShipPlug
Flask web service on Navvai's standing Render pattern.

Routes
  GET  /                      the app (static/index.html)
  GET  /healthz               Render health check
  POST /api/lead              capture a completed check
  GET  /admin/leads           leads as JSON        (needs ?key=ADMIN_KEY)
  GET  /admin/leads?format=text   leads as call prep sheets (needs ?key=ADMIN_KEY)
"""

import json
import logging
import os
import sys
from datetime import datetime, timezone
from urllib import request as urlrequest

from flask import Flask, jsonify, request, send_from_directory

APP_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(APP_DIR, "static")
LEADS_FILE = os.path.join(APP_DIR, "leads.jsonl")

ADMIN_KEY = os.environ.get("ADMIN_KEY", "")
LEAD_WEBHOOK_URL = os.environ.get("LEAD_WEBHOOK_URL", "")

app = Flask(__name__, static_folder=None)

# Gunicorn owns the log handlers, so Flask's own logger writes nowhere.
# Take gunicorn's handlers, and print to stdout as well, which Render
# captures however logging happens to be configured.
gunicorn_error = logging.getLogger("gunicorn.error")
if gunicorn_error.handlers:
    app.logger.handlers = gunicorn_error.handlers
app.logger.setLevel(logging.INFO)


def log(line):
    app.logger.info(line)
    print(line, flush=True)


@app.after_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")


@app.route("/healthz")
def healthz():
    return "ok", 200


@app.route("/<path:filename>")
def static_files(filename):
    return send_from_directory(STATIC_DIR, filename)


@app.route("/api/lead", methods=["POST"])
def api_lead():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip()
    if not email:
        return jsonify({"ok": False, "error": "email required"}), 400

    data["received_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    data["ip_country"] = request.headers.get("CF-IPCountry", "")

    # The log line is the durable record. Render wipes the disk on deploy.
    log("LEAD %s | %s | %s | %s | weakest %s %s | mid %s | first move: %s" % (
        data["received_at"], data.get("name", ""), email, data.get("company", ""),
        data.get("weakest_area", ""), data.get("weakest_score", ""),
        data.get("cost_mid", ""), data.get("first_move", "")))

    try:
        with open(LEADS_FILE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(data, ensure_ascii=False) + "\n")
    except Exception as exc:  # a disk problem must never lose the log line
        log("LEAD-FILE-ERROR %s" % exc)

    if LEAD_WEBHOOK_URL:
        try:
            req = urlrequest.Request(
                LEAD_WEBHOOK_URL,
                data=json.dumps(data).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            urlrequest.urlopen(req, timeout=5).read()
        except Exception as exc:  # a webhook failure never blocks capture
            log("LEAD-WEBHOOK-ERROR %s" % exc)

    return jsonify({"ok": True}), 200


def read_leads():
    if not os.path.exists(LEADS_FILE):
        return []
    out = []
    with open(LEADS_FILE, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


@app.route("/admin/leads")
def admin_leads():
    if not ADMIN_KEY or request.args.get("key") != ADMIN_KEY:
        return jsonify({"ok": False, "error": "unauthorised"}), 401

    leads = list(reversed(read_leads()))

    if request.args.get("format") == "text":
        blocks = []
        for lead in leads:
            lines = [
                "=" * 74,
                "%s   %s" % (lead.get("received_at", ""), lead.get("company", "")),
                "%s, %s   %s" % (lead.get("name", ""), lead.get("role", ""), lead.get("email", "")),
                "-" * 74,
                "Lane            %s" % lead.get("lane", ""),
                "Verdict         %s (%s at %s of 10)" % (
                    lead.get("verdict", ""), lead.get("weakest_area", ""), lead.get("weakest_score", "")),
                "Control score   %s%%" % lead.get("control_score", ""),
                "Areas           %s" % ", ".join(
                    "%s %s" % (k, v) for k, v in (lead.get("areas") or {}).items()),
                "Carrier spend   %s %s" % (lead.get("currency", ""), lead.get("carrier_spend", "")),
                "Annual leak     %s to %s (mid %s)" % (
                    lead.get("cost_low", ""), lead.get("cost_high", ""), lead.get("cost_mid", "")),
                "Gaps/strengths  %s / %s" % (lead.get("gaps", ""), lead.get("strengths", "")),
                "Stated goal     %s" % lead.get("goal", ""),
                "First move      %s" % lead.get("first_move", ""),
                "-" * 74,
                "ANSWERS",
            ]
            for ans in lead.get("answers") or []:
                lines.append("  %s" % ans.get("question", ""))
                if ans.get("tapped"):
                    lines.append("      tapped: %s" % ans["tapped"])
                if ans.get("typed"):
                    lines.append("      typed:  %s" % ans["typed"])
            blocks.append("\n".join(lines))
        body = "\n\n".join(blocks) if blocks else "No leads yet."
        return body, 200, {"Content-Type": "text/plain; charset=utf-8"}

    return jsonify({"ok": True, "count": len(leads), "leads": leads})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)

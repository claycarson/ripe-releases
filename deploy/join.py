"""Requests to join Ripe's iOS TestFlight: the endpoint behind the "Ripe for iPhone" card.

Stdlib only; runs on the droplet as ripe-join.service behind nginx (ripe.clay.lol):

    python3 join.py --store /var/lib/ripe-join/requests.jsonl --port 8798

Settings come from the environment (/etc/ripe-join.env on the droplet, never this repo):
    RIPE_JOIN_PASSWORD_SHA256   hex sha256 of the password (set-password.sh writes it). Unset = closed.
    RIPE_JOIN_FEED_TOKEN        secret path part of the Atom feed: GET /feed/<token>
    RIPE_JOIN_GITHUB_TOKEN      optional fine-grained PAT, Issues: read+write on RIPE_JOIN_GITHUB_REPO
    RIPE_JOIN_GITHUB_REPO       default claycarson/ripe-requests

POST /check {password}               200 {ok} or 403: lets the page show the email step
POST /join  {password, email, name}  stores the request, opens a GitHub issue, 200 {ok}
GET  /feed/<token>                   Atom feed of requests, for Miniflux
"""

import argparse
import hashlib
import hmac
import html
import json
import os
import re
import threading
import time
import urllib.request
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ORIGINS = {"https://claycarson.github.io", "http://127.0.0.1:8000", "http://localhost:8000"}
EMAIL = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$")
MAX_BODY = 4_000
WRONG_PER_HOUR = 8  # wrong passwords per IP before it's told to wait

_lock = threading.Lock()
_wrong: dict[str, list[float]] = {}


def password_ok(given: object) -> bool:
    want = os.environ.get("RIPE_JOIN_PASSWORD_SHA256", "").strip().lower()
    if not want or not isinstance(given, str) or len(given) > 200:
        return False
    got = hashlib.sha256(given.strip().encode()).hexdigest()
    return hmac.compare_digest(got, want)


def throttled(ip: str) -> bool:
    now = time.time()
    with _lock:
        recent = [t for t in _wrong.get(ip, []) if now - t < 3600]
        _wrong[ip] = recent
        return len(recent) >= WRONG_PER_HOUR


def note_wrong(ip: str) -> None:
    with _lock:
        _wrong.setdefault(ip, []).append(time.time())


def read(store: Path) -> list[dict]:
    if not store.exists():
        return []
    return [json.loads(line) for line in store.read_text().splitlines() if line.strip()]


def open_issue(rec: dict) -> str | None:
    token = os.environ.get("RIPE_JOIN_GITHUB_TOKEN", "").strip()
    repo = os.environ.get("RIPE_JOIN_GITHUB_REPO", "claycarson/ripe-requests").strip()
    if not token:
        return None
    who = f"{rec['name']} <{rec['email']}>" if rec["name"] else rec["email"]
    body = (
        f"**Email:** {rec['email']}\n**Name:** {rec['name'] or '(none given)'}\n"
        f"**Asked:** {rec['received_at']}\n\n"
        "Add them in App Store Connect → Ripe Reminders → TestFlight, then close this issue."
    )
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/issues",
        data=json.dumps({"title": f"TestFlight: {who}", "body": body}).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "ripe-join",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r).get("html_url")
    except Exception as e:  # the request is already stored; the feed still shows it
        print(f"ripe-join: issue failed: {e}", flush=True)
        return None


def feed(records: list[dict]) -> str:
    entries = []
    for r in reversed(records[-50:]):
        who = html.escape(f"{r['name']} <{r['email']}>" if r["name"] else r["email"])
        link = html.escape(r.get("issue") or "https://appstoreconnect.apple.com/")
        entries.append(f"""  <entry>
    <id>urn:uuid:{r['id']}</id>
    <title>TestFlight request: {who}</title>
    <updated>{r['received_at']}</updated>
    <link href="{link}"/>
    <content type="text">{who} asked to join Ripe's TestFlight.</content>
  </entry>""")
    updated = records[-1]["received_at"] if records else "2026-12-03T00:00:00+00:00"
    return f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <id>urn:ripe-join:requests</id>
  <title>Ripe TestFlight requests</title>
  <updated>{updated}</updated>
  <author><name>ripe-join</name></author>
{chr(10).join(entries)}
</feed>
"""


class Handler(BaseHTTPRequestHandler):
    store: Path

    def ip(self) -> str:
        return self.headers.get("X-Real-IP") or self.client_address[0]

    def cors(self):
        origin = self.headers.get("Origin", "")
        if origin in ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")

    def reply(self, status: int, payload: dict):
        body = json.dumps(payload).encode()
        self.send_response(status)
        self.cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.cors()
        self.send_header("Access-Control-Allow-Methods", "POST")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "86400")
        self.end_headers()

    def do_GET(self):
        token = os.environ.get("RIPE_JOIN_FEED_TOKEN", "").strip()
        if token and hmac.compare_digest(self.path, f"/feed/{token}"):
            body = feed(read(self.store)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/atom+xml; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    def do_POST(self):
        if self.path not in ("/check", "/join"):
            return self.send_error(404)
        if not os.environ.get("RIPE_JOIN_PASSWORD_SHA256"):
            return self.reply(503, {"error": "Requests are closed right now."})
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= MAX_BODY:
            return self.reply(413, {"error": "Too big."})
        try:
            data = json.loads(self.rfile.read(length))
            assert isinstance(data, dict)
        except Exception:
            return self.reply(400, {"error": "Bad request."})
        ip = self.ip()
        if throttled(ip):
            return self.reply(429, {"error": "Too many tries. Wait an hour and try again."})
        if not password_ok(data.get("password")):
            note_wrong(ip)
            return self.reply(403, {"error": "That password isn't right."})
        if self.path == "/check":
            return self.reply(200, {"ok": True})

        email = data.get("email")
        name = data.get("name") or ""
        if not isinstance(email, str) or not EMAIL.match(email.strip()):
            return self.reply(400, {"error": "That doesn't look like an email address."})
        if not isinstance(name, str) or len(name) > 100:
            return self.reply(400, {"error": "Name is too long."})
        email, name = email.strip(), " ".join(name.split())
        with _lock:
            if any(r["email"].lower() == email.lower() for r in read(self.store)):
                return self.reply(200, {"ok": True, "again": True})
            rec = {
                "id": uuid.uuid4().hex,
                "received_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "email": email,
                "name": name,
            }
            rec["issue"] = open_issue(rec)
            self.store.parent.mkdir(parents=True, exist_ok=True)
            with self.store.open("a") as f:
                f.write(json.dumps(rec) + "\n")
        self.reply(200, {"ok": True})

    def log_message(self, fmt, *args):  # no IPs or bodies in the journal
        pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", type=Path, required=True)
    ap.add_argument("--port", type=int, default=8798)
    a = ap.parse_args()
    Handler.store = a.store
    ThreadingHTTPServer(("127.0.0.1", a.port), Handler).serve_forever()


if __name__ == "__main__":
    main()

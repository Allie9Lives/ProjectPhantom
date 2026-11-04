"""Vercel entrypoint for ProjectPhantom's API.

The local app uses a small ``http.server`` implementation.  Vercel invokes
Python functions through WSGI, so this adapter keeps the same account, review,
and CollegeTransfer logic while translating requests and responses to Flask.
"""
from __future__ import annotations

import json
import os
import re
import ssl
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qsl, urlencode
from urllib.error import HTTPError, URLError
from urllib.request import HTTPSHandler, HTTPRedirectHandler, Request, build_opener, urlopen

# Vercel's deployment filesystem is read-only.  Keep the short-lived account
# store in /tmp unless the operator explicitly supplies another database.
if os.environ.get("VERCEL") and not os.environ.get("PHANTOM_ACCOUNT_DB"):
    os.environ["PHANTOM_ACCOUNT_DB"] = "/tmp/projectphantom/accounts.sqlite3"

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from flask import Flask, Response, jsonify, request, make_response  # noqa: E402

import accounts  # noqa: E402
import reviews  # noqa: E402

accounts.init()

BASE = "https://courseatlasservices.azurewebsites.net/odata/v2/"
KEYS = {
    "SenderReceivers": os.environ.get("COLLEGETRANSFER_SCHOOL_KEY", "aaa46c88-b7d4-4eb0-b2bf-e62783d5759b"),
    "EquivalencySources": os.environ.get("COLLEGETRANSFER_COURSE_KEY", "754dc412-ca84-492f-b597-9e64da4ffcf7"),
}
try:
    import certifi
    TLS = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    TLS = ssl.create_default_context()


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        target = __import__("urllib.parse", fromlist=["urlsplit"]).urlsplit(newurl)
        if target.scheme != "https" or target.hostname not in {"www.google.com", "t0.gstatic.com", "t1.gstatic.com", "t2.gstatic.com", "t3.gstatic.com"}:
            raise URLError("Unexpected redirect")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


OPENER = build_opener(SafeRedirect(), HTTPSHandler(context=TLS))
_CACHE, _CACHE_LOCK = {}, threading.Lock()


def retrieve(url, icon=False):
    with _CACHE_LOCK:
        cached = _CACHE.get(url)
    if cached and cached[0] > time.monotonic():
        return cached[1:]
    with OPENER.open(Request(url, headers={"User-Agent": "ProjectPhantom-Vercel/1.0", "Accept": "image/*" if icon else "application/json"}), timeout=40) as response:
        data = response.read(12_000_001)
        if len(data) > 12_000_000:
            raise ValueError("Response too large")
        content_type = response.headers.get_content_type()
    if not icon:
        body = json.loads(data)
        envelope = body.get("d", body) if isinstance(body, dict) else {}
        for key in ("odata.nextLink", "@odata.nextLink", "__next"):
            if key in envelope:
                from urllib.parse import urlsplit
                continuation = urlsplit(envelope[key])
                endpoint = continuation.path.rsplit("/", 1)[-1]
                if endpoint not in KEYS:
                    raise ValueError("Unexpected continuation")
                envelope[key] = "/api/" + endpoint + "?" + urlencode([(k, v) for k, v in parse_qsl(continuation.query) if k != "apikey"])
        data = json.dumps(body).encode()
        content_type = "application/json"
    elif content_type not in {"image/png", "image/jpeg", "image/x-icon", "image/vnd.microsoft.icon", "image/gif", "image/webp"}:
        raise ValueError("Invalid icon")
    with _CACHE_LOCK:
        if len(_CACHE) > 300:
            _CACHE.clear()
        _CACHE[url] = (time.monotonic() + (86400 if icon else 300), data, content_type)
    return data, content_type

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 10_000_000


@app.post('/api/syllabus-match')
def syllabus_match():
    from syllabus_match import compare
    try:
        return json_response(compare(request.get_json(silent=True)))
    except ValueError as error:
        return json_response({'error': str(error)}, 400)


def json_response(payload, status=200, cookie=None):
    response = make_response(jsonify(payload), status)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if cookie:
        response.headers.add("Set-Cookie", cookie)
    return response


def current_user():
    return accounts.session(request.headers)


def require_user(change_allowed=False):
    user = current_user()
    if not user:
        return None, json_response({"error": "Sign in again."}, 401)
    if user["must_change"] and not change_allowed:
        return None, json_response({"error": "Change your temporary password first."}, 403)
    csrf = request.headers.get("X-CSRF-Token", "")
    if not csrf or csrf != user["csrf"]:
        return None, json_response({"error": "Session check failed. Refresh and sign in again."}, 403)
    return user, None


@app.after_request
def security_headers(response):
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    return response


@app.get("/api/<endpoint>")
def college_transfer(endpoint):
    if endpoint not in KEYS:
        return json_response({"error": "Unknown endpoint"}, 404)
    pairs = [(key, value) for key, value in request.args.items(multi=True) if key != "path"]
    allowed = {"$format", "$expand", "$select", "$filter", "$orderby", "$top", "$skip", "$skiptoken"}
    if len(request.query_string) > 12_000 or any(key not in allowed for key, _ in pairs):
        return json_response({"error": "Invalid query"}, 400)
    try:
        data, content_type = retrieve(BASE + endpoint + "?" + urlencode(pairs + [("apikey", KEYS[endpoint])]))
        return Response(data, status=200, content_type=content_type)
    except Exception as error:
        # Keep upstream failures distinct from function/import failures.
        status = getattr(error, "code", None)
        if status:
            return json_response({"error": f"CollegeTransfer service returned HTTP {status}"}, 502)
        return json_response({"error": "Could not reach the data service. Check your internet connection and retry."}, 502)


@app.get("/favicon")
def favicon():
    domain = request.args.get("domain", "")
    if not re.fullmatch(r"[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", domain):
        return json_response({"error": "Invalid domain"}, 400)
    try:
        data, content_type = retrieve(
            "https://www.google.com/s2/favicons?" + urlencode({"domain_url": "https://" + domain, "sz": 64}),
            icon=True,
        )
        return Response(data, status=200, content_type=content_type)
    except Exception:
        return json_response({"error": "Brand unavailable"}, 502)


@app.get("/auth/me")
def auth_me():
    user = current_user()
    return json_response({"user": {key: user[key] for key in ("username", "role", "must_change", "csrf", "full_name")} if user else None})


@app.get("/health")
def health():
    return json_response({"status": "ok", "mode": "vercel"})


@app.get("/auth/users")
def auth_users():
    user = current_user()
    if not user or user["role"] != "admin" or user["must_change"]:
        return json_response({"error": "Administrator access required."}, 403)
    return json_response({"users": accounts.list_users(), "history": accounts.access_history()})


@app.get("/review/<ident>/original")
def review_original(ident):
    user = current_user()
    if not user or user["must_change"]:
        return json_response({"error": "Sign in and change your temporary password first."}, 401)
    try:
        entry = reviews.get(ident, user["username"])
        return Response(entry["data"], status=200, content_type="application/pdf")
    except ValueError as error:
        return json_response({"error": str(error)}, 400)


@app.post("/auth/<action>")
def auth_action(action):
    try:
        data = request.get_json(silent=True) or {}
        if action == "login":
            name, password = data.get("username", ""), data.get("password", "")
            token = accounts.login(name, password)
            return json_response(
                {"ok": True},
                cookie=f"phantom_session={token}; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=14400",
            )

        user, error = require_user(change_allowed=action in ("password", "logout"))
        if error:
            return error

        if action == "password":
            accounts.change_password(user, data.get("current", ""), data.get("password", ""))
            return json_response({"ok": True}, cookie="phantom_session=; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=0")
        if action == "logout":
            with accounts.connect() as connection:
                connection.execute("DELETE FROM sessions WHERE token=?", (user["token"],))
            with reviews.LOCK:
                for key in list(reviews.STORE):
                    if reviews.STORE[key]["owner"] == user["username"]:
                        del reviews.STORE[key]
            return json_response({"ok": True}, cookie="phantom_session=; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=0")
        if action == "users":
            if user["role"] != "admin":
                return json_response({"error": "Administrator access required."}, 403)
            accounts.create_user(data.get("username", ""), data.get("password", ""), data.get("role", ""), data.get("full_name", ""))
            with accounts.connect() as connection:
                connection.execute("INSERT INTO audit(username,action,at) VALUES (?,?,strftime('%s','now'))", (user["username"], "account:create " + data.get("role", "") + ": " + data.get("username", "")))
            return json_response({"ok": True})
        return json_response({"error": "Unknown action."}, 404)
    except (ValueError, TypeError, KeyError) as error:
        return json_response({"error": str(error) if isinstance(error, ValueError) else "Invalid request."}, 400)
    except Exception:
        return json_response({"error": "The request could not be completed. Try again."}, 500)


@app.post("/review/upload")
def review_upload():
    user, error = require_user()
    if error:
        return error
    try:
        return json_response(reviews.add(request.get_data(), user["username"]))
    except (ValueError, TypeError, KeyError) as exc:
        return json_response({"error": str(exc)}, 400)
    except Exception:
        return json_response({"error": "The request could not be completed. Try again."}, 500)


@app.post("/review/export")
def review_export():
    user, error = require_user()
    if error:
        return error
    try:
        data = request.get_json(silent=True) or {}
        if data.get("role") == "admin":
            return json_response({"error": "Choose Faculty Advisor or Registrar for the signing role."}, 400)
        if user['role'] != 'admin' and data.get('role') != user['role']:
            return json_response({'error': 'Your account cannot sign in that role.'}, 403)
        if data.get("confirmed") is not True:
            return json_response({"error": "Confirm you reviewed the original PDF and required signatures."}, 400)
        entry = reviews.get(data.get("id", ""), user["username"])
        pdf = reviews.export(entry, data.get("decision"), data.get("role"), data.get("name", ""), data.get("reason", ""), data.get("signature", ""))
        with accounts.connect() as connection:
            connection.execute("INSERT INTO audit(username,action,at) VALUES (?,?,strftime('%s','now'))", (user["username"], data.get("role", "") + ":" + data.get("decision", "")))
        response = Response(pdf, status=200, content_type="application/pdf")
        response.headers["Content-Disposition"] = f"attachment; filename=transient-{data.get('decision')}.pdf"
        return response
    except (ValueError, TypeError, KeyError) as exc:
        return json_response({"error": str(exc)}, 400)
    except Exception:
        return json_response({"error": "The request could not be completed. Try again."}, 500)


@app.errorhandler(413)
def too_large(_error):
    return json_response({"error": "Maximum upload size is 10 MB."}, 413)


@app.route("/api/index.py", methods=["GET", "POST"])
def rewritten_request():
    """Dispatch paths rewritten by vercel.json to this single function."""
    path = request.args.get("path", "/")
    if path == '/api/syllabus-match' and request.method == 'POST':
        return syllabus_match()
    if path.startswith("/api/") and request.method == "GET":
        return college_transfer(path.removeprefix("/api/"))
    if path == "/favicon" and request.method == "GET":
        return favicon()
    if path == "/auth/me" and request.method == "GET":
        return auth_me()
    if path == "/health" and request.method == "GET":
        return health()
    if path == "/auth/users" and request.method == "GET":
        return auth_users()
    if path.startswith("/review/") and path.endswith("/original") and request.method == "GET":
        return review_original(path.removeprefix("/review/").removesuffix("/original"))
    if path.startswith("/auth/") and request.method == "POST":
        return auth_action(path.removeprefix("/auth/"))
    if path == "/review/upload" and request.method == "POST":
        return review_upload()
    if path == "/review/export" and request.method == "POST":
        return review_export()
    return json_response({"error": "Not found"}, 404)


"""Core YAGNI logic — shared by web and CLI.

Park a purchase desire for 100 days, then decide: still want it → buy it,
urge dead → drop it.
"""
import html
import json
import os
import re
import secrets
import time

# --- constants --------------------------------------------------------------

DECIDE_AFTER = 100 * 86400  # the 100-day rule, in seconds
CODE_TTL = 15 * 60          # magic codes expire after 15 minutes
CODE_TRIES = 5              # failed attempts before a code is invalidated

DATA_DIR = os.environ.get("YAGNI_DATA", "data")
STORE_PATH = os.path.join(DATA_DIR, "lists.json")

EMAIL_RE = re.compile(r"^[^@\s]+@([^.@\s]+\.)+[^.@\s]+$")

STORE = {}  # token -> {"items": [...], "email": ..., "pending": {...}}
LOGIN_CODES = {}  # ephemeral in-memory: email -> {"code", "expires", "attempts"}


# --- pure helpers -----------------------------------------------------------

def make_token():
    return secrets.token_urlsafe(16)


def make_code():
    return f"{secrets.randbelow(1000000):06d}"


def valid_email(s):
    return bool(EMAIL_RE.match(s))


def deadline_for(created_at):
    return created_at + DECIDE_AFTER


def days_left(decide_at, now=None):
    if now is None:
        now = int(time.time())
    return max(0, (decide_at - now) // 86400)


def check_code(given, expires_at, attempts, expected, now):
    """One magic-code attempt -> (ok, reason)."""
    if attempts >= CODE_TRIES:
        return False, "locked"
    if now >= expires_at:
        return False, "expired"
    if not secrets.compare_digest(str(given), str(expected)):
        return False, "wrong"
    return True, "ok"


# --- store ---------------------------------------------------------------

def save_store(path, store):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(store, f)
    os.replace(tmp, path)  # atomic


def load_store(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save():
    os.makedirs(DATA_DIR, exist_ok=True)
    save_store(STORE_PATH, STORE)


def load():
    STORE.update(load_store(STORE_PATH))


def esc(s):
    return html.escape(str(s), quote=True)

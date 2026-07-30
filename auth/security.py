"""CSRF protection and NoSQL injection sanitization."""

import re
import secrets
from functools import wraps
from flask import session, request, abort, g


# ── CSRF ─────────────────────────────────────────────────────────────────────

_CSRF_KEY = "_csrf_token"
_SAFE_METHODS = frozenset(("GET", "HEAD", "OPTIONS", "TRACE"))


def generate_csrf_token() -> str:
    """Return the session CSRF token, creating it if absent."""
    if _CSRF_KEY not in session:
        session[_CSRF_KEY] = secrets.token_hex(32)
    return session[_CSRF_KEY]


def validate_csrf():
    """Abort 403 if the CSRF token is missing or wrong on state-changing requests."""
    if request.method in _SAFE_METHODS:
        return
    expected = session.get(_CSRF_KEY, "")
    submitted = request.form.get("_csrf_token") or request.headers.get("X-CSRFToken", "")
    if not expected or not submitted or not secrets.compare_digest(expected, submitted):
        abort(403)


def csrf_protect(f):
    """Route decorator that validates CSRF before the handler runs."""
    @wraps(f)
    def decorated(*args, **kwargs):
        validate_csrf()
        return f(*args, **kwargs)
    return decorated


# ── CSP nonce ────────────────────────────────────────────────────────────────

def get_csp_nonce() -> str:
    """Return the per-request CSP nonce stored in Flask g."""
    if not hasattr(g, "csp_nonce"):
        g.csp_nonce = secrets.token_urlsafe(16)
    return g.csp_nonce


# ── NoSQL injection ───────────────────────────────────────────────────────────

_OPERATOR = re.compile(r"^\s*\$")


def _check(value, depth: int = 0):
    if depth > 8:
        return
    if isinstance(value, str):
        if _OPERATOR.match(value):
            abort(400)
    elif isinstance(value, dict):
        for k, v in value.items():
            if _OPERATOR.match(str(k)):
                abort(400)
            _check(v, depth + 1)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _check(item, depth + 1)


def sanitize(*values):
    """Abort 400 if any value contains a MongoDB operator ($…)."""
    for v in values:
        _check(v)

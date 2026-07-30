import os
import sys
import json
import base64
from io import BytesIO
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

import jwt as pyjwt
import pyotp
import qrcode

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, jsonify, make_response, g, abort
)
from authlib.integrations.flask_client import OAuth

from config import (
    STORAGE_DIR, USERS_JSON_PATH, PROFILE_IMAGES_DIR, LOG_DIR,
    DEFAULT_ADMIN_USERNAME, DEFAULT_ADMIN_PASSWORD,
    MAX_OTP_ATTEMPTS, LOGIN_LOCKOUT_SECONDS,
    JWT_SECRET_KEY, FLASK_SECRET_KEY, REMEMBER_ME_DAYS,
    FIELD_ENCRYPTION_KEY,
    GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET,
    TOTP_ISSUER, FLASK_DEBUG,
    SSRF_ALLOWED_HOSTS,
    ESEWA_MERCHANT_CODE, ESEWA_SECRET, ESEWA_PAYMENT_URL, ESEWA_VERIFY_URL,
)
from auth.hashing import hash_password, verify_password
from auth.password_policy import validate_password, compute_strength, is_in_history
from auth.captcha_manager import CaptchaManager
from auth.otp_manager import OTPManager
from auth.rate_limiter import RateLimiter
from auth.security import (
    generate_csrf_token, validate_csrf, csrf_protect,
    get_csp_nonce, sanitize,
)
from auth.encryption import encrypt, decrypt
from shop import shop_bp
from data.user_store import UserStore
from data.audit_logger import login_logger, captcha_logger, otp_logger

_REMEMBER_COOKIE = "remember_token"

# ── App Setup ──────────────────────────────────────────────────────────────
app = Flask(__name__)
app.secret_key = FLASK_SECRET_KEY
app.register_blueprint(shop_bp)

# Jinja globals
app.jinja_env.globals["csrf_token"] = generate_csrf_token
app.jinja_env.globals["csp_nonce"]  = lambda: get_csp_nonce()

# ── OAuth 2.0 (Google) ────────────────────────────────────────────────────
oauth = OAuth(app)
google_oauth = oauth.register(
    name="google",
    client_id=GOOGLE_CLIENT_ID,
    client_secret=GOOGLE_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)

# Shared instances
user_store = UserStore()
captcha_mgr = CaptchaManager()
otp_mgr = OTPManager()

# Brute-force protection
login_limiter = RateLimiter()
otp_limiter   = RateLimiter(max_attempts=MAX_OTP_ATTEMPTS)


# ══════════════════════════════════════════════════════════════════════════════
#  SECURITY MIDDLEWARE
# ══════════════════════════════════════════════════════════════════════════════

@app.before_request
def _before():
    get_csp_nonce()  # generate nonce early so it is stable for both header and template


@app.after_request
def add_security_headers(response):
    nonce = get_csp_nonce()

    # Build strict Content-Security-Policy
    esewa_hosts = "https://rc-epay.esewa.com.np https://epay.esewa.com.np"
    csp_parts = [
        "default-src 'self'",
        f"script-src 'self' 'nonce-{nonce}'",
        f"style-src 'self' 'nonce-{nonce}' 'unsafe-inline'",   # unsafe-inline for now; move to nonces in prod
        "img-src 'self' data:",
        "font-src 'self'",
        f"connect-src 'self' {esewa_hosts}",
        f"form-action 'self' {esewa_hosts}",
        "frame-ancestors 'none'",
        "base-uri 'self'",
        "object-src 'none'",
        "upgrade-insecure-requests",
    ]
    response.headers["Content-Security-Policy"]   = "; ".join(csp_parts)
    response.headers["X-Content-Type-Options"]    = "nosniff"
    response.headers["X-Frame-Options"]           = "DENY"
    response.headers["X-XSS-Protection"]          = "1; mode=block"
    response.headers["Referrer-Policy"]           = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"]        = "geolocation=(), microphone=(), camera=()"

    # CORS — same-origin only; never null
    origin = request.headers.get("Origin", "")
    if origin:
        allowed = request.host_url.rstrip("/")
        if origin == allowed:
            response.headers["Access-Control-Allow-Origin"]      = origin
            response.headers["Access-Control-Allow-Credentials"] = "true"
            response.headers["Vary"]                             = "Origin"
        # Any other origin: no ACAO header → browser blocks the cross-origin request

    return response


# ── Error handlers (no stack traces to the browser) ───────────────────────

@app.errorhandler(400)
def bad_request(_e):
    return render_template("errors/400.html"), 400

@app.errorhandler(403)
def forbidden(_e):
    return render_template("errors/403.html"), 403

@app.errorhandler(404)
def not_found(_e):
    return render_template("errors/404.html"), 404

@app.errorhandler(500)
def internal_error(_e):
    app.logger.exception("500 error")
    return render_template("errors/500.html"), 500

@app.errorhandler(Exception)
def unhandled(e):
    app.logger.exception("Unhandled exception: %s", e)
    return render_template("errors/500.html"), 500


# ── Health endpoint ────────────────────────────────────────────────────────

@app.route("/health")
def health():
    return jsonify({"status": "ok", "service": "SecureAuth"}), 200


# ══════════════════════════════════════════════════════════════════════════════
#  JWT / Remember-me helpers
# ══════════════════════════════════════════════════════════════════════════════

def _issue_remember_cookie(response, username: str) -> None:
    version = user_store.get_token_version(username)
    exp = datetime.now(timezone.utc) + timedelta(days=REMEMBER_ME_DAYS)
    token = pyjwt.encode(
        {"sub": username, "ver": version, "exp": exp},
        JWT_SECRET_KEY, algorithm="HS256",
    )
    response.set_cookie(
        _REMEMBER_COOKIE, token,
        max_age=REMEMBER_ME_DAYS * 86400,
        httponly=True, samesite="Lax",
    )


def _verify_remember_cookie() -> str | None:
    token = request.cookies.get(_REMEMBER_COOKIE)
    if not token:
        return None
    try:
        payload = pyjwt.decode(token, JWT_SECRET_KEY, algorithms=["HS256"])
    except pyjwt.PyJWTError:
        return None
    username  = payload.get("sub")
    token_ver = payload.get("ver", 0)
    if not username:
        return None
    if token_ver != user_store.get_token_version(username):
        return None
    return username


def _clear_remember_cookie(response) -> None:
    response.delete_cookie(_REMEMBER_COOKIE)


# ══════════════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════════════

def _client_ip():
    return request.remote_addr or "unknown"


def _fmt_lockout(seconds: int) -> str:
    minutes = (seconds + 59) // 60
    return "about a minute" if minutes <= 1 else f"about {minutes} minutes"


def generate_captcha():
    text, pil_image = captcha_mgr.generate()
    session["captcha_text"] = text
    buf = BytesIO()
    pil_image.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def verify_captcha(user_input):
    expected = session.get("captcha_text", "")
    return user_input.strip().upper() == expected.upper()


# ── Bootstrap ─────────────────────────────────────────────────────────────

def bootstrap():
    for d in [STORAGE_DIR, PROFILE_IMAGES_DIR, LOG_DIR]:
        os.makedirs(d, exist_ok=True)
    if not user_store.user_exists(DEFAULT_ADMIN_USERNAME):
        user_store.create_user(DEFAULT_ADMIN_USERNAME, {
            "password_hash":    hash_password(DEFAULT_ADMIN_PASSWORD),
            "password_history": [],
            "created_at":       datetime.now().isoformat(),
            "last_login":       None,
            "is_admin":         True,
            "first_name":       "Admin",
            "last_name":        "User",
            "email":            encrypt("admin@system.local"),
            "contact":          "",
            "profile_image":    "",
            "totp_enabled":     False,
            "totp_secret":      "",
        })
        print(f"Admin account created: {DEFAULT_ADMIN_USERNAME} / {DEFAULT_ADMIN_PASSWORD}")


# ── Auth decorators ────────────────────────────────────────────────────────

def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            remembered = _verify_remember_cookie()
            if remembered:
                session["username"] = remembered
            else:
                flash("Please log in first.", "danger")
                return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "username" not in session:
            remembered = _verify_remember_cookie()
            if remembered:
                session["username"] = remembered
            else:
                flash("Please log in first.", "danger")
                return redirect(url_for("admin_login"))
        user = user_store.get_user(session["username"])
        if not user or not user.get("is_admin"):
            flash("Admin access required.", "danger")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# ══════════════════════════════════════════════════════════════════════════════
#  ROUTES
# ══════════════════════════════════════════════════════════════════════════════

# ── Login ──────────────────────────────────────────────────────────────────

@app.route("/", methods=["GET", "POST"])
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        validate_csrf()
        username      = request.form.get("username", "").strip()
        password      = request.form.get("password", "")
        captcha_input = request.form.get("captcha", "")
        remember_me   = request.form.get("remember_me") == "on"

        # NoSQL injection guard
        sanitize(username, password)

        ip_key   = f"login:ip:{_client_ip()}"
        user_key = f"login:user:{username.lower()}"
        locked   = max(login_limiter.is_locked(ip_key),
                       login_limiter.is_locked(user_key) if username else 0)
        if locked:
            login_logger.warning(f"Login blocked (rate limit) for '{username}' from {_client_ip()}")
            flash(f"Too many failed attempts. Try again in {_fmt_lockout(locked)}.", "danger")
            return render_template("login.html", captcha_img=generate_captcha(),
                                   errors={}, username=username)

        errors = {}
        if not username:      errors["username"] = "Username is required"
        if not password:      errors["password"] = "Password is required"
        if not captcha_input: errors["captcha"]  = "Enter the CAPTCHA"

        if errors:
            return render_template("login.html", captcha_img=generate_captcha(),
                                   errors=errors, username=username)

        def _fail():
            login_limiter.register_failure(ip_key)
            return login_limiter.register_failure(user_key)

        if not verify_captcha(captcha_input):
            captcha_logger.warning(f"Incorrect CAPTCHA on User Login by {username}")
            _fail()
            errors["captcha"] = "Invalid CAPTCHA"
            return render_template("login.html", captcha_img=generate_captcha(),
                                   errors=errors, username=username)

        user_data = user_store.get_user(username)
        if not user_data:
            login_logger.warning(f"Failed login: user '{username}' not found")
            _fail()
            errors["username"] = "Invalid credentials"
            return render_template("login.html", captcha_img=generate_captcha(),
                                   errors=errors, username=username)

        if user_data.get("is_admin"):
            errors["username"] = "Admin users must use Admin Login"
            return render_template("login.html", captcha_img=generate_captcha(),
                                   errors=errors, username=username)

        if not verify_password(password, user_data["password_hash"]):
            login_logger.warning(f"Failed login for {username}: wrong password")
            remaining = _fail()
            errors["password"] = "Invalid credentials"
            if remaining and remaining <= 2:
                flash(f"{remaining} attempt(s) left before temporary lockout.", "danger")
            return render_template("login.html", captcha_img=generate_captcha(),
                                   errors=errors, username=username)

        login_limiter.reset(ip_key)
        login_limiter.reset(user_key)

        # If TOTP enabled → skip email OTP, go straight to TOTP verification
        if user_data.get("totp_enabled"):
            session["totp_username"]    = username
            session["totp_remember_me"] = remember_me
            return redirect(url_for("totp_verify"))

        # Email OTP
        login_logger.info(f"Password verified for {username}, sending OTP")
        email = decrypt(user_data.get("email", ""))
        otp_mgr.send_otp(username, email)
        session["otp_username"]    = username
        session["otp_email"]       = email
        session["otp_remember_me"] = remember_me
        return redirect(url_for("otp_verify"))

    return render_template("login.html", captcha_img=generate_captcha(), errors={}, username="")


# ── Register ───────────────────────────────────────────────────────────────

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        validate_csrf()
        first_name    = request.form.get("first_name", "").strip()
        last_name     = request.form.get("last_name", "").strip()
        username      = request.form.get("username", "").strip()
        contact       = request.form.get("contact", "").strip()
        email         = request.form.get("email", "").strip()
        password      = request.form.get("password", "")
        confirm       = request.form.get("confirm_password", "")
        captcha_input = request.form.get("captcha", "")

        sanitize(username, email, first_name, last_name)

        errors = {}
        import re
        if not first_name:    errors["first_name"] = "First name is required"
        if not last_name:     errors["last_name"]  = "Last name is required"
        if not username:      errors["username"]   = "Username is required"
        elif not re.match(r"^[a-zA-Z0-9_]{3,20}$", username):
            errors["username"] = "3-20 chars: letters, numbers, underscores"
        elif user_store.user_exists(username):
            errors["username"] = "Username already taken"
        if not email:         errors["email"] = "Email is required"
        elif not re.match(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$", email):
            errors["email"] = "Invalid email format"
        if not password:      errors["password"] = "Password is required"
        else:
            is_valid, violations, _ = validate_password(password)
            if not is_valid:
                errors["password"] = violations[0]
        if password != confirm:
            errors["confirm_password"] = "Passwords do not match"
        if not captcha_input:  errors["captcha"] = "Enter the CAPTCHA"
        elif not verify_captcha(captcha_input):
            captcha_logger.warning(f"Incorrect CAPTCHA on Registration by {username}")
            errors["captcha"] = "Invalid CAPTCHA"

        if errors:
            return render_template("register.html", captcha_img=generate_captcha(),
                                   errors=errors, form=request.form)

        profile_image_rel = ""
        file = request.files.get("profile_image")
        if file and file.filename:
            ext  = os.path.splitext(file.filename)[1]
            dest = os.path.join(PROFILE_IMAGES_DIR, f"{username}{ext}")
            file.save(dest)
            profile_image_rel = f"profile_images/{username}{ext}"

        user_data = {
            "password_hash":    hash_password(password),
            "first_name":       first_name,
            "last_name":        last_name,
            "email":            encrypt(email),
            "contact":          encrypt(contact) if contact else "",
            "profile_image":    profile_image_rel,
            "is_admin":         False,
            "totp_enabled":     False,
            "totp_secret":      "",
        }

        if user_store.create_user(username, user_data):
            flash("Registration successful! You can now log in.", "success")
            return redirect(url_for("login"))
        else:
            errors["general"] = "Registration failed"
            return render_template("register.html", captcha_img=generate_captcha(),
                                   errors=errors, form=request.form)

    return render_template("register.html", captcha_img=generate_captcha(), errors={}, form={})


# ── Email OTP ──────────────────────────────────────────────────────────────

@app.route("/otp", methods=["GET", "POST"])
def otp_verify():
    username = session.get("otp_username")
    email    = session.get("otp_email", "")
    if not username:
        return redirect(url_for("login"))

    remaining = otp_mgr.get_expiry_seconds(username)
    otp_key   = f"otp:{username.lower()}"

    if request.method == "POST":
        validate_csrf()
        action = request.form.get("action")

        if action == "resend":
            otp_mgr.send_otp(username, email)
            flash("New OTP sent to your email.", "success")
            return redirect(url_for("otp_verify"))

        locked = otp_limiter.is_locked(otp_key)
        if locked:
            otp_logger.warning(f"OTP blocked (rate limit) for {username}")
            return render_template("otp.html", email=email,
                                   remaining=otp_mgr.get_expiry_seconds(username),
                                   error=f"Too many incorrect codes. Try again in {_fmt_lockout(locked)}.")

        code = request.form.get("otp", "").strip()
        if not code:
            return render_template("otp.html", email=email, remaining=remaining,
                                   error="Please enter the OTP")

        success, message = otp_mgr.verify_otp(username, code)
        if success:
            otp_limiter.reset(otp_key)
            user_store.update_last_login(username)
            remember_me = session.pop("otp_remember_me", False)
            session["username"] = username
            session.pop("otp_username", None)
            session.pop("otp_email", None)
            flash("Login successful!", "success")
            resp = make_response(redirect(url_for("shop.listing")))
            if remember_me:
                _issue_remember_cookie(resp, username)
            return resp
        else:
            remaining_attempts = otp_limiter.register_failure(otp_key)
            if remaining_attempts == 0:
                message = f"Too many incorrect codes. Try again in {_fmt_lockout(LOGIN_LOCKOUT_SECONDS)}."
            elif remaining_attempts <= 2:
                message = f"{message} ({remaining_attempts} attempt(s) left)"
            return render_template("otp.html", email=email,
                                   remaining=otp_mgr.get_expiry_seconds(username),
                                   error=message)

    return render_template("otp.html", email=email, remaining=remaining, error="")


# ── TOTP Verify (login step) ───────────────────────────────────────────────

@app.route("/totp", methods=["GET", "POST"])
def totp_verify():
    username = session.get("totp_username")
    if not username:
        return redirect(url_for("login"))

    if request.method == "POST":
        validate_csrf()
        code = request.form.get("totp_code", "").strip().replace(" ", "")
        sanitize(code)

        user_data = user_store.get_user(username)
        if not user_data or not user_data.get("totp_enabled"):
            return redirect(url_for("login"))

        totp_secret = decrypt(user_data.get("totp_secret", ""))
        totp        = pyotp.TOTP(totp_secret)

        if totp.verify(code, valid_window=1):
            user_store.update_last_login(username)
            remember_me = session.pop("totp_remember_me", False)
            session["username"] = username
            session.pop("totp_username", None)
            flash("Login successful!", "success")
            resp = make_response(redirect(url_for("shop.listing")))
            if remember_me:
                _issue_remember_cookie(resp, username)
            return resp
        else:
            flash("Invalid TOTP code. Please try again.", "danger")
            return render_template("totp_verify.html", username=username)

    return render_template("totp_verify.html", username=username)


# ── TOTP Setup (authenticated user) ───────────────────────────────────────

@app.route("/setup-totp", methods=["GET", "POST"])
@login_required
def setup_totp():
    username  = session["username"]
    user_data = user_store.get_user(username)

    if request.method == "POST":
        validate_csrf()
        action = request.form.get("action")

        if action == "disable":
            user_store.update_user(username, {"totp_enabled": False, "totp_secret": ""})
            flash("TOTP authenticator disabled.", "success")
            return redirect(url_for("setup_totp"))

        # Confirm setup: verify the user can produce a valid code
        pending_secret = session.get("pending_totp_secret", "")
        code           = request.form.get("totp_code", "").strip()
        if not pending_secret or not code:
            flash("Session expired. Please start again.", "danger")
            return redirect(url_for("setup_totp"))

        if pyotp.TOTP(pending_secret).verify(code, valid_window=1):
            user_store.update_user(username, {
                "totp_secret":  encrypt(pending_secret),
                "totp_enabled": True,
            })
            session.pop("pending_totp_secret", None)
            flash("TOTP authenticator enabled! Use your app to log in next time.", "success")
            return redirect(url_for("setup_totp"))
        else:
            flash("Code did not match. Scan the QR code again and retry.", "danger")
            return redirect(url_for("setup_totp"))

    # GET — generate a new pending secret and QR code
    totp_enabled = user_data.get("totp_enabled", False)
    qr_b64 = ""
    if not totp_enabled:
        secret = pyotp.random_base32()
        session["pending_totp_secret"] = secret
        uri = pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name=TOTP_ISSUER)
        img = qrcode.make(uri)
        buf = BytesIO()
        img.save(buf, format="PNG")
        qr_b64 = base64.b64encode(buf.getvalue()).decode()

    return render_template("totp_setup.html", totp_enabled=totp_enabled, qr_b64=qr_b64)


# ── OAuth 2.0 — Google ─────────────────────────────────────────────────────

@app.route("/oauth/google")
def oauth_google():
    if not GOOGLE_CLIENT_ID:
        flash("Google OAuth is not configured.", "danger")
        return redirect(url_for("login"))
    redirect_uri = url_for("oauth_google_callback", _external=True)
    return google_oauth.authorize_redirect(redirect_uri)


@app.route("/oauth/google/callback")
def oauth_google_callback():
    if not GOOGLE_CLIENT_ID:
        abort(404)
    try:
        token     = google_oauth.authorize_access_token()
        user_info = token.get("userinfo") or google_oauth.userinfo()
    except Exception:
        flash("Google authentication failed. Please try again.", "danger")
        return redirect(url_for("login"))

    google_email = user_info.get("email", "").lower()
    given_name   = user_info.get("given_name", "")
    family_name  = user_info.get("family_name", "")

    if not google_email:
        flash("Could not retrieve email from Google.", "danger")
        return redirect(url_for("login"))

    # Find user by Google email (decrypt stored emails for comparison)
    existing_username = user_store.find_by_email(google_email)

    if existing_username:
        user_store.update_last_login(existing_username)
        session["username"] = existing_username
        flash("Signed in with Google.", "success")
        return redirect(url_for("shop.listing"))

    # Auto-create account for new Google users
    import re, secrets as _sec
    base = re.sub(r"[^a-zA-Z0-9_]", "_", google_email.split("@")[0])[:16]
    username = base
    counter  = 1
    while user_store.user_exists(username):
        username = f"{base}_{counter}"; counter += 1

    user_store.create_user(username, {
        "password_hash":    hash_password(_sec.token_hex(32)),  # unusable random password
        "password_history": [],
        "created_at":       datetime.now().isoformat(),
        "last_login":       datetime.now().isoformat(),
        "is_admin":         False,
        "first_name":       given_name,
        "last_name":        family_name,
        "email":            encrypt(google_email),
        "contact":          "",
        "profile_image":    "",
        "totp_enabled":     False,
        "totp_secret":      "",
        "oauth_provider":   "google",
    })
    session["username"] = username
    flash(f"Account created via Google. Your username is: {username}", "success")
    return redirect(url_for("shop.listing"))


# ── Dashboard ──────────────────────────────────────────────────────────────

@app.route("/dashboard")
@login_required
def dashboard():
    return redirect(url_for("shop.listing"))


# ── Admin Login ────────────────────────────────────────────────────────────

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        validate_csrf()
        username      = request.form.get("username", "").strip()
        password      = request.form.get("password", "")
        captcha_input = request.form.get("captcha", "")
        remember_me   = request.form.get("remember_me") == "on"

        sanitize(username, password)

        ip_key   = f"adminlogin:ip:{_client_ip()}"
        user_key = f"adminlogin:user:{username.lower()}"
        locked   = max(login_limiter.is_locked(ip_key),
                       login_limiter.is_locked(user_key) if username else 0)
        if locked:
            login_logger.warning(f"Admin login blocked for '{username}' from {_client_ip()}")
            flash(f"Too many failed attempts. Try again in {_fmt_lockout(locked)}.", "danger")
            return render_template("admin_login.html", captcha_img=generate_captcha(),
                                   errors={}, username=username)

        errors = {}
        if not username:      errors["username"] = "Username is required"
        if not password:      errors["password"] = "Password is required"
        if not captcha_input: errors["captcha"]  = "Enter the CAPTCHA"

        if errors:
            return render_template("admin_login.html", captcha_img=generate_captcha(),
                                   errors=errors, username=username)

        def _fail():
            login_limiter.register_failure(ip_key)
            return login_limiter.register_failure(user_key)

        if not verify_captcha(captcha_input):
            captcha_logger.warning(f"Incorrect CAPTCHA on Admin Login by {username}")
            _fail()
            errors["captcha"] = "Invalid CAPTCHA"
            return render_template("admin_login.html", captcha_img=generate_captcha(),
                                   errors=errors, username=username)

        user_data = user_store.get_user(username)
        if not user_data or not user_data.get("is_admin"):
            login_logger.warning(f"Failed admin login for '{username}'")
            _fail()
            errors["username"] = "Invalid credentials"
            return render_template("admin_login.html", captcha_img=generate_captcha(),
                                   errors=errors, username=username)

        if not verify_password(password, user_data["password_hash"]):
            login_logger.warning(f"Failed admin login for {username}: wrong password")
            remaining = _fail()
            errors["password"] = "Invalid credentials"
            if remaining and remaining <= 2:
                flash(f"{remaining} attempt(s) left before temporary lockout.", "danger")
            return render_template("admin_login.html", captcha_img=generate_captcha(),
                                   errors=errors, username=username)

        login_logger.info(f"Admin login successful for {username}")
        login_limiter.reset(ip_key)
        login_limiter.reset(user_key)
        user_store.update_last_login(username)
        session["username"] = username
        flash("Admin login successful!", "success")
        resp = make_response(redirect(url_for("admin_panel")))
        if remember_me:
            _issue_remember_cookie(resp, username)
        return resp

    return render_template("admin_login.html", captcha_img=generate_captcha(), errors={}, username="")


# ── Admin Panel ────────────────────────────────────────────────────────────

@app.route("/admin")
@admin_required
def admin_panel():
    raw_users = user_store.list_users()
    # Decrypt sensitive fields before rendering
    users = {}
    for uname, data in raw_users.items():
        d = dict(data)
        d["email"]   = decrypt(d.get("email", ""))
        d["contact"] = decrypt(d.get("contact", ""))
        users[uname] = d
    return render_template("admin_panel.html", users=users, current_user=session["username"])


@app.route("/admin/delete/<username>", methods=["POST"])
@admin_required
def admin_delete_user(username):
    validate_csrf()
    if username == session["username"]:
        flash("You cannot delete your own account.", "danger")
        return redirect(url_for("admin_panel"))
    if user_store.delete_user(username):
        login_logger.info(f"User '{username}' deleted by admin")
        flash(f"User '{username}' deleted.", "success")
    else:
        flash("User not found.", "danger")
    return redirect(url_for("admin_panel"))


@app.route("/admin/reset-password/<username>", methods=["POST"])
@admin_required
def admin_reset_password(username):
    validate_csrf()
    new_pw  = request.form.get("new_password", "")
    confirm = request.form.get("confirm_password", "")

    if new_pw != confirm:
        flash("Passwords do not match.", "danger")
        return redirect(url_for("admin_panel"))

    is_valid, violations, _ = validate_password(new_pw)
    if not is_valid:
        flash(f"Invalid password: {violations[0]}", "danger")
        return redirect(url_for("admin_panel"))

    user_data = user_store.get_user(username)
    if not user_data:
        flash("User not found.", "danger")
        return redirect(url_for("admin_panel"))

    history    = user_data.get("password_history", [])
    curr_hash  = user_data.get("password_hash", "")
    all_hashes = history + ([curr_hash] if curr_hash else [])
    if is_in_history(new_pw, all_hashes):
        flash("Password was used recently. Choose a different one.", "danger")
        return redirect(url_for("admin_panel"))

    user_store.update_password(username, hash_password(new_pw))
    login_logger.info(f"Password reset for {username} by admin")
    flash(f"Password reset for '{username}'.", "success")
    return redirect(url_for("admin_panel"))


@app.route("/admin/create-user", methods=["POST"])
@admin_required
def admin_create_user():
    validate_csrf()
    import re
    first_name = request.form.get("first_name", "").strip()
    last_name  = request.form.get("last_name", "").strip()
    username   = request.form.get("username", "").strip()
    email      = request.form.get("email", "").strip()
    password   = request.form.get("password", "")
    is_admin   = request.form.get("is_admin", "0") == "1"

    sanitize(username, email)

    errors = []
    if not re.match(r"^[a-zA-Z0-9_]{3,20}$", username):
        errors.append("Username must be 3-20 chars: letters, numbers, underscores.")
    elif user_store.user_exists(username):
        errors.append(f"Username '{username}' is already taken.")
    if not re.match(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$", email):
        errors.append("Invalid email format.")
    is_valid, violations, _ = validate_password(password)
    if not is_valid:
        errors.append(f"Password: {violations[0]}")

    if errors:
        for e in errors:
            flash(e, "danger")
        return redirect(url_for("admin_panel"))

    user_store.create_user(username, {
        "password_hash":    hash_password(password),
        "password_history": [],
        "created_at":       datetime.now().isoformat(),
        "last_login":       None,
        "is_admin":         is_admin,
        "first_name":       first_name,
        "last_name":        last_name,
        "email":            encrypt(email),
        "contact":          "",
        "profile_image":    "",
        "totp_enabled":     False,
        "totp_secret":      "",
    })
    login_logger.info(f"User '{username}' created by admin '{session['username']}'")
    flash(f"User '{username}' created successfully.", "success")
    return redirect(url_for("admin_panel"))


# ── Logout ─────────────────────────────────────────────────────────────────

@app.route("/logout")
def logout():
    username = session.get("username")
    session.clear()
    if username:
        user_store.bump_token_version(username)
    flash("Logged out successfully.", "success")
    resp = make_response(redirect(url_for("login")))
    _clear_remember_cookie(resp)
    return resp


# ══════════════════════════════════════════════════════════════════════════════
#  API Endpoints
# ══════════════════════════════════════════════════════════════════════════════

@app.route("/api/check-username")
def api_check_username():
    username = request.args.get("username", "").strip()
    sanitize(username)
    import re
    if not username:
        return jsonify({"valid": False, "message": "Username is required"})
    if len(username) < 3:
        return jsonify({"valid": False, "message": "At least 3 characters"})
    if len(username) > 20:
        return jsonify({"valid": False, "message": "Maximum 20 characters"})
    if not re.match(r"^[a-zA-Z0-9_]+$", username):
        return jsonify({"valid": False, "message": "Only letters, numbers, underscores"})
    if user_store.user_exists(username):
        return jsonify({"valid": False, "message": "Username already taken"})
    return jsonify({"valid": True, "message": "Available"})


@app.route("/api/check-password")
def api_check_password():
    password = request.args.get("password", "")
    is_valid, violations, checks = validate_password(password)
    label, color, score = compute_strength(password)
    return jsonify({
        "valid": is_valid,
        "checks": checks,
        "strength": {"label": label, "color": color, "score": score},
        "violations": violations,
    })


@app.route("/api/captcha-refresh")
def api_captcha_refresh():
    return jsonify({"image": generate_captcha()})


@app.route("/api/otp-remaining")
def api_otp_remaining():
    username  = session.get("otp_username", "")
    remaining = otp_mgr.get_expiry_seconds(username) if username else 0
    return jsonify({"remaining": remaining})


# ══════════════════════════════════════════════════════════════════════════════
#  RUN
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    bootstrap()
    print("\n  Secure Auth System running at: http://localhost:5000\n")
    app.run(debug=FLASK_DEBUG, use_reloader=False, host="0.0.0.0", port=5000)

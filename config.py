import os
from dotenv import load_dotenv

load_dotenv()

# Paths
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STORAGE_DIR = os.path.join(BASE_DIR, "storage")
USERS_JSON_PATH = os.path.join(STORAGE_DIR, "users.json")
PROFILE_IMAGES_DIR = os.path.join(STORAGE_DIR, "profile_images")
LOG_DIR = os.path.join(BASE_DIR, "logs")
COMMON_PASSWORDS_FILE = os.path.join(BASE_DIR, "assets", "common_passwords.txt")

# MongoDB Configuration (read from environment variables)
MONGODB_URI = os.environ.get("MONGODB_URI", "mongodb://localhost:27017")
MONGODB_DB_NAME = os.environ.get("MONGODB_DB_NAME", "authSystem")
MONGODB_USERS_COLLECTION = os.environ.get("MONGODB_USERS_COLLECTION", "users")

# Password Policy
MIN_PASSWORD_LENGTH = 8
PASSWORD_HISTORY_LIMIT = 3

# OTP Settings
OTP_EXPIRY_SECONDS = 300  # 5 minutes
OTP_LENGTH = 6

# SMTP Configuration (read from environment variables)
SMTP_HOST = os.environ.get("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.environ.get("SMTP_PORT", "587"))
SMTP_USER = os.environ.get("SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("SMTP_PASSWORD", "")

# Rate Limiting / Brute-Force Protection
MAX_LOGIN_ATTEMPTS = 5          # failed attempts before lockout
LOGIN_LOCKOUT_SECONDS = 300     # lockout duration (5 minutes)
LOGIN_ATTEMPT_WINDOW = 900      # window for counting failures (15 minutes)
MAX_OTP_ATTEMPTS = 5            # invalid OTP entries before lockout

# CAPTCHA Settings
CAPTCHA_WIDTH = 200
CAPTCHA_HEIGHT = 80
CAPTCHA_LENGTH = 5

# Default Admin Account
DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "Admin@1234"

# "Keep me logged in" JWT
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "fallback-dev-secret-change-me")
FLASK_SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "fallback-flask-secret-change-me")
REMEMBER_ME_DAYS = 30

# AES field-level encryption (Fernet key — generate with Fernet.generate_key())
FIELD_ENCRYPTION_KEY = os.environ.get("FIELD_ENCRYPTION_KEY", "")

# Google OAuth 2.0
GOOGLE_CLIENT_ID     = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")

# TOTP
TOTP_ISSUER = "SecureAuth"

# Flask debug mode (False in production to suppress stack traces)
FLASK_DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"

# SSRF — allowed outbound domains for external HTTP calls
SSRF_ALLOWED_HOSTS = {
    "rc-epay.esewa.com.np",
    "epay.esewa.com.np",
    "accounts.google.com",
    "oauth2.googleapis.com",
    "openidconnect.googleapis.com",
    "www.googleapis.com",
}

# eSewa Payment Gateway
ESEWA_MERCHANT_CODE = os.environ.get("ESEWA_MERCHANT_CODE", "EPAYTEST")
ESEWA_SECRET        = os.environ.get("ESEWA_SECRET", "8gBm/:&EnhH.1/q")
ESEWA_PAYMENT_URL   = os.environ.get("ESEWA_PAYMENT_URL", "https://rc-epay.esewa.com.np/api/epay/main/v2/form")
ESEWA_VERIFY_URL    = os.environ.get("ESEWA_VERIFY_URL", "https://rc-epay.esewa.com.np/api/epay/transaction/status/")

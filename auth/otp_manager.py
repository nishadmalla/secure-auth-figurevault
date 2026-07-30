import random
import smtplib
import ssl
import threading
from datetime import datetime, timedelta
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

from config import OTP_EXPIRY_SECONDS, OTP_LENGTH, SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD
from data.audit_logger import otp_logger


class OTPManager:
    """Generate, send, and verify time-bound OTPs via email."""

    def __init__(self):
        self._pending = {}  # {username: {"code": str, "expires": datetime}}

    def generate_otp(self, username: str) -> str:
        """Generate a new OTP for the given username."""
        code = f"{random.randint(0, 10**OTP_LENGTH - 1):0{OTP_LENGTH}d}"
        self._pending[username] = {
            "code": code,
            "expires": datetime.now() + timedelta(seconds=OTP_EXPIRY_SECONDS),
        }
        return code

    def send_otp(self, username: str, email: str, callback=None):
        """Generate and send OTP via email in a background thread."""
        code = self.generate_otp(username)

        def _send():
            success = self._send_email(email, username, code)
            if callback:
                callback(success)

        thread = threading.Thread(target=_send, daemon=True)
        thread.start()
        return code

    def _send_email(self, recipient_email: str, username: str, code: str) -> bool:
        """Send OTP email via SMTP."""
        if not SMTP_USER or not SMTP_PASSWORD:
            otp_logger.warning(f"SMTP not configured. OTP for {username}: {code}")
            return False

        try:
            msg = MIMEMultipart()
            msg["From"] = SMTP_USER
            msg["To"] = recipient_email
            msg["Subject"] = "Your Login OTP"

            body = f"""Hello {username},

Your OTP for login is: {code}

This OTP will expire in 5 minutes.

If you didn't request this OTP, please ignore this email.

Best regards,
Your Application Team"""

            msg.attach(MIMEText(body, "plain"))

            context = ssl.create_default_context()
            with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
                server.starttls(context=context)
                server.login(SMTP_USER, SMTP_PASSWORD)
                server.sendmail(SMTP_USER, recipient_email, msg.as_string())

            otp_logger.info(f"OTP sent to {recipient_email} for user {username}")
            return True

        except Exception as e:
            otp_logger.error(f"Failed to send OTP to {recipient_email}: {e}")
            return False

    def verify_otp(self, username: str, code: str) -> tuple:
        """
        Verify OTP for username.
        Returns (success: bool, message: str)
        """
        entry = self._pending.get(username)

        if not entry:
            otp_logger.warning(f"No pending OTP for {username}")
            return False, "No OTP pending. Please request a new one."

        if datetime.now() > entry["expires"]:
            del self._pending[username]
            otp_logger.warning(f"Expired OTP attempt for {username}")
            return False, "OTP has expired. Please request a new one."

        if entry["code"] != code.strip():
            otp_logger.warning(f"Invalid OTP attempt for {username}")
            return False, "Invalid OTP. Please try again."

        del self._pending[username]
        otp_logger.info(f"OTP verified successfully for {username}")
        return True, "OTP verified successfully."

    def get_expiry_seconds(self, username: str) -> int:
        """Get remaining seconds before OTP expires. Returns 0 if expired/not found."""
        entry = self._pending.get(username)
        if not entry:
            return 0
        remaining = (entry["expires"] - datetime.now()).total_seconds()
        return max(0, int(remaining))

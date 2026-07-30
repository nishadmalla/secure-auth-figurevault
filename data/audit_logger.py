import logging
import os

from config import LOG_DIR


def _get_logger(name: str, filename: str) -> logging.Logger:
    """Create a file-based logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        os.makedirs(LOG_DIR, exist_ok=True)
        filepath = os.path.join(LOG_DIR, filename)
        handler = logging.FileHandler(filepath, encoding="utf-8")
        handler.setFormatter(logging.Formatter(
            "%(asctime)s | %(levelname)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        ))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


captcha_logger = _get_logger("captcha", "captcha_events.log")
login_logger = _get_logger("login", "login_events.log")
otp_logger = _get_logger("otp", "otp_events.log")

import re
import os
from config import MIN_PASSWORD_LENGTH, COMMON_PASSWORDS_FILE
from auth.hashing import verify_password

# Load common passwords once at module level
_common_passwords = set()
if os.path.exists(COMMON_PASSWORDS_FILE):
    with open(COMMON_PASSWORDS_FILE, "r", encoding="utf-8") as f:
        _common_passwords = {line.strip().lower() for line in f if line.strip()}

# Sequential patterns to reject
_SEQUENTIAL_PATTERNS = [
    "012345", "123456", "234567", "345678", "456789", "567890",
    "abcdef", "bcdefg", "cdefgh", "defghi", "efghij", "fghijk",
    "ghijkl", "hijklm", "ijklmn", "jklmno", "klmnop", "lmnopq",
    "mnopqr", "nopqrs", "opqrst", "pqrstu", "qrstuv", "rstuvw",
    "stuvwx", "tuvwxy", "uvwxyz",
    "qwerty", "asdfgh", "zxcvbn",
    "111111", "222222", "333333", "444444", "555555",
    "666666", "777777", "888888", "999999", "000000",
    "aaaaaa", "bbbbbb", "cccccc",
]


def validate_password(password: str) -> tuple:
    """
    Validate password against NIST-aligned policy.
    Returns (is_valid: bool, violations: list[str], checks: dict[str, bool])
    """
    checks = {
        "min_length": len(password) >= MIN_PASSWORD_LENGTH,
        "uppercase": bool(re.search(r"[A-Z]", password)),
        "lowercase": bool(re.search(r"[a-z]", password)),
        "digit": bool(re.search(r"[0-9]", password)),
        "special": bool(re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?`~]", password)),
        "not_common": not is_common_password(password),
        "not_sequential": not is_sequential(password),
    }

    violations = []
    if not checks["min_length"]:
        violations.append(f"Minimum {MIN_PASSWORD_LENGTH} characters")
    if not checks["uppercase"]:
        violations.append("At least one uppercase letter (A-Z)")
    if not checks["lowercase"]:
        violations.append("At least one lowercase letter (a-z)")
    if not checks["digit"]:
        violations.append("At least one number (0-9)")
    if not checks["special"]:
        violations.append("At least one special character (!@#$%^&*)")
    if not checks["not_common"]:
        violations.append("Password is too common")
    if not checks["not_sequential"]:
        violations.append("Password contains sequential patterns")

    is_valid = len(violations) == 0
    return is_valid, violations, checks


def compute_strength(password: str) -> tuple:
    """
    Compute password strength.
    Returns (label: str, color: str, score: int) where score is 0-5.
    """
    if not password:
        return "Weak", "#f44336", 0

    score = 0

    # Length scoring
    if len(password) >= 8:
        score += 1
    if len(password) >= 12:
        score += 1
    if len(password) >= 16:
        score += 1

    # Character variety
    if re.search(r"[A-Z]", password) and re.search(r"[a-z]", password):
        score += 1
    if re.search(r"[0-9]", password):
        score += 1
    if re.search(r"[!@#$%^&*()_+\-=\[\]{};':\"\\|,.<>/?`~]", password):
        score += 1

    if score <= 2:
        return "Weak", "#f44336", score
    elif score <= 4:
        return "Medium", "#ff9800", score
    else:
        return "Strong", "#4CAF50", score


def is_common_password(password: str) -> bool:
    """Check if password is in the common passwords blocklist."""
    return password.lower() in _common_passwords


def is_sequential(password: str) -> bool:
    """Check if password contains sequential or repeated patterns."""
    lower = password.lower()
    for pattern in _SEQUENTIAL_PATTERNS:
        if pattern in lower:
            return True
    return False


def is_in_history(password: str, history_hashes: list) -> bool:
    """Check if password matches any of the stored password hashes."""
    for old_hash in history_hashes:
        if verify_password(password, old_hash):
            return True
    return False

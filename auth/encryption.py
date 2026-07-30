"""AES field-level encryption using Fernet (AES-128-CBC + HMAC-SHA256).

Sensitive fields (email, contact) are encrypted at rest in MongoDB.
The encryption key must be a valid URL-safe base64-encoded 32-byte key,
generated once with:  python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
"""

from cryptography.fernet import Fernet, InvalidToken
from config import FIELD_ENCRYPTION_KEY

_fernet = Fernet(FIELD_ENCRYPTION_KEY.encode() if isinstance(FIELD_ENCRYPTION_KEY, str) else FIELD_ENCRYPTION_KEY)

# Prefix that marks a ciphertext, so we can detect unencrypted legacy values
_PREFIX = "enc:"


def encrypt(plaintext: str) -> str:
    """Encrypt a string. Returns the original if empty."""
    if not plaintext:
        return plaintext
    token = _fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")
    return _PREFIX + token


def decrypt(value: str) -> str:
    """Decrypt a string. Falls back to plaintext for legacy unencrypted data."""
    if not value:
        return value
    if not value.startswith(_PREFIX):
        return value  # legacy plaintext — return as-is
    try:
        return _fernet.decrypt(value[len(_PREFIX):].encode("utf-8")).decode("utf-8")
    except (InvalidToken, Exception):
        return value  # corrupted or wrong key — return raw rather than crash

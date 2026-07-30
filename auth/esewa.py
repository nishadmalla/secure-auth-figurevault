"""eSewa v2 payment helpers."""

import base64
import hashlib
import hmac
import json
import requests


def _sign(message: str, secret: str) -> str:
    """HMAC-SHA256 → base64 signature (eSewa v2 format)."""
    sig = hmac.new(
        secret.encode("utf-8"),
        message.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.b64encode(sig).decode("utf-8")


def build_payment_fields(
    total_amount: float,
    transaction_uuid: str,
    product_code: str,
    secret: str,
    success_url: str,
    failure_url: str,
) -> dict:
    """Return the form-field dict to POST to eSewa's payment URL."""
    amount = round(total_amount, 2)
    signed_field_names = "total_amount,transaction_uuid,product_code"
    message = f"total_amount={amount},transaction_uuid={transaction_uuid},product_code={product_code}"
    return {
        "amount":                   amount,
        "tax_amount":               "0",
        "total_amount":             amount,
        "transaction_uuid":         transaction_uuid,
        "product_code":             product_code,
        "product_service_charge":   "0",
        "product_delivery_charge":  "0",
        "success_url":              success_url,
        "failure_url":              failure_url,
        "signed_field_names":       signed_field_names,
        "signature":                _sign(message, secret),
    }


def verify_response_signature(payload: dict, secret: str) -> bool:
    """Verify the signature eSewa attaches to its callback payload."""
    signed_fields = payload.get("signed_field_names", "")
    if not signed_fields:
        return False
    parts = [f"{f}={payload.get(f, '')}" for f in signed_fields.split(",")]
    message = ",".join(parts)
    expected = _sign(message, secret)
    return hmac.compare_digest(expected, payload.get("signature", ""))


def decode_callback(data_b64: str) -> dict | None:
    """Decode the base64 JSON blob eSewa sends to the success/failure URL."""
    try:
        return json.loads(base64.b64decode(data_b64).decode("utf-8"))
    except Exception:
        return None


def _assert_allowed_host(url: str) -> None:
    """SSRF protection — abort if the URL target is not on the whitelist."""
    from urllib.parse import urlparse
    from config import SSRF_ALLOWED_HOSTS
    parsed = urlparse(url)
    host   = parsed.hostname or ""
    if not host or host not in SSRF_ALLOWED_HOSTS:
        raise ValueError(f"SSRF: outbound request to '{host}' is not allowed")


def check_transaction_status(
    transaction_uuid: str,
    total_amount: float,
    product_code: str,
    verify_url: str,
) -> dict | None:
    """Call eSewa's status API. Returns the response dict or None on error."""
    try:
        _assert_allowed_host(verify_url)  # SSRF guard
        resp = requests.get(
            verify_url,
            params={
                "product_code":     product_code,
                "transaction_uuid": transaction_uuid,
                "total_amount":     round(total_amount, 2),
            },
            timeout=10,
        )
        resp.raise_for_status()
        return resp.json()
    except Exception:
        return None

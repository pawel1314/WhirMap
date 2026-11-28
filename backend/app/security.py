from __future__ import annotations

import hashlib
import hmac
import os
import secrets
from cryptography.fernet import Fernet, InvalidToken

PASSWORD_ITERATIONS = 260_000


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS)
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, iterations_text, salt_hex, digest_hex = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_text)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def new_session_token() -> str:
    return secrets.token_urlsafe(40)
def _credential_cipher() -> Fernet:
    key = os.environ.get("WHIRMAP_CREDENTIAL_KEY", "").strip()

    if not key:
        raise RuntimeError(
            "WHIRMAP_CREDENTIAL_KEY environment variable is not configured"
        )

    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise RuntimeError(
            "WHIRMAP_CREDENTIAL_KEY is invalid"
        ) from exc


def encrypt_device_password(password: str) -> str:
    if not password:
        return ""

    cipher = _credential_cipher()
    return cipher.encrypt(password.encode("utf-8")).decode("utf-8")


def decrypt_device_password(encrypted_password: str) -> str:
    if not encrypted_password:
        return ""

    cipher = _credential_cipher()

    try:
        return cipher.decrypt(
            encrypted_password.encode("utf-8")
        ).decode("utf-8")
    except InvalidToken as exc:
        raise RuntimeError(
            "Unable to decrypt device password"
        ) from exc

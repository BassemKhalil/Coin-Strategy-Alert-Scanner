"""
API Key Encryption Module
Encrypts API keys at rest using Fernet (AES-128-CBC) symmetric encryption.
"""

import os
import base64
import hashlib
from pathlib import Path
from cryptography.fernet import Fernet, InvalidToken

KEY_FILE = Path(__file__).parent / ".encryption_key"


def _get_or_create_key() -> bytes:
    """Load or generate the encryption key."""
    if KEY_FILE.exists():
        return KEY_FILE.read_bytes().strip()

    key = Fernet.generate_key()
    KEY_FILE.write_bytes(key)
    # Restrict permissions to owner only
    try:
        os.chmod(KEY_FILE, 0o600)
    except OSError:
        pass
    return key


def _get_fernet() -> Fernet:
    return Fernet(_get_or_create_key())


def encrypt_value(plaintext: str) -> str:
    """Encrypt a string value, returning a base64-encoded ciphertext."""
    if not plaintext:
        return ""
    f = _get_fernet()
    token = f.encrypt(plaintext.encode("utf-8"))
    return token.decode("utf-8")


def decrypt_value(ciphertext: str) -> str:
    """Decrypt a base64-encoded ciphertext back to plaintext."""
    if not ciphertext:
        return ""
    f = _get_fernet()
    try:
        plaintext = f.decrypt(ciphertext.encode("utf-8"))
        return plaintext.decode("utf-8")
    except (InvalidToken, Exception):
        # If decryption fails, the value may be stored in plaintext (legacy)
        return ciphertext


def is_encrypted(value: str) -> bool:
    """Check if a value looks like a Fernet token."""
    if not value:
        return False
    try:
        decoded = base64.urlsafe_b64decode(value)
        # Fernet tokens start with version byte 0x80
        return len(decoded) >= 57 and decoded[0] == 0x80
    except Exception:
        return False


def migrate_plaintext_key(value: str) -> str:
    """Encrypt a value only if it is not already encrypted."""
    if not value:
        return ""
    if is_encrypted(value):
        return value
    return encrypt_value(value)

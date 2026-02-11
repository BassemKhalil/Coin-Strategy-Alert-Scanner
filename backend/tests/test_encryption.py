"""
Tests for the encryption module.
"""

import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from encryption import encrypt_value, decrypt_value, is_encrypted, migrate_plaintext_key


class TestEncryption:

    def test_encrypt_and_decrypt(self):
        original = "my_secret_api_key_12345"
        encrypted = encrypt_value(original)
        assert encrypted != original
        decrypted = decrypt_value(encrypted)
        assert decrypted == original

    def test_empty_string(self):
        assert encrypt_value("") == ""
        assert decrypt_value("") == ""

    def test_is_encrypted_detects_token(self):
        encrypted = encrypt_value("test_value")
        assert is_encrypted(encrypted) is True

    def test_is_encrypted_detects_plaintext(self):
        assert is_encrypted("plain_api_key") is False
        assert is_encrypted("") is False

    def test_migrate_plaintext_key_encrypts(self):
        plaintext = "my_plain_key"
        migrated = migrate_plaintext_key(plaintext)
        assert migrated != plaintext
        assert is_encrypted(migrated) is True
        assert decrypt_value(migrated) == plaintext

    def test_migrate_already_encrypted_key(self):
        original = "my_key"
        encrypted = encrypt_value(original)
        migrated = migrate_plaintext_key(encrypted)
        # Should not double-encrypt
        assert migrated == encrypted
        assert decrypt_value(migrated) == original

    def test_migrate_empty_key(self):
        assert migrate_plaintext_key("") == ""

    def test_decrypt_invalid_token_returns_original(self):
        """Decrypting a non-encrypted value should return the original (legacy support)."""
        result = decrypt_value("not_a_valid_fernet_token")
        assert result == "not_a_valid_fernet_token"

    def test_different_values_produce_different_tokens(self):
        enc1 = encrypt_value("key_one")
        enc2 = encrypt_value("key_two")
        assert enc1 != enc2

    def test_unicode_values(self):
        original = "api_key_with_unicode_\u00e9\u00e8\u00ea"
        encrypted = encrypt_value(original)
        decrypted = decrypt_value(encrypted)
        assert decrypted == original

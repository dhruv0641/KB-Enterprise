"""Unit tests for Windows DPAPI secret protection."""

from pathlib import Path
import pytest
from app.services.gemini.secret_storage import SecretManager, dpapi_decrypt, dpapi_encrypt

def test_dpapi_encrypt_decrypt_roundtrip():
    secret = "AIzaSyTestApiKeyForStudio1234567890"
    encrypted = dpapi_encrypt(secret)

    # Ensure cipher text is not plaintext
    assert secret not in encrypted
    assert len(encrypted) > len(secret)

    # Decrypt and assert identity
    decrypted = dpapi_decrypt(encrypted)
    assert decrypted == secret

def test_secret_manager_storage(tmp_path: Path):
    mgr = SecretManager(secrets_dir=tmp_path)
    assert mgr.get_gemini_api_key() is None

    test_key = "AIzaSy_Actual_Secret_Key_987654321"
    mgr.store_gemini_api_key(test_key)

    retrieved = mgr.get_gemini_api_key()
    assert retrieved == test_key

    # Delete
    mgr.delete_gemini_api_key()
    assert mgr.get_gemini_api_key() is None


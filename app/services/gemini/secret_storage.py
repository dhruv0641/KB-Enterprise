"""Secure credential storage for Windows using DPAPI (Data Protection API)."""

from __future__ import annotations
import base64
import ctypes
from ctypes import wintypes
import logging
from pathlib import Path
from typing import Optional
from app.core.paths import default_paths

logger = logging.getLogger("studio.secrets")

class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]

# Windows crypt32.dll bindings for DPAPI
crypt32 = ctypes.windll.crypt32

def dpapi_encrypt(plaintext: str) -> str:
    """Encrypt a string using the current Windows user's DPAPI credentials."""
    data_bytes = plaintext.encode("utf-8")
    in_blob = DATA_BLOB(len(data_bytes), ctypes.cast(ctypes.create_string_buffer(data_bytes), ctypes.POINTER(ctypes.c_char)))
    out_blob = DATA_BLOB()

    # CRYPTPROTECT_UI_FORBIDDEN = 0x1
    success = crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "ProductBackgroundStudioSecrets",
        None,
        None,
        None,
        0x1,
        ctypes.byref(out_blob),
    )
    if not success:
        raise ctypes.WinError()

    try:
        encrypted_bytes = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        return base64.b64encode(encrypted_bytes).decode("ascii")
    finally:
        ctypes.windll.kernel32.LocalFree(out_blob.pbData)

def dpapi_decrypt(cipher_b64: str) -> str:
    """Decrypt a DPAPI-encrypted base64 string using the current Windows user's credentials."""
    cipher_bytes = base64.b64decode(cipher_b64.encode("ascii"))
    in_blob = DATA_BLOB(len(cipher_bytes), ctypes.cast(ctypes.create_string_buffer(cipher_bytes), ctypes.POINTER(ctypes.c_char)))
    out_blob = DATA_BLOB()

    success = crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        0x1,
        ctypes.byref(out_blob),
    )
    if not success:
        raise ctypes.WinError()

    try:
        decrypted_bytes = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        return decrypted_bytes.decode("utf-8")
    finally:
        ctypes.windll.kernel32.LocalFree(out_blob.pbData)

class SecretManager:
    """Stores and retrieves secrets using Windows DPAPI."""

    def __init__(self, secrets_dir: Path | None = None) -> None:
        self.secrets_dir = secrets_dir or default_paths.secrets_dir
        self.secrets_dir.mkdir(parents=True, exist_ok=True)
        self.key_file = self.secrets_dir / "gemini_api.dat"

    def store_gemini_api_key(self, api_key: str) -> None:
        """Encrypt and save the Gemini API key."""
        encrypted_str = dpapi_encrypt(api_key.strip())
        self.key_file.write_text(encrypted_str, encoding="ascii")
        logger.info("Gemini API key encrypted and stored securely via DPAPI.")

    def get_gemini_api_key(self) -> Optional[str]:
        """Retrieve and decrypt the Gemini API key, or return None if not set."""
        if not self.key_file.exists():
            return None
        try:
            cipher_b64 = self.key_file.read_text(encoding="ascii").strip()
            if not cipher_b64:
                return None
            return dpapi_decrypt(cipher_b64)
        except Exception as e:
            logger.warning("Could not decrypt Gemini API key: %s", e)
            return None

    def delete_gemini_api_key(self) -> None:
        """Erase the stored API key."""
        if self.key_file.exists():
            self.key_file.unlink(missing_ok=True)
            logger.info("Stored Gemini API key removed.")

secret_manager = SecretManager()


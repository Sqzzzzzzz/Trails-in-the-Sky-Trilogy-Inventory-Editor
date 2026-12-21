"""Verify signed Sky releases with the Windows CNG ECDSA P-256 provider."""

import base64
import ctypes
import hashlib
import re
import sys

# Public BCRYPT_ECCKEY_BLOB only. No signing material is shipped with the editor.
PUBLIC_KEY = (
    "RUNTMSAAAAD9LDruSE3wFucrUNe5Qx8W8jtEDE3vCZmohg4mwv6adGNVhq0w9KeCN7mCI+qVNYXHCt/kU1gWV0ioUylP1kXL"
)


def verify(version: str, size: int, sha256: str, signature: str, notes: str) -> bool:
    if sys.platform != "win32" or type(size) is not int or size <= 0:
        return False
    try:
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version) or not re.fullmatch(
            "[0-9a-f]{64}", sha256
        ):
            return False
        key = base64.b64decode(PUBLIC_KEY, validate=True)
        sig = base64.b64decode(signature, validate=True)
        if len(sig) != 64 or not isinstance(notes, str) or not notes.strip():
            return False
        body = notes.replace("\r\n", "\n").strip()
        message = f"SkyInventory/1\n{version}\n{size}\n{sha256}\n{body}".encode()
        return _verify_hash(key, hashlib.sha256(message).digest(), sig)
    except (ValueError, TypeError, OSError, AttributeError):
        return False


def _verify_hash(blob: bytes, digest: bytes, signature: bytes) -> bool:
    # CNG takes raw, fixed-width r || s signatures, matching .NET ECDsaCng.SignData.
    cng = ctypes.WinDLL("bcrypt.dll", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
    handle, out, length = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.c_ulong
    wide, buf = ctypes.c_wchar_p, ctypes.c_char_p
    cng.BCryptOpenAlgorithmProvider.argtypes = [out, wide, wide, length]
    cng.BCryptImportKeyPair.argtypes = [handle, handle, wide, out, buf, length, length]
    cng.BCryptVerifySignature.argtypes = [handle, handle, buf, length, buf, length, length]
    cng.BCryptDestroyKey.argtypes = [handle]
    cng.BCryptCloseAlgorithmProvider.argtypes = [handle, length]
    provider, public = handle(), handle()
    if cng.BCryptOpenAlgorithmProvider(ctypes.byref(provider), "ECDSA_P256", None, 0):
        return False
    try:
        if cng.BCryptImportKeyPair(
            provider, None, "ECCPUBLICBLOB", ctypes.byref(public), blob, len(blob), 0
        ):
            return False
        try:
            return (
                cng.BCryptVerifySignature(
                    public, None, digest, len(digest), signature, len(signature), 0
                )
                == 0
            )
        finally:
            cng.BCryptDestroyKey(public)
    finally:
        cng.BCryptCloseAlgorithmProvider(provider, 0)

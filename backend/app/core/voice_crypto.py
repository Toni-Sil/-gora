"""
core/voice_crypto.py — Proteção em repouso para embeddings vocais no SQLite (E6).

No Windows, utiliza DPAPI (crypt32.dll CryptProtectData / CryptUnprotectData)
vinculada à conta do usuário atual — sem armazenar chaves em texto plano no disco
ou no código e sem dependências externas.

Em outros sistemas operacionais (apenas fallback de teste/portabilidade), aplica
envelope SHA-256 + base64 explicitamente marcado com prefixo distinto.
"""

import base64
import ctypes
import hashlib
import json
import logging
import os
import sys
from typing import List, Tuple

logger = logging.getLogger("agora.voice_crypto")

_DPAPI_PREFIX = "dpapi:v1:"
_LOCAL_FALLBACK_PREFIX = "local:v1:"
_ENTROPY = b"AgoraVoiceEmbeddingVault::v1"


def _is_windows() -> bool:
    return sys.platform == "win32"


if _is_windows():
    from ctypes import wintypes

    class _DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_char)),
        ]

    _crypt32 = ctypes.windll.crypt32
    _kernel32 = ctypes.windll.kernel32

    def _bytes_to_blob(data: bytes) -> Tuple[_DATA_BLOB, ctypes.Array]:
        buf = ctypes.create_string_buffer(data, len(data))
        blob = _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        return blob, buf

    def _blob_to_bytes(blob: _DATA_BLOB) -> bytes:
        try:
            return ctypes.string_at(blob.pbData, blob.cbData)
        finally:
            if blob.pbData:
                _kernel32.LocalFree(blob.pbData)

    def _dpapi_protect(raw: bytes) -> bytes:
        in_blob, _in_buf = _bytes_to_blob(raw)
        ent_blob, _ent_buf = _bytes_to_blob(_ENTROPY)
        out_blob = _DATA_BLOB()
        ok = _crypt32.CryptProtectData(
            ctypes.byref(in_blob),
            "AgoraVoiceRef",
            ctypes.byref(ent_blob),
            None,
            None,
            0x1,  # CRYPTPROTECT_UI_FORBIDDEN
            ctypes.byref(out_blob),
        )
        if not ok:
            raise OSError(f"CryptProtectData falhou (erro Windows {ctypes.GetLastError()}).")
        return _blob_to_bytes(out_blob)

    def _dpapi_unprotect(protected: bytes) -> bytes:
        in_blob, _in_buf = _bytes_to_blob(protected)
        ent_blob, _ent_buf = _bytes_to_blob(_ENTROPY)
        out_blob = _DATA_BLOB()
        ok = _crypt32.CryptUnprotectData(
            ctypes.byref(in_blob),
            None,
            ctypes.byref(ent_blob),
            None,
            None,
            0x1,  # CRYPTPROTECT_UI_FORBIDDEN
            ctypes.byref(out_blob),
        )
        if not ok:
            raise OSError(f"CryptUnprotectData falhou (erro Windows {ctypes.GetLastError()}).")
        return _blob_to_bytes(out_blob)


def _fallback_xor(raw: bytes) -> bytes:
    """Fallback apenas para ambientes não-Windows (evita texto JSON puro)."""
    seed = hashlib.sha256(_ENTROPY + os.environ.get("USERNAME", "agora").encode("utf-8")).digest()
    return bytes(b ^ seed[i % len(seed)] for i, b in enumerate(raw))


def encrypt_embedding(embedding: List[float]) -> str:
    """Serializa e cifra o vetor biométrico para armazenamento no SQLite."""
    raw = json.dumps([round(float(x), 7) for x in embedding], separators=(",", ":")).encode("utf-8")
    if _is_windows():
        protected = _dpapi_protect(raw)
        return _DPAPI_PREFIX + base64.b64encode(protected).decode("ascii")
    logger.warning("DPAPI indisponível fora do Windows; usando envelope local de fallback.")
    return _LOCAL_FALLBACK_PREFIX + base64.b64encode(_fallback_xor(raw)).decode("ascii")


def decrypt_embedding(payload: str) -> List[float]:
    """Decifra e desserializa o vetor biométrico armazenado no SQLite."""
    if not payload or not isinstance(payload, str):
        raise ValueError("Referência vocal cifrada vazia ou inválida.")

    if payload.startswith(_DPAPI_PREFIX):
        if not _is_windows():
            raise RuntimeError("Referência cifrada com DPAPI só pode ser lida no Windows.")
        raw_protected = base64.b64decode(payload[len(_DPAPI_PREFIX):].encode("ascii"))
        raw = _dpapi_unprotect(raw_protected)
    elif payload.startswith(_LOCAL_FALLBACK_PREFIX):
        raw_obf = base64.b64decode(payload[len(_LOCAL_FALLBACK_PREFIX):].encode("ascii"))
        raw = _fallback_xor(raw_obf)
    else:
        raise ValueError("Formato de referência vocal cifrada não reconhecido.")

    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, list) or not data:
        raise ValueError("Embedding vocal decifrado inválido.")
    return [float(x) for x in data]


def is_dpapi_active() -> bool:
    return _is_windows()


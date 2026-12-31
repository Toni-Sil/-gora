"""
core/security.py — Funções de segurança e criptografia local para PIN e perfis.

Regras e conformidade:
  - SDD Seção 18 (PIN local e lembranças reservadas), OPS08, OPS09.
  - PIN nunca trafega em texto puro em logs, requisições de IA ou histórico.
  - PBKDF2-HMAC-SHA256 com 100.000 iterações e salt aleatório de 16 bytes.
  - Tempo constante via hmac.compare_digest contra timing attacks.
  - Bloqueio após 3 tentativas consecutivas com expiração temporária (5 minutos).
"""

import hashlib
import hmac
import secrets
from datetime import datetime, timezone, timedelta
from typing import Tuple, Optional


MAX_PIN_ATTEMPTS = 3
LOCKOUT_MINUTES = 5


def validate_pin_format(pin: str) -> bool:
    """Valida se o PIN possui entre 4 e 8 dígitos estritamente numéricos."""
    if not pin or not isinstance(pin, str):
        return False
    pin_clean = pin.strip()
    return pin_clean.isdigit() and 4 <= len(pin_clean) <= 8


def hash_pin(pin: str) -> Tuple[str, str]:
    """Gera um salt aleatório e deriva o hash PBKDF2-HMAC-SHA256."""
    if not validate_pin_format(pin):
        raise ValueError("O PIN deve conter entre 4 e 8 dígitos numéricos.")

    salt = secrets.token_hex(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256",
        pin.strip().encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    )
    return salt, derived.hex()


def verify_pin(pin: str, salt: str, expected_hash: str) -> bool:
    """Verifica se o PIN corresponde ao hash esperado em tempo constante."""
    if not validate_pin_format(pin) or not salt or not expected_hash:
        return False

    derived = hashlib.pbkdf2_hmac(
        "sha256",
        pin.strip().encode("utf-8"),
        salt.encode("utf-8"),
        100_000,
    )
    return hmac.compare_digest(derived.hex(), expected_hash)


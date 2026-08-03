"""Encrypted-at-rest secrets (docs/SECURITY.md §4) — GitHub/Google tokens are
never stored in plaintext. Fernet with a key from the environment; swap for a
KMS-backed implementation in production by replacing `get_encryptor`."""
from __future__ import annotations

import os

from cryptography.fernet import Fernet


class Encryptor:
    def __init__(self, key: str) -> None:
        self._fernet = Fernet(key.encode())

    def encrypt(self, plaintext: str) -> str:
        return self._fernet.encrypt(plaintext.encode()).decode()

    def decrypt(self, ciphertext: str) -> str:
        return self._fernet.decrypt(ciphertext.encode()).decode()


def get_encryptor() -> Encryptor:
    """Builds fresh from the current env on every call (no process-wide
    cache): construction is cheap, and a cached singleton keyed off an env
    var is exactly the cross-test-module collision trap documented for
    `get_settings`/`get_engine` — not worth repeating here."""
    key = os.getenv("ENCRYPTION_KEY")
    if not key:
        raise RuntimeError(
            "ENCRYPTION_KEY is not set. Generate one with "
            "`python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\"` "
            "and set it in the environment before storing OAuth tokens."
        )
    return Encryptor(key)

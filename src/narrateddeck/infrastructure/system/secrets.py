"""OS-backed secret storage (Windows Credential Manager via keyring).
API keys are never written to files, project JSON, or logs.

If no OS keyring backend exists (e.g. stripped-down environments), reads
return None and writes raise a friendly error — cloud providers then simply
report themselves unavailable instead of crashing the application."""
from __future__ import annotations

import contextlib

import keyring
import keyring.errors

from ...errors import ErrorCode, NarratedDeckError

_SERVICE = "NarratedDeckStudio"


def backend_available() -> bool:
    try:
        return not isinstance(keyring.get_keyring(), keyring.backends.fail.Keyring)
    except Exception:                                             # noqa: BLE001
        return False


def set_api_key(provider: str, key: str) -> None:
    try:
        keyring.set_password(_SERVICE, f"tts:{provider}", key)
    except keyring.errors.KeyringError as exc:
        raise NarratedDeckError(
            ErrorCode.TTS_PROVIDER_UNAVAILABLE,
            "This computer has no secure credential store, so cloud voice keys cannot be saved.",
            "Cloud voices are optional; all local voices work without them.") from exc


def get_api_key(provider: str) -> str | None:
    try:
        return keyring.get_password(_SERVICE, f"tts:{provider}")
    except keyring.errors.KeyringError:
        return None


def delete_api_key(provider: str) -> None:
    with contextlib.suppress(keyring.errors.KeyringError):
        keyring.delete_password(_SERVICE, f"tts:{provider}")

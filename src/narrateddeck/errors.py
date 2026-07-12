"""Application error model: every user-facing failure carries a stable code,
a plain-language message, remediation advice and a diagnostic id."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from enum import Enum


class ErrorCode(str, Enum):
    INVALID_FILE = "NDS-1001"
    ENCRYPTED_PRESENTATION = "NDS-1002"
    ZIP_BOMB_SUSPECTED = "NDS-1003"
    FILE_TOO_LARGE = "NDS-1004"
    UNSUPPORTED_FORMAT = "NDS-1005"
    NO_NARRATION_SCRIPT = "NDS-2001"
    PLACEHOLDER_SCRIPT = "NDS-2002"
    REFERENCE_AUDIO_TOO_NOISY = "NDS-3001"
    REFERENCE_AUDIO_TOO_SHORT = "NDS-3002"
    VOICE_CONSENT_REQUIRED = "NDS-3003"
    TTS_PROVIDER_UNAVAILABLE = "NDS-4001"
    TTS_MODEL_NOT_INSTALLED = "NDS-4002"
    TTS_GENERATION_FAILED = "NDS-4003"
    TTS_OUT_OF_MEMORY = "NDS-4004"
    TTS_OUTPUT_SUSPECT = "NDS-4005"
    AUDIO_PROCESSING_FAILED = "NDS-5001"
    FFMPEG_UNAVAILABLE = "NDS-5002"
    EMBEDDING_FAILED = "NDS-6001"
    RELATIONSHIP_VALIDATION_FAILED = "NDS-6002"
    POWERPOINT_UNAVAILABLE = "NDS-7001"
    POWERPOINT_COM_TIMEOUT = "NDS-7002"
    POWERPOINT_MODAL_DIALOG = "NDS-7003"
    INSUFFICIENT_DISK_SPACE = "NDS-8001"
    PROJECT_SOURCE_CHANGED = "NDS-8002"
    INTERNAL = "NDS-9999"


@dataclass
class NarratedDeckError(Exception):
    code: ErrorCode
    message: str
    remediation: str = ""
    slide_number: int | None = None
    work_preserved: bool = True
    retryable: bool = False
    diagnostic_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])

    def __post_init__(self) -> None:
        super().__init__(self.message)

    def to_dict(self) -> dict:
        return {
            "code": self.code.value,
            "message": self.message,
            "remediation": self.remediation,
            "slide_number": self.slide_number,
            "work_preserved": self.work_preserved,
            "retryable": self.retryable,
            "diagnostic_id": self.diagnostic_id,
        }

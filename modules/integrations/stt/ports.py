"""Speech-to-Text port and value objects for WhatsApp voice notes."""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class MediaPayload:
    """Binary media payload downloaded from a messaging provider."""

    data: bytes
    mime_type: str
    filename: str
    duration_seconds: float | None = None


@dataclass(frozen=True, slots=True)
class STTResult:
    """Transcript produced by a speech-to-text provider."""

    text: str
    language: str | None = None
    duration_seconds: float | None = None
    provider: str = "mock"
    model: str | None = None


class STTProvider(Protocol):
    """Port abstracting speech-to-text transcription of voice notes."""

    def transcribe(self, media: MediaPayload) -> STTResult:
        """Transcribe an audio payload; raise ExternalServiceError on provider failure."""
        ...

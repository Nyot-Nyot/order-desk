"""Speech-to-Text adapters: deterministic mock and OpenAI-compatible HTTP provider."""

import httpx

from modules.integrations.stt.ports import MediaPayload, STTResult
from shared.config import Settings
from shared.exceptions.errors import ExternalServiceError

_MOCK_TRANSCRIPT = "Mohon kirim ringkasan pesanan dalam bentuk teks."


class MockSTTProvider:
    """Deterministic offline speech-to-text double for tests and local demos."""

    def __init__(self, transcript: str = _MOCK_TRANSCRIPT, language: str = "id") -> None:
        self._transcript = transcript
        self._language = language

    def transcribe(self, media: MediaPayload) -> STTResult:
        """Return a fixed transcript regardless of the audio payload."""
        return STTResult(
            text=self._transcript,
            language=self._language,
            duration_seconds=media.duration_seconds,
            provider="mock",
        )


class OpenAICompatibleSTTProvider:
    """Speech-to-text adapter for OpenAI-compatible `/audio/transcriptions` endpoints.

    Works with NVIDIA NIM-hosted Whisper deployments and other gateways that accept
    multipart audio uploads with an `Authorization: Bearer <api key>` header.
    """

    def __init__(
        self,
        settings: Settings,
        *,
        client: httpx.Client | None = None,
    ) -> None:
        if not settings.stt_api_key:
            raise ExternalServiceError(
                code="STT_NOT_CONFIGURED",
                message="STT_API_KEY must be configured for speech-to-text transcription",
                status_code=503,
            )
        self._base_url = settings.stt_base_url.rstrip("/")
        self._api_key = settings.stt_api_key
        self._model = settings.stt_model
        self._language = settings.stt_language
        self._timeout = settings.stt_timeout_seconds
        self._client = client

    def transcribe(self, media: MediaPayload) -> STTResult:
        """Transcribe an audio payload through the configured HTTP endpoint."""
        url = f"{self._base_url}/audio/transcriptions"
        files = {"file": (media.filename, media.data, media.mime_type)}
        data: dict[str, str] = {}
        if self._model:
            data["model"] = self._model
        if self._language:
            data["language"] = self._language

        client = self._client or httpx.Client(timeout=self._timeout)
        try:
            response = client.post(
                url,
                headers={"Authorization": f"Bearer {self._api_key}"},
                files=files,
                data=data,
                timeout=self._timeout,
            )
        except httpx.TimeoutException as exc:
            raise ExternalServiceError(
                code="STT_TIMEOUT",
                message=f"Speech-to-text provider timed out after {self._timeout}s",
                status_code=504,
            ) from exc
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="STT_UNAVAILABLE",
                message=f"Speech-to-text provider request failed: {exc}",
                status_code=502,
            ) from exc
        finally:
            if self._client is None:
                client.close()

        if response.status_code >= 400:
            raise ExternalServiceError(
                code="STT_REJECTED",
                message=(
                    f"Speech-to-text provider returned HTTP {response.status_code}: "
                    f"{response.text[:200]}"
                ),
                status_code=502,
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise ExternalServiceError(
                code="STT_MALFORMED_RESPONSE",
                message="Speech-to-text provider returned a non-JSON response",
                status_code=502,
            ) from exc

        text = str(payload.get("text") or "").strip()
        if not text:
            raise ExternalServiceError(
                code="STT_EMPTY_TRANSCRIPT",
                message="Speech-to-text provider returned an empty transcript",
                status_code=502,
            )
        return STTResult(
            text=text,
            language=str(payload.get("language") or self._language or "") or None,
            duration_seconds=_optional_float(payload.get("duration")),
            provider="http",
            model=str(payload.get("model") or self._model or "") or None,
        )


def _optional_float(value: object) -> float | None:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None

"""Meta Embedded Signup code-exchange service (Phase 19).

Flow: the dashboard opens Meta's Embedded Signup dialog (Facebook JS SDK).
After the business owner completes the dialog Meta returns a short-lived
``code``; this service exchanges it for WhatsApp Business assets:

1. ``code`` -> short-lived user access token (``/{app}/access_token``).
2. Short-lived -> long-lived token (``fb_exchange_token``).
3. Long-lived token -> the WhatsApp Business Account created by the signup.
4. WABA -> the business phone number (``phone_number_id``).

The resulting credentials are stored on the tenant's ``tenant_whatsapp_configs``
row (mode ``cloud``), which the existing per-tenant resolver and webhook
routing (Phase 17) already consume — no other plumbing changes are needed.
"""

from dataclasses import dataclass
from uuid import UUID

import httpx
from sqlalchemy.orm import Session

from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.tenants.application.services import upsert_whatsapp_config
from shared.config import Settings
from shared.exceptions.errors import ExternalServiceError, ValidationAppError


@dataclass(frozen=True, slots=True)
class EmbeddedSignupResult:
    """Outcome of a successful Embedded Signup exchange."""

    phone_number_id: str
    display_phone_number: str | None
    waba_id: str
    waba_name: str | None


class MetaEmbeddedSignupService:
    """Exchanges Embedded Signup codes for per-tenant WhatsApp Cloud credentials."""

    def __init__(
        self,
        db: Session,
        settings: Settings,
        *,
        transport: httpx.BaseTransport | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        self._db = db
        self._settings = settings
        self._transport = transport
        self._timeout = timeout_seconds

    @property
    def is_configured(self) -> bool:
        """Whether the Meta app credentials needed for signup are present."""
        return self._settings.meta_embedded_signup_enabled

    def public_config(self) -> dict[str, object]:
        """Non-secret configuration the frontend needs to offer the signup button."""
        return {
            "enabled": self.is_configured,
            "app_id": self._settings.meta_app_id.strip() or None,
            "config_id": self._settings.meta_embedded_signup_config_id.strip() or None,
            "graph_api_version": self._settings.meta_graph_api_version,
        }

    def exchange_code(
        self,
        *,
        tenant_id: UUID,
        actor_id: UUID,
        code: str,
        waba_id_hint: str | None = None,
    ) -> EmbeddedSignupResult:
        """Run the full code exchange and persist the tenant's cloud credentials."""
        if not self.is_configured:
            raise ValidationAppError(
                code="META_SIGNUP_NOT_CONFIGURED",
                message=(
                    "Embedded Signup belum dikonfigurasi di deployment ini. "
                    "Hubungi admin platform untuk memasang META_APP_ID / "
                    "META_APP_SECRET / META_EMBEDDED_SIGNUP_CONFIG_ID."
                ),
            )
        if not code.strip():
            raise ValidationAppError(
                code="INVALID_SIGNUP_CODE",
                message="Kode Embedded Signup dari Meta tidak boleh kosong.",
            )

        short_token = self._fetch_short_lived_token(code.strip())
        long_token = self._exchange_long_lived_token(short_token)
        waba_id, waba_name = self._resolve_waba(long_token, waba_id_hint)
        phone_number_id, display_phone = self._resolve_phone_number(long_token, waba_id)

        upsert_whatsapp_config(
            self._db,
            tenant_id,
            whatsapp_mode="cloud",
            whatsapp_access_token=long_token,
            whatsapp_phone_number_id=phone_number_id,
            # The app-level webhook subscription uses the global verify token;
            # signature verification needs the Meta app secret.
            whatsapp_app_secret=self._settings.meta_app_secret.strip(),
            whatsapp_verify_token="",
            bridge_url="",
            bridge_secret="",
        )
        AuditService(self._db).record(
            actor_type=ActorType.USER,
            actor_id=str(actor_id),
            action="whatsapp.embedded_signup_completed",
            entity_type="integration",
            entity_id="whatsapp_cloud",
            tenant_id=tenant_id,
            details={
                "waba_id": waba_id,
                "phone_number_id": phone_number_id,
                "display_phone_number": display_phone,
            },
        )
        self._db.commit()
        return EmbeddedSignupResult(
            phone_number_id=phone_number_id,
            display_phone_number=display_phone,
            waba_id=waba_id,
            waba_name=waba_name,
        )

    # -- Graph API helpers -------------------------------------------------

    def _graph_url(self, path: str) -> str:
        version = self._settings.meta_graph_api_version.strip().lstrip("/")
        return f"{self._settings.meta_graph_api_base_url.rstrip('/')}/{version}/{path.lstrip('/')}"

    def _client(self) -> httpx.Client:
        return httpx.Client(transport=self._transport, timeout=self._timeout)

    def _fetch_short_lived_token(self, code: str) -> str:
        params = {
            "client_id": self._settings.meta_app_id.strip(),
            "client_secret": self._settings.meta_app_secret.strip(),
            "code": code,
        }
        url = (
            f"{self._settings.meta_graph_api_base_url.rstrip('/')}/"
            f"{self._settings.meta_app_id.strip()}/access_token"
        )
        try:
            with self._client() as client:
                response = client.get(url, params=params)
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="META_GRAPH_UNREACHABLE",
                message="Tidak dapat menghubungi Graph API Meta.",
                status_code=502,
            ) from exc
        data = self._parse(response, "Gagal menukar kode Embedded Signup")
        token = str(data.get("access_token") or "").strip()
        if not token:
            raise ExternalServiceError(
                code="META_SIGNUP_FAILED",
                message="Meta tidak mengembalikan access token untuk kode signup ini.",
                status_code=502,
            )
        return token

    def _exchange_long_lived_token(self, short_token: str) -> str:
        params = {
            "grant_type": "fb_exchange_token",
            "client_id": self._settings.meta_app_id.strip(),
            "client_secret": self._settings.meta_app_secret.strip(),
            "fb_exchange_token": short_token,
        }
        try:
            with self._client() as client:
                response = client.get(
                    self._graph_url("oauth/access_token"), params=params
                )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="META_GRAPH_UNREACHABLE",
                message="Tidak dapat memperpanjang token Meta.",
                status_code=502,
            ) from exc
        data = self._parse(response, "Gagal memperpanjang token Meta")
        token = str(data.get("access_token") or "").strip()
        return token or short_token

    def _resolve_waba(self, token: str, waba_id_hint: str | None) -> tuple[str, str | None]:
        params = {
            "fields": "id,name,verification_state",
            "access_token": token,
        }
        try:
            with self._client() as client:
                response = client.get(
                    self._graph_url("me/whatsapp_business_accounts"), params=params
                )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="META_GRAPH_UNREACHABLE",
                message="Tidak dapat membaca WhatsApp Business Account dari Meta.",
                status_code=502,
            ) from exc
        data = self._parse(response, "Gagal membaca WhatsApp Business Account")
        accounts = data.get("data") or []
        if not isinstance(accounts, list) or not accounts:
            raise ExternalServiceError(
                code="META_WABA_NOT_FOUND",
                message=(
                    "Tidak ada WhatsApp Business Account yang terhubung ke akun Meta ini. "
                    "Selesaikan ulang Embedded Signup dan pastikan nomor bisnis terdaftar."
                ),
                status_code=502,
            )
        if waba_id_hint:
            for account in accounts:
                if str(account.get("id")) == waba_id_hint.strip():
                    return str(account["id"]), str(account.get("name") or "") or None
        first = accounts[0]
        return str(first["id"]), str(first.get("name") or "") or None

    def _resolve_phone_number(self, token: str, waba_id: str) -> tuple[str, str | None]:
        params = {
            "fields": "id,display_phone_number,verified_name,code_status",
            "access_token": token,
        }
        try:
            with self._client() as client:
                response = client.get(
                    self._graph_url(f"{waba_id}/phone_numbers"), params=params
                )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                code="META_GRAPH_UNREACHABLE",
                message="Tidak dapat membaca daftar nomor WhatsApp dari Meta.",
                status_code=502,
            ) from exc
        data = self._parse(response, "Gagal membaca nomor WhatsApp")
        numbers = data.get("data") or []
        if not isinstance(numbers, list) or not numbers:
            raise ExternalServiceError(
                code="META_PHONE_NOT_FOUND",
                message=(
                    "Belum ada nomor WhatsApp pada akun bisnis ini. "
                    "Tambahkan nomor lewat Embedded Signup atau WhatsApp Manager Meta."
                ),
                status_code=502,
            )
        first = numbers[0]
        return str(first["id"]), str(first.get("display_phone_number") or "") or None

    def _parse(self, response: httpx.Response, message: str) -> dict:
        if response.status_code >= 400:
            detail = ""
            try:
                detail = str(response.json().get("error", {}).get("message") or "")[:200]
            except Exception:  # noqa: BLE001 - best-effort detail only
                detail = response.text[:200]
            raise ExternalServiceError(
                code="META_GRAPH_ERROR",
                message=f"{message} (HTTP {response.status_code}). {detail}".strip(),
                status_code=502,
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise ExternalServiceError(
                code="META_GRAPH_ERROR",
                message=f"{message}: respons Meta bukan JSON.",
                status_code=502,
            ) from exc
        if not isinstance(data, dict):
            raise ExternalServiceError(
                code="META_GRAPH_ERROR",
                message=f"{message}: struktur respons tak terduga.",
                status_code=502,
            )
        return data
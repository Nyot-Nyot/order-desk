"""Supabase Auth HTTP + JWKS adapter."""

from functools import lru_cache
from uuid import UUID

import httpx
import jwt
from jwt import PyJWKClient

from modules.auth.application.ports import AuthSession, VerifiedIdentity
from shared.config import Settings
from shared.exceptions.errors import AuthenticationError, ExternalServiceError


@lru_cache(maxsize=4)
def _get_jwk_client(jwks_url: str) -> PyJWKClient:
    return PyJWKClient(jwks_url, cache_keys=True, lifespan=600)


class SupabaseAuthGateway:
    """AuthGateway implementation backed by Supabase GoTrue Auth."""

    def __init__(self, settings: Settings, timeout_seconds: float = 10.0) -> None:
        self._base_url = settings.supabase_url.rstrip("/")
        self._api_key = settings.supabase_publishable_key
        self._service_key = settings.supabase_secret_key
        self._audience = settings.supabase_jwt_audience
        self._jwt_secret = settings.supabase_jwt_secret
        self._timeout = timeout_seconds

    def _ensure_configured(self) -> None:
        if not self._base_url or not self._api_key:
            raise ExternalServiceError(
                code="AUTH_NOT_CONFIGURED",
                message="Supabase Auth URL or publishable key is not configured",
                status_code=503,
            )

    def _ensure_admin_configured(self) -> None:
        if not self._service_key:
            raise ExternalServiceError(
                code="AUTH_ADMIN_NOT_CONFIGURED",
                message="Supabase service key is required for account provisioning",
                status_code=503,
            )

    def _admin_headers(self) -> dict[str, str]:
        self._ensure_admin_configured()
        return {
            "apikey": self._service_key,
            "Authorization": f"Bearer {self._service_key}",
            "Content-Type": "application/json",
        }

    def _headers(self, access_token: str | None = None) -> dict[str, str]:
        headers = {
            "apikey": self._api_key,
            "Content-Type": "application/json",
        }
        if access_token:
            headers["Authorization"] = f"Bearer {access_token}"
        return headers

    def sign_in_with_password(self, email: str, password: str) -> AuthSession:
        """Authenticate email and password against Supabase Auth."""
        self._ensure_configured()
        url = f"{self._base_url}/auth/v1/token?grant_type=password"
        try:
            response = httpx.post(
                url,
                headers=self._headers(),
                json={"email": email.strip().lower(), "password": password},
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(message="Unable to reach Supabase Auth") from exc

        if response.status_code in (400, 401):
            raise AuthenticationError(
                message="Invalid email or password",
                code="INVALID_CREDENTIALS",
            )
        if response.status_code >= 400:
            raise ExternalServiceError(
                message=f"Supabase Auth returned status {response.status_code}"
            )

        payload = response.json()
        user_data = payload.get("user") or {}
        try:
            user_id = UUID(user_data["id"])
        except (KeyError, ValueError, TypeError) as exc:
            raise ExternalServiceError(message="Malformed user ID from Supabase Auth") from exc

        return AuthSession(
            user_id=user_id,
            email=str(user_data.get("email") or email),
            access_token=str(payload["access_token"]),
            refresh_token=str(payload.get("refresh_token") or ""),
            token_type=str(payload.get("token_type") or "bearer"),
            expires_in=int(payload.get("expires_in") or 3600),
        )

    def refresh_session(self, refresh_token: str) -> AuthSession:
        """Rotate a Supabase session using the refresh token grant."""
        self._ensure_configured()
        if not refresh_token.strip():
            raise AuthenticationError(
                message="Refresh token is required",
                code="INVALID_REFRESH_TOKEN",
            )
        url = f"{self._base_url}/auth/v1/token?grant_type=refresh_token"
        try:
            response = httpx.post(
                url,
                headers=self._headers(),
                json={"refresh_token": refresh_token.strip()},
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(message="Unable to reach Supabase Auth") from exc

        if response.status_code in (400, 401):
            raise AuthenticationError(
                message="Refresh token is invalid or has expired",
                code="INVALID_REFRESH_TOKEN",
            )
        if response.status_code >= 400:
            raise ExternalServiceError(
                message=f"Supabase Auth refresh returned status {response.status_code}"
            )

        payload = response.json()
        user_data = payload.get("user") or {}
        try:
            user_id = UUID(user_data["id"])
        except (KeyError, ValueError, TypeError) as exc:
            raise ExternalServiceError(message="Malformed user ID from Supabase Auth") from exc

        rotated_refresh = str(payload.get("refresh_token") or "")
        if not rotated_refresh:
            raise ExternalServiceError(
                message="Supabase Auth did not return a rotated refresh token"
            )

        return AuthSession(
            user_id=user_id,
            email=str(user_data.get("email") or ""),
            access_token=str(payload["access_token"]),
            refresh_token=rotated_refresh,
            token_type=str(payload.get("token_type") or "bearer"),
            expires_in=int(payload.get("expires_in") or 3600),
        )

    def register_account(
        self,
        email: str,
        password: str,
        *,
        full_name: str | None = None,
    ) -> UUID:
        """Create a Supabase Auth account through the admin API."""
        self._ensure_configured()
        self._ensure_admin_configured()
        normalized = email.strip().lower()
        body: dict[str, object] = {
            "email": normalized,
            "password": password,
            "email_confirm": True,
        }
        if full_name:
            body["user_metadata"] = {"full_name": full_name}

        url = f"{self._base_url}/auth/v1/admin/users"
        try:
            response = httpx.post(
                url,
                headers=self._admin_headers(),
                json=body,
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(message="Unable to reach Supabase Auth") from exc

        if response.status_code >= 400:
            existing = self.find_account_by_email(normalized)
            if existing is not None:
                return existing.user_id
            raise ExternalServiceError(
                message=(
                    "Supabase Auth could not create the account "
                    f"(status {response.status_code})"
                ),
                status_code=502,
            )

        payload = response.json()
        try:
            return UUID(str(payload["id"]))
        except (KeyError, ValueError, TypeError) as exc:
            raise ExternalServiceError(message="Malformed user ID from Supabase Auth") from exc

    def list_accounts(self) -> list[VerifiedIdentity]:
        """List Supabase Auth accounts for provisioning synchronisation."""
        self._ensure_configured()
        self._ensure_admin_configured()
        accounts: list[VerifiedIdentity] = []
        page = 1
        while page <= 20:
            url = f"{self._base_url}/auth/v1/admin/users?per_page=200&page={page}"
            try:
                response = httpx.get(
                    url,
                    headers=self._admin_headers(),
                    timeout=self._timeout,
                )
            except httpx.HTTPError as exc:
                raise ExternalServiceError(message="Unable to reach Supabase Auth") from exc
            if response.status_code >= 400:
                raise ExternalServiceError(
                    message=f"Supabase Auth account listing failed (status {response.status_code})",
                    status_code=502,
                )
            payload = response.json()
            users = payload.get("users") if isinstance(payload, dict) else None
            if not isinstance(users, list) or not users:
                break
            for raw in users:
                if not isinstance(raw, dict):
                    continue
                try:
                    user_id = UUID(str(raw["id"]))
                except (KeyError, ValueError, TypeError):
                    continue
                accounts.append(
                    VerifiedIdentity(user_id=user_id, email=str(raw.get("email") or ""))
                )
            if len(users) < 200:
                break
            page += 1
        return accounts

    def find_account_by_email(self, email: str) -> VerifiedIdentity | None:
        """Return the identity-provider account matching an email address."""
        normalized = email.strip().lower()
        for account in self.list_accounts():
            if account.email.strip().lower() == normalized:
                return account
        return None

    def sign_out(self, access_token: str) -> None:
        """Revoke current Supabase session via /auth/v1/logout."""
        self._ensure_configured()
        url = f"{self._base_url}/auth/v1/logout"
        try:
            response = httpx.post(
                url,
                headers=self._headers(access_token=access_token),
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(message="Unable to reach Supabase Auth") from exc

        if response.status_code in (401, 403):
            raise AuthenticationError(message="Invalid or expired session", code="INVALID_TOKEN")
        if response.status_code >= 400:
            raise ExternalServiceError(message="Failed to revoke session with Supabase Auth")

    def verify_access_token(self, access_token: str) -> VerifiedIdentity:
        """Verify Supabase JWT and confirm session is still active."""
        self._ensure_configured()
        issuer = f"{self._base_url}/auth/v1"
        payload = self._decode_jwt(access_token, issuer)

        # Verify session has not been logged out/revoked on Supabase Auth.
        try:
            response = httpx.get(
                f"{self._base_url}/auth/v1/user",
                headers=self._headers(access_token=access_token),
                timeout=self._timeout,
            )
        except httpx.HTTPError as exc:
            raise ExternalServiceError(
                message="Unable to verify session with Supabase Auth"
            ) from exc

        if response.status_code in (401, 403):
            raise AuthenticationError(message="Session is invalid or expired", code="INVALID_TOKEN")
        if response.status_code >= 400:
            raise ExternalServiceError(message="Supabase Auth verification failed")

        user_payload = response.json()
        sub = user_payload.get("id") or payload.get("sub")
        email = user_payload.get("email") or payload.get("email") or ""
        try:
            return VerifiedIdentity(user_id=UUID(str(sub)), email=str(email))
        except (ValueError, TypeError) as exc:
            raise AuthenticationError(
                message="Invalid token subject",
                code="INVALID_TOKEN",
            ) from exc

    def _decode_jwt(self, token: str, issuer: str) -> dict[str, object]:
        try:
            header = jwt.get_unverified_header(token)
        except jwt.PyJWTError as exc:
            raise AuthenticationError(
                message="Malformed access token",
                code="INVALID_TOKEN",
            ) from exc

        alg = header.get("alg", "")
        try:
            if alg == "HS256":
                if not self._jwt_secret:
                    raise AuthenticationError(
                        message="JWT secret not configured for HS256 verification",
                        code="INVALID_TOKEN",
                    )
                decoded: dict[str, object] = jwt.decode(
                    token,
                    self._jwt_secret,
                    algorithms=["HS256"],
                    audience=self._audience,
                    issuer=issuer,
                )
                return decoded

            if alg in ("RS256", "ES256"):
                jwk_client = _get_jwk_client(f"{issuer}/.well-known/jwks.json")
                signing_key = jwk_client.get_signing_key_from_jwt(token)
                decoded = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=["RS256", "ES256"],
                    audience=self._audience,
                    issuer=issuer,
                )
                return decoded

            raise AuthenticationError(message="Unsupported token algorithm", code="INVALID_TOKEN")
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationError(message="Access token expired", code="TOKEN_EXPIRED") from exc
        except jwt.PyJWTError as exc:
            raise AuthenticationError(message="Invalid access token", code="INVALID_TOKEN") from exc

"""Normalization of Meta WhatsApp Graph API errors into stable application codes.

Meta returns HTTP errors with a Graph API payload such as::

    {"error": {"code": 131047, "title": "Re-engagement message",
               "message": "Message failed to send because more than 24 hours..."}}

Operators (and the automated demo) need a stable, actionable code instead of a raw
Graph API string. The mapping below covers the failure modes that realistically
occur during a live demonstration.
"""

from dataclasses import dataclass

# Meta error code -> (stable application code, operator-facing guidance)
META_ERROR_CODES: dict[int, tuple[str, str]] = {
    0: ("WHATSAPP_GRAPH_UNSPECIFIED", "Meta returned an unspecified Graph API error."),
    1: ("WHATSAPP_GRAPH_INVALID_REQUEST", "The Graph API request was invalid."),
    2: (
        "WHATSAPP_GRAPH_SERVICE_UNAVAILABLE",
        "The Meta Graph API service is temporarily unavailable.",
    ),
    3: ("WHATSAPP_GRAPH_API_METHOD", "The Graph API method is not supported."),
    100: ("WHATSAPP_INVALID_PARAMETER", "A message parameter was rejected by Meta."),
    190: ("WHATSAPP_ACCESS_TOKEN_EXPIRED", "The WhatsApp access token is invalid or expired."),
    200: (
        "WHATSAPP_API_PERMISSION",
        "The access token lacks the required WhatsApp permission.",
    ),
    4: ("WHATSAPP_API_RATE_LIMIT", "Meta rate limit reached; slow down and retry later."),
    80007: ("WHATSAPP_RATE_LIMIT_HIT", "The WhatsApp message rate limit was hit; retry later."),
    368: ("WHATSAPP_TEMPORARILY_BLOCKED", "The phone number is temporarily blocked by Meta."),
    131047: (
        "WHATSAPP_OUTSIDE_SERVICE_WINDOW",
        "Message rejected because the 24-hour customer service window expired; "
        "use an approved message template.",
    ),
    131051: (
        "WHATSAPP_UNSUPPORTED_MESSAGE_TYPE",
        "The message type is not supported for this conversation.",
    ),
    131052: ("WHATSAPP_MEDIA_UNSUPPORTED", "The attached media is not supported by Meta."),
    131056: (
        "WHATSAPP_PAIR_RATE_LIMIT",
        "Too many messages were sent to this number; Meta throttled the conversation.",
    ),
    131009: ("WHATSAPP_PARAMETER_FORMAT", "A message parameter had an invalid format."),
    132000: (
        "WHATSAPP_TEMPLATE_PARAMETER_COUNT",
        "The template parameter count does not match the approved template.",
    ),
    132001: ("WHATSAPP_TEMPLATE_NOT_EXISTS", "The requested template does not exist."),
    132005: ("WHATSAPP_TEMPLATE_REJECTED", "The message template was rejected by Meta."),
    132007: ("WHATSAPP_TEMPLATE_DISABLED", "The message template is disabled."),
    132012: ("WHATSAPP_TEMPLATE_PARAMETER_FORMAT", "A template parameter format is invalid."),
    132015: ("WHATSAPP_TEMPLATE_PARAMETER_DUPLICATE", "A template parameter is duplicated."),
    132016: ("WHATSAPP_TEMPLATE_PARAMETER_TOO_LONG", "A template parameter is too long."),
    470: (
        "WHATSAPP_OUTSIDE_SERVICE_WINDOW",
        "Message rejected because the 24-hour customer service window expired; "
        "use an approved message template.",
    ),
    1_330_000: ("WHATSAPP_GRAPH_INVALID_REQUEST", "The Graph API request was invalid."),
}


@dataclass(frozen=True, slots=True)
class WhatsAppErrorInfo:
    """Normalized description of a WhatsApp delivery failure."""

    code: str
    message: str
    meta_code: int | None = None
    http_status: int | None = None


def normalize_meta_error(
    http_status: int,
    payload: object,
    *,
    fallback: str = "",
) -> WhatsAppErrorInfo:
    """Translate a Meta Graph API error response into a stable application error.

    Unknown payloads still produce a deterministic code so callers can branch on it.
    """
    meta_code: int | None = None
    title = ""
    detail = ""

    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, str) and error.strip():
            # WhatsApp Web bridge shape: {"ok": false, "error": "<baileys message>"}.
            # Preserve the real reason instead of collapsing to a bare HTTP status.
            detail = error.strip()
        if isinstance(error, dict):
            raw_code = error.get("code")
            if isinstance(raw_code, int):
                meta_code = raw_code
            elif isinstance(raw_code, str) and raw_code.isdigit():
                meta_code = int(raw_code)
            title = str(error.get("title") or "")
            detail = str(error.get("message") or "")
            nested = error.get("error_data")
            if isinstance(nested, dict):
                detail = str(nested.get("details") or detail)

    mapped = META_ERROR_CODES.get(meta_code) if meta_code is not None else None
    if mapped is not None:
        code, guidance = mapped
        detail_text = title or detail or "no details"
        message = f"{guidance} (Meta code {meta_code}: {detail_text})"
        return WhatsAppErrorInfo(
            code=code, message=message, meta_code=meta_code, http_status=http_status
        )

    if meta_code is None:
        message = fallback or (
            f"WhatsApp delivery failed with HTTP {http_status}: {detail}"
            if detail
            else f"WhatsApp delivery failed with HTTP {http_status}"
        )
        return WhatsAppErrorInfo(
            code="WHATSAPP_DELIVERY_FAILED",
            message=message,
            http_status=http_status,
        )

    detail_text = title or detail or "no details"
    return WhatsAppErrorInfo(
        code="WHATSAPP_DELIVERY_FAILED",
        message=f"WhatsApp delivery failed (Meta code {meta_code}: {detail_text})",
        meta_code=meta_code,
        http_status=http_status,
    )


def normalize_meta_error_text(
    http_status: int,
    body: str,
    *,
    fallback: str = "",
) -> WhatsAppErrorInfo:
    """Normalize a Meta error response whose body is not valid JSON."""
    snippet = body.strip()[:300]
    message = fallback or (
        f"WhatsApp delivery failed with HTTP {http_status}: {snippet}" if snippet else ""
    )
    return WhatsAppErrorInfo(
        code="WHATSAPP_DELIVERY_FAILED",
        message=message or f"WhatsApp delivery failed with HTTP {http_status}",
        http_status=http_status,
    )

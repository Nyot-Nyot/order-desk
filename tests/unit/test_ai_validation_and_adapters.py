"""Unit tests for AI schema validation retry and NVIDIA NIM adapter."""

import json

import httpx
import pytest

from modules.agent.application.validation import run_with_schema_retry
from modules.agent.domain.schemas import AgentContext, MessageIntent, OrderExtractionOutput
from modules.agent.infrastructure.nvidia_nim import NvidiaNimAIProvider
from shared.config import Settings
from shared.exceptions.errors import ExternalServiceError


def test_schema_retry_recovers_from_malformed_json_and_strips_fences() -> None:
    responses = iter(
        [
            "not valid json at all",
            '```json\n{"intent": "create_order", "items": '
            '[{"mentioned_name": "beras premium", "quantity": 5, "unit": "karung"}]}\n```',
        ]
    )
    result = run_with_schema_retry(
        lambda _feedback: next(responses),
        OrderExtractionOutput,
        max_retries=2,
    )
    assert result.intent == MessageIntent.CREATE_ORDER
    assert len(result.items) == 1
    assert result.items[0].mentioned_name == "beras premium"


def test_schema_retry_exhaustion_raises_external_service_error() -> None:
    with pytest.raises(ExternalServiceError) as exc_info:
        run_with_schema_retry(
            lambda _feedback: "{bad json",
            OrderExtractionOutput,
            max_retries=1,
        )
    assert exc_info.value.code == "AI_SCHEMA_VALIDATION_FAILED"


def test_nvidia_nim_provider_parses_structured_output_and_tracks_tokens() -> None:
    captured_payload: dict[str, object] = {}

    def _handler(request: httpx.Request) -> httpx.Response:
        captured_payload.update(json.loads(request.content.decode("utf-8")))
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "role": "assistant",
                            "content": json.dumps(
                                {
                                    "intent": "create_order",
                                    "items": [
                                        {
                                            "mentioned_name": "beras premium",
                                            "quantity": 5,
                                            "unit": "karung",
                                        }
                                    ],
                                    "delivery_request": "besok",
                                    "confidence": 0.95,
                                }
                            ),
                        }
                    }
                ],
                "usage": {"prompt_tokens": 120, "completion_tokens": 40, "total_tokens": 160},
            },
        )

    settings = Settings(
        ai_provider="nvidia_nim",
        ai_api_key="test-key",
        ai_model="nvidia/nemotron-3.5-lightning-30b-a3b",
    )
    provider = NvidiaNimAIProvider(settings, transport=httpx.MockTransport(_handler))
    result = provider.extract_order(
        "Bang, kirim beras premium 5 karung. Kirim besok.",
        AgentContext(customer_name="Toko Makmur"),
    )

    assert result.intent == MessageIntent.CREATE_ORDER
    assert result.items[0].quantity == 5
    assert provider.last_usage.total_tokens == 160
    assert captured_payload["chat_template_kwargs"] == {"enable_thinking": False}
    # Verify customer text is wrapped as untrusted data
    messages = captured_payload["messages"]
    assert isinstance(messages, list)
    assert "<untrusted_customer_message>" in messages[1]["content"]

"""Print the messages of a conversation from the running demo stack.

Usage:
    uv run python scripts/show_conversation.py <whatsapp-number>
"""

from __future__ import annotations

import json
import sys
import urllib.request

API = "http://127.0.0.1:8000/api/v1"


def _request(path: str, *, token: str | None = None, method: str = "GET") -> dict:
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(  # noqa: S310
        f"{API}{path}", headers=headers, method=method
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        payload: dict = json.loads(response.read().decode("utf-8"))
    return payload


def login() -> str:
    """Authenticate as the demo owner and return the access token."""
    request = urllib.request.Request(  # noqa: S310
        f"{API}/auth/login",
        data=json.dumps({"email": "owner@orderdesk.demo", "password": "demo123"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        payload: dict = json.loads(response.read().decode("utf-8"))
    return str(payload["data"]["access_token"])


def main(argv: list[str]) -> int:
    """Print the conversation identified by the given WhatsApp number."""
    token = login()
    payload = _request("/conversations", token=token)["data"]
    conversations = payload.get("items", payload) if isinstance(payload, dict) else payload
    target = argv[1] if len(argv) > 1 else "6281234567890"
    for conversation in conversations:
        if target in str(conversation.get("external_thread_id", "")):
            print(json.dumps(conversation, indent=2)[:4000])
            messages = _request(f"/conversations/{conversation['id']}", token=token)["data"]
            messages = messages.get("messages", [])
            print("--- messages ---")
            for message in messages:
                content = message.get("content") or {}
                print(
                    f"{message.get('direction'):<8} "
                    f"{message.get('sender_type'):<10} "
                    f"{str(content.get('text'))[:110]}"
                )
            return 0
    print(f"No conversation found for {target}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

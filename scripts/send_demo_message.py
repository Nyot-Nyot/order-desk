"""Send a WhatsApp Cloud API shaped payload to the running demo stack.

Used for live verification of the demo pipeline:

    uv run python scripts/send_demo_message.py "Pesan Beras Premium 5 kg 3 karung"
"""

from __future__ import annotations

import json
import sys
import urllib.request
from uuid import uuid4

API_URL = "http://127.0.0.1:8000/api/v1/webhooks/whatsapp"


def build_payload(text: str, sender: str = "6281234567890") -> dict[str, object]:
    """Build a Meta WhatsApp Cloud API shaped inbound payload."""
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "demo-waba",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "contacts": [
                                {"wa_id": sender, "profile": {"name": "Toko Makmur"}}
                            ],
                            "messages": [
                                {
                                    "id": f"wamid.demo.{uuid4().hex[:10]}",
                                    "from": sender,
                                    "timestamp": "1796791700",
                                    "type": "text",
                                    "text": {"body": text},
                                }
                            ],
                        },
                    }
                ],
            }
        ],
    }


def main(argv: list[str]) -> int:
    """Post the payload and print the response."""
    text = argv[1] if len(argv) > 1 else "Pesan Beras Premium 5 kg 3 karung"
    sender = argv[2] if len(argv) > 2 else "6281234567890"
    payload = build_payload(text, sender)
    request = urllib.request.Request(  # noqa: S310
        API_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:  # noqa: S310
        print(response.read().decode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))

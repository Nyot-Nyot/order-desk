"""Factory that selects the WhatsApp transport configured for this deployment.

All transports implement the same :class:`WhatsAppGateway` port, so the API and
the background worker can share this single selection point:

* ``mock``       — offline simulator used by tests and local development.
* ``cloud``      — official Meta WhatsApp Business Platform Cloud API.
* ``web_bridge`` — zero-cost WhatsApp Web bridge used for live demonstrations.
"""

from modules.integrations.whatsapp.adapter import MockWhatsAppGateway, WhatsAppCloudAdapter
from modules.integrations.whatsapp.bridge import WhatsAppWebBridgeGateway
from modules.integrations.whatsapp.contracts import WhatsAppGateway
from shared.config import Settings


def build_whatsapp_gateway(settings: Settings) -> WhatsAppGateway:
    """Build the WhatsApp gateway described by ``settings``."""
    if settings.whatsapp_uses_cloud_api:
        return WhatsAppCloudAdapter(settings)
    if settings.whatsapp_uses_web_bridge:
        return WhatsAppWebBridgeGateway(settings)
    return MockWhatsAppGateway(app_secret=settings.whatsapp_app_secret)


__all__ = [
    "MockWhatsAppGateway",
    "WhatsAppCloudAdapter",
    "WhatsAppGateway",
    "WhatsAppWebBridgeGateway",
    "build_whatsapp_gateway",
]

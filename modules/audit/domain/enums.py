"""Audit domain enums."""

from enum import StrEnum


class ActorType(StrEnum):
    """Source actor responsible for an audited action."""

    SYSTEM = "system"
    AGENT = "agent"
    USER = "user"
    CUSTOMER = "customer"

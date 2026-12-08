"""Approval domain enums."""

from enum import StrEnum


class ApprovalStatus(StrEnum):
    """Lifecycle states for a human approval request."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    INVALIDATED = "invalidated"


class ApprovalType(StrEnum):
    """Categories of actions requiring human authorization."""

    TRANSACTION_LIMIT_EXCEEDED = "transaction_limit_exceeded"
    UNVERIFIED_CUSTOMER = "unverified_customer"
    SPECIAL_DISCOUNT = "special_discount"
    PRICE_DISCREPANCY = "price_discrepancy"
    MANUAL_OVERRIDE = "manual_override"

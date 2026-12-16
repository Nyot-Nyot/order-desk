"""Pricing application service for deterministic price lookup and calculation."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from modules.pricing.domain.rules import PriceStatus, ensure_utc
from modules.pricing.infrastructure.models import PriceListModel, ProductPriceModel
from modules.pricing.infrastructure.repositories import PricingRepository
from modules.products.domain.rules import normalize_unit
from shared.database.base import utc_now
from shared.exceptions.errors import ConflictError, ValidationAppError


@dataclass(frozen=True, slots=True)
class PriceLookupResult:
    """Resolved official price or explicit unavailability reason."""

    found: bool
    price_source_id: UUID | None
    price_list_code: str | None
    unit_price: Decimal | None
    discount_percent: Decimal
    currency: str
    selling_unit: str
    effective_from: datetime | None
    effective_to: datetime | None
    reason: str | None = None


class PricingService:
    """Authoritative backend price lookup service."""

    def __init__(self, db: Session, repo: PricingRepository | None = None) -> None:
        self._db = db
        self._repo = repo or PricingRepository(db)

    def create_price_list(
        self,
        *,
        code: str,
        name: str,
        customer_id: UUID | None = None,
        priority: int = 100,
        currency: str = "IDR",
        is_active: bool = True,
    ) -> PriceListModel:
        """Create a customer-specific or general price list."""
        cleaned_code = code.strip()
        if self._repo.get_price_list_by_code(cleaned_code) is not None:
            raise ConflictError(
                code="DUPLICATE_PRICE_LIST",
                message=f"Price list '{cleaned_code}' already exists",
            )
        pl = self._repo.create_price_list(
            PriceListModel(
                code=cleaned_code,
                name=name.strip(),
                customer_id=customer_id,
                priority=priority,
                currency=currency.strip().upper(),
                is_active=is_active,
            )
        )
        self._db.commit()
        return pl

    def set_product_price(
        self,
        *,
        price_list_id: UUID,
        product_id: UUID,
        selling_unit: str,
        unit_price: Decimal,
        discount_percent: Decimal = Decimal("0"),
        effective_from: datetime | None = None,
        effective_to: datetime | None = None,
        status: PriceStatus = PriceStatus.ACTIVE,
    ) -> ProductPriceModel:
        """Register an official product price entry."""
        if unit_price < 0:
            raise ValidationAppError(code="INVALID_PRICE", message="Unit price cannot be negative")
        if discount_percent < 0 or discount_percent > 100:
            raise ValidationAppError(
                code="INVALID_DISCOUNT",
                message="Discount percent must be between 0 and 100",
            )
        eff_from = ensure_utc(effective_from or utc_now())
        eff_to = ensure_utc(effective_to) if effective_to else None
        if eff_to is not None and eff_to < eff_from:
            raise ValidationAppError(
                code="INVALID_EFFECTIVE_RANGE",
                message="effective_to cannot precede effective_from",
            )

        entry = self._repo.create_product_price(
            ProductPriceModel(
                price_list_id=price_list_id,
                product_id=product_id,
                selling_unit=normalize_unit(selling_unit),
                unit_price=unit_price,
                discount_percent=discount_percent,
                effective_from=eff_from,
                effective_to=eff_to,
                status=status.value,
            )
        )
        self._db.commit()
        return entry

    def lookup_price(
        self,
        *,
        product_id: UUID,
        selling_unit: str,
        customer_id: UUID | None = None,
        as_of: datetime | None = None,
    ) -> PriceLookupResult:
        """Resolve the highest-priority active, non-expired price for a product."""
        norm_unit = normalize_unit(selling_unit)
        check_time = ensure_utc(as_of or utc_now())

        candidates = self._repo.find_candidate_prices(
            product_id=product_id,
            selling_unit=norm_unit,
            customer_id=customer_id,
        )
        for entry in candidates:
            eff_from = ensure_utc(entry.effective_from)
            eff_to = ensure_utc(entry.effective_to) if entry.effective_to else None
            if eff_from <= check_time and (eff_to is None or eff_to >= check_time):
                return PriceLookupResult(
                    found=True,
                    price_source_id=entry.id,
                    price_list_code=entry.price_list.code,
                    unit_price=Decimal(entry.unit_price),
                    discount_percent=Decimal(entry.discount_percent),
                    currency=entry.price_list.currency,
                    selling_unit=entry.selling_unit,
                    effective_from=eff_from,
                    effective_to=eff_to,
                )

        return PriceLookupResult(
            found=False,
            price_source_id=None,
            price_list_code=None,
            unit_price=None,
            discount_percent=Decimal("0"),
            currency="IDR",
            selling_unit=norm_unit,
            effective_from=None,
            effective_to=None,
            reason=f"No active valid price found for unit '{norm_unit}'",
        )

"""Pricing repository operations."""

from uuid import UUID

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.orm import Session, selectinload

from modules.pricing.infrastructure.models import PriceListModel, ProductPriceModel


class PricingRepository:
    """Data access layer for price lists and product prices."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_price_list_by_code(self, code: str) -> PriceListModel | None:
        """Fetch price list by unique code."""
        stmt = select(PriceListModel).where(PriceListModel.code == code.strip())
        return self._db.scalar(stmt)

    def create_price_list(self, price_list: PriceListModel) -> PriceListModel:
        """Persist a new price list."""
        self._db.add(price_list)
        self._db.flush()
        return price_list

    def create_product_price(self, price: ProductPriceModel) -> ProductPriceModel:
        """Persist a new product price record."""
        self._db.add(price)
        self._db.flush()
        return price

    def find_candidate_prices(
        self,
        *,
        product_id: UUID,
        selling_unit: str,
        customer_id: UUID | None,
    ) -> list[ProductPriceModel]:
        """Load active price entries for a product/unit ordered by customer specificity."""
        pl_filter: ColumnElement[bool] = PriceListModel.customer_id.is_(None)
        if customer_id is not None:
            pl_filter = or_(
                PriceListModel.customer_id == customer_id,
                PriceListModel.customer_id.is_(None),
            )

        stmt = (
            select(ProductPriceModel)
            .join(PriceListModel, ProductPriceModel.price_list_id == PriceListModel.id)
            .options(selectinload(ProductPriceModel.price_list))
            .where(
                ProductPriceModel.product_id == product_id,
                ProductPriceModel.selling_unit == selling_unit,
                ProductPriceModel.status == "active",
                PriceListModel.is_active.is_(True),
                pl_filter,
            )
            .order_by(
                # Customer-specific price lists always precede general lists.
                PriceListModel.customer_id.is_(None).asc(),
                PriceListModel.priority.asc(),
                ProductPriceModel.effective_from.desc(),
            )
        )
        return list(self._db.scalars(stmt).all())

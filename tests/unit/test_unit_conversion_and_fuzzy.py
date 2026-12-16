"""Unit tests for fuzzy product matching and unit conversion rules."""

from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from modules.products.application.services import ProductService
from modules.products.domain.rules import MatchType
from modules.products.infrastructure.models import ProductModel
from shared.exceptions.errors import ValidationAppError


def test_fuzzy_search_matches_typo_and_flags_ambiguity(db_session: Session) -> None:
    p1 = ProductModel(
        sku="BR001",
        name="Beras Premium 5 kg",
        base_unit="kg",
        selling_unit="karung",
        status="active",
    )
    p2 = ProductModel(
        sku="MY001",
        name="Minyak Goreng 1 L",
        base_unit="botol",
        selling_unit="dus",
        status="active",
    )
    p3 = ProductModel(
        sku="MY002",
        name="Minyak Goreng 2 L",
        base_unit="botol",
        selling_unit="dus",
        status="active",
    )
    db_session.add_all([p1, p2, p3])
    db_session.commit()

    service = ProductService(db_session)

    # Typo resolves uniquely to BR001
    res = service.search_products("beras premiun 5kg")
    assert res.is_ambiguous is False
    assert len(res.candidates) == 1
    assert res.candidates[0].product.sku == "BR001"
    assert res.candidates[0].match_type == MatchType.FUZZY

    # Typo across nearly identical variants flags ambiguity
    amb = service.search_products("minyak gorng")
    assert amb.is_ambiguous is True
    assert {c.product.sku for c in amb.candidates} == {"MY001", "MY002"}


def test_unit_conversion_prefers_product_specific_over_global_and_rejects_unknown(
    db_session: Session,
) -> None:
    p1 = ProductModel(
        sku="MY001",
        name="Minyak Goreng 1 L",
        base_unit="botol",
        selling_unit="dus",
        status="active",
    )
    p2 = ProductModel(
        sku="GL001",
        name="Gula Pasir 1 kg",
        base_unit="kg",
        selling_unit="sak",
        status="active",
    )
    db_session.add_all([p1, p2])
    db_session.commit()

    service = ProductService(db_session)
    service.register_unit_conversion(from_unit="dus", to_unit="botol", factor=Decimal("12"))
    service.register_unit_conversion(
        from_unit="dus",
        to_unit="botol",
        factor=Decimal("24"),
        product_identifier="MY001",
    )

    # Product-specific rule overrides global rule
    converted = service.convert_quantity(
        product_id=p1.id,
        quantity=Decimal("2"),
        from_unit="dus",
        to_unit="botol",
    )
    assert converted.normalized_quantity == Decimal("48.0000")
    assert converted.factor == Decimal("24")

    # Identity conversion needs no rule
    same_unit = service.convert_quantity(
        product_id=p2.id,
        quantity=Decimal("3"),
        from_unit="sak",
        to_unit="sak",
    )
    assert same_unit.normalized_quantity == Decimal("3")

    # Unknown conversion raises validation error
    with pytest.raises(ValidationAppError) as exc_info:
        service.convert_quantity(
            product_id=p2.id,
            quantity=Decimal("1"),
            from_unit="peti",
            to_unit="kg",
        )
    assert exc_info.value.code == "UNSUPPORTED_UNIT_CONVERSION"

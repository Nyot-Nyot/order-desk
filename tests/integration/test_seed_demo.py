"""Tests for the PRD Section 4.2 100-product, 20-customer demo seeder."""

from sqlalchemy.orm import Session

from scripts.seed_demo import seed_demo_data


def test_seed_demo_data_populates_prd_volumes_and_is_idempotent(db_session: Session) -> None:
    first = seed_demo_data(db_session)
    assert first.users == 3
    assert first.products == 100
    assert first.customers == 20
    assert first.price_lists == 4
    assert first.unit_conversions >= 6
    assert first.inventory_records == 100
    assert first.order_tasks == 4

    # Re-running the seeder must remain idempotent with zero duplicate errors.
    second = seed_demo_data(db_session)
    assert second.products == 100
    assert second.customers == 20

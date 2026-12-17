"""Central ORM model registry for development schema creation.

Importing every model module guarantees that ``Base.metadata`` knows about all
OrderDesk tables before ``create_all`` runs, regardless of which application
entry point triggered the schema bootstrap.
"""

from sqlalchemy import Engine

from shared.database.base import Base


def import_all_models() -> None:
    """Import every ORM model module so the metadata is fully populated."""
    from modules.approvals.infrastructure import models as _approvals_models  # noqa: F401
    from modules.audit.infrastructure import models as _audit_models  # noqa: F401
    from modules.conversations.infrastructure import models as _conversation_models  # noqa: F401
    from modules.customers.infrastructure import models as _customer_models  # noqa: F401
    from modules.inventory.infrastructure import models as _inventory_models  # noqa: F401
    from modules.orders.infrastructure import models as _order_models  # noqa: F401
    from modules.pricing.infrastructure import models as _pricing_models  # noqa: F401
    from modules.products.infrastructure import models as _product_models  # noqa: F401
    from modules.quotations.infrastructure import models as _quotation_models  # noqa: F401
    from modules.settings.infrastructure import models as _settings_models  # noqa: F401
    from modules.tenants.infrastructure import models as _tenant_models  # noqa: F401
    from modules.users.infrastructure import models as _user_models  # noqa: F401
    from modules.workflows.infrastructure import models as _workflow_models  # noqa: F401


def create_all_tables(engine: Engine) -> None:
    """Create every OrderDesk table (development/SQLite bootstrap helper)."""
    import_all_models()
    Base.metadata.create_all(engine)

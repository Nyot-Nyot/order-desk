"""Customers application services (lookup, listing, and CSV import)."""

import csv
import io
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.customers.domain.rules import (
    CustomerLookupStatus,
    CustomerStatus,
    normalize_whatsapp_number,
)
from modules.customers.infrastructure.models import CustomerModel
from modules.customers.infrastructure.repositories import CustomerRepository
from modules.tenants.infrastructure.models import TenantModel
from shared.exceptions.errors import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationAppError,
)

REQUIRED_CUSTOMER_COLUMNS = frozenset({"customer_id", "customer_name", "whatsapp_number", "status"})


@dataclass(frozen=True, slots=True)
class CustomerImportRowError:
    """Validation or conflict error reported for a single CSV row."""

    row_number: int
    customer_code: str | None
    reason: str


@dataclass(frozen=True, slots=True)
class CustomerImportResult:
    """Summary of a customer CSV import operation."""

    created: int
    rejected: int
    conflicts: int
    errors: list[CustomerImportRowError]


@dataclass(frozen=True, slots=True)
class DeletedCustomerResult:
    """Summary of a permanently deleted customer (row no longer exists)."""

    id: UUID
    customer_code: str
    name: str
    whatsapp_number: str
    forced: bool = False
    deleted_counts: dict[str, int] | None = None


@dataclass(frozen=True, slots=True)
class CustomerIdentificationResult:
    """Result of matching a WhatsApp number against customer master."""

    status: CustomerLookupStatus
    customer: CustomerModel | None
    matching_customer_ids: list[UUID]


class CustomerService:
    """Business operations for B2B customer master data."""

    def __init__(
        self,
        db: Session,
        repo: CustomerRepository | None = None,
        tenant: TenantModel | None = None,
    ) -> None:
        self._db = db
        self._tenant = tenant
        self._repo = repo or CustomerRepository(db, tenant=tenant)

    @property
    def _tenant_id(self) -> UUID | None:
        return self._tenant.id if self._tenant is not None else None

    def list_customers(
        self,
        *,
        search: str | None = None,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[CustomerModel], int]:
        """List customers with optional filters."""
        return self._repo.list_customers(search=search, status=status, limit=limit, offset=offset)

    def get_customer(self, identifier: str) -> CustomerModel:
        """Retrieve customer by UUID or unique customer_code."""
        customer: CustomerModel | None = None
        try:
            customer = self._repo.get_by_id(UUID(identifier))
        except ValueError:
            customer = self._repo.get_by_code(identifier)
        if customer is None:
            raise NotFoundError(
                code="CUSTOMER_NOT_FOUND",
                message=f"Customer '{identifier}' was not found",
            )
        return customer

    def identify_by_whatsapp(self, raw_number: str) -> CustomerIdentificationResult:
        """Identify a single active customer by normalized WhatsApp number."""
        normalized = normalize_whatsapp_number(raw_number)
        matches = self._repo.find_by_whatsapp(normalized)
        if not matches:
            return CustomerIdentificationResult(
                status=CustomerLookupStatus.UNKNOWN_CUSTOMER,
                customer=None,
                matching_customer_ids=[],
            )
        if len(matches) > 1 or any(m.whatsapp_conflict for m in matches):
            return CustomerIdentificationResult(
                status=CustomerLookupStatus.CUSTOMER_CONFLICT,
                customer=None,
                matching_customer_ids=[m.id for m in matches],
            )
        return CustomerIdentificationResult(
            status=CustomerLookupStatus.FOUND,
            customer=matches[0],
            matching_customer_ids=[matches[0].id],
        )

    def import_csv(self, content: str) -> CustomerImportResult:
        """Import customers from CSV content, normalizing phones and flagging conflicts."""
        reader = csv.DictReader(io.StringIO(content))
        headers = {h.strip() for h in (reader.fieldnames or []) if h}
        missing = sorted(REQUIRED_CUSTOMER_COLUMNS - headers)
        if missing:
            raise ValidationAppError(
                code="INVALID_CSV_HEADERS",
                message=f"Missing required CSV columns: {', '.join(missing)}",
            )

        created = 0
        conflicts = 0
        errors: list[CustomerImportRowError] = []
        affected_numbers: set[str] = set()

        for row_num, raw_row in enumerate(reader, start=2):
            row = {k.strip(): (v or "").strip() for k, v in raw_row.items() if k}
            code = row.get("customer_id", "")
            name = row.get("customer_name", "")
            raw_phone = row.get("whatsapp_number", "")
            raw_status = row.get("status", "active").lower() or "active"
            address = row.get("default_delivery_address") or None

            if not code or not name or not raw_phone:
                errors.append(
                    CustomerImportRowError(
                        row_number=row_num,
                        customer_code=code or None,
                        reason=(
                            "Missing required field (customer_id, customer_name, whatsapp_number)"
                        ),
                    )
                )
                continue

            try:
                status_val = CustomerStatus(raw_status)
                normalized_phone = normalize_whatsapp_number(raw_phone)
            except (ValueError, ValidationAppError) as exc:
                msg = exc.message if isinstance(exc, ValidationAppError) else str(exc)
                errors.append(
                    CustomerImportRowError(row_number=row_num, customer_code=code, reason=msg)
                )
                continue

            if self._repo.get_by_code(code) is not None:
                errors.append(
                    CustomerImportRowError(
                        row_number=row_num,
                        customer_code=code,
                        reason=f"Duplicate customer_id '{code}'",
                    )
                )
                continue

            existing_with_phone = self._repo.find_by_whatsapp(normalized_phone)
            has_conflict = len(existing_with_phone) > 0
            if has_conflict:
                conflicts += 1
                affected_numbers.add(normalized_phone)

            self._repo.create(
                CustomerModel(
                    tenant_id=self._tenant_id,
                    customer_code=code,
                    name=name,
                    whatsapp_number=normalized_phone,
                    whatsapp_conflict=has_conflict,
                    status=status_val.value,
                    default_delivery_address=address,
                )
            )
            created += 1

        for number in affected_numbers:
            self._repo.mark_whatsapp_conflict(number, True)

        self._db.commit()
        return CustomerImportResult(
            created=created,
            rejected=len(errors),
            conflicts=conflicts,
            errors=errors,
        )

    def create_customer(
        self,
        *,
        customer_code: str,
        name: str,
        whatsapp_number: str,
        status: str = "active",
        default_delivery_address: str | None = None,
    ) -> CustomerModel:
        """Create a single customer account with normalized WhatsApp number."""
        cleaned_code = customer_code.strip()
        cleaned_name = name.strip()
        if not cleaned_code or not cleaned_name:
            raise ValidationAppError(
                code="INVALID_CUSTOMER_INPUT",
                message="customer_code and name are required",
            )

        if self._repo.get_by_code(cleaned_code) is not None:
            raise ConflictError(
                code="DUPLICATE_CUSTOMER_CODE",
                message=f"Customer code '{cleaned_code}' already exists",
            )

        normalized_phone = normalize_whatsapp_number(whatsapp_number)

        existing_with_phone = self._repo.find_by_whatsapp(normalized_phone)
        has_conflict = len(existing_with_phone) > 0

        customer = self._repo.create(
            CustomerModel(
                tenant_id=self._tenant_id,
                customer_code=cleaned_code,
                name=cleaned_name,
                whatsapp_number=normalized_phone,
                whatsapp_conflict=has_conflict,
                status=status,
                default_delivery_address=default_delivery_address,
            )
        )
        self._db.commit()

        if has_conflict:
            for number in {normalized_phone}:
                self._repo.mark_whatsapp_conflict(number, True)
            self._db.commit()

        return customer

    def update_customer(
        self,
        customer_id: UUID,
        *,
        name: str | None = None,
        whatsapp_number: str | None = None,
        status: str | None = None,
        default_delivery_address: str | None = None,
    ) -> CustomerModel:
        """Update fields of an existing customer account."""
        customer = self.get_customer(str(customer_id))

        if name is not None:
            cleaned_name = name.strip()
            if not cleaned_name:
                raise ValidationAppError(
                    code="INVALID_CUSTOMER_INPUT",
                    message="Customer name cannot be empty",
                )
            customer.name = cleaned_name

        if whatsapp_number is not None:
            normalized_phone = normalize_whatsapp_number(whatsapp_number)
            existing_with_phone = self._repo.find_by_whatsapp(normalized_phone)
            conflicts_with_other = any(m.id != customer.id for m in existing_with_phone)
            customer.whatsapp_number = normalized_phone
            customer.whatsapp_conflict = conflicts_with_other or bool(existing_with_phone)

        if status is not None:
            customer.status = status

        if default_delivery_address is not None:
            customer.default_delivery_address = default_delivery_address or None

        self._db.commit()
        return customer

    def delete_customer(
        self,
        customer_id: UUID,
        *,
        actor_id: UUID | None = None,
        force: bool = False,
        allow_force: bool = False,
    ) -> DeletedCustomerResult:
        """Permanently delete a customer, optionally with its demo history.

        Customers referenced by orders, drafts, quotations, or sales orders
        are protected by RESTRICT foreign keys and by business audit needs:
        plain deletion is refused with a friendly conflict explaining how
        many records reference the customer, and operators should deactivate
        the customer instead. In non-production (demo) environments only,
        ``force=True`` additionally deletes the customer's transactional
        tree (orders, quotations, chats) so presenter test accounts can be
        cleaned up — the same posture as the demo simulator/reset features.
        Conversations alone never block a plain delete (FK is SET NULL).
        """
        customer = self.get_customer(str(customer_id))
        counts = self._repo.count_transaction_references(customer.id)
        blocking = {label: n for label, n in counts.items() if n > 0}
        deleted_counts: dict[str, int] | None = None
        if blocking:
            if force and not allow_force:
                raise AuthorizationError(
                    code="FORCE_DELETE_DEMO_ONLY",
                    message=(
                        "Hapus paksa beserta riwayat hanya tersedia di mode demo. "
                        "Di production, pelanggan ber-riwayat hanya bisa dinonaktifkan."
                    ),
                )
            if not force:
                labels = {
                    "order_tasks": "order",
                    "order_drafts": "draft pesanan",
                    "quotations": "penawaran",
                    "sales_orders": "sales order",
                }
                detail = ", ".join(f"{blocking[k]} {labels[k]}" for k in sorted(blocking))
                raise ConflictError(
                    code="CUSTOMER_HAS_HISTORY",
                    message=(
                        f"Pelanggan '{customer.customer_code}' tidak bisa dihapus permanen "
                        f"karena sudah memiliki riwayat transaksi ({detail}). "
                        "Nonaktifkan pelanggan ini lewat Edit bila tidak ingin dipakai lagi."
                    ),
                )
            deleted_counts = self._repo.delete_customer_tree(customer.id)

        result = DeletedCustomerResult(
            id=customer.id,
            customer_code=customer.customer_code,
            name=customer.name,
            whatsapp_number=customer.whatsapp_number,
            forced=force and bool(deleted_counts),
            deleted_counts=deleted_counts,
        )
        phone = customer.whatsapp_number
        self._repo.delete(customer)

        # Recompute the shared-number conflict flag for any remaining rows.
        remaining = self._repo.find_by_whatsapp(phone)
        self._repo.mark_whatsapp_conflict(phone, len(remaining) > 1)

        AuditService(self._db).record(
            actor_type=ActorType.USER,
            actor_id=str(actor_id) if actor_id is not None else None,
            action="customer.deleted",
            entity_type="customer",
            entity_id=result.customer_code,
            details={
                "customer_id": str(result.id),
                "name": result.name,
                "whatsapp_number": result.whatsapp_number,
                "forced": result.forced,
                "deleted_counts": deleted_counts or {},
            },
        )
        self._db.commit()
        return result

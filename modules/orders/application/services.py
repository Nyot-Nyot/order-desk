"""Deterministic Order Engine application service."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from modules.customers.application.services import CustomerService
from modules.customers.domain.rules import CustomerLookupStatus
from modules.customers.infrastructure.models import CustomerModel
from modules.inventory.application.services import InventoryService
from modules.inventory.domain.rules import InventoryCheckStatus
from modules.orders.domain.rules import (
    ValidationStatus,
    WorkflowState,
    aggregate_validation_status,
    workflow_state_for_validation,
)
from modules.orders.infrastructure.models import (
    OrderDraftModel,
    OrderItemModel,
    OrderTaskModel,
)
from modules.orders.infrastructure.repositories import OrderRepository
from modules.pricing.application.services import PricingService
from modules.pricing.domain.rules import calculate_line_amounts, round_money
from modules.products.application.services import ProductService
from modules.products.domain.rules import normalize_unit
from modules.products.infrastructure.models import ProductModel
from modules.tenants.infrastructure.models import TenantModel
from shared.exceptions.errors import ConflictError, NotFoundError, ValidationAppError


@dataclass(frozen=True, slots=True)
class OrderItemInput:
    """Structured item request submitted to the deterministic order engine."""

    product_query: str
    quantity: Decimal
    unit: str
    sku: str | None = None


class OrderDraftService:
    """Coordinates deterministic validation, pricing, stock, and calculation for order drafts."""

    def __init__(
        self,
        db: Session,
        *,
        orders: OrderRepository | None = None,
        customers: CustomerService | None = None,
        products: ProductService | None = None,
        pricing: PricingService | None = None,
        inventory: InventoryService | None = None,
        inventory_max_age_minutes: int = 1440,
        tenant: TenantModel | None = None,
    ) -> None:
        self._db = db
        self._tenant = tenant
        self._orders = orders or OrderRepository(db, tenant=tenant)
        self._customers = customers or CustomerService(db, tenant=tenant)
        self._products = products or ProductService(db, tenant=tenant)
        self._pricing = pricing or PricingService(db)
        self._inventory = inventory or InventoryService(
            db,
            product_service=self._products,
            max_age_minutes=inventory_max_age_minutes,
        )

    def create_structured_draft(
        self,
        *,
        items: list[OrderItemInput],
        customer_identifier: str | None = None,
        whatsapp_number: str | None = None,
        delivery_address: str | None = None,
        created_by_user_id: UUID | None = None,
        as_of: datetime | None = None,
    ) -> OrderTaskModel:
        """Create an order task and draft, validating all items deterministically without AI."""
        if not items:
            raise ValidationAppError(
                code="EMPTY_ORDER_ITEMS",
                message="At least one order item is required",
            )

        customer, customer_status, customer_reason = self._resolve_customer(
            customer_identifier=customer_identifier,
            whatsapp_number=whatsapp_number,
        )
        resolved_address = delivery_address or (
            customer.default_delivery_address if customer else None
        )

        task_number = f"ORD-TASK-{uuid4().hex[:8].upper()}"
        task = OrderTaskModel(
            tenant_id=self._tenant.id if self._tenant is not None else None,
            task_number=task_number,
            customer_id=customer.id if customer else None,
            workflow_state=WorkflowState.VALIDATING_ORDER.value,
            created_by_user_id=created_by_user_id,
        )
        draft = OrderDraftModel(
            order_task=task,
            customer_id=customer.id if customer else None,
            delivery_address=resolved_address,
        )
        task.draft = draft

        self._evaluate_draft(
            task=task,
            draft=draft,
            customer=customer,
            customer_status=customer_status,
            customer_reason=customer_reason,
            items=items,
            as_of=as_of,
        )

        self._orders.create_task(task)
        self._db.commit()
        return self.get_order(str(task.id))

    def create_pending_clarification_draft(
        self,
        *,
        customer_identifier: str | None = None,
        whatsapp_number: str | None = None,
        delivery_address: str | None = None,
        created_by_user_id: UUID | None = None,
        unclear_items: list[dict[str, object]],
        unparsed_segments: list[str] | None = None,
        issues: list[str],
    ) -> OrderTaskModel:
        """Create a waiting_for_customer draft when extracted items lack quantity or unit."""
        customer, customer_status, customer_reason = self._resolve_customer(
            customer_identifier=customer_identifier,
            whatsapp_number=whatsapp_number,
        )
        resolved_address = delivery_address or (
            customer.default_delivery_address if customer else None
        )
        all_issues = ([customer_reason] if customer_reason else []) + list(issues)
        overall = (
            ValidationStatus.REQUIRES_HUMAN_REVIEW
            if customer_status == ValidationStatus.REQUIRES_HUMAN_REVIEW
            else ValidationStatus.REQUIRES_CLARIFICATION
        )

        task = OrderTaskModel(
            tenant_id=self._tenant.id if self._tenant is not None else None,
            task_number=f"ORD-TASK-{uuid4().hex[:8].upper()}",
            customer_id=customer.id if customer else None,
            workflow_state=workflow_state_for_validation(overall).value,
            validation_status=overall.value,
            requires_attention=True,
            attention_reason="; ".join(all_issues) if all_issues else None,
            created_by_user_id=created_by_user_id,
        )
        draft = OrderDraftModel(
            order_task=task,
            customer_id=customer.id if customer else None,
            delivery_address=resolved_address,
            validation_status=overall.value,
            validation_summary={
                "customer_status": customer_status.value,
                "customer_reason": customer_reason,
                "item_count": 0,
                "unclear_items": unclear_items,
                "unparsed_segments": unparsed_segments or [],
                "issues": all_issues,
            },
        )
        task.draft = draft
        self._orders.create_task(task)
        self._db.commit()
        return self.get_order(str(task.id))

    def attach_unclear_items(
        self,
        order_id: UUID,
        *,
        unclear_items: list[dict[str, object]],
        unparsed_segments: list[str],
        extra_issues: list[str],
    ) -> OrderTaskModel:
        """Record unclear items/unparsed segments on an existing draft and flag clarification."""
        task = self.get_order(str(order_id))
        if task.draft is None:
            raise NotFoundError(code="DRAFT_NOT_FOUND", message="Order draft not found")

        summary = dict(task.draft.validation_summary or {})
        raw_issues = summary.get("issues")
        existing_issues = [str(x) for x in raw_issues] if isinstance(raw_issues, list) else []
        merged_issues = existing_issues + extra_issues
        summary["unclear_items"] = unclear_items
        summary["unparsed_segments"] = unparsed_segments
        summary["issues"] = merged_issues

        task.draft.validation_summary = summary
        if task.validation_status not in (
            ValidationStatus.REQUIRES_HUMAN_REVIEW.value,
            ValidationStatus.SOURCE_UNAVAILABLE.value,
            ValidationStatus.INVALID.value,
        ):
            task.validation_status = ValidationStatus.REQUIRES_CLARIFICATION.value
            task.draft.validation_status = ValidationStatus.REQUIRES_CLARIFICATION.value
            task.workflow_state = WorkflowState.WAITING_FOR_CUSTOMER.value
        task.requires_attention = True
        task.attention_reason = "; ".join(str(i) for i in merged_issues) if merged_issues else None
        self._db.commit()
        return self.get_order(str(task.id))

    def update_draft(
        self,
        order_identifier: str,
        *,
        items: list[OrderItemInput] | None = None,
        delivery_address: str | None = None,
        as_of: datetime | None = None,
    ) -> OrderTaskModel:
        """Update draft items or delivery address and re-validate deterministically."""
        task = self.get_order(order_identifier)
        if task.workflow_state in (
            WorkflowState.COMPLETED.value,
            WorkflowState.CANCELLED.value,
        ):
            raise ConflictError(
                code="ORDER_IMMUTABLE",
                message=f"Cannot modify draft in '{task.workflow_state}' state",
            )
        if task.draft is None:
            raise NotFoundError(code="DRAFT_NOT_FOUND", message="Order draft not found")

        if delivery_address is not None:
            task.draft.delivery_address = delivery_address

        item_inputs = items
        if item_inputs is None:
            item_inputs = [
                OrderItemInput(
                    product_query=existing.requested_name,
                    quantity=Decimal(existing.requested_quantity),
                    unit=existing.requested_unit,
                )
                for existing in task.draft.items
            ]

        if not item_inputs:
            raise ValidationAppError(
                code="EMPTY_ORDER_ITEMS",
                message="Order draft must contain at least one item",
            )

        customer = self._customers.get_customer(str(task.customer_id)) if task.customer_id else None
        customer_status, customer_reason = self._check_customer_record(customer)

        task.draft.items.clear()
        self._db.flush()

        self._evaluate_draft(
            task=task,
            draft=task.draft,
            customer=customer,
            customer_status=customer_status,
            customer_reason=customer_reason,
            items=item_inputs,
            as_of=as_of,
        )
        self._db.commit()
        return self.get_order(str(task.id))

    def cancel_order(self, order_identifier: str) -> OrderTaskModel:
        """Cancel an open order task."""
        task = self.get_order(order_identifier)
        if task.workflow_state == WorkflowState.COMPLETED.value:
            raise ConflictError(
                code="ORDER_ALREADY_COMPLETED",
                message="Completed order cannot be cancelled here",
            )
        task.workflow_state = WorkflowState.CANCELLED.value
        task.requires_attention = False
        self._db.commit()
        return self.get_order(str(task.id))

    def list_orders(
        self,
        *,
        workflow_state: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[OrderTaskModel], int]:
        """List order tasks."""
        return self._orders.list_tasks(
            workflow_state=workflow_state,
            search=search,
            limit=limit,
            offset=offset,
        )

    def get_order(self, identifier: str) -> OrderTaskModel:
        """Fetch an order task by UUID or task_number."""
        task: OrderTaskModel | None = None
        try:
            task = self._orders.get_task_by_id(UUID(identifier))
        except ValueError:
            task = self._orders.get_task_by_number(identifier)
        if task is None:
            raise NotFoundError(
                code="ORDER_NOT_FOUND",
                message=f"Order task '{identifier}' was not found",
            )
        return task

    def _resolve_customer(
        self,
        *,
        customer_identifier: str | None,
        whatsapp_number: str | None,
    ) -> tuple[CustomerModel | None, ValidationStatus, str | None]:
        if customer_identifier:
            try:
                customer = self._customers.get_customer(customer_identifier)
            except NotFoundError:
                return (
                    None,
                    ValidationStatus.REQUIRES_HUMAN_REVIEW,
                    f"Customer '{customer_identifier}' was not found",
                )
            status, reason = self._check_customer_record(customer)
            return customer, status, reason

        if whatsapp_number:
            lookup = self._customers.identify_by_whatsapp(whatsapp_number)
            if lookup.status == CustomerLookupStatus.UNKNOWN_CUSTOMER:
                return (
                    None,
                    ValidationStatus.REQUIRES_HUMAN_REVIEW,
                    "Unknown customer WhatsApp number",
                )
            if lookup.status == CustomerLookupStatus.CUSTOMER_CONFLICT:
                return (
                    None,
                    ValidationStatus.REQUIRES_HUMAN_REVIEW,
                    "WhatsApp number conflicts across multiple customer accounts",
                )
            status, reason = self._check_customer_record(lookup.customer)
            return lookup.customer, status, reason

        return (
            None,
            ValidationStatus.REQUIRES_HUMAN_REVIEW,
            "Customer identifier or WhatsApp number is required",
        )

    def _check_customer_record(
        self,
        customer: CustomerModel | None,
    ) -> tuple[ValidationStatus, str | None]:
        if customer is None:
            return ValidationStatus.REQUIRES_HUMAN_REVIEW, "Customer not identified"
        if customer.whatsapp_conflict:
            return (
                ValidationStatus.REQUIRES_HUMAN_REVIEW,
                "Customer WhatsApp number has unresolved conflict",
            )
        if customer.status != "active":
            return (
                ValidationStatus.REQUIRES_HUMAN_REVIEW,
                f"Customer account status is '{customer.status}'",
            )
        return ValidationStatus.VALID, None

    def _evaluate_draft(
        self,
        *,
        task: OrderTaskModel,
        draft: OrderDraftModel,
        customer: CustomerModel | None,
        customer_status: ValidationStatus,
        customer_reason: str | None,
        items: list[OrderItemInput],
        as_of: datetime | None,
    ) -> None:
        all_statuses: list[ValidationStatus] = [customer_status]
        attention_reasons: list[str] = []
        if customer_reason:
            attention_reasons.append(customer_reason)

        subtotal_acc = Decimal("0.00")
        discount_acc = Decimal("0.00")
        total_acc = Decimal("0.00")
        currency = "IDR"

        for idx, item_input in enumerate(items, start=1):
            evaluated_item, item_status, item_reasons, item_currency, net_sub = self._validate_item(
                line_number=idx,
                item_input=item_input,
                customer_id=customer.id if customer else None,
                as_of=as_of,
            )
            draft.items.append(evaluated_item)
            all_statuses.append(item_status)
            attention_reasons.extend(item_reasons)
            if item_currency:
                currency = item_currency
            if evaluated_item.unit_price is not None and evaluated_item.normalized_quantity:
                gross_line = round_money(
                    Decimal(evaluated_item.normalized_quantity) * Decimal(evaluated_item.unit_price)
                )
                subtotal_acc = round_money(subtotal_acc + gross_line)
                discount_acc = round_money(discount_acc + Decimal(evaluated_item.discount_amount))
                total_acc = round_money(total_acc + net_sub)

        overall_status = aggregate_validation_status(all_statuses)
        draft.currency = currency
        draft.subtotal_amount = subtotal_acc
        draft.discount_amount = discount_acc
        draft.tax_amount = Decimal("0.00")
        draft.total_amount = total_acc
        draft.validation_status = overall_status.value
        draft.validation_summary = {
            "customer_status": customer_status.value,
            "customer_reason": customer_reason,
            "item_count": len(items),
            "issues": attention_reasons,
        }

        task.validation_status = overall_status.value
        task.workflow_state = workflow_state_for_validation(overall_status).value
        task.requires_attention = overall_status != ValidationStatus.VALID
        task.attention_reason = "; ".join(attention_reasons) if attention_reasons else None

    def _validate_item(
        self,
        *,
        line_number: int,
        item_input: OrderItemInput,
        customer_id: UUID | None,
        as_of: datetime | None,
    ) -> tuple[OrderItemModel, ValidationStatus, list[str], str | None, Decimal]:
        norm_req_unit = normalize_unit(item_input.unit)
        if item_input.quantity <= 0:
            raise ValidationAppError(
                code="INVALID_QUANTITY",
                message=f"Line {line_number}: quantity must be positive",
            )

        product, match_meta, match_status, match_reasons = self._match_product(item_input)
        if product is None or match_status != ValidationStatus.VALID:
            item_model = OrderItemModel(
                line_number=line_number,
                requested_name=item_input.product_query,
                product_id=product.id if product else None,
                requested_quantity=item_input.quantity,
                requested_unit=norm_req_unit,
                validation_status=match_status.value,
                validation_reasons=match_reasons,
                match_metadata=match_meta,
            )
            return item_model, match_status, match_reasons, None, Decimal("0.00")

        # Unit validation & conversion to product.selling_unit
        try:
            conversion = self._products.convert_quantity(
                product_id=product.id,
                quantity=item_input.quantity,
                from_unit=norm_req_unit,
                to_unit=product.selling_unit,
            )
        except ValidationAppError as exc:
            reason = f"SKU {product.sku}: {exc.message}"
            item_model = OrderItemModel(
                line_number=line_number,
                requested_name=item_input.product_query,
                product_id=product.id,
                requested_quantity=item_input.quantity,
                requested_unit=norm_req_unit,
                validation_status=ValidationStatus.REQUIRES_CLARIFICATION.value,
                validation_reasons=[reason],
                match_metadata=match_meta,
            )
            return (
                item_model,
                ValidationStatus.REQUIRES_CLARIFICATION,
                [reason],
                None,
                Decimal("0.00"),
            )

        # Official price lookup
        price_res = self._pricing.lookup_price(
            product_id=product.id,
            selling_unit=product.selling_unit,
            customer_id=customer_id,
            as_of=as_of,
        )
        if not price_res.found or price_res.unit_price is None:
            reason = f"SKU {product.sku}: {price_res.reason or 'Price unavailable'}"
            item_model = OrderItemModel(
                line_number=line_number,
                requested_name=item_input.product_query,
                product_id=product.id,
                requested_quantity=item_input.quantity,
                requested_unit=norm_req_unit,
                normalized_quantity=conversion.normalized_quantity,
                normalized_unit=conversion.normalized_unit,
                validation_status=ValidationStatus.INVALID.value,
                validation_reasons=[reason],
                match_metadata=match_meta,
            )
            return item_model, ValidationStatus.INVALID, [reason], None, Decimal("0.00")

        _, discount_amt, net_subtotal = calculate_line_amounts(
            quantity=conversion.normalized_quantity,
            unit_price=price_res.unit_price,
            discount_percent=price_res.discount_percent,
        )

        # Inventory availability & freshness check
        inv_res = self._inventory.check_availability(
            product_id=product.id,
            requested_quantity=conversion.normalized_quantity,
            requested_unit=conversion.normalized_unit,
            as_of=as_of,
        )

        item_status = ValidationStatus.VALID
        reasons: list[str] = []
        if inv_res.status == InventoryCheckStatus.SOURCE_UNAVAILABLE:
            item_status = ValidationStatus.SOURCE_UNAVAILABLE
            reasons.append(f"SKU {product.sku}: {inv_res.reason}")
        elif inv_res.status == InventoryCheckStatus.INSUFFICIENT:
            item_status = ValidationStatus.PARTIALLY_AVAILABLE
            reasons.append(f"SKU {product.sku}: {inv_res.reason}")

        enriched_meta: dict[str, object] = {
            **match_meta,
            "price_list_code": price_res.price_list_code,
            "discount_percent": str(price_res.discount_percent),
            "inventory_status": inv_res.status.value,
            "sellable_quantity": (
                str(inv_res.sellable_quantity) if inv_res.sellable_quantity is not None else None
            ),
            "inventory_unit": inv_res.unit,
        }

        item_model = OrderItemModel(
            line_number=line_number,
            requested_name=item_input.product_query,
            product_id=product.id,
            requested_quantity=item_input.quantity,
            requested_unit=norm_req_unit,
            normalized_quantity=conversion.normalized_quantity,
            normalized_unit=conversion.normalized_unit,
            unit_price=price_res.unit_price,
            discount_amount=discount_amt,
            subtotal_amount=net_subtotal,
            price_source_id=price_res.price_source_id,
            validation_status=item_status.value,
            validation_reasons=reasons,
            match_metadata=enriched_meta,
        )
        return item_model, item_status, reasons, price_res.currency, net_subtotal

    def _match_product(
        self,
        item_input: OrderItemInput,
    ) -> tuple[ProductModel | None, dict[str, object], ValidationStatus, list[str]]:
        if item_input.sku:
            try:
                product = self._products.get_product(item_input.sku)
            except NotFoundError:
                return (
                    None,
                    {"query": item_input.sku},
                    ValidationStatus.REQUIRES_CLARIFICATION,
                    [f"SKU '{item_input.sku}' was not found in catalog"],
                )
            if product.status != "active":
                return (
                    product,
                    {"matched_sku": product.sku, "match_type": "exact_sku"},
                    ValidationStatus.INVALID,
                    [f"Product SKU '{product.sku}' is {product.status}"],
                )
            return (
                product,
                {"matched_sku": product.sku, "match_type": "exact_sku"},
                ValidationStatus.VALID,
                [],
            )

        search_res = self._products.search_products(item_input.product_query, include_inactive=True)
        if not search_res.candidates:
            return (
                None,
                {"query": item_input.product_query},
                ValidationStatus.REQUIRES_CLARIFICATION,
                [f"No product matched '{item_input.product_query}'"],
            )

        if search_res.is_ambiguous:
            candidate_skus = [c.product.sku for c in search_res.candidates]
            return (
                None,
                {"query": item_input.product_query, "candidate_skus": candidate_skus},
                ValidationStatus.REQUIRES_CLARIFICATION,
                [
                    f"Ambiguous product '{item_input.product_query}'; "
                    f"candidates: {', '.join(candidate_skus)}"
                ],
            )

        top = search_res.candidates[0]
        product = top.product
        meta: dict[str, object] = {
            "matched_sku": product.sku,
            "match_type": top.match_type.value,
            "matched_term": top.matched_term,
            "score": top.score,
        }
        if product.status != "active":
            return (
                product,
                meta,
                ValidationStatus.INVALID,
                [f"Product SKU '{product.sku}' is {product.status}"],
            )
        return product, meta, ValidationStatus.VALID, []

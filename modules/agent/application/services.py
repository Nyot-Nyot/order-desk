"""Order interpretation service bridging AI extraction and deterministic validation."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from modules.agent.application.ports import AIProvider
from modules.agent.domain.schemas import (
    AgentContext,
    ClarificationMessageOutput,
    ExtractedOrderItem,
    MessageIntent,
    OrderExtractionOutput,
)
from modules.customers.application.services import CustomerService
from modules.customers.domain.rules import CustomerLookupStatus
from modules.messaging.domain.customer_formatter import format_customer_clarification_issues
from modules.orders.application.services import OrderDraftService, OrderItemInput
from modules.orders.domain.rules import ValidationStatus
from modules.orders.infrastructure.models import OrderTaskModel
from modules.products.application.services import ProductService
from shared.exceptions.errors import NotFoundError


@dataclass(frozen=True, slots=True)
class OrderInterpretationResult:
    """Result of interpreting an unstructured message into a validated order draft."""

    intent: MessageIntent
    extracted: OrderExtractionOutput
    order_task: OrderTaskModel | None
    clarification: ClarificationMessageOutput | None
    reply_text: str | None


class OrderInterpretationService:
    """Orchestrates AI interpretation while enforcing backend validation as source of truth."""

    def __init__(
        self,
        db: Session,
        ai_provider: AIProvider,
        *,
        customers: CustomerService | None = None,
        products: ProductService | None = None,
        orders: OrderDraftService | None = None,
        inventory_max_age_minutes: int = 1440,
    ) -> None:
        self._db = db
        self._ai = ai_provider
        self._customers = customers or CustomerService(db)
        self._products = products or ProductService(db)
        self._orders = orders or OrderDraftService(
            db,
            customers=self._customers,
            products=self._products,
            inventory_max_age_minutes=inventory_max_age_minutes,
        )

    def interpret_message(
        self,
        *,
        message: str,
        customer_identifier: str | None = None,
        whatsapp_number: str | None = None,
        delivery_address: str | None = None,
        created_by_user_id: UUID | None = None,
    ) -> OrderInterpretationResult:
        """Interpret a customer message and create a validated draft when intent is an order."""
        customer_name, customer_code = self._peek_customer_context(
            customer_identifier=customer_identifier,
            whatsapp_number=whatsapp_number,
        )
        context = AgentContext(
            customer_name=customer_name,
            customer_code=customer_code,
        )

        extracted = self._ai.extract_order(message=message, context=context)

        if extracted.intent == MessageIntent.MANIPULATION_ATTEMPT:
            return OrderInterpretationResult(
                intent=extracted.intent,
                extracted=extracted,
                order_task=None,
                clarification=None,
                reply_text=(
                    "Maaf, saya hanya dapat membantu pemrosesan pesanan sesuai "
                    "katalog dan ketentuan resmi kami."
                ),
            )

        if extracted.intent in (
            MessageIntent.NON_ORDER,
            MessageIntent.INQUIRY,
            MessageIntent.CANCEL_ORDER,
            MessageIntent.CONFIRM_ORDER,
        ):
            reply = self._ai.generate_response(
                f"Respond politely to customer intent '{extracted.intent.value}'",
                context,
            )
            return OrderInterpretationResult(
                intent=extracted.intent,
                extracted=extracted,
                order_task=None,
                clarification=None,
                reply_text=reply,
            )

        complete_inputs: list[OrderItemInput] = []
        unclear_items: list[dict[str, object]] = []
        unclear_issues: list[str] = []

        for item in extracted.items:
            if item.quantity is None or item.unit is None:
                # If the product does not exist in the catalog at all, say so
                # immediately instead of asking for the quantity of something
                # that can never be fulfilled (observed 18 Dec 2026).
                catalog_check = self._products.search_products(
                    item.mentioned_name, include_inactive=False
                )
                if not catalog_check.candidates:
                    unclear_issues.append(
                        f"Produk '{item.mentioned_name}' belum tersedia di katalog kami. "
                        "Mohon sebutkan nama produk lain yang ingin dipesan."
                    )
                    continue
                unclear_items.append(
                    {
                        "mentioned_name": item.mentioned_name,
                        "quantity": str(item.quantity) if item.quantity is not None else None,
                        "unit": item.unit,
                        "quantity_unclear": item.quantity_unclear,
                        "unit_unclear": item.unit_unclear,
                        "source_excerpt": item.source_excerpt,
                    }
                )
                unclear_issues.append(self._describe_unclear_item(item))
                continue

            extra_attrs = [
                attr
                for attr in item.attributes
                if attr.strip() and attr.strip().lower() not in item.mentioned_name.lower()
            ]
            search_query = " ".join([item.mentioned_name, *extra_attrs]).strip()
            resolved_sku = self._assist_product_disambiguation(search_query, context)
            complete_inputs.append(
                OrderItemInput(
                    product_query=search_query,
                    sku=resolved_sku,
                    quantity=item.quantity,
                    unit=item.unit,
                )
            )

        for segment in extracted.unparsed_segments:
            unclear_issues.append(f"Permintaan '{segment}' belum dapat dipahami dengan jelas")

        if (
            not complete_inputs
            and not unclear_items
            and not extracted.unparsed_segments
            and not unclear_issues
        ):
            # Order intent stated without any identifiable item -> request clarification safely
            unclear_issues.append(
                "Mohon sebutkan nama produk, jumlah, dan satuan yang ingin dipesan."
            )

        delivery = delivery_address or extracted.delivery_request
        if complete_inputs:
            task = self._orders.create_structured_draft(
                items=complete_inputs,
                customer_identifier=customer_identifier,
                whatsapp_number=whatsapp_number,
                delivery_address=delivery,
                created_by_user_id=created_by_user_id,
            )
            if unclear_items or extracted.unparsed_segments:
                task = self._orders.attach_unclear_items(
                    task.id,
                    unclear_items=unclear_items,
                    unparsed_segments=extracted.unparsed_segments,
                    extra_issues=unclear_issues,
                )
        else:
            task = self._orders.create_pending_clarification_draft(
                customer_identifier=customer_identifier,
                whatsapp_number=whatsapp_number,
                delivery_address=delivery,
                created_by_user_id=created_by_user_id,
                unclear_items=unclear_items,
                unparsed_segments=extracted.unparsed_segments,
                issues=unclear_issues,
            )

        clarification: ClarificationMessageOutput | None = None
        reply_text: str | None = None
        if task.validation_status in (
            ValidationStatus.REQUIRES_CLARIFICATION.value,
            ValidationStatus.PARTIALLY_AVAILABLE.value,
            ValidationStatus.SOURCE_UNAVAILABLE.value,
            ValidationStatus.INVALID.value,
        ):
            customer_issues = format_customer_clarification_issues(task, db=self._db)
            clar_context = AgentContext(
                customer_name=customer_name,
                customer_code=customer_code,
                current_workflow_state=task.workflow_state,
                validation_issues=customer_issues,
                draft_items_summary=[
                    {
                        "name": it.requested_name,
                        "status": it.validation_status,
                        "reasons": it.validation_reasons,
                    }
                    for it in (task.draft.items if task.draft else [])
                ],
            )
            clarification = self._ai.generate_clarification(customer_issues, clar_context)
            reply_text = clarification.message
        elif task.validation_status == ValidationStatus.VALID.value:
            reply_text = "Pesanan Anda sudah kami catat dan rincian penawarannya siap dikirimkan."

        return OrderInterpretationResult(
            intent=extracted.intent,
            extracted=extracted,
            order_task=task,
            clarification=clarification,
            reply_text=reply_text,
        )

    def _peek_customer_context(
        self,
        *,
        customer_identifier: str | None,
        whatsapp_number: str | None,
    ) -> tuple[str | None, str | None]:
        if customer_identifier:
            try:
                customer = self._customers.get_customer(customer_identifier)
                return customer.name, customer.customer_code
            except NotFoundError:
                return None, None
        if whatsapp_number:
            lookup = self._customers.identify_by_whatsapp(whatsapp_number)
            if lookup.status == CustomerLookupStatus.FOUND and lookup.customer is not None:
                return lookup.customer.name, lookup.customer.customer_code
        return None, None

    def _assist_product_disambiguation(
        self,
        mentioned_name: str,
        context: AgentContext,
    ) -> str | None:
        search_res = self._products.search_products(mentioned_name, include_inactive=False)
        if not search_res.is_ambiguous or len(search_res.candidates) <= 1:
            return None

        candidate_dicts: list[dict[str, object]] = [
            {
                "sku": c.product.sku,
                "name": c.product.name,
                "selling_unit": c.product.selling_unit,
            }
            for c in search_res.candidates
        ]
        allowed_skus = {str(c["sku"]) for c in candidate_dicts}
        choice = self._ai.disambiguate_product(mentioned_name, candidate_dicts, context)
        if (
            not choice.is_ambiguous
            and choice.selected_sku is not None
            and choice.selected_sku in allowed_skus
        ):
            return choice.selected_sku
        return None

    def _describe_unclear_item(self, item: ExtractedOrderItem) -> str:
        if item.quantity is None and item.unit is None:
            return f"Produk '{item.mentioned_name}': mohon informasikan jumlah dan satuannya."
        if item.quantity is None:
            return f"Produk '{item.mentioned_name}': mohon informasikan jumlah pesanannya."
        return (
            f"Produk '{item.mentioned_name}' ({item.quantity}): "
            "mohon informasikan satuan yang diinginkan."
        )

    def _collect_task_issues(self, task: OrderTaskModel) -> list[str]:
        if task.draft is None:
            return []
        summary_issues = task.draft.validation_summary.get("issues")
        if isinstance(summary_issues, list):
            return [str(issue) for issue in summary_issues if str(issue).strip()]
        return []

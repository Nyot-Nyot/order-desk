"""Conversations application service for dashboard chat and operator takeover."""

from uuid import UUID

from sqlalchemy.orm import Session

from modules.audit.application.services import AuditService
from modules.audit.domain.enums import ActorType
from modules.conversations.infrastructure.models import ConversationModel, MessageModel
from modules.conversations.infrastructure.repositories import ConversationRepository
from modules.integrations.whatsapp.contracts import WhatsAppGateway
from modules.tenants.infrastructure.models import TenantModel
from modules.users.domain.entities import AuthenticatedUser
from shared.database.base import utc_now
from shared.exceptions.errors import NotFoundError


class ConversationService:
    """Manages conversation threads, operator takeover, and manual messages."""

    def __init__(
        self,
        db: Session,
        *,
        repo: ConversationRepository | None = None,
        whatsapp: WhatsAppGateway | None = None,
        audit: AuditService | None = None,
        tenant: TenantModel | None = None,
    ) -> None:
        self._db = db
        self._tenant = tenant
        self._repo = repo or ConversationRepository(db, tenant=tenant)
        self._whatsapp = whatsapp
        self._audit = audit or AuditService(db)

    def list_conversations(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ConversationModel], int]:
        """List conversation threads ordered by recent activity."""
        return self._repo.list_conversations(status=status, limit=limit, offset=offset)

    def get_conversation(self, conversation_id: UUID) -> ConversationModel:
        """Fetch conversation detail with chronological messages."""
        conv = self._repo.get_by_id(conversation_id)
        if conv is None:
            raise NotFoundError(
                code="CONVERSATION_NOT_FOUND",
                message=f"Conversation '{conversation_id}' was not found",
            )
        return conv

    def takeover(self, conversation_id: UUID, *, operator: AuthenticatedUser) -> ConversationModel:
        """Switch a conversation to human_takeover mode so AI stops auto-replying."""
        conv = self.get_conversation(conversation_id)
        conv.status = "human_takeover"
        conv.unread_count = 0
        self._repo.add_message(
            MessageModel(
                tenant_id=conv.tenant_id,
                conversation_id=conv.id,
                direction="outbound",
                sender_type="system",
                sender_id=str(operator.id),
                message_type="text",
                content={"text": f"Conversation taken over by {operator.full_name}"},
                delivery_status="delivered",
                received_at=utc_now(),
            )
        )
        self._audit.record(
            actor_type=ActorType.USER,
            actor_id=str(operator.id),
            action="conversation.takeover",
            entity_type="conversation",
            entity_id=str(conv.id),
        )
        self._db.commit()
        return self.get_conversation(conv.id)

    def release_takeover(
        self,
        conversation_id: UUID,
        *,
        operator: AuthenticatedUser,
    ) -> ConversationModel:
        """Return a human_takeover conversation back to automated AI handling."""
        conv = self.get_conversation(conversation_id)
        conv.status = "open"
        self._repo.add_message(
            MessageModel(
                tenant_id=conv.tenant_id,
                conversation_id=conv.id,
                direction="outbound",
                sender_type="system",
                sender_id=str(operator.id),
                message_type="text",
                content={"text": f"AI assistant resumed by {operator.full_name}"},
                delivery_status="delivered",
                received_at=utc_now(),
            )
        )
        self._audit.record(
            actor_type=ActorType.USER,
            actor_id=str(operator.id),
            action="conversation.released_to_ai",
            entity_type="conversation",
            entity_id=str(conv.id),
        )
        self._db.commit()
        return self.get_conversation(conv.id)

    def send_operator_message(
        self,
        conversation_id: UUID,
        *,
        text: str,
        operator: AuthenticatedUser,
        order_task_id: UUID | None = None,
    ) -> MessageModel:
        """Send a manual message as a human operator (distinct from AI agent messages)."""
        conv = self.get_conversation(conversation_id)
        now = utc_now()

        ext_id: str | None = None
        delivery_status = "sent"
        err_msg: str | None = None
        if self._whatsapp is not None:
            res = self._whatsapp.send_text(conv.external_thread_id, text)
            ext_id = res.external_message_id
            delivery_status = res.status
            err_msg = res.error_message

        msg = self._repo.add_message(
            MessageModel(
                tenant_id=conv.tenant_id,
                conversation_id=conv.id,
                order_task_id=order_task_id,
                external_message_id=ext_id,
                direction="outbound",
                sender_type="operator",
                sender_id=str(operator.id),
                message_type="text",
                content={"text": text},
                delivery_status=delivery_status,
                error_message=err_msg,
                received_at=now,
            )
        )
        conv.last_message_at = now
        conv.unread_count = 0
        self._audit.record(
            order_task_id=order_task_id,
            actor_type=ActorType.USER,
            actor_id=str(operator.id),
            action="message.operator_sent",
            entity_type="conversation",
            entity_id=str(conv.id),
            details={"delivery_status": delivery_status},
        )
        self._db.commit()
        return msg

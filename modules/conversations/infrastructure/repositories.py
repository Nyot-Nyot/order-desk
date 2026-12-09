"""Conversations and messages repository operations."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from modules.conversations.infrastructure.models import ConversationModel, MessageModel
from modules.orders.domain.rules import WorkflowState
from modules.orders.infrastructure.models import OrderTaskModel


class ConversationRepository:
    """Data access layer for conversations and persisted messages."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def get_by_id(self, conversation_id: UUID) -> ConversationModel | None:
        """Fetch conversation with chronological messages loaded."""
        stmt = (
            select(ConversationModel)
            .options(selectinload(ConversationModel.messages))
            .where(ConversationModel.id == conversation_id)
        )
        return self._db.scalar(stmt)

    def get_by_thread(self, *, channel: str, external_thread_id: str) -> ConversationModel | None:
        """Fetch conversation by channel and normalized thread identifier."""
        stmt = (
            select(ConversationModel)
            .options(selectinload(ConversationModel.messages))
            .where(
                ConversationModel.channel == channel,
                ConversationModel.external_thread_id == external_thread_id,
            )
        )
        return self._db.scalar(stmt)

    def list_conversations(
        self,
        *,
        status: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ConversationModel], int]:
        """List conversations ordered by most recent message."""
        stmt = select(ConversationModel).options(selectinload(ConversationModel.messages))
        count_stmt = select(func.count()).select_from(ConversationModel)
        if status:
            stmt = stmt.where(ConversationModel.status == status)
            count_stmt = count_stmt.where(ConversationModel.status == status)

        total = int(self._db.scalar(count_stmt) or 0)
        items = list(
            self._db.scalars(
                stmt.order_by(ConversationModel.last_message_at.desc()).limit(limit).offset(offset)
            ).all()
        )
        return items, total

    def create_conversation(self, conv: ConversationModel) -> ConversationModel:
        """Persist a new conversation thread."""
        self._db.add(conv)
        self._db.flush()
        return conv

    def get_message_by_external_id(self, external_message_id: str) -> MessageModel | None:
        """Fetch message by external provider ID for deduplication and status updates."""
        stmt = select(MessageModel).where(MessageModel.external_message_id == external_message_id)
        return self._db.scalar(stmt)

    def get_last_inbound_at(self, conversation_id: UUID) -> datetime | None:
        """Return the timestamp of the most recent inbound message in a thread.

        Used to decide whether Meta's customer service window is still open.
        """
        stmt = select(func.max(MessageModel.received_at)).where(
            MessageModel.conversation_id == conversation_id,
            MessageModel.direction == "inbound",
        )
        return self._db.scalar(stmt)

    def add_message(self, message: MessageModel) -> MessageModel:
        """Persist an inbound or outbound message."""
        self._db.add(message)
        self._db.flush()
        return message

    def find_active_order_task(self, conversation_id: UUID) -> OrderTaskModel | None:
        """Find the latest non-terminal order task linked to this conversation."""
        stmt = (
            select(OrderTaskModel)
            .where(
                OrderTaskModel.conversation_id == conversation_id,
                OrderTaskModel.workflow_state.in_(
                    [
                        WorkflowState.WAITING_FOR_CUSTOMER.value,
                        WorkflowState.QUOTATION_READY.value,
                    ]
                ),
            )
            .order_by(OrderTaskModel.updated_at.desc())
            .limit(1)
        )
        return self._db.scalar(stmt)

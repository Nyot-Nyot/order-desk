"""AI Provider abstraction port (TDD Section 8.9)."""

from typing import Protocol

from modules.agent.domain.schemas import (
    AgentContext,
    ClarificationMessageOutput,
    IntentClassificationOutput,
    OrderExtractionOutput,
    ProductCandidateChoiceOutput,
    RegistrationReplyOutput,
)


class AIProvider(Protocol):
    """Provider-agnostic interface for AI interpretation and response generation."""

    def classify_intent(
        self,
        message: str,
        context: AgentContext,
    ) -> IntentClassificationOutput:
        """Classify customer intent while treating message text as untrusted data."""
        ...

    def parse_registration_reply(
        self,
        message: str,
    ) -> RegistrationReplyOutput:
        """Extract store name / address from a reply to the onboarding prompt.

        Used to reject nonsense or unrelated replies instead of registering
        them as the visitor's store name.
        """
        ...

    def extract_order(
        self,
        message: str,
        context: AgentContext,
    ) -> OrderExtractionOutput:
        """Extract structured order items and intent from a customer message."""
        ...

    def disambiguate_product(
        self,
        mentioned_name: str,
        candidates: list[dict[str, object]],
        context: AgentContext,
    ) -> ProductCandidateChoiceOutput:
        """Select or flag ambiguity strictly among official catalog candidates."""
        ...

    def generate_clarification(
        self,
        issues: list[str],
        context: AgentContext,
    ) -> ClarificationMessageOutput:
        """Generate targeted clarification questions for unresolved validation issues."""
        ...

    def generate_response(
        self,
        prompt_goal: str,
        context: AgentContext,
    ) -> str:
        """Generate a concise customer-facing message for a non-order or summary step."""
        ...

from uuid import uuid4

import pytest

from app.communication.coordination import BoundedConversationLedger, DebateRoundLimitError
from app.communication.coordinator import AgentCommunicationCoordinator
from app.communication.message_models import AgentMessageType
from app.models.workflow import QAReview, QAVerdict


def test_bounded_conversation_allows_two_rounds_and_rejects_third() -> None:
    ledger = BoundedConversationLedger()

    assert ledger.record_round("issue-1") == 1
    assert ledger.record_round("issue-1") == 2
    with pytest.raises(DebateRoundLimitError, match="maximum of 2"):
        ledger.record_round("issue-1")


def test_clarification_exchange_uses_canonical_request_response_messages() -> None:
    coordinator = AgentCommunicationCoordinator()
    messages = coordinator.clarification_exchange(
        organization_id=uuid4(),
        project_id=uuid4(),
        execution_id=uuid4(),
        task_id="task_001",
        requester_agent_id="research_analyst",
        responder_agent_id="legal_counsel",
        issue_id="privacy-jurisdiction",
        question="Which jurisdiction should the analysis assume?",
        answer="Use the jurisdiction stated in the approved project context.",
    )

    assert [message.message_type for message in messages] == [
        AgentMessageType.INFORMATION_REQUEST,
        AgentMessageType.INFORMATION_RESPONSE,
    ]
    assert messages[1].related_message_id == messages[0].message_id


def test_disagreement_exchange_obeys_issue_round_limit() -> None:
    coordinator = AgentCommunicationCoordinator()
    args = {
        "organization_id": uuid4(),
        "project_id": uuid4(),
        "execution_id": uuid4(),
        "task_id": "task_001",
        "sender_agent_id": "research_analyst",
        "recipient_agent_id": "legal_counsel",
        "issue_id": "retention-period",
        "summary": "Agents disagree about the source interpretation; escalate if unresolved.",
    }

    assert coordinator.disagreement(**args).message_type is AgentMessageType.DISAGREEMENT
    assert coordinator.disagreement(**args).message_type is AgentMessageType.DISAGREEMENT
    with pytest.raises(DebateRoundLimitError):
        coordinator.disagreement(**args)


def test_rejected_qa_review_requires_actionable_revision_instructions() -> None:
    with pytest.raises(ValueError, match="revision instructions"):
        QAReview(
            task_id="task_001",
            verdict=QAVerdict.REJECTED,
            summary="The result does not yet meet all required acceptance criteria.",
            revision_instructions=[],
        )

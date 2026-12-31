from uuid import UUID

from app.communication.coordination import BoundedConversationLedger
from app.communication.message_models import AgentMessage, AgentMessageType


class AgentCommunicationCoordinator:
    """Builds typed operational exchanges and enforces per-issue round limits."""

    def __init__(self, rounds_by_issue: dict[str, int] | None = None) -> None:
        self._ledger = BoundedConversationLedger(rounds_by_issue)

    def clarification_exchange(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        execution_id: UUID,
        task_id: str,
        requester_agent_id: str,
        responder_agent_id: str,
        issue_id: str,
        question: str,
        answer: str,
        max_rounds: int = 2,
    ) -> list[AgentMessage]:
        self._ledger.record_round(issue_id, max_rounds=max_rounds)
        request = AgentMessage(
            organization_id=organization_id,
            project_id=project_id,
            execution_id=execution_id,
            task_id=task_id,
            sender_agent_id=requester_agent_id,
            recipient_agent_id=responder_agent_id,
            message_type=AgentMessageType.INFORMATION_REQUEST,
            content=question,
        )
        response = AgentMessage(
            organization_id=organization_id,
            project_id=project_id,
            execution_id=execution_id,
            task_id=task_id,
            sender_agent_id=responder_agent_id,
            recipient_agent_id=requester_agent_id,
            message_type=AgentMessageType.INFORMATION_RESPONSE,
            content=answer,
            related_message_id=request.message_id,
        )
        return [request, response]

    def disagreement(
        self,
        *,
        organization_id: UUID,
        project_id: UUID,
        execution_id: UUID,
        task_id: str,
        sender_agent_id: str,
        recipient_agent_id: str,
        issue_id: str,
        summary: str,
        max_rounds: int = 2,
    ) -> AgentMessage:
        self._ledger.record_round(issue_id, max_rounds=max_rounds)
        return AgentMessage(
            organization_id=organization_id,
            project_id=project_id,
            execution_id=execution_id,
            task_id=task_id,
            sender_agent_id=sender_agent_id,
            recipient_agent_id=recipient_agent_id,
            message_type=AgentMessageType.DISAGREEMENT,
            content=summary,
        )

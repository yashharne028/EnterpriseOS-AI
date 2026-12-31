from datetime import UTC, datetime
from enum import StrEnum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class AgentMessageType(StrEnum):
    ASSIGNMENT = "ASSIGNMENT"
    ACKNOWLEDGEMENT = "ACKNOWLEDGEMENT"
    PROGRESS = "PROGRESS"
    INFORMATION_REQUEST = "INFORMATION_REQUEST"
    INFORMATION_RESPONSE = "INFORMATION_RESPONSE"
    FINDING = "FINDING"
    HANDOFF = "HANDOFF"
    DISAGREEMENT = "DISAGREEMENT"
    REVIEW_FEEDBACK = "REVIEW_FEEDBACK"
    BLOCKER = "BLOCKER"
    COMPLETION = "COMPLETION"
    ESCALATION = "ESCALATION"


class AgentMessage(BaseModel):
    model_config = ConfigDict(extra="forbid")

    message_id: UUID = Field(default_factory=uuid4)
    organization_id: UUID
    project_id: UUID
    execution_id: UUID
    task_id: str | None = None
    sender_agent_id: str
    recipient_agent_id: str | None = None
    message_type: AgentMessageType
    content: str = Field(min_length=1, max_length=4000)
    related_message_id: UUID | None = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))

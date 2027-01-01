from uuid import uuid4

import pytest

from app.communication.message_models import AgentMessage, AgentMessageType
from app.tools.registry import build_mock_tool_registry

CANONICAL_MESSAGE_TYPES = (
    "ASSIGNMENT",
    "ACKNOWLEDGEMENT",
    "PROGRESS",
    "INFORMATION_REQUEST",
    "INFORMATION_RESPONSE",
    "FINDING",
    "HANDOFF",
    "DISAGREEMENT",
    "REVIEW_FEEDBACK",
    "BLOCKER",
    "COMPLETION",
    "ESCALATION",
)


def test_canonical_message_types_match_frozen_contract() -> None:
    assert [member.value for member in AgentMessageType] == list(CANONICAL_MESSAGE_TYPES)
    assert len(AgentMessageType) == 12


@pytest.mark.parametrize("message_type", list(AgentMessageType))
def test_every_canonical_message_type_serializes_as_contract_string(
    message_type: AgentMessageType,
) -> None:
    message = AgentMessage(
        organization_id=uuid4(),
        project_id=uuid4(),
        execution_id=uuid4(),
        sender_agent_id="research_analyst",
        message_type=message_type,
        content=f"Operational update for {message_type.value}.",
    )
    dumped = message.model_dump(mode="json")

    assert dumped["message_type"] == message_type.value
    assert dumped["timestamp"].endswith("Z")


def test_structured_message_requires_execution_identity() -> None:
    message = AgentMessage(
        organization_id=uuid4(),
        project_id=uuid4(),
        execution_id=uuid4(),
        sender_agent_id="research_analyst",
        message_type=AgentMessageType.FINDING,
        content="A source-backed finding is ready for the project team.",
    )

    assert message.message_type == AgentMessageType.FINDING
    assert message.task_id is None


@pytest.mark.parametrize(
    "invalid_type",
    ["PRIVATE_CHAIN_OF_THOUGHT", "PROGRESS_UPDATE", "ACKNOWLEDGMENT", "SYSTEM_ALERT"],
)
def test_message_rejects_unknown_or_non_canonical_message_type(invalid_type: str) -> None:
    with pytest.raises(ValueError):
        AgentMessage(
            organization_id=uuid4(),
            project_id=uuid4(),
            execution_id=uuid4(),
            sender_agent_id="research_analyst",
            message_type=invalid_type,
            content="This message type is not part of the approved contract.",
        )


def test_mock_tool_registry_rejects_unregistered_tools() -> None:
    registry = build_mock_tool_registry()

    definitions = registry.validate_agent_tools(["web_search", "document_retrieval"])
    assert [tool.tool_id for tool in definitions] == [
        "web_search",
        "document_retrieval",
    ]

    with pytest.raises(ValueError, match="Unknown tool"):
        registry.validate_agent_tools(["arbitrary_shell"])

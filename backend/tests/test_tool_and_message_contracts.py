from uuid import uuid4

import pytest

from app.communication.message_models import AgentMessage, AgentMessageType
from app.tools.registry import build_mock_tool_registry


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


def test_message_rejects_unknown_message_type() -> None:
    with pytest.raises(ValueError):
        AgentMessage(
            organization_id=uuid4(),
            project_id=uuid4(),
            execution_id=uuid4(),
            sender_agent_id="research_analyst",
            message_type="PRIVATE_CHAIN_OF_THOUGHT",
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

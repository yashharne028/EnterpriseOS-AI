import pytest

from app.agents.registry import AgentRegistryError, build_default_registry
from app.models.agent import AgentDefinition


def test_default_registry_contains_sprint_one_specialists() -> None:
    registry = build_default_registry()

    ids = {agent.agent_id for agent in registry.list_active()}
    assert {"research_analyst", "legal_counsel", "technical_writer"} <= ids


def test_registry_matches_all_required_capabilities() -> None:
    registry = build_default_registry()

    agent = registry.match_capabilities(["legal_analysis", "regulatory_compliance"])

    assert agent.agent_id == "legal_counsel"


def test_registry_rejects_duplicate_agent_ids() -> None:
    registry = build_default_registry()
    agent = registry.get("research_analyst")

    with pytest.raises(AgentRegistryError, match="already registered"):
        registry.register(agent)


def test_registry_rejects_unknown_capability() -> None:
    registry = build_default_registry()

    with pytest.raises(AgentRegistryError, match="No active registered agent"):
        registry.match_capabilities(["unbounded_autonomous_action"])


def test_agent_definition_rejects_duplicate_capabilities() -> None:
    with pytest.raises(ValueError, match="unique"):
        AgentDefinition(
            agent_id="example_agent",
            name="Example Agent",
            role="Domain Expert",
            department="Operations",
            description="A valid example agent definition for registry testing.",
            capabilities=["research", "research"],
            system_prompt="A sufficiently long system prompt for this example agent.",
            output_schema="AgentTaskResult",
        )

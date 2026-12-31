from uuid import uuid4

from app.agents.context import build_task_scoped_context
from app.agents.registry import build_default_registry
from app.models.workflow import PlannedTask
from app.orchestration.state import build_initial_state


def test_domain_specialists_have_distinct_registered_prompts() -> None:
    registry = build_default_registry()

    research = registry.get("research_analyst")
    legal = registry.get("legal_counsel")

    assert research.system_prompt != legal.system_prompt
    assert research.capabilities != legal.capabilities


def test_specialist_context_includes_only_approved_declared_dependencies() -> None:
    state = build_initial_state(
        organization_id=uuid4(),
        objective="Prepare a comprehensive data privacy policy for a new technology startup.",
    )
    state["task_results"] = [
        {
            "task_id": "task_research",
            "agent_id": "research_analyst",
            "summary": "Approved research summary.",
            "content": "Approved research content.",
            "evidence": [],
        },
        {
            "task_id": "task_unrelated",
            "agent_id": "business_analyst",
            "summary": "Unrelated result.",
            "content": "This must not be injected.",
            "evidence": [],
        },
    ]
    task = PlannedTask(
        task_id="task_legal",
        title="Analyze legal compliance requirements",
        description="Analyze the requirements based on approved research and project context.",
        required_capabilities=["legal_analysis"],
        dependencies=["task_research"],
        acceptance_criteria=["Legal obligations are mapped to the context."],
        expected_deliverables=["Legal analysis"],
    )

    context = build_task_scoped_context(state, task, revision_number=0)

    assert [item["task_id"] for item in context["dependency_results"]] == ["task_research"]
    assert "This must not be injected." not in str(context)
    assert context["acceptance_criteria"] == task.acceptance_criteria

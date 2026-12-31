import pytest

from app.agents.registry import build_default_registry
from app.models.workflow import ExecutionBudget, PlanningRequest, ProjectPlan
from app.orchestration.validation import PlanValidationError, validate_and_assign_plan
from app.providers.mock import MockLLMProvider


@pytest.mark.asyncio
async def test_mock_provider_builds_privacy_policy_plan() -> None:
    provider = MockLLMProvider()
    request = PlanningRequest(
        objective="Prepare a comprehensive data privacy policy for a new technology startup.",
        available_agent_ids=[
            "research_analyst",
            "legal_counsel",
            "technical_writer",
        ],
    )

    plan = await provider.generate_plan(request)

    assert len(plan.tasks) == 3
    assert plan.tasks[0].task_id == "task_001"
    assert plan.tasks[1].dependencies == ["task_001"]
    assert plan.tasks[2].dependencies == ["task_002"]


@pytest.mark.asyncio
async def test_planner_assignments_resolve_to_registered_agents() -> None:
    provider = MockLLMProvider()
    plan = await provider.generate_plan(
        PlanningRequest(
            objective="Prepare a comprehensive data privacy policy for a new technology startup.",
            available_agent_ids=["research_analyst", "legal_counsel", "technical_writer"],
        )
    )

    validated, order = validate_and_assign_plan(
        plan,
        registry=build_default_registry(),
        budget=ExecutionBudget(),
    )

    assert order == ["task_001", "task_002", "task_003"]
    assert [task.assigned_agent_id for task in validated.tasks] == [
        "research_analyst",
        "legal_counsel",
        "technical_writer",
    ]


def test_validator_rejects_circular_dependencies() -> None:
    plan = ProjectPlan(
        objective="Prepare a comprehensive data privacy policy for a new technology startup.",
        project_summary="A plan with a circular dependency for validation testing.",
        execution_strategy="Two tasks depend on each other and must be rejected.",
        tasks=[
            {
                "task_id": "task_alpha",
                "title": "Research requirements",
                "description": "Research the requirements and summarize the supporting material.",
                "required_capabilities": ["web_research"],
                "dependencies": ["task_beta"],
                "acceptance_criteria": ["Requirements are summarized"],
                "expected_deliverables": ["Research brief"],
            },
            {
                "task_id": "task_beta",
                "title": "Draft the policy",
                "description": "Draft the policy after reviewing the research requirements.",
                "required_capabilities": ["technical_writing"],
                "dependencies": ["task_alpha"],
                "acceptance_criteria": ["The policy draft is complete"],
                "expected_deliverables": ["Policy draft"],
            },
        ],
        expected_deliverables=["Research brief", "Policy draft"],
    )

    with pytest.raises(PlanValidationError, match="cycle"):
        validate_and_assign_plan(
            plan,
            registry=build_default_registry(),
            budget=ExecutionBudget(),
        )


def test_validator_orders_tasks_by_dependencies_not_provider_list_order() -> None:
    plan = ProjectPlan(
        objective="Prepare a comprehensive data privacy policy for a new technology startup.",
        project_summary="A valid plan deliberately supplied out of dependency order.",
        execution_strategy=(
            "The validator must sort tasks before the dispatcher creates assignments."
        ),
        tasks=[
            {
                "task_id": "task_beta",
                "title": "Draft the policy",
                "description": "Draft the policy after reviewing the research requirements.",
                "required_capabilities": ["technical_writing"],
                "dependencies": ["task_alpha"],
                "acceptance_criteria": ["The policy draft is complete"],
                "expected_deliverables": ["Policy draft"],
            },
            {
                "task_id": "task_alpha",
                "title": "Research requirements",
                "description": "Research the requirements and summarize the supporting material.",
                "required_capabilities": ["web_research"],
                "dependencies": [],
                "acceptance_criteria": ["Requirements are summarized"],
                "expected_deliverables": ["Research brief"],
            },
        ],
        expected_deliverables=["Research brief", "Policy draft"],
    )

    validated, order = validate_and_assign_plan(
        plan,
        registry=build_default_registry(),
        budget=ExecutionBudget(),
    )

    assert order == ["task_alpha", "task_beta"]
    assert [task.task_id for task in validated.tasks] == order


def test_validator_rejects_tasks_without_acceptance_criteria() -> None:
    invalid_plan = {
        "objective": "Prepare a comprehensive data privacy policy for a new technology startup.",
        "project_summary": "A plan with a missing acceptance criterion.",
        "execution_strategy": "The plan should fail Pydantic validation before dispatch.",
        "tasks": [
            {
                "task_id": "task_001",
                "title": "Research requirements",
                "description": "Research applicable requirements and summarize the findings.",
                "required_capabilities": ["web_research"],
                "acceptance_criteria": [],
                "expected_deliverables": ["Research brief"],
            }
        ],
        "expected_deliverables": ["Research brief"],
    }

    with pytest.raises(PlanValidationError, match="Invalid project plan"):
        validate_and_assign_plan(
            invalid_plan,
            registry=build_default_registry(),
            budget=ExecutionBudget(),
        )


def test_validator_enforces_execution_task_budget() -> None:
    plan = ProjectPlan(
        objective="Prepare a comprehensive data privacy policy for a new technology startup.",
        project_summary="A valid small plan used to test a strict task budget.",
        execution_strategy="The task count must not exceed the configured execution budget.",
        tasks=[
            {
                "task_id": "task_001",
                "title": "Research requirements",
                "description": "Research applicable requirements and summarize the findings.",
                "required_capabilities": ["web_research"],
                "acceptance_criteria": ["Requirements are summarized"],
                "expected_deliverables": ["Research brief"],
            },
            {
                "task_id": "task_002",
                "title": "Draft the policy",
                "description": "Draft the policy based on the validated research brief.",
                "required_capabilities": ["technical_writing"],
                "dependencies": ["task_001"],
                "acceptance_criteria": ["A draft is produced"],
                "expected_deliverables": ["Policy draft"],
            },
        ],
        expected_deliverables=["Research brief", "Policy draft"],
    )

    with pytest.raises(PlanValidationError, match="budget allows"):
        validate_and_assign_plan(
            plan,
            registry=build_default_registry(),
            budget=ExecutionBudget(max_tasks=1),
        )


def test_validator_rejects_unknown_dependencies() -> None:
    plan = ProjectPlan(
        objective="Prepare a comprehensive data privacy policy for a new technology startup.",
        project_summary="A plan with a dependency that does not exist.",
        execution_strategy="The validator must reject dependencies outside the plan.",
        tasks=[
            {
                "task_id": "task_alpha",
                "title": "Research requirements",
                "description": "Research the requirements and summarize the supporting material.",
                "required_capabilities": ["web_research"],
                "dependencies": ["task_missing"],
                "acceptance_criteria": ["Requirements are summarized"],
                "expected_deliverables": ["Research brief"],
            }
        ],
        expected_deliverables=["Research brief"],
    )

    with pytest.raises(PlanValidationError, match="unknown dependencies"):
        validate_and_assign_plan(
            plan,
            registry=build_default_registry(),
            budget=ExecutionBudget(),
        )


def test_validator_rejects_self_dependencies() -> None:
    plan = ProjectPlan(
        objective="Prepare a comprehensive data privacy policy for a new technology startup.",
        project_summary="A plan where a task depends on itself.",
        execution_strategy="A task cannot be its own prerequisite.",
        tasks=[
            {
                "task_id": "task_alpha",
                "title": "Research requirements",
                "description": "Research the requirements and summarize the supporting material.",
                "required_capabilities": ["web_research"],
                "dependencies": ["task_alpha"],
                "acceptance_criteria": ["Requirements are summarized"],
                "expected_deliverables": ["Research brief"],
            }
        ],
        expected_deliverables=["Research brief"],
    )

    with pytest.raises(PlanValidationError, match="cannot depend on itself"):
        validate_and_assign_plan(
            plan,
            registry=build_default_registry(),
            budget=ExecutionBudget(),
        )

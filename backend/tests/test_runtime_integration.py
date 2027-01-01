import json
from uuid import uuid4

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.models.agent import AgentDefinition
from app.models.workflow import (
    AgentTaskResult,
    ExecutionBudget,
    PlannedTask,
    PlanningRequest,
    ProjectPlan,
    QAReview,
    QAVerdict,
    WorkflowEvent,
)
from app.orchestration.graph import create_enterprise_graph
from app.orchestration.state import build_backend_initial_state, build_initial_state
from app.providers.mock import MockLLMProvider
from app.providers.mock_specialist_runtime import MockSpecialistRuntimeProvider

OBJECTIVE = "Prepare a comprehensive data privacy policy for a new technology startup."


@pytest.mark.asyncio
async def test_direct_graph_invocation_with_separate_planning_specialist_and_qa_providers() -> None:
    calls: list[str] = []

    class CustomPlanningProvider(MockLLMProvider):
        async def generate_plan(self, request: PlanningRequest) -> ProjectPlan:
            calls.append("planning")
            return await super().generate_plan(request)

    class CustomSpecialistProvider(MockSpecialistRuntimeProvider):
        async def execute_task(self, *, agent: AgentDefinition, task: PlannedTask, context: dict):
            calls.append(f"execute:{agent.agent_id}:{task.task_id}")
            return await super().execute_task(agent=agent, task=task, context=context)

    class SeparateQAProvider:
        async def review_task(
            self,
            *,
            reviewer: AgentDefinition,
            task: PlannedTask,
            result: AgentTaskResult,
            review_criteria: list[str],
        ) -> QAReview:
            calls.append(f"qa:{reviewer.agent_id}:{task.task_id}")
            return QAReview(
                task_id=task.task_id,
                reviewer_agent_id=reviewer.agent_id,
                verdict=QAVerdict.APPROVED,
                summary=f"Independent QA approved '{task.title}'.",
                findings=[f"Verified {len(review_criteria)} acceptance criteria."],
                revision_instructions=[],
            )

    org_id, project_id, execution_id, thread_id = uuid4(), uuid4(), uuid4(), uuid4()
    state = build_backend_initial_state(
        organization_id=org_id,
        project_id=project_id,
        execution_id=execution_id,
        thread_id=thread_id,
        objective=OBJECTIVE,
    )
    graph = create_enterprise_graph(
        checkpointer=InMemorySaver(),
        config={"recursion_limit": 50},
        provider=CustomPlanningProvider(),
        specialist_provider=CustomSpecialistProvider(),
        qa_provider=SeparateQAProvider(),
    )

    result = await graph.ainvoke(state, config={"configurable": {"thread_id": str(thread_id)}})

    assert result["workflow_status"] == "COMPLETED"
    assert result["current_stage"] == "WORKFLOW_COMPLETED"
    assert calls == [
        "planning",
        "execute:research_analyst:task_001",
        "qa:qa_compliance_officer:task_001",
        "execute:legal_counsel:task_002",
        "qa:qa_compliance_officer:task_002",
        "execute:technical_writer:task_003",
        "qa:qa_compliance_officer:task_003",
    ]
    assert len(result["task_results"]) == 3
    assert len(result["qa_results"]) == 3
    assert [WorkflowEvent.model_validate(ev).type for ev in result["workflow_events"]][-1] == (
        "workflow.completed"
    )
    json.dumps(result)


@pytest.mark.asyncio
async def test_checkpoint_isolation_across_distinct_threads_and_projects() -> None:
    checkpointer = InMemorySaver()
    graph = create_enterprise_graph(
        checkpointer=checkpointer,
        config={"recursion_limit": 50},
    )

    state_a = build_backend_initial_state(
        organization_id=uuid4(),
        project_id=uuid4(),
        execution_id=uuid4(),
        thread_id=uuid4(),
        objective="Prepare a comprehensive data privacy policy for a new technology startup.",
    )
    state_b = build_backend_initial_state(
        organization_id=uuid4(),
        project_id=uuid4(),
        execution_id=uuid4(),
        thread_id=uuid4(),
        objective="Evaluate market entry options for an enterprise software product.",
    )

    config_a = {"configurable": {"thread_id": state_a["thread_id"]}}
    config_b = {"configurable": {"thread_id": state_b["thread_id"]}}

    result_a = await graph.ainvoke(state_a, config=config_a)
    result_b = await graph.ainvoke(state_b, config=config_b)

    snap_a = graph.get_state(config_a).values
    snap_b = graph.get_state(config_b).values

    assert snap_a["organization_id"] == state_a["organization_id"]
    assert snap_a["project_id"] == state_a["project_id"]
    assert snap_a["execution_id"] == state_a["execution_id"]
    assert snap_a["thread_id"] == state_a["thread_id"]
    assert snap_b["organization_id"] == state_b["organization_id"]
    assert snap_b["project_id"] == state_b["project_id"]
    assert snap_b["execution_id"] == state_b["execution_id"]
    assert snap_b["thread_id"] == state_b["thread_id"]

    assert result_a["project_plan"]["tasks"][1]["assigned_agent_id"] == "legal_counsel"
    assert result_b["project_plan"]["tasks"][1]["assigned_agent_id"] == "business_analyst"
    assert all(msg["project_id"] == state_a["project_id"] for msg in snap_a["messages"])
    assert all(msg["project_id"] == state_b["project_id"] for msg in snap_b["messages"])


def test_graph_factory_fails_closed_on_unsupported_env_provider(monkeypatch) -> None:
    monkeypatch.setenv("ENTERPRISEOS_AI_PROVIDER", "openai")

    with pytest.raises(ValueError, match="Phase 1 supports: mock"):
        create_enterprise_graph()


@pytest.mark.asyncio
async def test_dependent_task_handles_three_revisions_without_debate_limit_crash() -> None:
    provider = MockSpecialistRuntimeProvider(
        review_verdicts={
            "task_002": [
                QAVerdict.REJECTED,
                QAVerdict.REJECTED,
                QAVerdict.REJECTED,
                QAVerdict.APPROVED,
            ],
        }
    )
    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)

    result = await create_enterprise_graph(specialist_provider=provider).ainvoke(state)

    assert result["workflow_status"] == "COMPLETED"
    assert len(result["revision_history"]) == 3
    assert [item["task_id"] for item in result["revision_history"]] == [
        "task_002",
        "task_002",
        "task_002",
    ]
    assert result["communication_rounds"] == {
        "task_002:task_001": 1,
        "task_003:task_002": 1,
    }


@pytest.mark.asyncio
async def test_planning_provider_failure_exhausts_retries_safely() -> None:
    class FailingPlanner:
        async def generate_plan(self, request: PlanningRequest) -> ProjectPlan:
            raise RuntimeError("Authorization: Bearer sk-supersecret999")

    state = build_initial_state(
        organization_id=uuid4(),
        objective=OBJECTIVE,
        execution_budget=ExecutionBudget(max_provider_retries=1),
    )

    result = await create_enterprise_graph(provider=FailingPlanner()).ainvoke(state)

    assert result["workflow_status"] == "FAILED"
    assert result["current_stage"] == "PLAN_FAILED"
    assert result["llm_calls_used"] == 2
    assert result["error_context"]["code"] == "PLANNING_PROVIDER_FAILED"
    assert "sk-supersecret999" not in result["error_context"]["summary"]
    assert "Bearer" not in result["error_context"]["summary"]
    events = [WorkflowEvent.model_validate(ev) for ev in result["workflow_events"]]
    assert [ev.type for ev in events] == ["workflow.error"]


@pytest.mark.asyncio
async def test_invalid_qa_output_is_retried_then_escalated_with_sanitized_error() -> None:
    class InvalidQAProvider(MockSpecialistRuntimeProvider):
        async def review_task(self, **kwargs):
            return {"task_id": "task_001", "verdict": "REJECTED", "revision_instructions": []}

    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    result = await create_enterprise_graph(specialist_provider=InvalidQAProvider()).ainvoke(state)

    assert result["workflow_status"] == "ESCALATED"
    assert result["current_stage"] == "EXECUTION_ESCALATED"
    assert result["error_context"]["code"] == "QA_PROVIDER_FAILED"
    assert result["tasks"][0]["status"] == "BLOCKED"
    events = [WorkflowEvent.model_validate(ev) for ev in result["workflow_events"]]
    assert "task.execution_escalated" in [ev.type for ev in events]
    assert "workflow.escalated" in [ev.type for ev in events]


@pytest.mark.asyncio
async def test_provider_retries_do_not_consume_autonomous_qa_revisions() -> None:
    class FlakySpecialistAndQA(MockSpecialistRuntimeProvider):
        def __init__(self) -> None:
            super().__init__(review_verdicts={"task_001": [QAVerdict.REJECTED, QAVerdict.APPROVED]})
            self._failed_once = False

        async def execute_task(self, **kwargs):
            if not self._failed_once:
                self._failed_once = True
                raise TimeoutError("simulated transient specialist timeout")
            return await super().execute_task(**kwargs)

    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    result = await create_enterprise_graph(specialist_provider=FlakySpecialistAndQA()).ainvoke(
        state
    )

    assert result["workflow_status"] == "COMPLETED"
    assert len(result["revision_history"]) == 1
    assert result["revision_history"][0]["revision_number"] == 1
    assert result["llm_calls_used"] == 10


@pytest.mark.asyncio
async def test_sensitive_exception_details_are_scrubbed_from_error_context_and_messages() -> None:
    class LeakyProvider(MockSpecialistRuntimeProvider):
        async def execute_task(self, **kwargs):
            raise RuntimeError("Upstream rejected Bearer sk-secret-token-value-12345")

    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    result = await create_enterprise_graph(specialist_provider=LeakyProvider()).ainvoke(state)

    assert result["workflow_status"] == "ESCALATED"
    assert "sk-secret-token-value-12345" not in result["error_context"]["summary"]
    assert "Bearer" not in result["error_context"]["summary"]
    assert all("sk-secret-token-value-12345" not in msg["content"] for msg in result["messages"])
    events = [WorkflowEvent.model_validate(ev) for ev in result["workflow_events"]]
    assert all(ev.occurred_at.tzinfo is not None for ev in events)
    assert all(ev.model_dump(mode="json")["occurred_at"].endswith("Z") for ev in events)


@pytest.mark.asyncio
async def test_value_error_provider_details_never_reach_public_error_channels() -> None:
    marker = "DO_NOT_LEAK_VALUE_ERROR_PAYLOAD_7F3A"

    class LeakyValueErrorProvider(MockSpecialistRuntimeProvider):
        async def execute_task(self, **kwargs):
            raise ValueError(f"credential={marker}; raw provider response contained private data")

    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    result = await create_enterprise_graph(specialist_provider=LeakyValueErrorProvider()).ainvoke(
        state
    )

    assert result["workflow_status"] == "ESCALATED"
    assert result["error_context"]["code"] == "SPECIALIST_PROVIDER_FAILED"
    assert "rejected an invalid value" in result["error_context"]["summary"]

    public_error_channels = {
        "error_context": result.get("error_context"),
        "messages": result.get("messages", []),
        "workflow_events": result.get("workflow_events", []),
    }
    serialized_public_channels = json.dumps(public_error_channels, sort_keys=True)
    assert marker not in serialized_public_channels
    assert "credential=" not in serialized_public_channels
    assert "raw provider response" not in serialized_public_channels


def test_exception_summary_uses_allowlisted_operation_and_generic_value_error_text() -> None:
    from app.orchestration.events import sanitize_exception_summary

    marker = "UNTRUSTED_OPERATION_AND_EXCEPTION_TEXT"
    summary = sanitize_exception_summary(
        ValueError(marker),
        operation=marker,
    )

    assert summary == "Workflow operation rejected an invalid value."
    assert marker not in summary


@pytest.mark.asyncio
async def test_state_dependency_mechanism_controls_downstream_context_without_join_table() -> None:
    captured_contexts: dict[str, dict] = {}

    class InspectingSpecialistProvider(MockSpecialistRuntimeProvider):
        async def execute_task(self, *, agent: AgentDefinition, task: PlannedTask, context: dict):
            captured_contexts[task.task_id] = context
            return await super().execute_task(agent=agent, task=task, context=context)

    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    result = await create_enterprise_graph(
        specialist_provider=InspectingSpecialistProvider()
    ).ainvoke(state)

    assert result["workflow_status"] == "COMPLETED"
    assert captured_contexts["task_001"]["dependency_results"] == []
    assert [d["task_id"] for d in captured_contexts["task_002"]["dependency_results"]] == [
        "task_001"
    ]
    assert [d["task_id"] for d in captured_contexts["task_003"]["dependency_results"]] == [
        "task_002"
    ]


@pytest.mark.asyncio
async def test_escalation_and_revision_events_conform_to_workflow_event_schema() -> None:
    provider = MockSpecialistRuntimeProvider(review_verdicts={"task_001": [QAVerdict.REJECTED] * 4})
    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    result = await create_enterprise_graph(specialist_provider=provider).ainvoke(state)

    assert result["workflow_status"] == "ESCALATED"
    assert result["tasks"][0]["status"] == "BLOCKED"
    events = [WorkflowEvent.model_validate(ev) for ev in result["workflow_events"]]
    event_types = [ev.type for ev in events]
    assert event_types.count("task.revision_requested") == 3
    assert event_types[-1] == "workflow.escalated"
    assert all(ev.schema_version == 1 for ev in events)
    assert [ev.sequence for ev in events] == list(range(1, len(events) + 1))

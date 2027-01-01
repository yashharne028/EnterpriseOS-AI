from uuid import uuid4

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from app.models.workflow import ExecutionBudget, QAVerdict
from app.orchestration.graph import create_enterprise_graph
from app.orchestration.state import build_initial_state
from app.providers.mock_specialist_runtime import MockSpecialistRuntimeProvider

OBJECTIVE = "Prepare a comprehensive data privacy policy for a new technology startup."


@pytest.mark.asyncio
async def test_compiled_graph_executes_specialists_and_qa_to_completion() -> None:
    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)

    result = await create_enterprise_graph().ainvoke(state)

    assert result["workflow_status"] == "COMPLETED"
    assert result["current_stage"] == "WORKFLOW_COMPLETED"
    assert len(result["tasks"]) == 3
    assert len(result["task_results"]) == 3
    assert len(result["qa_results"]) == 3
    assert result["execution_order"] == ["task_001", "task_002", "task_003"]
    assert [item["agent_id"] for item in result["task_results"]] == [
        "research_analyst",
        "legal_counsel",
        "technical_writer",
    ]
    assert all(item["status"] == "COMPLETED" for item in result["task_results"])
    assert all(item["verdict"] == "APPROVED" for item in result["qa_results"])


@pytest.mark.asyncio
async def test_graph_emits_sequenced_events_and_structured_messages() -> None:
    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)

    result = await create_enterprise_graph().ainvoke(state)

    events = result["workflow_events"]
    assert len(events) > 8
    assert [event["sequence"] for event in events] == list(range(1, len(events) + 1))
    assert len({event["event_id"] for event in events}) == len(events)

    message_types = {message["message_type"] for message in result["messages"]}
    assert {
        "ASSIGNMENT",
        "ACKNOWLEDGEMENT",
        "PROGRESS",
        "FINDING",
        "HANDOFF",
        "COMPLETION",
        "INFORMATION_REQUEST",
        "INFORMATION_RESPONSE",
    } <= message_types
    assert "qa.review_completed" in {event["type"] for event in events}
    assert "workflow.completed" in {event["type"] for event in events}
    assert result["communication_rounds"] == {
        "task_002:task_001": 1,
        "task_003:task_002": 1,
    }


@pytest.mark.asyncio
async def test_plan_only_graph_retains_phase_one_dispatch_ready_boundary() -> None:
    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)

    result = await create_enterprise_graph(execute_specialists=False).ainvoke(state)

    assert result["workflow_status"] == "RUNNING"
    assert result["current_stage"] == "READY_FOR_EXECUTION"
    assert result.get("task_results", []) == []
    assert result.get("qa_results", []) == []


@pytest.mark.asyncio
async def test_graph_accepts_injected_checkpointer_and_stable_thread_id() -> None:
    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    config = {"configurable": {"thread_id": state["thread_id"]}}
    graph = create_enterprise_graph(checkpointer=InMemorySaver())

    result = await graph.ainvoke(state, config=config)
    snapshot = graph.get_state(config)

    assert snapshot.values["execution_id"] == result["execution_id"]
    assert snapshot.values["thread_id"] == state["thread_id"]
    assert snapshot.values["workflow_status"] == "COMPLETED"


@pytest.mark.asyncio
async def test_qa_rejection_routes_task_back_for_one_bounded_revision() -> None:
    provider = MockSpecialistRuntimeProvider(
        review_verdicts={
            "task_001": [QAVerdict.REJECTED, QAVerdict.APPROVED],
        }
    )
    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)

    result = await create_enterprise_graph(specialist_provider=provider).ainvoke(state)

    assert result["workflow_status"] == "COMPLETED"
    assert len(result["revision_history"]) == 1
    assert result["revision_history"][0]["revision_number"] == 1
    assert result["revision_history"][0]["revision_source"] == "AUTONOMOUS_QA"
    assert [item["verdict"] for item in result["qa_results"][:2]] == [
        "REJECTED",
        "APPROVED",
    ]
    assert "REVIEW_FEEDBACK" in {item["message_type"] for item in result["messages"]}


@pytest.mark.asyncio
async def test_three_revision_limit_escalates_after_fourth_rejection() -> None:
    provider = MockSpecialistRuntimeProvider(
        review_verdicts={
            "task_001": [QAVerdict.REJECTED] * 4,
        }
    )
    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)

    result = await create_enterprise_graph(specialist_provider=provider).ainvoke(state)

    assert result["workflow_status"] == "ESCALATED"
    assert result["current_task_id"] == "task_001"
    assert result["current_task_revision_count"] == 3
    assert len(result["revision_history"]) == 3
    assert len(result["qa_results"]) == 4
    assert "workflow.escalated" in {event["type"] for event in result["workflow_events"]}


@pytest.mark.asyncio
async def test_qa_can_escalate_without_repeated_revisions() -> None:
    provider = MockSpecialistRuntimeProvider(review_verdicts={"task_001": [QAVerdict.ESCALATED]})
    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)

    result = await create_enterprise_graph(specialist_provider=provider).ainvoke(state)

    assert result["workflow_status"] == "ESCALATED"
    assert result["current_task_revision_count"] == 0


@pytest.mark.asyncio
async def test_execution_budget_limits_total_provider_calls() -> None:
    state = build_initial_state(
        organization_id=uuid4(),
        objective=OBJECTIVE,
        execution_budget=ExecutionBudget(max_llm_calls=2),
    )

    result = await create_enterprise_graph().ainvoke(state)

    assert result["workflow_status"] == "ESCALATED"
    assert result["error_context"]["code"] == "QA_PROVIDER_FAILED"
    assert result["llm_calls_used"] == 2


@pytest.mark.asyncio
async def test_transient_specialist_provider_failure_is_retried() -> None:
    class FailOnceProvider(MockSpecialistRuntimeProvider):
        def __init__(self) -> None:
            super().__init__()
            self.failed = False

        async def execute_task(self, **kwargs):
            if not self.failed:
                self.failed = True
                raise TimeoutError("simulated transient timeout")
            return await super().execute_task(**kwargs)

    provider = FailOnceProvider()
    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)

    result = await create_enterprise_graph(specialist_provider=provider).ainvoke(state)

    assert result["workflow_status"] == "COMPLETED"
    assert result["llm_calls_used"] == 8


@pytest.mark.asyncio
async def test_exhausted_specialist_retries_escalate_instead_of_looping() -> None:
    class AlwaysFailProvider(MockSpecialistRuntimeProvider):
        async def execute_task(self, **kwargs):
            raise TimeoutError("simulated persistent timeout")

    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    result = await create_enterprise_graph(specialist_provider=AlwaysFailProvider()).ainvoke(state)

    assert result["workflow_status"] == "ESCALATED"
    assert result["error_context"]["code"] == "SPECIALIST_PROVIDER_FAILED"
    assert result["llm_calls_used"] == 4


@pytest.mark.asyncio
async def test_invalid_specialist_output_is_retried_then_escalated() -> None:
    class InvalidOutputProvider(MockSpecialistRuntimeProvider):
        async def execute_task(self, **kwargs):
            return {"task_id": "task_001", "agent_id": "research_analyst"}

    state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    result = await create_enterprise_graph(specialist_provider=InvalidOutputProvider()).ainvoke(
        state
    )

    assert result["workflow_status"] == "ESCALATED"
    assert result["error_context"]["code"] == "SPECIALIST_PROVIDER_FAILED"
    assert result["llm_calls_used"] == 4

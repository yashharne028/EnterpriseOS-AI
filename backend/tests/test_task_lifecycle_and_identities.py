from uuid import uuid4

import pytest

from app.models.workflow import TaskStatus, transition_task_status
from app.orchestration.graph import create_enterprise_graph
from app.orchestration.state import build_backend_initial_state, build_initial_state

OBJECTIVE = "Prepare a comprehensive data privacy policy for a new technology startup."


def test_task_status_contains_all_canonical_architecture_states() -> None:
    assert [status.value for status in TaskStatus] == [
        "BACKLOG",
        "READY",
        "ASSIGNED",
        "IN_PROGRESS",
        "WAITING",
        "BLOCKED",
        "IN_REVIEW",
        "REVISION_REQUIRED",
        "COMPLETED",
        "CANCELLED",
    ]


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (TaskStatus.BACKLOG, TaskStatus.READY),
        (TaskStatus.READY, TaskStatus.ASSIGNED),
        (TaskStatus.ASSIGNED, TaskStatus.IN_PROGRESS),
        (TaskStatus.IN_PROGRESS, TaskStatus.WAITING),
        (TaskStatus.WAITING, TaskStatus.IN_PROGRESS),
        (TaskStatus.IN_PROGRESS, TaskStatus.IN_REVIEW),
        (TaskStatus.IN_REVIEW, TaskStatus.REVISION_REQUIRED),
        (TaskStatus.REVISION_REQUIRED, TaskStatus.IN_PROGRESS),
        (TaskStatus.IN_REVIEW, TaskStatus.COMPLETED),
        (TaskStatus.IN_REVIEW, TaskStatus.BLOCKED),
    ],
)
def test_valid_task_status_transitions_succeed(current: TaskStatus, target: TaskStatus) -> None:
    assert transition_task_status(current, target) is target


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (TaskStatus.BACKLOG, TaskStatus.COMPLETED),
        (TaskStatus.READY, TaskStatus.COMPLETED),
        (TaskStatus.ASSIGNED, TaskStatus.IN_REVIEW),
        (TaskStatus.COMPLETED, TaskStatus.IN_PROGRESS),
        (TaskStatus.CANCELLED, TaskStatus.READY),
    ],
)
def test_invalid_task_status_transitions_fail(current: TaskStatus, target: TaskStatus) -> None:
    with pytest.raises(ValueError, match="Invalid task status transition"):
        transition_task_status(current, target)


def test_build_backend_initial_state_requires_distinct_valid_uuids() -> None:
    org_id = uuid4()
    project_id = uuid4()
    execution_id = uuid4()
    thread_id = uuid4()

    state = build_backend_initial_state(
        organization_id=org_id,
        project_id=project_id,
        execution_id=execution_id,
        thread_id=thread_id,
        objective=OBJECTIVE,
    )

    assert state["organization_id"] == str(org_id)
    assert state["project_id"] == str(project_id)
    assert state["execution_id"] == str(execution_id)
    assert state["thread_id"] == str(thread_id)


def test_identity_validation_rejects_malformed_and_colliding_uuids() -> None:
    org_id = uuid4()
    project_id = uuid4()
    execution_id = uuid4()

    with pytest.raises(ValueError, match="valid UUID"):
        build_initial_state(organization_id="not-a-uuid", objective=OBJECTIVE)

    with pytest.raises(ValueError, match="valid UUID"):
        build_backend_initial_state(
            organization_id=org_id,
            project_id="",
            execution_id=execution_id,
            thread_id=uuid4(),
            objective=OBJECTIVE,
        )

    with pytest.raises(ValueError, match="distinct UUIDs"):
        build_backend_initial_state(
            organization_id=org_id,
            project_id=project_id,
            execution_id=project_id,
            thread_id=uuid4(),
            objective=OBJECTIVE,
        )


@pytest.mark.asyncio
async def test_graph_preserves_backend_identities_and_separates_stage_from_status() -> None:
    org_id = str(uuid4())
    project_id = str(uuid4())
    execution_id = str(uuid4())
    thread_id = str(uuid4())
    state = build_backend_initial_state(
        organization_id=org_id,
        project_id=project_id,
        execution_id=execution_id,
        thread_id=thread_id,
        objective=OBJECTIVE,
    )

    plan_only = await create_enterprise_graph(execute_specialists=False).ainvoke(
        state,
        config={"configurable": {"thread_id": thread_id}},
    )
    assert plan_only["organization_id"] == org_id
    assert plan_only["project_id"] == project_id
    assert plan_only["execution_id"] == execution_id
    assert plan_only["thread_id"] == thread_id
    assert plan_only["workflow_status"] == "RUNNING"
    assert plan_only["current_stage"] == "READY_FOR_EXECUTION"
    assert [task["status"] for task in plan_only["tasks"]] == [
        "ASSIGNED",
        "BACKLOG",
        "BACKLOG",
    ]

    full_run = await create_enterprise_graph().ainvoke(
        state,
        config={"configurable": {"thread_id": thread_id}},
    )
    assert full_run["organization_id"] == org_id
    assert full_run["project_id"] == project_id
    assert full_run["execution_id"] == execution_id
    assert full_run["thread_id"] == thread_id
    assert full_run["workflow_status"] == "COMPLETED"
    assert full_run["current_stage"] == "WORKFLOW_COMPLETED"
    assert [task["status"] for task in full_run["tasks"]] == [
        "COMPLETED",
        "COMPLETED",
        "COMPLETED",
    ]


@pytest.mark.asyncio
async def test_graph_rejects_raw_state_with_malformed_or_mismatched_thread_id() -> None:
    bad_state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    bad_state["execution_id"] = "malformed-execution-id"

    bad_result = await create_enterprise_graph().ainvoke(bad_state)
    assert bad_result["workflow_status"] == "FAILED"
    assert bad_result["current_stage"] == "INTAKE_REJECTED"
    assert bad_result["error_context"]["code"] == "INVALID_EXECUTION_IDENTITY"

    valid_state = build_initial_state(organization_id=uuid4(), objective=OBJECTIVE)
    mismatched = await create_enterprise_graph().ainvoke(
        valid_state,
        config={"configurable": {"thread_id": str(uuid4())}},
    )
    assert mismatched["workflow_status"] == "FAILED"
    assert mismatched["current_stage"] == "INTAKE_REJECTED"
    assert mismatched["error_context"]["code"] == "INVALID_EXECUTION_IDENTITY"

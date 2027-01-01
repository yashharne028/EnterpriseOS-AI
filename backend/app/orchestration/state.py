import operator
from typing import Annotated, Any, NotRequired
from uuid import UUID, uuid4

from typing_extensions import TypedDict

from app.models.workflow import ExecutionBudget


class EnterpriseState(TypedDict):
    """Serializable graph state. Domain IDs are deliberately distinct."""

    organization_id: str
    project_id: str
    execution_id: str
    thread_id: str
    objective: str
    constraints: list[str]
    context_references: list[str]
    project_plan: NotRequired[dict[str, Any]]
    tasks: NotRequired[list[dict[str, Any]]]
    execution_order: NotRequired[list[str]]
    task_results: Annotated[list[dict[str, Any]], operator.add]
    agent_assignments: Annotated[list[dict[str, Any]], operator.add]
    messages: Annotated[list[dict[str, Any]], operator.add]
    deliverables: Annotated[list[dict[str, Any]], operator.add]
    qa_results: Annotated[list[dict[str, Any]], operator.add]
    revision_history: Annotated[list[dict[str, Any]], operator.add]
    workflow_events: Annotated[list[dict[str, Any]], operator.add]
    current_stage: str
    workflow_status: str
    human_decision: str | None
    human_feedback: str | None
    execution_budget: dict[str, Any]
    plan_validation_errors: NotRequired[list[str]]
    error_context: NotRequired[dict[str, Any] | None]
    current_task_index: NotRequired[int]
    current_task_id: NotRequired[str | None]
    current_task_revision_count: NotRequired[int]
    current_task_result: NotRequired[dict[str, Any] | None]
    current_qa_review: NotRequired[dict[str, Any] | None]
    llm_calls_used: NotRequired[int]
    communication_rounds: NotRequired[dict[str, int]]


def _require_uuid(value: str | UUID | None, field_name: str, *, allow_generate: bool) -> str:
    if value is None:
        if allow_generate:
            return str(uuid4())
        raise ValueError(f"{field_name} is required and must be a valid UUID")
    raw = str(value).strip()
    if not raw:
        raise ValueError(f"{field_name} is required and must be a valid UUID")
    try:
        return str(UUID(raw))
    except ValueError as exc:
        raise ValueError(f"{field_name} must be a valid UUID") from exc


def validate_runtime_identities(
    state: EnterpriseState,
    *,
    runnable_thread_id: str | None = None,
) -> tuple[str, str, str, str]:
    """Validate UUID syntax, distinctness, and checkpoint thread consistency."""

    org_id = _require_uuid(state.get("organization_id"), "organization_id", allow_generate=False)
    project_id = _require_uuid(state.get("project_id"), "project_id", allow_generate=False)
    execution_id = _require_uuid(state.get("execution_id"), "execution_id", allow_generate=False)
    thread_id = _require_uuid(state.get("thread_id"), "thread_id", allow_generate=False)

    if len({org_id, project_id, execution_id, thread_id}) != 4:
        raise ValueError(
            "organization_id, project_id, execution_id, and thread_id must be distinct UUIDs"
        )

    if runnable_thread_id is not None:
        normalized_runnable_thread = _require_uuid(
            runnable_thread_id,
            "configurable.thread_id",
            allow_generate=False,
        )
        if normalized_runnable_thread != thread_id:
            raise ValueError(
                "RunnableConfig thread_id does not match state['thread_id']; "
                "arbitrary checkpoint thread overrides are not allowed"
            )

    return org_id, project_id, execution_id, thread_id


def _build_state_payload(
    *,
    organization_id: str,
    project_id: str,
    execution_id: str,
    thread_id: str,
    objective: str,
    constraints: list[str] | None,
    context_references: list[str] | None,
    execution_budget: ExecutionBudget | None,
) -> EnterpriseState:
    if len({organization_id, project_id, execution_id, thread_id}) != 4:
        raise ValueError(
            "organization_id, project_id, execution_id, and thread_id must be distinct UUIDs"
        )

    normalized_objective = objective.strip()
    if not 12 <= len(normalized_objective) <= 2000:
        raise ValueError("objective must contain between 12 and 2000 characters")

    constraint_values = [item.strip() for item in (constraints or [])]
    if len(constraint_values) > 30 or any(not item for item in constraint_values):
        raise ValueError("constraints must contain at most 30 non-empty values")

    references = [item.strip() for item in (context_references or [])]
    if len(references) > 30 or any(not item for item in references):
        raise ValueError("context_references must contain at most 30 non-empty values")

    budget = execution_budget or ExecutionBudget()
    return EnterpriseState(
        organization_id=organization_id,
        project_id=project_id,
        execution_id=execution_id,
        thread_id=thread_id,
        objective=normalized_objective,
        constraints=constraint_values,
        context_references=references,
        task_results=[],
        agent_assignments=[],
        messages=[],
        deliverables=[],
        qa_results=[],
        revision_history=[],
        workflow_events=[],
        current_stage="INTAKE",
        workflow_status="QUEUED",
        human_decision=None,
        human_feedback=None,
        execution_budget=budget.model_dump(mode="json"),
        error_context=None,
    )


def build_initial_state(
    *,
    organization_id: str | UUID,
    objective: str,
    constraints: list[str] | None = None,
    context_references: list[str] | None = None,
    project_id: str | UUID | None = None,
    execution_id: str | UUID | None = None,
    thread_id: str | UUID | None = None,
    execution_budget: ExecutionBudget | None = None,
) -> EnterpriseState:
    """Build a bounded initial state for local CLI or test execution."""

    return _build_state_payload(
        organization_id=_require_uuid(organization_id, "organization_id", allow_generate=False),
        project_id=_require_uuid(project_id, "project_id", allow_generate=True),
        execution_id=_require_uuid(execution_id, "execution_id", allow_generate=True),
        thread_id=_require_uuid(thread_id, "thread_id", allow_generate=True),
        objective=objective,
        constraints=constraints,
        context_references=context_references,
        execution_budget=execution_budget,
    )


def build_backend_initial_state(
    *,
    organization_id: str | UUID,
    project_id: str | UUID,
    execution_id: str | UUID,
    thread_id: str | UUID,
    objective: str,
    constraints: list[str] | None = None,
    context_references: list[str] | None = None,
    execution_budget: ExecutionBudget | None = None,
) -> EnterpriseState:
    """Build initial state using mandatory backend-issued identifiers."""

    return _build_state_payload(
        organization_id=_require_uuid(organization_id, "organization_id", allow_generate=False),
        project_id=_require_uuid(project_id, "project_id", allow_generate=False),
        execution_id=_require_uuid(execution_id, "execution_id", allow_generate=False),
        thread_id=_require_uuid(thread_id, "thread_id", allow_generate=False),
        objective=objective,
        constraints=constraints,
        context_references=context_references,
        execution_budget=execution_budget,
    )

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from pydantic import ValidationError

from app.agents.context import build_task_scoped_context
from app.agents.registry import AgentRegistry
from app.communication.coordinator import AgentCommunicationCoordinator
from app.communication.message_models import AgentMessage, AgentMessageType
from app.models.workflow import (
    AgentTaskResult,
    ExecutionBudget,
    PlannedTask,
    QAReview,
    QAVerdict,
)
from app.orchestration.state import EnterpriseState
from app.providers.specialist_runtime import SpecialistRuntimeProvider

SPECIALIST_AGENT_IDS = (
    "research_analyst",
    "legal_counsel",
    "technical_writer",
    "business_analyst",
)


class ProviderInvocationError(RuntimeError):
    def __init__(self, message: str, *, attempts: int) -> None:
        super().__init__(message)
        self.attempts = attempts


async def _invoke_with_retry(
    operation: Callable[[], Awaitable[Any]],
    *,
    retries: int,
    timeout_seconds: float,
    calls_used: int,
    max_calls: int,
) -> tuple[Any, int]:
    attempts = 0
    last_error: Exception | None = None

    for _ in range(retries + 1):
        if calls_used + attempts >= max_calls:
            raise ProviderInvocationError(
                "The configured LLM call budget has been exhausted.",
                attempts=attempts,
            )
        attempts += 1
        try:
            return await asyncio.wait_for(operation(), timeout=timeout_seconds), attempts
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            last_error = exc

    raise ProviderInvocationError(
        f"Provider operation failed after {attempts} bounded attempt(s): {last_error}",
        attempts=attempts,
    ) from last_error


def _current_task(state: EnterpriseState) -> PlannedTask:
    tasks = state.get("tasks", [])
    index = state.get("current_task_index", 0)
    if index < 0 or index >= len(tasks):
        raise ValueError(f"Current task index {index} is outside the task list")
    return PlannedTask.model_validate(tasks[index])


def _message(
    state: EnterpriseState,
    *,
    sender: str,
    recipient: str | None,
    task_id: str,
    message_type: AgentMessageType,
    content: str,
    related_message_id: UUID | None = None,
) -> dict[str, Any]:
    return AgentMessage(
        organization_id=UUID(state["organization_id"]),
        project_id=UUID(state["project_id"]),
        execution_id=UUID(state["execution_id"]),
        task_id=task_id,
        sender_agent_id=sender,
        recipient_agent_id=recipient,
        message_type=message_type,
        content=content,
        related_message_id=related_message_id,
    ).model_dump(mode="json")


def _event(
    state: EnterpriseState,
    event_type: str,
    *,
    task_id: str | None = None,
    agent_id: str | None = None,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "event_id": str(uuid4()),
        "sequence": len(state.get("workflow_events", [])) + 1,
        "organization_id": state["organization_id"],
        "project_id": state["project_id"],
        "execution_id": state["execution_id"],
        "task_id": task_id,
        "agent_id": agent_id,
        "type": event_type,
        "occurred_at": datetime.now(UTC).isoformat(),
        "schema_version": 1,
        "payload": payload or {},
    }


def _execution_failure(
    state: EnterpriseState,
    *,
    task: PlannedTask,
    agent_id: str,
    error_code: str,
    summary: str,
    attempts: int,
) -> dict[str, Any]:
    return {
        "workflow_status": "ESCALATED",
        "current_stage": "EXECUTION_ESCALATED",
        "error_context": {"code": error_code, "summary": summary},
        "messages": [
            _message(
                state,
                sender=agent_id,
                recipient="project_manager",
                task_id=task.task_id,
                message_type=AgentMessageType.BLOCKER,
                content=f"Task execution is blocked: {summary}",
            ),
            _message(
                state,
                sender=agent_id,
                recipient="project_manager",
                task_id=task.task_id,
                message_type=AgentMessageType.ESCALATION,
                content="Execution was escalated after the configured retry/budget policy.",
            ),
        ],
        "workflow_events": [
            _event(
                state,
                "task.execution_escalated",
                task_id=task.task_id,
                agent_id=agent_id,
                payload={"error_code": error_code, "attempts": attempts},
            )
        ],
    }


def make_specialist_execution_node(
    agent_id: str,
    *,
    registry: AgentRegistry,
    provider: SpecialistRuntimeProvider,
):
    """Create a distinct specialist node bound to the registered role prompt."""

    async def specialist_execution_node(state: EnterpriseState) -> dict[str, Any]:
        task = _current_task(state)
        if task.assigned_agent_id != agent_id:
            return _execution_failure(
                state,
                task=task,
                agent_id=agent_id,
                error_code="SPECIALIST_ROUTING_MISMATCH",
                summary=(
                    f"Task '{task.task_id}' is assigned to '{task.assigned_agent_id}', "
                    f"not '{agent_id}'."
                ),
                attempts=0,
            )

        specialist = registry.get(agent_id)
        budget = ExecutionBudget.model_validate(state["execution_budget"])
        calls_used = state.get("llm_calls_used", 0)
        task_context = build_task_scoped_context(
            state,
            task,
            revision_number=state.get("current_task_revision_count", 0),
        )
        communication_rounds = dict(state.get("communication_rounds", {}))
        communication = AgentCommunicationCoordinator(communication_rounds)
        clarification_messages: list[dict[str, Any]] = []
        if budget.max_debate_rounds_per_issue > 0:
            for dependency in task_context["dependency_results"]:
                exchange = communication.clarification_exchange(
                    organization_id=UUID(state["organization_id"]),
                    project_id=UUID(state["project_id"]),
                    execution_id=UUID(state["execution_id"]),
                    task_id=task.task_id,
                    requester_agent_id=agent_id,
                    responder_agent_id=dependency["agent_id"],
                    issue_id=f"{task.task_id}:{dependency['task_id']}",
                    question=(
                        f"Please confirm the approved summary from '{dependency['task_id']}' "
                        f"that is relevant to '{task.task_id}'."
                    ),
                    answer=(
                        f"Approved dependency summary: {dependency['summary']} "
                        "The complete approved result is present in task-scoped context."
                    ),
                    max_rounds=budget.max_debate_rounds_per_issue,
                )
                clarification_messages.extend(
                    message.model_dump(mode="json") for message in exchange
                )

        async def execute_and_validate() -> AgentTaskResult:
            raw_result = await provider.execute_task(
                agent=specialist,
                task=task,
                context=task_context,
            )
            return AgentTaskResult.model_validate(raw_result)

        try:
            result, attempts = await _invoke_with_retry(
                execute_and_validate,
                retries=budget.max_provider_retries,
                timeout_seconds=budget.provider_timeout_seconds,
                calls_used=calls_used,
                max_calls=budget.max_llm_calls,
            )
        except ProviderInvocationError as exc:
            return {
                **_execution_failure(
                    state,
                    task=task,
                    agent_id=agent_id,
                    error_code="SPECIALIST_PROVIDER_FAILED",
                    summary=str(exc),
                    attempts=exc.attempts,
                ),
                "llm_calls_used": calls_used + exc.attempts,
            }

        messages = [
            *clarification_messages,
            _message(
                state,
                sender="project_manager",
                recipient=agent_id,
                task_id=task.task_id,
                message_type=AgentMessageType.ASSIGNMENT,
                content=f"Execute the bounded task '{task.title}' against its acceptance criteria.",
            ),
            _message(
                state,
                sender=agent_id,
                recipient="project_manager",
                task_id=task.task_id,
                message_type=AgentMessageType.ACKNOWLEDGEMENT,
                content=f"Accepted assignment '{task.task_id}'.",
            ),
            _message(
                state,
                sender=agent_id,
                recipient="project_manager",
                task_id=task.task_id,
                message_type=AgentMessageType.PROGRESS,
                content=f"Started task-scoped execution for '{task.title}'.",
            ),
            _message(
                state,
                sender=agent_id,
                recipient="qa_compliance_officer",
                task_id=task.task_id,
                message_type=AgentMessageType.FINDING,
                content=result.summary,
            ),
            _message(
                state,
                sender=agent_id,
                recipient="qa_compliance_officer",
                task_id=task.task_id,
                message_type=AgentMessageType.HANDOFF,
                content="Structured task result submitted for independent QA review.",
            ),
        ]
        return {
            "current_task_result": result.model_dump(mode="json"),
            "current_stage": "QA_REVIEW",
            "workflow_status": "RUNNING",
            "llm_calls_used": calls_used + attempts,
            "communication_rounds": communication_rounds,
            "messages": messages,
            "workflow_events": [
                _event(
                    state,
                    "agent.task_completed",
                    task_id=task.task_id,
                    agent_id=agent_id,
                    payload={"result_status": result.status, "provider_attempts": attempts},
                )
            ],
        }

    return specialist_execution_node


def make_qa_review_node(
    *,
    registry: AgentRegistry,
    provider: SpecialistRuntimeProvider,
):
    async def qa_review_node(state: EnterpriseState) -> dict[str, Any]:
        task = _current_task(state)
        result = AgentTaskResult.model_validate(state["current_task_result"])
        reviewer = registry.get("qa_compliance_officer")
        budget = ExecutionBudget.model_validate(state["execution_budget"])
        calls_used = state.get("llm_calls_used", 0)

        async def review_and_validate() -> QAReview:
            raw_review = await provider.review_task(
                reviewer=reviewer,
                task=task,
                result=result,
                review_criteria=task.acceptance_criteria,
            )
            review = QAReview.model_validate(raw_review)
            if review.task_id != task.task_id:
                raise ValueError("QA review task_id does not match the active task")
            return review

        try:
            review, attempts = await _invoke_with_retry(
                review_and_validate,
                retries=budget.max_provider_retries,
                timeout_seconds=budget.provider_timeout_seconds,
                calls_used=calls_used,
                max_calls=budget.max_llm_calls,
            )
        except ProviderInvocationError as exc:
            return {
                **_execution_failure(
                    state,
                    task=task,
                    agent_id=reviewer.agent_id,
                    error_code="QA_PROVIDER_FAILED",
                    summary=str(exc),
                    attempts=exc.attempts,
                ),
                "llm_calls_used": calls_used + exc.attempts,
            }

        message_type = (
            AgentMessageType.REVIEW_FEEDBACK
            if review.verdict is QAVerdict.REJECTED
            else AgentMessageType.COMPLETION
            if review.verdict is QAVerdict.APPROVED
            else AgentMessageType.ESCALATION
        )
        message_content = (
            "; ".join(review.revision_instructions)
            if review.verdict is QAVerdict.REJECTED
            else review.summary
        )
        return {
            "current_qa_review": review.model_dump(mode="json"),
            "current_stage": f"QA_{review.verdict.value}",
            "workflow_status": "RUNNING",
            "llm_calls_used": calls_used + attempts,
            "qa_results": [review.model_dump(mode="json")],
            "messages": [
                _message(
                    state,
                    sender=reviewer.agent_id,
                    recipient=result.agent_id,
                    task_id=task.task_id,
                    message_type=message_type,
                    content=message_content,
                )
            ],
            "workflow_events": [
                _event(
                    state,
                    "qa.review_completed",
                    task_id=task.task_id,
                    agent_id=reviewer.agent_id,
                    payload={"verdict": review.verdict.value, "provider_attempts": attempts},
                )
            ],
        }

    return qa_review_node


def make_revision_request_node():
    async def revision_request_node(state: EnterpriseState) -> dict[str, Any]:
        task = _current_task(state)
        review = QAReview.model_validate(state["current_qa_review"])
        next_revision = state.get("current_task_revision_count", 0) + 1
        record = {
            "task_id": task.task_id,
            "revision_number": next_revision,
            "revision_source": "AUTONOMOUS_QA",
            "instructions": list(review.revision_instructions),
            "review_summary": review.summary,
        }
        return {
            "current_task_revision_count": next_revision,
            "current_task_result": None,
            "current_qa_review": None,
            "current_stage": "TASK_REVISION",
            "workflow_status": "RUNNING",
            "revision_history": [record],
            "workflow_events": [
                _event(
                    state,
                    "task.revision_requested",
                    task_id=task.task_id,
                    agent_id=task.assigned_agent_id,
                    payload={"revision_number": next_revision, "source": "AUTONOMOUS_QA"},
                )
            ],
        }

    return revision_request_node


def make_advance_task_node():
    async def advance_task_node(state: EnterpriseState) -> dict[str, Any]:
        task = _current_task(state)
        result = AgentTaskResult.model_validate(state["current_task_result"])
        tasks = state.get("tasks", [])
        next_index = state.get("current_task_index", 0) + 1

        update: dict[str, Any] = {
            "task_results": [result.model_dump(mode="json")],
            "current_task_result": None,
            "current_qa_review": None,
            "workflow_status": "RUNNING",
        }
        if next_index >= len(tasks):
            update.update(
                {
                    "current_stage": "WORKFLOW_COMPLETED",
                    "workflow_status": "COMPLETED",
                    "workflow_events": [
                        _event(
                            state,
                            "workflow.completed",
                            task_id=task.task_id,
                            payload={"approved_task_count": len(tasks)},
                        )
                    ],
                }
            )
            return update

        next_task = PlannedTask.model_validate(tasks[next_index])
        next_agent_id = next_task.assigned_agent_id or "project_manager"
        update.update(
            {
                "current_task_index": next_index,
                "current_task_id": next_task.task_id,
                "current_task_revision_count": 0,
                "current_stage": "SPECIALIST_EXECUTION",
                "messages": [
                    _message(
                        state,
                        sender=result.agent_id,
                        recipient=next_agent_id,
                        task_id=next_task.task_id,
                        message_type=AgentMessageType.HANDOFF,
                        content=(
                            f"Approved dependency output for '{task.task_id}' is available "
                            f"to the next task '{next_task.task_id}'."
                        ),
                    )
                ],
                "workflow_events": [
                    _event(
                        state,
                        "task.approved",
                        task_id=task.task_id,
                        agent_id=result.agent_id,
                        payload={"next_task_id": next_task.task_id},
                    )
                ],
            }
        )
        return update

    return advance_task_node


def make_escalation_node():
    async def execution_escalation_node(state: EnterpriseState) -> dict[str, Any]:
        task_id = state.get("current_task_id")
        review_data = state.get("current_qa_review")
        review = QAReview.model_validate(review_data) if review_data else None
        existing_error = state.get("error_context") or {}
        reason = (
            review.summary
            if review
            else existing_error.get("summary", "The workflow could not safely continue.")
        )
        error_code = existing_error.get("code", "QA_ESCALATION")
        agent_id = review.reviewer_agent_id if review else "project_manager"
        return {
            "workflow_status": "ESCALATED",
            "current_stage": "EXECUTION_ESCALATED",
            "error_context": {"code": error_code, "summary": reason},
            "messages": (
                [
                    _message(
                        state,
                        sender=agent_id,
                        recipient="project_manager",
                        task_id=task_id or "unknown_task",
                        message_type=AgentMessageType.ESCALATION,
                        content=reason,
                    )
                ]
                if task_id
                else []
            ),
            "workflow_events": [
                _event(
                    state,
                    "workflow.escalated",
                    task_id=task_id,
                    agent_id=agent_id,
                    payload={
                        "reason": reason,
                        "revision_count": state.get("current_task_revision_count", 0),
                    },
                )
            ],
        }

    return execution_escalation_node


def route_to_current_specialist(state: EnterpriseState) -> str:
    try:
        task = _current_task(state)
    except (ValueError, ValidationError):
        return "execution_escalated"
    agent_id = task.assigned_agent_id
    return agent_id if agent_id in SPECIALIST_AGENT_IDS else "execution_escalated"


def route_after_specialist(state: EnterpriseState) -> str:
    return "execution_escalated" if state.get("workflow_status") == "ESCALATED" else "qa_review"


def route_after_qa(state: EnterpriseState) -> str:
    if state.get("workflow_status") == "ESCALATED":
        return "escalate"
    review_data = state.get("current_qa_review")
    if not review_data:
        return "escalate"
    review = QAReview.model_validate(review_data)
    if review.verdict is QAVerdict.APPROVED:
        return "advance"
    if review.verdict is QAVerdict.ESCALATED:
        return "escalate"

    budget = ExecutionBudget.model_validate(state["execution_budget"])
    revision_count = state.get("current_task_revision_count", 0)
    return "revise" if revision_count < budget.max_revisions_per_task else "escalate"


def route_after_advance(state: EnterpriseState) -> str:
    if state.get("workflow_status") == "COMPLETED":
        return "end"
    return route_to_current_specialist(state)

from typing import Any
from uuid import UUID, uuid4

from langchain_core.runnables import RunnableConfig
from pydantic import ValidationError

from app.agents.registry import AgentRegistry
from app.models.workflow import (
    AgentAssignment,
    ExecutionBudget,
    PlannedTask,
    PlanningRequest,
    ProjectPlan,
    TaskStatus,
    transition_task_status,
)
from app.orchestration.events import build_error_context, build_workflow_event
from app.orchestration.retry import ProviderInvocationError, invoke_with_retry
from app.orchestration.state import EnterpriseState, validate_runtime_identities
from app.orchestration.validation import PlanValidationError, validate_and_assign_plan
from app.providers.base import PlanningProvider


def _can_emit_identity_event(state: EnterpriseState) -> bool:
    try:
        UUID(str(state.get("organization_id", "")))
        UUID(str(state.get("project_id", "")))
        UUID(str(state.get("execution_id", "")))
    except ValueError:
        return False
    return True


def make_project_manager_node(provider: PlanningProvider, registry: AgentRegistry):
    async def project_manager_node(
        state: EnterpriseState,
        config: RunnableConfig | None = None,
    ) -> dict[str, Any]:
        configurable = (config or {}).get("configurable", {})
        runnable_thread_id = (
            configurable.get("thread_id") if isinstance(configurable, dict) else None
        )

        try:
            validate_runtime_identities(state, runnable_thread_id=runnable_thread_id)
            budget = ExecutionBudget.model_validate(state["execution_budget"])
        except (ValidationError, ValueError) as exc:
            error_ctx = build_error_context(
                code="INVALID_EXECUTION_IDENTITY",
                summary=str(exc),
                category="IDENTITY",
            )
            update: dict[str, Any] = {
                "current_stage": "INTAKE_REJECTED",
                "workflow_status": "FAILED",
                "error_context": error_ctx,
            }
            if _can_emit_identity_event(state):
                update["workflow_events"] = [
                    build_workflow_event(
                        state,
                        "workflow.error",
                        payload={"code": error_ctx["code"], "summary": error_ctx["summary"]},
                    )
                ]
            return update

        calls_used = state.get("llm_calls_used", 0)
        request = PlanningRequest(
            objective=state["objective"],
            constraints=state["constraints"],
            context_references=state["context_references"],
            available_agent_ids=[agent.agent_id for agent in registry.list_active()],
        )

        async def plan_and_validate() -> ProjectPlan:
            raw_plan = await provider.generate_plan(request)
            plan = ProjectPlan.model_validate(raw_plan)
            if plan.objective.strip() != state["objective"].strip():
                raise ValueError("Provider plan objective does not match the CEO objective")
            return plan

        try:
            plan, attempts = await invoke_with_retry(
                plan_and_validate,
                operation_name="Project Manager planning",
                retries=budget.max_provider_retries,
                timeout_seconds=budget.provider_timeout_seconds,
                calls_used=calls_used,
                max_calls=budget.max_llm_calls,
            )
        except ProviderInvocationError as exc:
            error_ctx = build_error_context(
                code="PLANNING_PROVIDER_FAILED",
                summary=str(exc),
                category="PROVIDER",
                retryable=not exc.budget_exhausted,
            )
            return {
                "llm_calls_used": calls_used + exc.attempts,
                "current_stage": "PLAN_FAILED",
                "workflow_status": "FAILED",
                "error_context": error_ctx,
                "workflow_events": [
                    build_workflow_event(
                        state,
                        "workflow.error",
                        payload={
                            "code": error_ctx["code"],
                            "attempts": exc.attempts,
                        },
                    )
                ],
            }

        return {
            "project_plan": plan.model_dump(mode="json"),
            "llm_calls_used": calls_used + attempts,
            "current_stage": "PLAN_VALIDATION",
            "workflow_status": "RUNNING",
            "workflow_events": [
                build_workflow_event(
                    state,
                    "project.planning_started",
                    payload={"planner": "project_manager", "provider_attempts": attempts},
                )
            ],
        }

    return project_manager_node


def make_plan_validation_node(registry: AgentRegistry):
    async def plan_validation_node(state: EnterpriseState) -> dict[str, Any]:
        try:
            budget = ExecutionBudget.model_validate(state["execution_budget"])
            plan = ProjectPlan.model_validate(state["project_plan"])
            validated_plan, execution_order = validate_and_assign_plan(
                plan,
                registry=registry,
                budget=budget,
            )
        except (ValidationError, PlanValidationError, ValueError) as exc:
            error_ctx = build_error_context(
                code="PLAN_VALIDATION_FAILED",
                summary=str(exc),
                category="VALIDATION",
            )
            return {
                "plan_validation_errors": [error_ctx["summary"]],
                "current_stage": "PLAN_REJECTED",
                "workflow_status": "FAILED",
                "error_context": error_ctx,
                "workflow_events": [
                    build_workflow_event(
                        state,
                        "workflow.error",
                        payload={
                            "code": error_ctx["code"],
                            "summary": error_ctx["summary"],
                        },
                    )
                ],
            }

        return {
            "project_plan": validated_plan.model_dump(mode="json"),
            "tasks": [task.model_dump(mode="json") for task in validated_plan.tasks],
            "execution_order": execution_order,
            "current_stage": "TASK_DISPATCH",
            "workflow_status": "RUNNING",
            "plan_validation_errors": [],
            "workflow_events": [
                build_workflow_event(
                    state,
                    "project.plan_created",
                    payload={
                        "task_count": len(validated_plan.tasks),
                        "execution_order": execution_order,
                    },
                )
            ],
        }

    return plan_validation_node


def make_task_dispatcher_node(*, ready_only: bool = False):
    async def task_dispatcher_node(state: EnterpriseState) -> dict[str, Any]:
        assignments: list[dict[str, Any]] = []
        events: list[dict[str, Any]] = []
        updated_tasks: list[dict[str, Any]] = []
        sequence_number = len(state.get("workflow_events", [])) + 1

        raw_tasks = state.get("tasks", [])
        for index, task_data in enumerate(raw_tasks):
            task = PlannedTask.model_validate(task_data)
            agent_id = task.assigned_agent_id
            assignment = AgentAssignment(
                assignment_id=uuid4(),
                task_id=task.task_id,
                agent_id=agent_id,
            )
            assignments.append(assignment.model_dump(mode="json"))

            if index == 0 and task.status is TaskStatus.READY:
                task = task.model_copy(
                    update={"status": transition_task_status(task.status, TaskStatus.ASSIGNED)}
                )
            updated_tasks.append(task.model_dump(mode="json"))

            events.append(
                build_workflow_event(
                    state,
                    "task.created",
                    task_id=task.task_id,
                    payload={
                        "title": task.title,
                        "priority": task.priority.value,
                        "status": task.status.value,
                    },
                    sequence=sequence_number,
                )
            )
            sequence_number += 1
            events.append(
                build_workflow_event(
                    state,
                    "task.assigned",
                    task_id=task.task_id,
                    agent_id=agent_id,
                    payload={
                        "assignment_id": str(assignment.assignment_id),
                        "status": task.status.value,
                    },
                    sequence=sequence_number,
                )
            )
            sequence_number += 1

        return {
            "tasks": updated_tasks,
            "agent_assignments": assignments,
            "current_task_index": 0,
            "current_task_id": updated_tasks[0]["task_id"] if updated_tasks else None,
            "current_task_revision_count": 0,
            "llm_calls_used": state.get("llm_calls_used", 0),
            "communication_rounds": {},
            "current_stage": "READY_FOR_EXECUTION" if ready_only else "SPECIALIST_EXECUTION",
            "workflow_status": "RUNNING",
            "workflow_events": events,
        }

    return task_dispatcher_node


def route_after_project_manager(state: EnterpriseState) -> str:
    return "fail" if state.get("workflow_status") == "FAILED" else "validate"


def route_after_plan_validation(state: EnterpriseState) -> str:
    return "reject" if state.get("plan_validation_errors") else "dispatch"

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from pydantic import ValidationError

from app.agents.registry import AgentRegistry
from app.models.workflow import AgentAssignment, ExecutionBudget, PlanningRequest, ProjectPlan
from app.orchestration.state import EnterpriseState
from app.orchestration.validation import PlanValidationError, validate_and_assign_plan
from app.providers.base import PlanningProvider


def _event(
    state: EnterpriseState,
    event_type: str,
    *,
    task_id: str | None = None,
    agent_id: str | None = None,
    payload: dict[str, Any] | None = None,
    sequence: int | None = None,
) -> dict[str, Any]:
    return {
        "event_id": str(uuid4()),
        "sequence": sequence or len(state.get("workflow_events", [])) + 1,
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


def make_project_manager_node(provider: PlanningProvider, registry: AgentRegistry):
    async def project_manager_node(state: EnterpriseState) -> dict[str, Any]:
        request = PlanningRequest(
            objective=state["objective"],
            constraints=state["constraints"],
            context_references=state["context_references"],
            available_agent_ids=[agent.agent_id for agent in registry.list_active()],
        )
        plan = await provider.generate_plan(request)
        if plan.objective.strip() != state["objective"].strip():
            raise PlanValidationError("Provider plan objective does not match the CEO objective")

        return {
            "project_plan": plan.model_dump(mode="json"),
            "llm_calls_used": state.get("llm_calls_used", 0) + 1,
            "current_stage": "PLAN_VALIDATION",
            "workflow_status": "RUNNING",
            "workflow_events": [
                _event(
                    state,
                    "project.planning_started",
                    payload={"planner": "project_manager"},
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
            message = str(exc)
            return {
                "plan_validation_errors": [message],
                "current_stage": "PLAN_REJECTED",
                "workflow_status": "FAILED",
                "error_context": {"code": "PLAN_VALIDATION_FAILED", "summary": message},
                "workflow_events": [
                    _event(
                        state,
                        "workflow.error",
                        payload={"code": "PLAN_VALIDATION_FAILED", "summary": message},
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
                _event(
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
        sequence_number = len(state.get("workflow_events", [])) + 1

        for task in state.get("tasks", []):
            agent_id = task["assigned_agent_id"]
            assignment = AgentAssignment(
                assignment_id=uuid4(),
                task_id=task["task_id"],
                agent_id=agent_id,
            )
            assignments.append(assignment.model_dump(mode="json"))
            events.append(
                _event(
                    state,
                    "task.created",
                    task_id=task["task_id"],
                    payload={"title": task["title"], "priority": task["priority"]},
                    sequence=sequence_number,
                )
            )
            sequence_number += 1
            events.append(
                _event(
                    state,
                    "task.assigned",
                    task_id=task["task_id"],
                    agent_id=agent_id,
                    payload={"assignment_id": str(assignment.assignment_id)},
                    sequence=sequence_number,
                )
            )
            sequence_number += 1

        return {
            "agent_assignments": assignments,
            "current_task_index": 0,
            "current_task_id": state.get("tasks", [{}])[0].get("task_id"),
            "current_task_revision_count": 0,
            "llm_calls_used": state.get("llm_calls_used", 0),
            "communication_rounds": {},
            "current_stage": "READY_FOR_EXECUTION" if ready_only else "SPECIALIST_EXECUTION",
            "workflow_status": "RUNNING",
            "workflow_events": events,
        }

    return task_dispatcher_node


def route_after_plan_validation(state: EnterpriseState) -> str:
    return "reject" if state.get("plan_validation_errors") else "dispatch"

from collections.abc import Sequence

from pydantic import ValidationError

from app.agents.registry import AgentRegistry, AgentRegistryError
from app.models.workflow import (
    ExecutionBudget,
    PlannedTask,
    ProjectPlan,
    TaskStatus,
    transition_task_status,
)


class PlanValidationError(ValueError):
    """Raised when a proposed plan violates execution or delegation rules."""


def validate_and_assign_plan(
    plan_data: ProjectPlan | dict[str, object],
    *,
    registry: AgentRegistry,
    budget: ExecutionBudget,
) -> tuple[ProjectPlan, list[str]]:
    """Validate plan integrity, resolve agents and return a deterministic task order."""

    try:
        plan = (
            plan_data
            if isinstance(plan_data, ProjectPlan)
            else ProjectPlan.model_validate(plan_data)
        )
    except ValidationError as exc:
        raise PlanValidationError(f"Invalid project plan: {exc}") from exc

    if len(plan.tasks) > budget.max_tasks:
        raise PlanValidationError(
            f"Plan contains {len(plan.tasks)} tasks; budget allows {budget.max_tasks}"
        )

    task_ids = {task.task_id for task in plan.tasks}
    assigned_tasks: list[PlannedTask] = []

    for task in plan.tasks:
        unknown_dependencies = set(task.dependencies) - task_ids
        if unknown_dependencies:
            raise PlanValidationError(
                f"Task '{task.task_id}' has unknown dependencies: "
                f"{', '.join(sorted(unknown_dependencies))}"
            )
        if task.task_id in task.dependencies:
            raise PlanValidationError(f"Task '{task.task_id}' cannot depend on itself")

        try:
            if task.assigned_agent_id:
                agent = registry.get(task.assigned_agent_id)
                if not set(task.required_capabilities).issubset(set(agent.capabilities)):
                    raise PlanValidationError(
                        f"Agent '{agent.agent_id}' lacks capabilities for task '{task.task_id}'"
                    )
            else:
                agent = registry.match_capabilities(task.required_capabilities)
        except AgentRegistryError as exc:
            raise PlanValidationError(f"Cannot assign task '{task.task_id}': {exc}") from exc

        initial_status = (
            transition_task_status(task.status, TaskStatus.READY)
            if not task.dependencies
            else TaskStatus.BACKLOG
        )
        assigned_tasks.append(
            task.model_copy(update={"assigned_agent_id": agent.agent_id, "status": initial_status})
        )

    execution_order = _topological_order(assigned_tasks)
    tasks_by_id = {task.task_id: task for task in assigned_tasks}
    ordered_tasks = [tasks_by_id[task_id] for task_id in execution_order]
    validated_plan = plan.model_copy(update={"tasks": ordered_tasks})
    return validated_plan, execution_order


def _topological_order(tasks: Sequence[PlannedTask]) -> list[str]:
    remaining = {task.task_id: set(task.dependencies) for task in tasks}
    ordered: list[str] = []

    while remaining:
        ready = sorted(task_id for task_id, deps in remaining.items() if not deps)
        if not ready:
            cycle_members = ", ".join(sorted(remaining))
            raise PlanValidationError(
                f"Task dependencies contain a cycle involving: {cycle_members}"
            )

        for task_id in ready:
            ordered.append(task_id)
            remaining.pop(task_id)
        for dependencies in remaining.values():
            dependencies.difference_update(ready)

    return ordered

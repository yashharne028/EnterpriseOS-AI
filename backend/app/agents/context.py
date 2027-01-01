from app.models.workflow import PlannedTask
from app.orchestration.state import EnterpriseState


def build_task_scoped_context(
    state: EnterpriseState,
    task: PlannedTask,
    *,
    revision_number: int,
) -> dict:
    """Return only the objective and approved results of this task's dependencies."""

    dependency_ids = set(task.dependencies)
    dependency_results = [
        {
            "task_id": result["task_id"],
            "agent_id": result["agent_id"],
            "summary": result["summary"],
            "content": result["content"],
            "evidence": result.get("evidence", []),
        }
        for result in state.get("task_results", [])
        if result.get("task_id") in dependency_ids
    ]

    return {
        "objective": state["objective"],
        "constraints": list(state.get("constraints", [])),
        "context_references": list(state.get("context_references", [])),
        "task_id": task.task_id,
        "acceptance_criteria": list(task.acceptance_criteria),
        "dependency_results": dependency_results,
        "revision_number": revision_number,
    }

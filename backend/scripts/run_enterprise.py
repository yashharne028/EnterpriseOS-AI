import argparse
import asyncio
import json
from uuid import uuid4

from app.orchestration.graph import create_enterprise_graph
from app.orchestration.state import build_initial_state
from app.providers.runtime import AIRuntimeSettings, create_planning_provider


async def run(objective: str, *, plan_only: bool = False) -> None:
    runtime_settings = AIRuntimeSettings.from_environment()
    provider = create_planning_provider(runtime_settings)
    state = build_initial_state(
        organization_id=uuid4(),
        objective=objective,
    )
    graph = create_enterprise_graph(
        provider=provider,
        execute_specialists=not plan_only,
    )
    result = await graph.ainvoke(
        state,
        config={"configurable": {"thread_id": state["thread_id"]}},
    )

    report = {
        "runtime_mode": f"LOCAL_{runtime_settings.provider_mode.value.upper()}",
        "provider": runtime_settings.provider_mode.value,
        "execution_scope": (
            "PLANNING_AND_ASSIGNMENT_ONLY" if plan_only else "MOCK_MULTI_AGENT_EXECUTION_AND_QA"
        ),
        "notice": (
            "Deterministic local mock demonstration. No live LLM, external tools, database "
            "persistence, API integration, or human approval is performed."
        ),
        "organization_id": result["organization_id"],
        "project_id": result["project_id"],
        "execution_id": result["execution_id"],
        "thread_id": result["thread_id"],
        "workflow_status": result["workflow_status"],
        "current_stage": result["current_stage"],
        "task_statuses": {task["task_id"]: task["status"] for task in result.get("tasks", [])},
        "project_plan": result.get("project_plan"),
        "execution_order": result.get("execution_order", []),
        "agent_assignments": result.get("agent_assignments", []),
        "completed_task_results": result.get("task_results", []),
        "qa_reviews": result.get("qa_results", []),
        "revision_history": result.get("revision_history", []),
        "agent_messages": result.get("messages", []),
        "communication_rounds": result.get("communication_rounds", {}),
        "event_types": [event["type"] for event in result.get("workflow_events", [])],
        "plan_validation_errors": result.get("plan_validation_errors", []),
        "error_context": result.get("error_context"),
    }
    print(json.dumps(report, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the EnterpriseOS AI local mock multi-agent workflow."
    )
    parser.add_argument(
        "--objective",
        default="Prepare a comprehensive data privacy policy for a new technology startup.",
        help="CEO objective to decompose into a bounded project plan.",
    )
    parser.add_argument(
        "--plan-only",
        action="store_true",
        help="Stop after planning and assignment, without executing specialists or QA.",
    )
    args = parser.parse_args()
    asyncio.run(run(args.objective, plan_only=args.plan_only))


if __name__ == "__main__":
    main()

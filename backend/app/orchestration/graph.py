from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph

from app.agents.registry import AgentRegistry, build_default_registry
from app.orchestration.execution import (
    SPECIALIST_AGENT_IDS,
    make_advance_task_node,
    make_escalation_node,
    make_qa_review_node,
    make_revision_request_node,
    make_specialist_execution_node,
    route_after_advance,
    route_after_qa,
    route_after_specialist,
    route_to_current_specialist,
)
from app.orchestration.nodes import (
    make_plan_validation_node,
    make_project_manager_node,
    make_task_dispatcher_node,
    route_after_plan_validation,
    route_after_project_manager,
)
from app.orchestration.state import EnterpriseState
from app.providers.base import PlanningProvider
from app.providers.runtime import (
    create_planning_provider,
    create_qa_review_provider,
    create_specialist_runtime_provider,
)
from app.providers.specialist_runtime import (
    QAReviewProvider,
    SpecialistExecutionProvider,
)


def _resolve_qa_provider(
    specialist_provider: SpecialistExecutionProvider | None,
    qa_provider: QAReviewProvider | None,
) -> QAReviewProvider:
    if qa_provider is not None:
        return qa_provider
    if specialist_provider is not None and hasattr(specialist_provider, "review_task"):
        return specialist_provider  # type: ignore[return-value]
    return create_qa_review_provider()


def create_enterprise_graph(
    *,
    checkpointer: Any = None,
    config: RunnableConfig | None = None,
    registry: AgentRegistry | None = None,
    provider: PlanningProvider | None = None,
    specialist_provider: SpecialistExecutionProvider | None = None,
    qa_provider: QAReviewProvider | None = None,
    execute_specialists: bool = True,
):
    """Compile the planning graph, optionally extending it through bounded QA.

    Member 2 supplies production persistence and stable thread identity. This module
    owns agent execution/routing and never opens database connections or API routes.
    """

    active_registry = registry or build_default_registry()
    active_planning_provider = provider or create_planning_provider()
    active_specialist_provider = (
        specialist_provider
        if specialist_provider is not None
        else create_specialist_runtime_provider()
    )
    active_qa_provider = _resolve_qa_provider(specialist_provider, qa_provider)

    builder = StateGraph(EnterpriseState)
    builder.add_node(
        "project_manager",
        make_project_manager_node(active_planning_provider, active_registry),
    )
    builder.add_node("plan_validation", make_plan_validation_node(active_registry))
    builder.add_node(
        "task_dispatcher",
        make_task_dispatcher_node(ready_only=not execute_specialists),
    )

    builder.add_edge(START, "project_manager")
    builder.add_conditional_edges(
        "project_manager",
        route_after_project_manager,
        {"validate": "plan_validation", "fail": END},
    )
    builder.add_conditional_edges(
        "plan_validation",
        route_after_plan_validation,
        {"dispatch": "task_dispatcher", "reject": END},
    )

    if execute_specialists:
        for agent_id in SPECIALIST_AGENT_IDS:
            builder.add_node(
                agent_id,
                make_specialist_execution_node(
                    agent_id,
                    registry=active_registry,
                    provider=active_specialist_provider,
                ),
            )

        builder.add_node(
            "qa_review",
            make_qa_review_node(
                registry=active_registry,
                provider=active_qa_provider,
            ),
        )
        builder.add_node("revision_request", make_revision_request_node())
        builder.add_node("advance_task", make_advance_task_node())
        builder.add_node("execution_escalated", make_escalation_node())

        specialist_routes = {agent_id: agent_id for agent_id in SPECIALIST_AGENT_IDS}
        specialist_routes["execution_escalated"] = "execution_escalated"

        builder.add_conditional_edges(
            "task_dispatcher",
            route_to_current_specialist,
            specialist_routes,
        )

        for agent_id in SPECIALIST_AGENT_IDS:
            builder.add_conditional_edges(
                agent_id,
                route_after_specialist,
                {"qa_review": "qa_review", "execution_escalated": "execution_escalated"},
            )

        builder.add_conditional_edges(
            "qa_review",
            route_after_qa,
            {
                "revise": "revision_request",
                "advance": "advance_task",
                "escalate": "execution_escalated",
            },
        )
        builder.add_conditional_edges(
            "revision_request",
            route_to_current_specialist,
            specialist_routes,
        )
        builder.add_conditional_edges(
            "advance_task",
            route_after_advance,
            {**specialist_routes, "end": END},
        )
        builder.add_edge("execution_escalated", END)
    else:
        builder.add_edge("task_dispatcher", END)

    compiled = builder.compile(checkpointer=checkpointer)
    return compiled.with_config(config) if config else compiled
